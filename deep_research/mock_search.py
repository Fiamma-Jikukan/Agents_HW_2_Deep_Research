"""Labelled fake search results for tests and failure demos (SEARCH_MODE=mock).

Every mock source uses the reserved domain mock.example and is stored with mock=True, so it can never
be mistaken for a real source. Special markers in a query force a failure:
  __fail__     the search raises an error
  __empty__    the search returns no results
  __timeout__  the search hangs (the caller's timeout cuts it)
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field


class MockSearchError(RuntimeError):
    """A forced search failure."""


@dataclass
class MockResult:
    title: str
    url: str


@dataclass
class MockSearchResponse:
    results: list[MockResult] = field(default_factory=list)
    text: str = ""


# (keywords, titles, facts). Checked in order; the first fixture with a keyword in the query wins.
# The hospital fixtures make findings that need a choice of direction (mid-research question); the
# higher-education fixtures answer a detailed request about outcomes, costs and risks in one round.
_FIXTURES: list[tuple[tuple[str, ...], list[str], str]] = [
    (
        ("scheduling", "billing", "administrative", "documentation", "no-show", "back office"),
        ["[MOCK] Hospital scheduling agents: no-show study", "[MOCK] AI documentation assistants and staff time"],
        "[MOCK] Administrative AI agents in hospitals (scheduling, billing, clinical documentation) are judged "
        "by operational measures: one hospital network reported 18% fewer missed appointments and nurses saved "
        "about 40 minutes a shift on documentation. These tools are not medical devices and are bought by "
        "operations departments. Clinical AI is evaluated on patient outcomes instead, so reviews advise not "
        "to compare the two on one measure.",
    ),
    (
        ("triage", "diagnos", "clinical decision", "patient outcome"),
        ["[MOCK] Clinical decision support agents: trial results", "[MOCK] Regulation of clinical AI as a medical device"],
        "[MOCK] Clinical AI agents (triage, diagnosis support) are regulated as medical devices and evaluated in "
        "clinical trials on patient outcomes; a multi-site trial found faster triage with no change in "
        "mortality. Approval takes years and the evidence is not comparable with administrative tools, which "
        "are measured by operational savings.",
    ),
    (
        ("hospital", "healthcare", "health care", "clinical", "medical"),
        ["[MOCK] AI agents in hospitals: a review of two separate fields", "[MOCK] Clinical vs administrative AI adoption"],
        "[MOCK] The sources split into two separate fields that barely overlap. Clinical agents (triage, "
        "diagnosis support) are regulated as medical devices and evaluated by patient outcomes in trials; "
        "administrative agents (scheduling, billing, documentation) are evaluated by operational savings and "
        "bought by different departments. The evidence, regulation and buyers differ, so one report cannot "
        "compare them on the same measures; the reviews recommend choosing one focus.",
    ),
    (
        ("cost", "budget", "pricing", "price", "roi"),
        ["[MOCK] Costs of AI advising agents in universities", "[MOCK] Budgeting a student-service AI pilot"],
        "[MOCK] Universities reported licence costs of about 3-8 EUR per student per year for AI advising "
        "agents, plus integration work of 2-4 months of staff time. A Dutch university pilot cost about "
        "120,000 EUR in its first year, mostly integration and staff training.",
    ),
    (
        ("risk", "privacy", "gdpr", "bias", "regulat", "ethic"),
        ["[MOCK] Risks of AI agents in student services", "[MOCK] GDPR and the EU AI Act for universities"],
        "[MOCK] The main risks reported were wrong answers on regulations (about 4% of answers in one audit), "
        "student data privacy under GDPR and Israel's privacy law, and over-reliance; most pilots kept a "
        "human escalation path. The EU AI Act treats some education uses as high risk.",
    ),
    (
        ("higher education", "universit", "advising", "student service", "academic"),
        ["[MOCK] Measured outcomes of AI advising in universities", "[MOCK] Student-service AI agents in production"],
        "[MOCK] Measured outcomes: an Israeli university's advising agent answered 70% of student questions "
        "without staff and cut response time from 2 days to minutes; a European pilot reported 12% fewer "
        "late course registrations. Student satisfaction rose in both, while complex cases still went to staff.",
    ),
    (
        ("school",),
        ["[MOCK] AI agents in K-12 classrooms", "[MOCK] Teacher workload and AI assistants"],
        "[MOCK] Schools use AI assistants mainly for lesson planning and feedback on homework.",
    ),
    (
        ("assessment", "grading"),
        ["[MOCK] AI-assisted grading study", "[MOCK] Academic integrity and AI assessment"],
        "[MOCK] AI-assisted grading saved instructors time; integrity concerns remain open.",
    ),
]

_DEFAULT_TITLES = ["[MOCK] Overview article", "[MOCK] Background report"]
_DEFAULT_TEXT = "[MOCK] General background facts for the query."


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "query"


async def mock_search(query: str, fault: str | None = None) -> MockSearchResponse:
    """Return fake, clearly labelled results for a query, or a forced failure.

    `fault` ("fail", "empty" or "timeout") forces the outcome without a marker in the query text.
    """
    lowered = query.lower()
    if fault == "fail" or "__fail__" in lowered:
        raise MockSearchError("forced mock search failure")
    if fault == "timeout" or "__timeout__" in lowered:
        await asyncio.sleep(3600)
    if fault == "empty" or "__empty__" in lowered:
        return MockSearchResponse()
    titles, text = _DEFAULT_TITLES, _DEFAULT_TEXT
    for keywords, fixture_titles, fixture_text in _FIXTURES:
        if any(keyword in lowered for keyword in keywords):
            titles, text = fixture_titles, fixture_text
            break
    slug = _slug(query)
    results = [MockResult(title=t, url=f"https://mock.example/{slug}/{i + 1}") for i, t in enumerate(titles)]
    return MockSearchResponse(results=results, text=text)
