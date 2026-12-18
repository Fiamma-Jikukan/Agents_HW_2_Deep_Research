"""Model clients.

The agents run on Claude through the OpenAI Agents SDK, using Anthropic's OpenAI-compatible
endpoint (as in the course's Lab 4). Web search calls Anthropic's Messages API directly with the
official `anthropic` SDK, because only that API returns the search result blocks with real URLs.
Clients are created lazily, so importing this module needs no API key (offline tests).
"""

from __future__ import annotations

import os
from functools import lru_cache

import anthropic
from agents import OpenAIChatCompletionsModel, set_tracing_disabled
from openai import AsyncOpenAI

from .config import ANTHROPIC_OPENAI_BASE_URL

# OpenAI tracing needs an OpenAI key; the app keeps its own tool-call log instead.
set_tracing_disabled(True)


@lru_cache(maxsize=1)
def _openai_compatible_client() -> AsyncOpenAI:
    # A placeholder keeps imports and offline tests working without a key; real calls then fail with 401.
    return AsyncOpenAI(base_url=ANTHROPIC_OPENAI_BASE_URL, api_key=os.getenv("ANTHROPIC_API_KEY") or "missing-key")


@lru_cache(maxsize=None)
def chat_model(model_id: str) -> OpenAIChatCompletionsModel:
    """An Agents SDK model object for a Claude model id."""
    return OpenAIChatCompletionsModel(model=model_id, openai_client=_openai_compatible_client())


@lru_cache(maxsize=1)
def anthropic_client() -> anthropic.AsyncAnthropic:
    """The Anthropic SDK client used for web search (reads ANTHROPIC_API_KEY)."""
    return anthropic.AsyncAnthropic()
