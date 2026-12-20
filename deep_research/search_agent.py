"""The search agent (from the lab) and its web_search tool.

The lab's hosted WebSearchTool needs an OpenAI key, so (as in the course's Lab 4) the tool asks Claude to
search with Anthropic's web search. The tool stores every result it actually receives as a Source in the
research state; the URLs come only from the search result blocks, never from model text.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any

import anthropic
from agents import Agent, ModelSettings, RunConfig, RunContextWrapper, Runner, function_tool
from agents.exceptions import MaxTurnsExceeded

from . import models
from .config import AGENT_MODEL, SEARCH_MODE, SEARCH_MODEL, WEB_SEARCH_MAX_USES, WEB_SEARCH_TOOL_TYPE, Limits
from .contracts import SearchResult, SearchSummary
from .mock_search import mock_search
from .state import ResearchState

MAX_PAUSE_CONTINUATIONS = 2


@dataclass
class SearchRunContext:
    """Context of one search agent run (one query). Parallel queries each get their own."""

    state: ResearchState
    limits: Limits
    query: str
    mock: bool = False
    source_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    limit_reached: bool = False
    calls: int = 0  # web searches run for this query


# One search per query. The search agent may reword once only after an empty result; a failed search is
# retried by search_web instead (counted in the retries counter).
MAX_CALLS_PER_QUERY = 2


@dataclass
class ParsedSearch:
    """What one Anthropic web search call returned."""

    results: list[dict[str, Any]] = field(default_factory=list)  # {"title", "url", "page_age"}
    text_blocks: list[tuple[str, list[str]]] = field(default_factory=list)  # (text, cited urls)
    errors: list[str] = field(default_factory=list)
    web_search_requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


def parse_search_response(response: Any, parsed: ParsedSearch | None = None) -> ParsedSearch:
    """Read result URLs, cited text and errors from an Anthropic Messages response."""
    parsed = parsed or ParsedSearch()
    for block in response.content:
        block_type = getattr(block, "type", "")
        if block_type == "web_search_tool_result":
            content = block.content
            if isinstance(content, list):  # success: a list of web_search_result
                for item in content:
                    if getattr(item, "type", "web_search_result") == "web_search_result" and getattr(item, "url", None):
                        parsed.results.append(
                            {"title": getattr(item, "title", "") or "", "url": item.url,
                             "page_age": getattr(item, "page_age", None)}
                        )
            else:  # error: a single object with an error_code
                parsed.errors.append(str(getattr(content, "error_code", content)))
        elif block_type == "text":
            urls = [c.url for c in (getattr(block, "citations", None) or []) if getattr(c, "url", None)]
            parsed.text_blocks.append((block.text, urls))
    usage = getattr(response, "usage", None)
    if usage is not None:
        parsed.input_tokens += getattr(usage, "input_tokens", 0) or 0
        parsed.output_tokens += getattr(usage, "output_tokens", 0) or 0
        server = getattr(usage, "server_tool_use", None)
        if server is not None:
            parsed.web_search_requests += getattr(server, "web_search_requests", 0) or 0
    return parsed


async def anthropic_web_search(query: str) -> ParsedSearch:
    """One search with Anthropic's web search tool (continues a paused turn up to twice)."""
    client = models.anthropic_client()
    messages: list[dict[str, Any]] = [
        {"role": "user", "content": f"Search the web for: {query}\nReport the key facts you find, with their sources."}
    ]
    parsed = ParsedSearch()
    for _ in range(MAX_PAUSE_CONTINUATIONS + 1):
        response = await client.messages.create(
            model=SEARCH_MODEL,
            max_tokens=8000,
            output_config={"effort": "low"},
            tools=[{"type": WEB_SEARCH_TOOL_TYPE, "name": "web_search", "max_uses": WEB_SEARCH_MAX_USES}],
            messages=messages,
        )
        parse_search_response(response, parsed)
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})
    return parsed


