"""ResearchService: keeps every research in memory and runs the manager for it.

start() creates a research and runs the manager until it pauses (a question), finishes (the report)
or fails. answer() records the user's reply and resumes the same manager with its history.
cancel() stops a running or waiting research. A per-research lock prevents double runs.
"""

from __future__ import annotations

import asyncio
from typing import Any

from agents import Agent, RunConfig, Runner
from agents.exceptions import MaxTurnsExceeded

from .config import LIMITS, SEARCH_MODE, Limits
from .contracts import UserAction, UserAnswer
from .hooks import ManagerHooks
from .logging_utils import RunLogger
from .manager_agent import manager_agent
from .state import ResearchState, ResearchStatus
from .tools import ManagerContext


class ResearchBusyError(RuntimeError):
    """The research is already running (for example after a repeated click)."""


class UnknownResearchError(KeyError):
    """No research with this id."""


class ResearchService:
    def __init__(
        self,
        limits: Limits = LIMITS,
        mock: bool | None = None,
        manager: Agent[ManagerContext] | None = None,
        run_config: RunConfig | None = None,
        logger: RunLogger | None = None,
    ) -> None:
        self.limits = limits
        self.mock = SEARCH_MODE == "mock" if mock is None else mock
        self.manager = manager or manager_agent
        self.run_config = run_config
        self.logger = logger or RunLogger()
        self._states: dict[str, ResearchState] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._tasks: dict[str, asyncio.Task] = {}

    # ------------------------------------------------------------------ queries

    def get(self, research_id: str) -> ResearchState:
        try:
            return self._states[research_id]
        except KeyError as exc:
            raise UnknownResearchError(research_id) from exc

    def list_for_session(self, session_id: str) -> list[ResearchState]:
        return [s for s in self._states.values() if s.session_id == session_id]

    def is_running(self, research_id: str) -> bool:
        lock = self._locks.get(research_id)
        return bool(lock and lock.locked())

    # ------------------------------------------------------------------ commands

    def create(self, session_id: str, request: str, mock: bool | None = None) -> ResearchState:
        """Register a new research (not started yet), so the UI can show it while it runs."""
        request = request.strip()
        if not request:
            raise ValueError("the research request is empty")
        state = ResearchState(session_id=session_id, original_request=request,
                              mock_search=self.mock if mock is None else mock)
        self._states[state.research_id] = state
        self._locks[state.research_id] = asyncio.Lock()
        return state

    async def begin(self, research_id: str) -> ResearchState:
        """Run the manager on a research created with create()."""
        state = self.get(research_id)
        if state.counters.manager_runs:
            raise ResearchBusyError(f"research {research_id} was already started")
        self.logger.event(state, "started", request=state.original_request, mock=state.mock_search)
        await self._run_segment(state, {"role": "user", "content": f"New research request: {state.original_request}"})
        return state

    async def start(self, session_id: str, request: str, mock: bool | None = None) -> ResearchState:
        state = self.create(session_id, request, mock)
        return await self.begin(state.research_id)

    async def answer(
        self,
        research_id: str,
        question_id: str,
        action: UserAction = "answer",
        answers: list[str] | None = None,
        free_text: str = "",
    ) -> ResearchState:
        state = self.get(research_id)
        if self.is_running(research_id):
            raise ResearchBusyError(f"research {research_id} is already running")
        answer = UserAnswer(question_id=question_id, action=action, answers=answers or [], free_text=free_text)
        clarification = state.record_answer(answer)  # raises on duplicate or unknown question ids
        self.logger.event(state, "answered", question_id=question_id, action=action, answer=answer.as_text())
        if state.status is ResearchStatus.CANCELLED:
            self._close_cancelled(state)
            return state
        await self._run_segment(state, {"role": "user", "content": state.answer_message(clarification)})
        return state

    async def cancel(self, research_id: str) -> ResearchState:
        state = self.get(research_id)
        if state.is_closed:
            return state
        state.cancel_requested = True
        task = self._tasks.get(research_id)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001 - the run is being stopped
                pass
        if state.pending_question is not None:
            state.answered_question_ids.append(state.pending_question.question_id)
            state.pending_question = None
        self._close_cancelled(state)
        return state

    # ------------------------------------------------------------------ the manager run

    async def _run_segment(self, state: ResearchState, new_item: dict[str, Any]) -> None:
        lock = self._locks[state.research_id]
        if lock.locked():
            raise ResearchBusyError(f"research {state.research_id} is already running")
        async with lock:
            if state.is_closed:
                return
            turns_left = state.manager_turns_left(self.limits)
            if turns_left == 0:
                self._fail(state, f"the manager turn limit ({self.limits.manager_max_turns_total}) is used up")
                return
            state.set_status(ResearchStatus.WORKING)
            state.counters.manager_runs += 1
            ctx = ManagerContext(state=state, limits=self.limits, mock=state.mock_search, run_config=self.run_config)
            task = asyncio.create_task(Runner.run(
                self.manager,
                state.history + [new_item],
                context=ctx,
                hooks=ManagerHooks(),
                max_turns=min(self.limits.manager_max_turns_per_segment, turns_left),
                run_config=self.run_config,
            ))
            self._tasks[state.research_id] = task
            try:
                result = await task
            except asyncio.CancelledError:
                if not state.cancel_requested:
                    raise
                self._close_cancelled(state)
                return
            except MaxTurnsExceeded:
                self._fail(state, "the manager reached its turn limit before finishing")
                return
            except Exception as exc:  # noqa: BLE001 - shown to the user as a failure with an explanation
                self._fail(state, f"{type(exc).__name__}: {exc}")
                return
            finally:
                self._tasks.pop(state.research_id, None)

            state.history = result.to_input_list()
            self._settle(state, result.final_output)
            self.logger.flush(state)

    def _settle(self, state: ResearchState, final_output: Any) -> None:
        """Set the status after a manager run ended normally."""
        if state.cancel_requested:
            self._close_cancelled(state)
        elif state.pending_question is not None:
            state.set_status(ResearchStatus.WAITING)
            self.logger.event(state, "waiting", question_id=state.pending_question.question_id,
                              kind=state.pending_question.kind)
        elif state.report is not None:
            state.set_status(ResearchStatus.COMPLETED, "the report is ready")
            self.logger.event(state, "completed", findings=len(state.findings), sources=len(state.sources))
        else:
            self._fail(state, f"the manager ended without a report: {str(final_output)[:400]}")

    # ------------------------------------------------------------------ endings

    def progress_note(self, state: ResearchState) -> str:
        """What was done and what is missing (shown when a research ends early)."""
        plan = state.current_plan
        done = [
            f"plan v{plan.version} ({'approved' if state.is_plan_approved else 'not approved'})" if plan else "no plan",
            f"{state.counters.searches} searches",
            f"{len(state.findings)} findings",
            f"{len(state.sources)} sources",
        ]
        missing = []
        if plan is None:
            missing.append("a research plan")
        elif not state.is_plan_approved:
            missing.append("approval of the plan")
        if not state.findings:
            missing.append("findings")
        if state.report is None:
            missing.append("the final report")
        return f"Done: {', '.join(done)}. Missing: {', '.join(missing) or 'nothing'}."

    def _fail(self, state: ResearchState, reason: str) -> None:
        state.error = reason
        state.tools_locked = False
        state.set_status(ResearchStatus.FAILED, f"{reason}. {self.progress_note(state)}")
        self.logger.event(state, "failed", reason=reason)
        self.logger.flush(state)

    def _close_cancelled(self, state: ResearchState) -> None:
        state.tools_locked = False
        state.set_status(ResearchStatus.CANCELLED, f"Cancelled by the user. {self.progress_note(state)}")
        self.logger.event(state, "cancelled")
        self.logger.flush(state)
