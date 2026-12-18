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


# keyword -> (titles, facts). Checked in order; the first keyword found in the query wins.
_FIXTURES: list[tuple[str, list[str], str]] = [
    (
        "higher education",
        ["[MOCK] University AI tutor pilot results", "[MOCK] Measured outcomes of AI advising in universities"],
        "[MOCK] A university pilot of an AI tutor reported higher pass rates in an introductory course. "
        "[MOCK] An AI advising agent at another university cut response times for student questions.",
    ),
    (
        "school",
        ["[MOCK] AI agents in K-12 classrooms", "[MOCK] Teacher workload and AI assistants"],
        "[MOCK] Schools use AI assistants mainly for lesson planning and feedback on homework.",
    ),
    (
        "assessment",
        ["[MOCK] AI-assisted grading study", "[MOCK] Academic integrity and AI assessment"],
        "[MOCK] AI-assisted grading saved instructors time; integrity concerns remain open.",
    ),
    (
        "student service",
        ["[MOCK] AI chatbots for student services", "[MOCK] 24/7 enrolment help with AI agents"],
        "[MOCK] Student-service chatbots already run in production at several universities.",
    ),
]

_DEFAULT_TITLES = ["[MOCK] Overview article", "[MOCK] Background report"]
_DEFAULT_TEXT = "[MOCK] General background facts for the query."


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "query"


async def mock_search(query: str) -> MockSearchResponse:
    """Return fake, clearly labelled results for a query (or a forced failure)."""
    lowered = query.lower()
    if "__fail__" in lowered:
        raise MockSearchError("forced mock search failure")
    if "__timeout__" in lowered:
        await asyncio.sleep(3600)
    if "__empty__" in lowered:
        return MockSearchResponse()
    titles, text = _DEFAULT_TITLES, _DEFAULT_TEXT
    for keyword, fixture_titles, fixture_text in _FIXTURES:
        if keyword in lowered:
            titles, text = fixture_titles, fixture_text
            break
    slug = _slug(query)
    results = [MockResult(title=t, url=f"https://mock.example/{slug}/{i + 1}") for i, t in enumerate(titles)]
    return MockSearchResponse(results=results, text=text)
