"""The state of one research conversation, kept in memory for the life of the server process.

Code owns the state: it stores what the agents produced, enforces the plan-approval gate and the
limits, and records every decision and tool call. The research order is decided by the manager.
"""

from __future__ import annotations

import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from .config import Limits
from .contracts import (
    ClarificationKind,
    ClarificationQuestion,
    ClarificationRequest,
    Finding,
    PendingQuestion,
    PlanVersion,
    ReportData,
    ResearchPlan,
    Source,
    UserAnswer,
    utc_now,
)


class ResearchStatus(str, Enum):
    WORKING = "working"
    WAITING = "waiting"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


TERMINAL_STATUSES = {ResearchStatus.COMPLETED, ResearchStatus.CANCELLED, ResearchStatus.FAILED}


class UnknownQuestionError(ValueError):
    """The answer refers to a question that is not the pending one."""


class DuplicateAnswerError(ValueError):
    """The question was already answered (for example after a repeated click)."""


class ResearchClosedError(ValueError):
    """The research is completed, cancelled or failed."""


class Counters(BaseModel):
    """Usage counters for the whole research. They accumulate across stop and resume."""

    searches: int = 0
    clarification_rounds: int = 0
    retries: int = 0
    manager_turns: int = 0
    manager_runs: int = 0
    inner_agent_runs: int = 0
    web_search_requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class Clarification(BaseModel):
    """One clarification round: the questions and, once given, the user's answer."""

    question_id: str
    round: int
    kind: ClarificationKind
    questions: list[ClarificationQuestion]
    context: str = ""
    plan_version: int | None = None
    asked_at: str = Field(default_factory=utc_now)
    answer: UserAnswer | None = None
    answered_at: str | None = None


class Decision(BaseModel):
    """A manager decision: the tool it chose and a short operational reason."""

    at: str = Field(default_factory=utc_now)
    tool: str
    args_summary: str = ""
    reason: str = ""


class ToolLogEntry(BaseModel):
    """One line of the tool-call log: input, a summary of the output, the research status, errors."""

    at: str = Field(default_factory=utc_now)
    tool: str
    input_summary: str = ""
    output_summary: str = ""
    status: str = ""
    research_status: str = ""
    error: str | None = None