async def execute_web_search(ctx: SearchRunContext, query: str) -> dict[str, Any]:
    """Run one search, store its sources in the state, and return what the search agent sees."""
    state, limits = ctx.state, ctx.limits
    if state.cancel_requested:
        return {"status": "cancelled", "message": "The research was cancelled."}
    if ctx.source_ids or ctx.errors or ctx.calls >= MAX_CALLS_PER_QUERY:  # not run and not counted
        return {"status": "already_searched",
                "message": "This query was already searched. Write the summary now from the results you have."}
    if state.counters.searches >= limits.max_searches:
        ctx.limit_reached = True
        return {"status": "limit_reached", "message": f"The search limit ({limits.max_searches}) is used up."}
    state.counters.searches += 1
    ctx.calls += 1

    try:
        if ctx.mock:
            mock = await mock_search(query, fault=state.mock_fault_for(ctx.query))
            parsed = ParsedSearch(
                results=[{"title": r.title, "url": r.url, "page_age": None} for r in mock.results],
                text_blocks=[(mock.text, [r.url for r in mock.results])] if mock.results else [],
            )
        else:
            parsed = await anthropic_web_search(query)
    except (anthropic.APIError, RuntimeError) as exc:
        ctx.errors.append(f"{type(exc).__name__}: {exc}")
        return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}

    state.counters.web_search_requests += parsed.web_search_requests
    state.counters.input_tokens += parsed.input_tokens
    state.counters.output_tokens += parsed.output_tokens
    ctx.errors += [f"search error: {code}" for code in parsed.errors]

    url_to_id: dict[str, str] = {}
    for result in parsed.results:
        source_id = state.add_source(result["title"], result["url"], query, result["page_age"], mock=ctx.mock)
        url_to_id[result["url"]] = source_id
        if source_id not in ctx.source_ids:
            ctx.source_ids.append(source_id)

    if not url_to_id:
        status = "failed" if parsed.errors else "empty"
        return {"status": status, "errors": parsed.errors, "message": "No results were returned."}

    findings_text = []
    for text, urls in parsed.text_blocks:
        ids = sorted({url_to_id[u] for u in urls if u in url_to_id}, key=lambda s: int(s[1:]))
        findings_text.append(text.strip() + (" " + " ".join(f"[{i}]" for i in ids) if ids else ""))
    sources = [{"source_id": url_to_id[r["url"]], "title": r["title"]} for r in parsed.results]
    return {
        "status": "ok",
        "mock": ctx.mock,
        "sources": list({s["source_id"]: s for s in sources}.values()),
        "findings": " ".join(t for t in findings_text if t),
    }


@function_tool
async def web_search(ctx: RunContextWrapper[SearchRunContext], query: str) -> str:
    """Search the web for the given search term and return what was found, with source ids.

    Args:
        query: The search term.
    """
    return json.dumps(await execute_web_search(ctx.context, query), ensure_ascii=False)


INSTRUCTIONS = """
You are a research assistant. Given a search term, you search the web for that term and
produce a concise summary of the results. The summary must be 2-3 paragraphs and less than 300 words.
Capture the main points and be succinct.
Call your web_search tool once before writing the summary. Use only facts that the tool
returned, and cite them with the source ids it gave you, e.g. [S3]. Never write URLs.
Only if the tool returns no results may you try one reworded search. If it returns an error, do not
search again (the error is retried for you); say plainly that nothing was found. In source_ids, list the ids your summary relies on.
"""

# tool_choice="required" is rejected by Claude through the compatible endpoint, so the instructions ask for the tool.
search_agent = Agent[SearchRunContext](
    name="Search Agent",
    instructions=INSTRUCTIONS,
    tools=[web_search],
    model=models.chat_model(AGENT_MODEL),
    output_type=SearchSummary,
    model_settings=ModelSettings(max_tokens=4000, parallel_tool_calls=False),
)


async def run_search(
    state: ResearchState,
    query: str,
    reason: str,
    limits: Limits,
    mock: bool | None = None,
    run_config: RunConfig | None = None,
) -> SearchResult:
    """Run the search agent for one query and store the finding. Never raises: failures become a status."""
    mock = SEARCH_MODE == "mock" if mock is None else mock
    ctx = SearchRunContext(state=state, limits=limits, query=query, mock=mock)
    message = f"Search term: {query}\nReason for searching: {reason or 'requested by the research manager'}"
    state.counters.inner_agent_runs += 1
    try:
        result = await asyncio.wait_for(
            Runner.run(search_agent, message, context=ctx, max_turns=limits.inner_agent_max_turns, run_config=run_config),
            timeout=limits.search_timeout_s,
        )
    except asyncio.TimeoutError:
        return SearchResult(query=query, status="failed", error=f"timeout after {limits.search_timeout_s:.0f}s",
                            source_ids=ctx.source_ids, mock=ctx.mock)
    except MaxTurnsExceeded:
        return SearchResult(query=query, status="failed", error="search agent turn limit reached",
                            source_ids=ctx.source_ids, mock=ctx.mock)
    except Exception as exc:  # noqa: BLE001 - any failure becomes a status here
        return SearchResult(query=query, status="failed", error=f"{type(exc).__name__}: {exc}",
                            source_ids=ctx.source_ids, mock=ctx.mock)

    usage = result.context_wrapper.usage
    state.counters.input_tokens += usage.input_tokens
    state.counters.output_tokens += usage.output_tokens

    if not ctx.source_ids:
        if ctx.calls == 0 and not ctx.errors and not ctx.limit_reached:
            # The agent answered without searching: a failure (retried by search_web), not "no results".
            ctx.errors.append("the search agent made no web search")
        error = "; ".join(ctx.errors) or ("search limit reached" if ctx.limit_reached else None)
        status = "failed" if ctx.errors or ctx.limit_reached else "empty"
        return SearchResult(query=query, status=status, error=error, mock=ctx.mock)

    summary: SearchSummary = result.final_output
    cited = [sid for sid in summary.source_ids if sid in ctx.source_ids] or list(ctx.source_ids)
    finding = state.add_finding(query, summary.summary, cited, mock=ctx.mock)
    return SearchResult(query=query, status="ok", summary=summary.summary, source_ids=finding.source_ids,
                        finding_id=finding.finding_id, mock=ctx.mock)
