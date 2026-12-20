"""Input and output contracts between the manager, the tools, the inner agents and the UI.

The lab's `WebSearchItem`, `WebSearchPlan` and `ReportData` are kept and extended.
Every model is validated with Pydantic; tools never pass free text where a contract is defined.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, Field, field_validator

MAX_QUESTIONS_PER_ROUND = 3


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_LEAKED_TAG = re.compile(r"\s*</?[A-Za-z_]+(\s[^>]*)?>")


def _lenient_list(value: Any) -> Any:
    """Accept a list that the model sent as a JSON string ('["a", "b"]') or as one plain string.

    The model sometimes leaks tool-call markup after the value ('["a", "b"]</questions> <parameter ...'):
    the JSON list at the start is kept and the markup after it is dropped.
    """
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("["):
            try:
                parsed, _ = json.JSONDecoder().raw_decode(text)
            except json.JSONDecodeError:
                parsed = None
            if parsed is not None:
                return parsed if isinstance(parsed, list) else [parsed]
        text = _LEAKED_TAG.split(text, maxsplit=1)[0].strip()
        return [text] if text else []
    if value is None:
        return []
    return value


LenientStrList = Annotated[list[str], BeforeValidator(_lenient_list)]


def as_str_list(value: Any) -> list[str]:
    """Normalise a tool argument that may arrive as a list, a JSON string of a list, or one string.

    Tool parameters use `list[str] | str` because the Agents SDK drops Annotated validators when it
    builds a tool's argument model.
    """
    return [str(v) for v in _lenient_list(value) if str(v).strip()]


# ----------------------------------------------------------------------------- research plan


class ResearchScope(BaseModel):
    """What the user wants, as far as it is known. Empty strings mean "not given yet"."""

    purpose: str = Field(default="", description="Why the research is done, e.g. an overview or a pilot recommendation.")
    audience: str = Field(default="", description="Who will read the report.")
    geography: str = Field(default="", description="Countries or regions in scope, or 'global'.")
    time_range: str = Field(default="", description="The period the research covers, e.g. '2024-2026'.")
    comparisons: LenientStrList = Field(default_factory=list, description="Alternatives to compare, if any.")


class WebSearchItem(BaseModel):
    """One planned search (from the lab)."""

    reason: str = Field(description="Your reasoning for why this search is important to the query.")
    query: str = Field(description="The search term to use for the web search.")


class WebSearchPlan(BaseModel):
    """The lab's plan: a list of searches."""

    searches: list[WebSearchItem] = Field(
        description="A list of web searches to perform to best answer the query."
    )


class ResearchPlan(WebSearchPlan):
    """The planner's output: the lab's search list plus the refined question, scope and topics."""

    refined_question: str = Field(description="The research question rewritten to include every clarification (Hebrew).")
    scope: ResearchScope = Field(description="Purpose, audience, geography, time range and comparisons.")
    topics: LenientStrList = Field(description="The topics the research covers (Hebrew), 2-5 items.")
    assumptions: LenientStrList = Field(
        default_factory=list, description="Assumptions made where the user gave no answer (Hebrew)."
    )
    scope_change_from_previous: bool = Field(
        default=False,
        description="True if this plan changes the scope (topics, audience, geography, time range) of the previous plan.",
    )
    change_summary: str = Field(default="", description="What changed from the previous plan, if there was one (Hebrew).")


class PlanVersion(BaseModel):
    """A plan as stored in the state, with its version number (set by code, not by the model)."""

    version: int
    plan: ResearchPlan
    created_at: str = Field(default_factory=utc_now)
    approval_note: str = ""


# ----------------------------------------------------------------------------- search

QueryStatus = Literal["ok", "empty", "failed"]
BatchStatus = Literal["ok", "partial", "failed", "blocked", "limit_reached", "cancelled"]


class Source(BaseModel):
    """A source that was actually returned by a search. URLs never come from model text."""

    source_id: str
    title: str
    url: str
    query: str = Field(description="The query whose search returned this source first.")
    retrieved_at: str = Field(default_factory=utc_now)
    page_age: str | None = None
    mock: bool = False


class Finding(BaseModel):
    """What one query found, with the ids of the stored sources behind it."""

    finding_id: str
    query: str
    summary: str
    source_ids: list[str] = Field(default_factory=list)
    plan_version: int | None = None
    mock: bool = False


