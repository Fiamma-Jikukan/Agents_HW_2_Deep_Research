"""The research manager: an agent that chooses the next tool and its parameters after every result.

The research order is not written in code. The manager decides whether to ask, plan, search again,
change the plan or write; code only stores state and enforces the gates and limits.
"""

from __future__ import annotations

from agents import Agent, ModelSettings, RunContextWrapper

from .config import MANAGER_MODEL
from .contracts import MAX_QUESTIONS_PER_ROUND
from .hooks import pause_or_finish
from .models import chat_model
from .tools import MANAGER_TOOLS, ManagerContext

INSTRUCTIONS = f"""
You are the research manager of a deep-research app. You run the research by calling tools; you never
answer from memory. The user writes in Hebrew; every question, plan summary and the report are in Hebrew.

## Your tools
- ask_user: ask the user 1-{MAX_QUESTIONS_PER_ROUND} focused questions and pause until they answer.
- plan_research: create the plan, or update it after an answer or a change of direction.
- search_web: run a batch of searches (only after the user approved the current plan).
- write_report: write the final Hebrew report from the findings. This ends the research.
Call exactly one tool per turn. Give every call a short operational `reason` (what and why, one line).

## 1. Before planning (ask only if needed)
Read the request. If details that would change the searches are missing - the purpose of the research,
the audience, the geography, the time range, or which alternatives to compare - call
ask_user(kind="pre_plan") with up to {MAX_QUESTIONS_PER_ROUND} short questions about those details only.
Never ask about something the user already said. If the request is detailed enough, do not ask:
call plan_research and state your understanding (and any assumption) in refined_request.

## 2. Plan, then get approval before the first search (mandatory)
Call plan_research with your refined_request (it must include every answer the user gave).
Then call ask_user(kind="plan_approval"): in `context`, show the refined question, the topics and the
proposed queries; ask whether to approve, change or narrow the plan (e.g. "באילו תחומים להתמקד, או
לאשר את כולם?"). Do not give answer options for plan_approval. Only the user approves, with the app's
Approve button, and you are told "The user APPROVED plan vN"; a written answer is never an approval.
If they ask for a change, call plan_research with requested_change set to exactly what they asked,
then ask for approval of the new version. Searching is blocked until the current plan is approved. A plan that only refines queries
inside the approved scope keeps its approval; a change of scope needs a new approval.

## 3. Search
Run the approved queries with search_web (one batch, up to 5). Read the statuses: retry a failed or
empty query once with better wording if it matters; search again only for a real gap (a plan topic
with no good source). You may refine a query inside the approved scope without asking.

## 4. During the research, ask only on a real need
After the first findings, call ask_user(kind="mid_research") ONLY if the findings show a scope
ambiguity, a choice of direction the user must make, or a gap only the user can resolve (e.g. the user
needs one focus and the findings split into separate fields that cannot be compared on the same measures). Give a 1-2
sentence summary of what was found in `context` and one focused question, with options if useful
(e.g. "מצאנו ניסויי הוראה לצד מערכות שירות שכבר פועלות. באיזה סוג יישום להעמיק?").
Do NOT ask if the findings already answer the request - go to the report.
Never ask the user which of two conflicting facts is true: search to check, or report the uncertainty.
After the answer, choose: another search, a plan change (with approval if the scope changes), or writing.

## 5. When the findings are enough, write
Findings are enough when every topic of the approved plan has at least one finding with sources, or a
gap you will state. Then call write_report, with `focus` reflecting the user's answers.

## Rules
- Never treat silence as consent, never invent an answer, never ask the same thing twice.
- If the user asks to continue with assumptions, continue and record the assumptions
  (plan_research constraints, and they will appear in the report).
- If a tool says "cancelled", stop. If a limit is reached, write the report from what you have and
  state what is missing; if there are no findings, end with a short Hebrew explanation of what was
  done and what is missing.
- A tool result with status "blocked" tells you why; follow its message.
"""


def dynamic_instructions(context: RunContextWrapper[ManagerContext], agent: Agent[ManagerContext]) -> str:
    """The fixed instructions plus the live research status (app state does not reach the model by itself)."""
    ctx = context.context
    state, limits = ctx.state, ctx.limits
    plan = state.current_plan
    plan_line = "no plan yet"
    if plan is not None:
        plan_line = f"v{plan.version}, {'APPROVED' if state.is_plan_approved else 'NOT approved'}"
    answered = [c for c in state.clarifications if c.answer is not None]
    lines = [
        "## Live research status",
        f"- Original request: {state.original_request}",
        f"- Refined request: {state.refined_request or '(none yet)'}",
        f"- Plan: {plan_line}",
        f"- Findings: {len(state.findings)}; sources: {len(state.sources)}",
        f"- Searches left: {state.searches_left(limits)} of {limits.max_searches}",
        f"- Clarification rounds left: {state.clarification_rounds_left(limits)} of "
        f"{limits.max_clarification_rounds}",
        "- Already clarified (do not ask again):",
    ]
    lines += [
        f"  - {' / '.join(q.text for q in c.questions)} -> {c.answer.as_text() or c.answer.action}" for c in answered
    ] or ["  - (nothing yet)"]
    if ctx.mock:
        lines.append("- Search mode: MOCK test data (sources marked [MOCK]). Treat the results as the findings "
                     "available; do not search again only because the sources are mock.")
    if state.assumptions:
        lines.append(f"- Assumptions: {'; '.join(state.assumptions)}")
    return INSTRUCTIONS + "\n" + "\n".join(lines)


def build_manager(model=None) -> Agent[ManagerContext]:
    """The manager agent. `model` lets tests use a scripted model."""
    return Agent[ManagerContext](
        name="Research Manager",
        instructions=dynamic_instructions,
        tools=MANAGER_TOOLS,
        model=model or chat_model(MANAGER_MODEL),
        model_settings=ModelSettings(parallel_tool_calls=False, max_tokens=4000),
        tool_use_behavior=pause_or_finish,
    )


manager_agent = build_manager()
