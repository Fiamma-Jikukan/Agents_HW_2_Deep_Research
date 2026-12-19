"""Settings read from the environment (.env): models, search mode and run limits."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv(override=True)

ANTHROPIC_OPENAI_BASE_URL = "https://api.anthropic.com/v1/"

MANAGER_MODEL = os.getenv("MANAGER_MODEL", "claude-haiku-5-5")
AGENT_MODEL = os.getenv("AGENT_MODEL", "claude-haiku-5-5")
SEARCH_MODEL = os.getenv("SEARCH_MODEL", "claude-haiku-5-5")

# "real" calls Anthropic web search; "mock" returns labelled fake results (tests and failure demos).
SEARCH_MODE = os.getenv("SEARCH_MODE", "real").strip().lower()

# The basic web search version: on Claude Haiku 5.5 it returns clean results and citations,
# while the dynamic-filtering versions produced tool-input errors and no citations.
WEB_SEARCH_TOOL_TYPE = "web_search_20250305"
WEB_SEARCH_MAX_USES = int(os.getenv("WEB_SEARCH_MAX_USES", "2"))

# How many searches the planner proposes for a new plan.
PLANNED_SEARCHES = int(os.getenv("PLANNED_SEARCHES", "5"))


def _int_env(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


@dataclass(frozen=True)
class Limits:
    """Run limits for one research. Counters are kept across stop and resume and never reset."""

    max_searches: int = 15
    max_queries_per_batch: int = 5
    max_clarification_rounds: int = 4
    max_retries_per_search: int = 1
    manager_max_turns_per_segment: int = 12
    manager_max_turns_total: int = 40
    inner_agent_max_turns: int = 4
    search_timeout_s: float = 90.0

    @classmethod
    def from_env(cls) -> "Limits":
        return cls(
            max_searches=_int_env("MAX_SEARCHES", cls.max_searches),
            max_queries_per_batch=_int_env("MAX_QUERIES_PER_BATCH", cls.max_queries_per_batch),
            max_clarification_rounds=_int_env("MAX_CLARIFICATION_ROUNDS", cls.max_clarification_rounds),
            max_retries_per_search=_int_env("MAX_RETRIES_PER_SEARCH", cls.max_retries_per_search),
            manager_max_turns_per_segment=_int_env(
                "MANAGER_MAX_TURNS_PER_SEGMENT", cls.manager_max_turns_per_segment
            ),
            manager_max_turns_total=_int_env("MANAGER_MAX_TURNS_TOTAL", cls.manager_max_turns_total),
            inner_agent_max_turns=_int_env("INNER_AGENT_MAX_TURNS", cls.inner_agent_max_turns),
            search_timeout_s=float(os.getenv("SEARCH_TIMEOUT_S", str(cls.search_timeout_s))),
        )


LIMITS = Limits.from_env()


# Prices used to estimate a run's cost from its usage counters (Claude Haiku 5.5, Anthropic web search).
PRICE_INPUT_PER_M = 0.10   # USD per 1M input tokens
PRICE_OUTPUT_PER_M = 0.50  # USD per 1M output tokens
PRICE_PER_WEB_SEARCH = 0.01  # USD per web search request


def estimated_cost_usd(counters) -> float:
    """Estimated API cost of one research, from its counters."""
    return (counters.input_tokens * PRICE_INPUT_PER_M / 1e6
            + counters.output_tokens * PRICE_OUTPUT_PER_M / 1e6
            + counters.web_search_requests * PRICE_PER_WEB_SEARCH)
