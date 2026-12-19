"""The manager's tools: plan_research, search_web, write_report and ask_user.

Each tool wraps one job (the lab's planner, search and writer agents, or a question to the user).
Code enforces the gates and limits and returns a structured status the manager must react to;
it never decides the next research step.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Literal

from agents import RunConfig, RunContextWrapper, Runner, function_tool

from .config import LIMITS, SEARCH_MODE, Limits
from .contracts import (
    ClarificationQuestion,
    ClarificationRequest,
    as_str_list,
    ReportData,
    ResearchPlan,
    SearchBatchResult,
    SearchResult,
)
from .planner_agent import build_planner_input, planner_agent
from .search_agent import run_search
from .state import ResearchState
from .writer_agent import build_writer_input, render_report, validate_citations, writer_agent


@dataclass
class ManagerContext:
    """What the manager's tools can reach. The model never sees this object directly."""

    state: ResearchState
    limits: Limits = LIMITS
    mock: bool = field(default_factory=lambda: SEARCH_MODE == "mock")
    run_config: RunConfig | None = None  # tests inject a scripted model here


def _dump(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _short(value: Any, limit: int = 300) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _finish(ctx: ManagerContext, tool: str, args: dict[str, Any], payload: dict[str, Any]) -> str:
    """Log the call and return the payload as JSON."""
    ctx.state.log_tool(
        tool,
        input_summary=_short(args),
        output_summary=_short({k: v for k, v in payload.items() if k not in ("results", "searches")}),
        status=str(payload.get("status", "")),
        error=payload.get("error"),
    )
    return _dump(payload)


def tool_error(context: RunContextWrapper[Any], error: Exception) -> str:
    """Errors (including invalid arguments) go back to the manager as a structured status."""
    return _dump({"status": "error", "error": f"{type(error).__name__}: {str(error)[:500]}",
                  "message": "The tool call failed. Fix the arguments and try again."})


def _common_gate(ctx: ManagerContext) -> dict[str, Any] | None:
    """Refuse research work while the research is closed or waiting for the user."""
    state = ctx.state
    if state.cancel_requested:
        return {"status": "cancelled", "message": "The research was cancelled. Stop."}
    if state.is_closed:
        return {"status": "blocked", "reason": "research_closed", "message": f"The research is {state.status.value}."}
    if state.pending_question is not None or state.tools_locked:
        return {"status": "blocked", "reason": "pending_user_question",
                "message": "A question is waiting for the user. Nothing may run until the user answers."}
    return None


def _plan_view(state: ResearchState) -> dict[str, Any]:
    current = state.current_plan
    if current is None:
        return {}
    plan = current.plan
    return {
        "plan_version": current.version,
        "approved": state.is_plan_approved,
        "approval_note": current.approval_note,
        "refined_question": plan.refined_question,
        "scope": plan.scope.model_dump(),
        "topics": plan.topics,
        "searches": [s.model_dump() for s in plan.searches],
        "assumptions": plan.assumptions,
        "scope_change_from_previous": plan.scope_change_from_previous,
        "change_summary": plan.change_summary,
    }


# ----------------------------------------------------------------------------- plan_research


async def do_plan_research(
    ctx: ManagerContext, reason: str, refined_request: str = "", requested_change: str = "",
    constraints: list[str] | None = None,
) -> str:
    args = {"refined_request": refined_request, "requested_change": requested_change,
            "constraints": constraints or [], "reason": reason}
    state = ctx.state
    state.add_decision("plan_research", _short(args, 200), reason)
    if (gate := _common_gate(ctx)) is not None:
        return _finish(ctx, "plan_research", args, gate)

    clarifications = [
        f"{' / '.join(q.text for q in c.questions)} -> {c.answer.as_text() or c.answer.action}"
        for c in state.clarifications if c.answer is not None
    ]
    message = build_planner_input(
        state.original_request, refined_request or state.refined_request, clarifications,
        list(constraints or []) + state.assumptions, state.current_plan, requested_change,
    )
    state.counters.inner_agent_runs += 1
    try:
        result = await asyncio.wait_for(
            Runner.run(planner_agent, message, max_turns=ctx.limits.inner_agent_max_turns, run_config=ctx.run_config),
            timeout=ctx.limits.search_timeout_s,
        )
    except Exception as exc:  # noqa: BLE001 - becomes a status for the manager
        return _finish(ctx, "plan_research", args, {"status": "error", "error": f"{type(exc).__name__}: {exc}"})
    usage = result.context_wrapper.usage
    state.counters.input_tokens += usage.input_tokens
    state.counters.output_tokens += usage.output_tokens

    plan: ResearchPlan = result.final_output
    version = state.add_plan(plan)
    payload = {"status": "ok", **_plan_view(state)}
    payload["next_step_rule"] = (
        "Plan approval carried over: you may search." if state.is_plan_approved else
        f"Plan v{version.version} is NOT approved. Show it to the user with ask_user(kind='plan_approval') "
        "before any search."
    )
    return _finish(ctx, "plan_research", args, payload)


@function_tool(failure_error_function=tool_error)
async def plan_research(
    ctx: RunContextWrapper[ManagerContext],
    reason: str,
    refined_request: str = "",
    requested_change: str = "",
    constraints: list[str] | str = "",
) -> str:
    """Create the research plan, or update it after the user's answers or a change of direction.

    The tool already knows the original request and every clarification the user gave.

    Args:
        reason: One short operational reason for this call (logged).
        refined_request: Your current understanding of the request, including the user's answers.
        requested_change: For an update: exactly what must change (e.g. the user's narrowing request).
        constraints: Extra constraints or explicit assumptions to respect.
    """
    return await do_plan_research(ctx.context, reason, refined_request, requested_change, as_str_list(constraints))


# ----------------------------------------------------------------------------- search_web


async def do_search_web(ctx: ManagerContext, queries: list[str], reason: str, purpose: str = "") -> str:
    state, limits = ctx.state, ctx.limits
    args = {"queries": queries, "purpose": purpose, "reason": reason}
    state.add_decision("search_web", _short(queries, 200), reason)

    def done(batch: SearchBatchResult) -> str:
        batch.searches_used = state.counters.searches
        batch.searches_remaining = state.searches_left(limits)
        return _finish(ctx, "search_web", args, batch.model_dump())

    if (gate := _common_gate(ctx)) is not None:
        return done(SearchBatchResult(status=gate["status"] if gate["status"] == "cancelled" else "blocked",
                                      message=gate["message"]))
    if state.current_plan is None:
        return done(SearchBatchResult(status="blocked", message="No plan yet. Call plan_research first."))
    if not state.is_plan_approved:
        return done(SearchBatchResult(
            status="blocked",
            message=f"Plan v{state.current_plan.version} is not approved. Ask the user to approve it first."))

    wanted = [q.strip() for q in dict.fromkeys(queries) if q and q.strip()]
    if not wanted:
        return done(SearchBatchResult(status="failed", message="No queries were given."))
    left = state.searches_left(limits)
    if left == 0:
        return done(SearchBatchResult(
            status="limit_reached",
            message=f"The search limit ({limits.max_searches}) is used up. Write the report from the findings "
                    "you have and state the gaps."))

    notes = []
    allowed = min(left, limits.max_queries_per_batch)
    if len(wanted) > allowed:
        notes.append(f"Only the first {allowed} queries ran (batch or search limit).")
        wanted = wanted[:allowed]

    async def one(query: str) -> SearchResult:
        state.query_attempts[query] = state.query_attempts.get(query, 0) + 1
        result = await run_search(state, query, purpose or reason, limits, mock=ctx.mock, run_config=ctx.run_config)
        retries = 0
        while (result.status == "failed" and retries < limits.max_retries_per_search
               and state.searches_left(limits) > 0 and not state.cancel_requested):
            retries += 1
            state.counters.retries += 1
            state.query_attempts[query] += 1
            result = await run_search(state, query, purpose or reason, limits, mock=ctx.mock,
                                      run_config=ctx.run_config)
        return result

    results = await asyncio.gather(*(one(q) for q in wanted))
    ok = sum(r.status == "ok" for r in results)
    if state.cancel_requested:
        status = "cancelled"
    elif ok == len(results):
        status = "ok"
    elif ok:
        status = "partial"
    elif state.searches_left(limits) == 0:
        status = "limit_reached"
    else:
        status = "failed"
    notes.append(f"Findings so far: {len(state.findings)}; sources: {len(state.sources)}.")
    return done(SearchBatchResult(status=status, results=list(results), message=" ".join(notes)))


@function_tool(failure_error_function=tool_error)
async def search_web(
    ctx: RunContextWrapper[ManagerContext],
    queries: list[str] | str,
    reason: str,
    purpose: str = "",
) -> str:
    """Run a batch of web searches in parallel (only after the user approved the current plan).

    Returns, for each query, its status (ok, empty or failed), a summary of what was found and the
    ids of the sources behind it. Failed searches are retried once automatically.

    Args:
        queries: The queries to run now, from the approved plan or refined inside its scope (max 5).
        reason: One short operational reason for this batch (logged).
        purpose: What this batch should find out.
    """
    return await do_search_web(ctx.context, as_str_list(queries), reason, purpose)


# ----------------------------------------------------------------------------- write_report


async def do_write_report(ctx: ManagerContext, reason: str, focus: str = "") -> str:
    state = ctx.state
    args = {"focus": focus, "reason": reason}
    state.add_decision("write_report", _short(focus, 200), reason)
    if (gate := _common_gate(ctx)) is not None:
        return _finish(ctx, "write_report", args, gate)
    if not state.findings:
        return _finish(ctx, "write_report", args, {
            "status": "blocked", "reason": "no_findings",
            "message": "There are no findings to write from. Search first, or end with an explanation."})

    state.counters.inner_agent_runs += 1
    try:
        result = await asyncio.wait_for(
            Runner.run(writer_agent, build_writer_input(state, focus), max_turns=ctx.limits.inner_agent_max_turns,
                       run_config=ctx.run_config),
            timeout=max(ctx.limits.search_timeout_s, 240.0),
        )
    except Exception as exc:  # noqa: BLE001
        return _finish(ctx, "write_report", args, {"status": "error", "error": f"{type(exc).__name__}: {exc}"})
    usage = result.context_wrapper.usage
    state.counters.input_tokens += usage.input_tokens
    state.counters.output_tokens += usage.output_tokens

    report: ReportData = result.final_output
    valid, unknown = validate_citations(report, state)
    state.report = report
    state.final_markdown = render_report(report, state)
    state.touch()
    return _finish(ctx, "write_report", args, {
        "status": "ok",
        "short_summary": report.short_summary,
        "cited_source_ids": valid,
        "removed_unknown_ids": unknown,
        "sections": {"findings": len(report.findings), "conclusions": len(report.conclusions),
                     "limitations": len(report.limitations), "gaps": len(report.gaps)},
    })


@function_tool(failure_error_function=tool_error)
async def write_report(ctx: RunContextWrapper[ManagerContext], reason: str, focus: str = "") -> str:
    """Write (or rewrite) the final report in Hebrew from the stored findings. Ends the research.

    The writer gets the refined question, the clarifications, the assumptions and every finding with its
    source ids. The report separates findings, conclusions, assumptions, limitations and gaps.

    Args:
        reason: One short operational reason, e.g. why the findings are enough (logged).
        focus: Optional emphasis that follows from the user's answers.
    """
    return await do_write_report(ctx.context, reason, focus)


# ----------------------------------------------------------------------------- ask_user


async def do_ask_user(
    ctx: ManagerContext, kind: str, questions: list[str], reason: str, context: str = "",
    options: list[str] | None = None,
) -> str:
    state, limits = ctx.state, ctx.limits
    args = {"kind": kind, "questions": questions, "context": context, "options": options or [], "reason": reason}
    state.add_decision("ask_user", f"{kind}: {_short(questions, 160)}", reason)
    if state.cancel_requested or state.is_closed:
        return _finish(ctx, "ask_user", args, {"status": "cancelled", "message": "The research is closed. Stop."})
    if state.pending_question is not None:
        return _finish(ctx, "ask_user", args, {
            "status": "error", "error": f"question {state.pending_question.question_id} is already waiting"})
    if state.clarification_rounds_left(limits) == 0:
        return _finish(ctx, "ask_user", args, {
            "status": "limit_reached",
            "message": f"No clarification rounds left ({limits.max_clarification_rounds} used). Continue with "
                       "explicit assumptions if the plan is approved; otherwise stop and explain."})
    if kind == "plan_approval":
        # Approval is an action of the user (the Approve button), never an answer option: an option such as
        # "approve the plan" would arrive as an ordinary answer and leave the plan unapproved.
        options = []
        if state.current_plan is None:
            return _finish(ctx, "ask_user", args, {"status": "error", "error": "no plan to approve yet"})
        if state.is_plan_approved:
            return _finish(ctx, "ask_user", args, {
                "status": "error", "error": f"plan v{state.current_plan.version} is already approved"})

    asked_before = {q.text.strip().lower() for c in state.clarifications for q in c.questions}
    repeated = [q for q in questions if q.strip().lower() in asked_before]
    if repeated:
        return _finish(ctx, "ask_user", args, {
            "status": "error", "error": f"already asked: {repeated}. Never ask about a detail twice."})

    try:
        request = ClarificationRequest(
            kind=kind,
            questions=[ClarificationQuestion(text=q, options=options or []) if i == 0 and options
                       else ClarificationQuestion(text=q) for i, q in enumerate(questions)],
            context=context,
            plan_version=state.current_plan.version if kind == "plan_approval" and state.current_plan else None,
        )
        pending = state.register_question(request)
    except ValueError as exc:
        return _finish(ctx, "ask_user", args, {"status": "error", "error": str(exc)})
    return _finish(ctx, "ask_user", args, {
        "status": "waiting_for_user", "question_id": pending.question_id, "kind": pending.kind,
        "message": "The research is paused until the user answers."})


@function_tool(failure_error_function=tool_error)
async def ask_user(
    ctx: RunContextWrapper[ManagerContext],
    kind: Literal["pre_plan", "plan_approval", "mid_research"],
    questions: list[str] | str,
    reason: str,
    context: str = "",
    options: list[str] | str = "",
) -> str:
    """Ask the user 1-3 focused questions in Hebrew and pause the research until they answer.

    Args:
        kind: pre_plan (missing details before planning), plan_approval (show the plan, ask to approve,
            change or narrow it), or mid_research (findings need a direction choice).
        questions: 1-3 short, focused questions in Hebrew, about details not given yet.
        reason: One short operational reason (logged).
        context: A short summary in Hebrew the user sees with the questions (e.g. the plan, or what was found).
        options: Optional answer choices for the first question (the user can still answer freely).
            Not used for plan_approval: the user approves with the app's Approve button.
    """
    return await do_ask_user(ctx.context, kind, as_str_list(questions), reason, context, as_str_list(options))


MANAGER_TOOLS = [plan_research, search_web, write_report, ask_user]
