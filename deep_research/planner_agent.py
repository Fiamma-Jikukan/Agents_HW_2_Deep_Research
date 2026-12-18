"""The planner agent (from the lab), extended to create or update a plan from the clarifications."""

from __future__ import annotations

from agents import Agent, ModelSettings

from .config import AGENT_MODEL, PLANNED_SEARCHES
from .contracts import PlanVersion, ResearchPlan
from .models import chat_model

INSTRUCTIONS = f"""
You are a research assistant. Given a research request, the user's clarifications and, if there is one,
the previous plan and the requested change, create or update a research plan.

The plan contains:
- refined_question: the research question rewritten in Hebrew so that it includes every clarification
  the user gave (purpose, audience, geography, time range, comparisons). Never drop an answer.
- scope: purpose, audience, geography, time_range and comparisons. Leave a field empty only if it is
  unknown and no assumption was given.
- topics: 2-5 topics in Hebrew that the research covers.
- searches: about {PLANNED_SEARCHES} web searches. Each has a query and a short reason that explains its
  role in the plan. Write each query in the language that will find the best sources (usually English),
  and make every query reflect the scope (for example the audience, the region and the years).
- assumptions: in Hebrew, every assumption you made where the user gave no answer.
- scope_change_from_previous: true if, compared with the previous plan, the topics, purpose, audience,
  geography, time range or comparisons changed. False for a first plan, or when only the wording of
  queries changed inside the same scope.
- change_summary: in Hebrew, what changed from the previous plan (empty for a first plan).

When the user asks to narrow, focus or change the plan, apply exactly what was asked: remove topics and
searches that are out of the new scope, and add searches for what was added.
"""

planner_agent = Agent(
    name="Planner Agent",
    instructions=INSTRUCTIONS,
    model=chat_model(AGENT_MODEL),
    output_type=ResearchPlan,
    model_settings=ModelSettings(max_tokens=8000),
)


def build_planner_input(
    original_request: str,
    refined_request: str,
    clarifications: list[str],
    constraints: list[str],
    previous_plan: PlanVersion | None,
    requested_change: str,
) -> str:
    """The message the plan_research tool sends to the planner."""
    lines = [f"Original request: {original_request}"]
    if refined_request:
        lines.append(f"Current refined request: {refined_request}")
    lines.append("User clarifications:")
    lines += [f"- {c}" for c in clarifications] or ["- (none yet)"]
    if constraints:
        lines.append("Constraints and assumptions:")
        lines += [f"- {c}" for c in constraints]
    if previous_plan is not None:
        lines.append(f"Previous plan (v{previous_plan.version}):")
        lines.append(previous_plan.plan.model_dump_json(indent=1))
    if requested_change:
        lines.append(f"Requested change: {requested_change}")
    return "\n".join(lines)