class SearchSummary(BaseModel):
    """The search agent's output for one query."""

    summary: str = Field(description="A concise summary of what the search found, 2-3 paragraphs, under 300 words.")
    source_ids: LenientStrList = Field(
        default_factory=list, description="The ids (e.g. S3) of the sources the summary relies on."
    )


class SearchRequest(BaseModel):
    """Input of the search_web tool: a batch of queries chosen by the manager."""

    queries: LenientStrList
    purpose: str = ""


class SearchResult(BaseModel):
    """The outcome of one query."""

    query: str
    status: QueryStatus
    summary: str = ""
    source_ids: list[str] = Field(default_factory=list)
    finding_id: str | None = None
    error: str | None = None
    mock: bool = False


class SearchBatchResult(BaseModel):
    """Output of the search_web tool."""

    status: BatchStatus
    results: list[SearchResult] = Field(default_factory=list)
    searches_used: int = 0
    searches_remaining: int = 0
    message: str = ""


# ----------------------------------------------------------------------------- report


class ReportFinding(BaseModel):
    claim: str = Field(description="One finding, stated in Hebrew.")
    source_ids: LenientStrList = Field(description="The ids of the sources that support it, e.g. ['S1', 'S4'].")


class ReportData(BaseModel):
    """The writer's output (the lab's fields plus a clear split of findings, conclusions and limitations)."""

    short_summary: str = Field(description="A short 2-3 sentence summary of the findings (Hebrew).")
    markdown_report: str = Field(
        description="The full report in Hebrew markdown, citing sources only as [S1], [S2]... "
        "with no URLs and no reference list."
    )
    follow_up_questions: LenientStrList = Field(description="Suggested topics to research further (Hebrew).")
    findings: list[ReportFinding] = Field(default_factory=list, description="The main findings with their sources.")
    conclusions: LenientStrList = Field(default_factory=list, description="Conclusions drawn from the findings (Hebrew).")
    limitations: LenientStrList = Field(default_factory=list, description="Limitations of the research (Hebrew).")
    assumptions: LenientStrList = Field(default_factory=list, description="Assumptions the report relies on (Hebrew).")
    gaps: LenientStrList = Field(default_factory=list, description="Information gaps that remain open (Hebrew).")
    cited_source_ids: LenientStrList = Field(default_factory=list, description="Every source id cited in the report.")


# ----------------------------------------------------------------------------- clarification

ClarificationKind = Literal["pre_plan", "plan_approval", "mid_research"]
UserAction = Literal["answer", "approve_plan", "proceed_with_assumptions", "cancel"]


class ClarificationQuestion(BaseModel):
    text: str
    options: LenientStrList = Field(default_factory=list)
    allow_free_text: bool = True


def _lenient_questions(value: Any) -> Any:
    value = _lenient_list(value)
    if isinstance(value, list):
        return [{"text": item} if isinstance(item, str) else item for item in value]
    return value


class ClarificationRequest(BaseModel):
    """Input of the ask_user tool."""

    kind: ClarificationKind
    questions: Annotated[list[ClarificationQuestion], BeforeValidator(_lenient_questions)]
    context: str = ""
    plan_version: int | None = None

    @field_validator("questions")
    @classmethod
    def _one_to_three(cls, questions: list[ClarificationQuestion]) -> list[ClarificationQuestion]:
        questions = [q for q in questions if q.text.strip()]
        if not questions:
            raise ValueError("ask_user needs at least one question")
        if len(questions) > MAX_QUESTIONS_PER_ROUND:
            raise ValueError(f"ask_user allows at most {MAX_QUESTIONS_PER_ROUND} questions per round")
        return questions


class PendingQuestion(BaseModel):
    """A question waiting for the user, as shown in the UI."""

    question_id: str
    research_id: str
    kind: ClarificationKind
    questions: list[ClarificationQuestion]
    context: str = ""
    plan_version: int | None = None
    created_at: str = Field(default_factory=utc_now)


class UserAnswer(BaseModel):
    """The user's reply to a pending question."""

    question_id: str
    action: UserAction = "answer"
    answers: list[str] = Field(default_factory=list)
    free_text: str = ""

    def as_text(self) -> str:
        parts = [a.strip() for a in self.answers if a and a.strip()]
        if self.free_text.strip():
            parts.append(self.free_text.strip())
        return " | ".join(parts)