class ResearchState(BaseModel):
    """Everything saved for one conversation."""

    session_id: str
    research_id: str = Field(default_factory=lambda: f"R-{uuid.uuid4().hex[:8]}")
    status: ResearchStatus = ResearchStatus.WORKING
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)

    original_request: str
    mock_search: bool = False
    refined_request: str = ""
    clarifications: list[Clarification] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)

    plans: list[PlanVersion] = Field(default_factory=list)
    approved_plan_version: int | None = None

    findings: list[Finding] = Field(default_factory=list)
    sources: dict[str, Source] = Field(default_factory=dict)

    pending_question: PendingQuestion | None = None
    report: ReportData | None = None
    final_markdown: str = ""

    counters: Counters = Field(default_factory=Counters)
    history: list[dict[str, Any]] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    tool_log: list[ToolLogEntry] = Field(default_factory=list)

    error: str | None = None
    end_note: str = ""
    cancel_requested: bool = False
    tools_locked: bool = False
    answered_question_ids: list[str] = Field(default_factory=list)
    query_attempts: dict[str, int] = Field(default_factory=dict)
    # Test-only fault injection for mock search: the first queries that reach a search get these outcomes
    # ("fail", "empty" or "timeout"), one per query, and keep it on retries.
    mock_faults: list[str] = Field(default_factory=list)
    mock_fault_by_query: dict[str, str] = Field(default_factory=dict)

    # ------------------------------------------------------------------ basics

    def mock_fault_for(self, query: str) -> str | None:
        """The forced mock outcome for a query (assigned from mock_faults the first time it is searched)."""
        if query not in self.mock_fault_by_query and self.mock_faults:
            self.mock_fault_by_query[query] = self.mock_faults.pop(0)
        return self.mock_fault_by_query.get(query)

    def touch(self) -> None:
        self.updated_at = utc_now()

    @property
    def is_closed(self) -> bool:
        return self.status in TERMINAL_STATUSES

    def set_status(self, status: ResearchStatus, note: str = "") -> None:
        self.status = status
        if note:
            self.end_note = note
        self.touch()

    # ------------------------------------------------------------------ plan

    @property
    def current_plan(self) -> PlanVersion | None:
        return self.plans[-1] if self.plans else None

    @property
    def is_plan_approved(self) -> bool:
        plan = self.current_plan
        return plan is not None and self.approved_plan_version == plan.version

    def add_plan(self, plan: ResearchPlan) -> PlanVersion:
        """Store a new plan version.

        A new version keeps the approval only if the previous version was approved and the scope
        did not change: the planner says so AND the topics and scope fields are the same. Any change
        of scope needs a new approval from the user.
        """
        previous = self.current_plan
        version = PlanVersion(version=len(self.plans) + 1, plan=plan)
        carry = (
            previous is not None
            and self.approved_plan_version == previous.version
            and not plan.scope_change_from_previous
            and _same_scope(previous.plan, plan)
        )
        self.plans.append(version)
        if carry:
            self.approved_plan_version = version.version
            version.approval_note = (
                f"approval carried over from v{previous.version} (query refinement inside the approved scope)"
            )
        if plan.refined_question.strip():
            self.refined_request = plan.refined_question.strip()
        for assumption in plan.assumptions:
            if assumption not in self.assumptions:
                self.assumptions.append(assumption)
        self.touch()
        return version

    def approve_plan(self, version: int) -> None:
        plan = self.current_plan
        if plan is None or plan.version != version:
            raise ValueError(f"plan v{version} is not the current plan")
        self.approved_plan_version = version
        plan.approval_note = "approved by the user"
        self.touch()

    # ------------------------------------------------------------------ sources and findings

    def add_source(self, title: str, url: str, query: str, page_age: str | None = None, mock: bool = False) -> str:
        """Store a source returned by a search and return its id. The same URL keeps one id."""
        url = url.strip()
        for source in self.sources.values():
            if source.url == url:
                return source.source_id
        source_id = f"S{len(self.sources) + 1}"
        self.sources[source_id] = Source(
            source_id=source_id, title=title.strip() or url, url=url, query=query, page_age=page_age, mock=mock
        )
        self.touch()
        return source_id

    def add_finding(self, query: str, summary: str, source_ids: list[str], mock: bool = False) -> Finding:
        known = [sid for sid in dict.fromkeys(source_ids) if sid in self.sources]
        finding = Finding(
            finding_id=f"F{len(self.findings) + 1}",
            query=query,
            summary=summary,
            source_ids=known,
            plan_version=self.current_plan.version if self.current_plan else None,
            mock=mock,
        )
        self.findings.append(finding)
        self.touch()
        return finding

    # ------------------------------------------------------------------ clarification

    def clarification_rounds_left(self, limits: Limits) -> int:
        return max(0, limits.max_clarification_rounds - self.counters.clarification_rounds)

    def register_question(self, request: ClarificationRequest) -> PendingQuestion:
        """Record a question for the user and move the research to the waiting state.

        Every wait counts as one clarification round, plan approval included.
        """
        if self.is_closed:
            raise ResearchClosedError(f"research is {self.status.value}")
        if self.pending_question is not None:
            raise ValueError(f"question {self.pending_question.question_id} is still waiting for an answer")
        self.counters.clarification_rounds += 1
        question_id = f"Q{len(self.clarifications) + 1}"
        plan_version = request.plan_version
        if request.kind == "plan_approval" and plan_version is None and self.current_plan:
            plan_version = self.current_plan.version
        pending = PendingQuestion(
            question_id=question_id,
            research_id=self.research_id,
            kind=request.kind,
            questions=request.questions,
            context=request.context,
            plan_version=plan_version,
        )
        self.clarifications.append(
            Clarification(
                question_id=question_id,
                round=self.counters.clarification_rounds,
                kind=request.kind,
                questions=request.questions,
                context=request.context,
                plan_version=plan_version,
            )
        )
        self.pending_question = pending
        self.tools_locked = True
        self.set_status(ResearchStatus.WAITING)
        return pending

    def record_answer(self, answer: UserAnswer) -> Clarification:
        """Attach the user's answer to the pending question and leave the waiting state.

        Raises DuplicateAnswerError for an answer to an already-answered question, and
        UnknownQuestionError when no question with that id is waiting.
        """
        if answer.question_id in self.answered_question_ids:
            raise DuplicateAnswerError(f"question {answer.question_id} was already answered")
        if self.is_closed:
            raise ResearchClosedError(f"research is {self.status.value}")
        pending = self.pending_question
        if pending is None or pending.question_id != answer.question_id:
            raise UnknownQuestionError(f"question {answer.question_id} is not waiting for an answer")
        if answer.action == "approve_plan":
            if pending.kind != "plan_approval" or pending.plan_version is None:
                raise ValueError("this question is not a plan approval")
            self.approve_plan(pending.plan_version)

        clarification = next(c for c in self.clarifications if c.question_id == answer.question_id)
        clarification.answer = answer
        clarification.answered_at = utc_now()
        self.answered_question_ids.append(answer.question_id)
        self.pending_question = None
        self.tools_locked = False
        if answer.action == "cancel":
            self.cancel_requested = True
            self.set_status(ResearchStatus.CANCELLED, "the user cancelled the research")
        else:
            self.set_status(ResearchStatus.WORKING)
        return clarification

    def answer_message(self, clarification: Clarification) -> str:
        """The message that gives the user's answer to the manager (app state does not reach the model by itself)."""
        answer = clarification.answer
        assert answer is not None
        questions = " / ".join(q.text for q in clarification.questions)
        header = f"[Answer to {clarification.question_id} ({clarification.kind}"
        if clarification.plan_version is not None:
            header += f", plan v{clarification.plan_version}"
        header += ")]"
        if answer.action == "approve_plan":
            body = f"The user APPROVED plan v{clarification.plan_version}. You may now search within this plan."
            if answer.as_text():
                body += f" Comment: {answer.as_text()}"
        elif answer.action == "proceed_with_assumptions":
            body = (
                "The user asks you to continue with explicit assumptions instead of answering. "
                "State the assumptions in the plan and in the report."
            )
            if answer.as_text():
                body += f" Note: {answer.as_text()}"
        elif answer.action == "cancel":
            body = "The user cancelled the research. Stop."
        else:
            body = f"Questions: {questions}\nUser answer: {answer.as_text()}"
            if clarification.kind == "plan_approval":
                body += (
                    f"\nThis is NOT an approval: plan v{clarification.plan_version} stays unapproved (only the "
                    "app's Approve button approves). If the answer asks for a change, call plan_research with "
                    "requested_change and then ask for approval of the new version. If it only says to approve, "
                    "ask for approval again and tell the user to press the button 'אשר תוכנית'. Never call "
                    "plan_research just to record an approval."
                )
        return f"{header}\n{body}"

    # ------------------------------------------------------------------ limits

    def searches_left(self, limits: Limits) -> int:
        return max(0, limits.max_searches - self.counters.searches)

    def manager_turns_left(self, limits: Limits) -> int:
        return max(0, limits.manager_max_turns_total - self.counters.manager_turns)

    # ------------------------------------------------------------------ logging

    def add_decision(self, tool: str, args_summary: str = "", reason: str = "") -> Decision:
        decision = Decision(tool=tool, args_summary=args_summary, reason=reason)
        self.decisions.append(decision)
        return decision

    def log_tool(
        self, tool: str, input_summary: str = "", output_summary: str = "", status: str = "", error: str | None = None
    ) -> ToolLogEntry:
        entry = ToolLogEntry(
            tool=tool,
            input_summary=input_summary,
            output_summary=output_summary,
            status=status,
            research_status=self.status.value,
            error=error,
        )
        self.tool_log.append(entry)
        return entry

    def snapshot(self) -> dict[str, Any]:
        """The saved state without the raw model history (for the UI and the run logs)."""
        return self.model_dump(mode="json", exclude={"history"})


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _same_scope(old: ResearchPlan, new: ResearchPlan) -> bool:
    """True if the topics and the scope fields are unchanged (queries may differ)."""
    if {_norm(t) for t in old.topics} != {_norm(t) for t in new.topics}:
        return False
    a, b = old.scope, new.scope
    return (
        _norm(a.purpose) == _norm(b.purpose)
        and _norm(a.audience) == _norm(b.audience)
        and _norm(a.geography) == _norm(b.geography)
        and _norm(a.time_range) == _norm(b.time_range)
        and {_norm(c) for c in a.comparisons} == {_norm(c) for c in b.comparisons}
    )
