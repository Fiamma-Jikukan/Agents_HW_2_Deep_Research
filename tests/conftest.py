"""Shared fixtures. All tests run offline: no API calls are made."""

from __future__ import annotations

import pytest

from deep_research.config import Limits
from deep_research.contracts import ResearchPlan, ResearchScope, WebSearchItem
from deep_research.state import ResearchState


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Fail loudly if a test tries to reach the Anthropic API."""
    from deep_research import models

    def _blocked(*_args, **_kwargs):
        raise AssertionError("offline test tried to create an API client")

    monkeypatch.setattr(models, "anthropic_client", _blocked)


@pytest.fixture
def limits() -> Limits:
    return Limits(max_searches=5, max_clarification_rounds=3, search_timeout_s=2.0)


@pytest.fixture
def state() -> ResearchState:
    return ResearchState(session_id="session-a", original_request="חקור סוכני AI בחינוך")


def make_plan(topics=("הוראה", "הערכה"), audience="השכלה גבוהה", queries=("AI tutors universities",),
              scope_change=False) -> ResearchPlan:
    return ResearchPlan(
        refined_question="סוכני AI בהשכלה גבוהה",
        scope=ResearchScope(purpose="המלצה על פיילוט", audience=audience, geography="ישראל", time_range="2024-2026"),
        topics=list(topics),
        searches=[WebSearchItem(query=q, reason="r") for q in queries],
        scope_change_from_previous=scope_change,
    )
