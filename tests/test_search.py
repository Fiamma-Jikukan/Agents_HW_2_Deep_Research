from types import SimpleNamespace as NS

import pytest

from deep_research import search_agent
from deep_research.search_agent import SearchRunContext, execute_web_search, parse_search_response


def fake_response(stop_reason="end_turn", error=None):
    if error:
        result_block = NS(type="web_search_tool_result", content=NS(error_code=error))
    else:
        result_block = NS(type="web_search_tool_result", content=[
            NS(type="web_search_result", title="Study A", url="https://a.org/study", page_age="2026-01-01"),
            NS(type="web_search_result", title="Study B", url="https://b.org/study", page_age=None),
        ])
    return NS(
        stop_reason=stop_reason,
        content=[
            NS(type="server_tool_use"),
            result_block,
            NS(type="text", text="Pass rates rose.", citations=[NS(url="https://b.org/study")]),
            NS(type="text", text="See also https://invented.example", citations=None),
        ],
        usage=NS(input_tokens=100, output_tokens=20, server_tool_use=NS(web_search_requests=1)),
    )


def test_parse_reads_urls_only_from_result_blocks():
    parsed = parse_search_response(fake_response())
    assert [r["url"] for r in parsed.results] == ["https://a.org/study", "https://b.org/study"]
    assert parsed.text_blocks[0] == ("Pass rates rose.", ["https://b.org/study"])
    assert parsed.web_search_requests == 1 and parsed.input_tokens == 100


def test_parse_reports_error_objects():
    parsed = parse_search_response(fake_response(error="max_uses_exceeded"))
    assert parsed.results == [] and parsed.errors == ["max_uses_exceeded"]


class FakeMessages:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    async def create(self, **kwargs):
        self.calls += 1
        assert kwargs["tools"][0]["type"] == "web_search_20250305"
        return self.responses.pop(0)


def use_fake_client(monkeypatch, responses):
    messages = FakeMessages(responses)
    monkeypatch.setattr(search_agent.models, "anthropic_client", lambda: NS(messages=messages))
    return messages


async def test_real_search_stores_sources_and_maps_citations(monkeypatch, state, limits):
    use_fake_client(monkeypatch, [fake_response()])
    ctx = SearchRunContext(state=state, limits=limits, query="ai tutors", mock=False)
    out = await execute_web_search(ctx, "ai tutors")
    assert out["status"] == "ok"
    assert [s.url for s in state.sources.values()] == ["https://a.org/study", "https://b.org/study"]
    assert all(not s.mock and s.query == "ai tutors" for s in state.sources.values())
    assert "Pass rates rose. [S2]" in out["findings"]
    assert "invented.example" not in {s.url for s in state.sources.values()}
    assert state.counters.searches == 1 and state.counters.web_search_requests == 1


async def test_paused_turn_is_continued(monkeypatch, state, limits):
    messages = use_fake_client(monkeypatch, [fake_response(stop_reason="pause_turn"), fake_response()])
    ctx = SearchRunContext(state=state, limits=limits, query="q", mock=False)
    await execute_web_search(ctx, "q")
    assert messages.calls == 2


async def test_search_error_object_is_a_failed_status(monkeypatch, state, limits):
    use_fake_client(monkeypatch, [fake_response(error="too_many_requests")])
    ctx = SearchRunContext(state=state, limits=limits, query="q", mock=False)
    out = await execute_web_search(ctx, "q")
    assert out["status"] == "failed" and state.sources == {}


async def test_mock_search_is_labelled(state, limits):
    ctx = SearchRunContext(state=state, limits=limits, query="AI in higher education", mock=True)
    out = await execute_web_search(ctx, "AI in higher education")
    assert out["status"] == "ok" and out["mock"] is True
    assert all(s.mock and s.url.startswith("https://mock.example/") for s in state.sources.values())
    assert "[MOCK]" in out["findings"]


@pytest.mark.parametrize("marker,status", [("__empty__", "empty"), ("__fail__", "failed")])
async def test_mock_failures(state, limits, marker, status):
    ctx = SearchRunContext(state=state, limits=limits, query=marker, mock=True)
    out = await execute_web_search(ctx, f"topic {marker}")
    assert out["status"] == status and state.sources == {}


async def test_search_limit_is_enforced(state, limits):
    state.counters.searches = limits.max_searches
    ctx = SearchRunContext(state=state, limits=limits, query="q", mock=True)
    out = await execute_web_search(ctx, "q")
    assert out["status"] == "limit_reached" and ctx.limit_reached
    assert state.counters.searches == limits.max_searches  # never goes past the limit


async def test_cancelled_research_does_not_search(state, limits):
    state.cancel_requested = True
    ctx = SearchRunContext(state=state, limits=limits, query="q", mock=True)
    assert (await execute_web_search(ctx, "q"))["status"] == "cancelled"
    assert state.counters.searches == 0


async def test_one_search_per_query(state, limits):
    ctx = SearchRunContext(state=state, limits=limits, query="AI in higher education", mock=True)
    assert (await execute_web_search(ctx, "AI in higher education"))["status"] == "ok"
    again = await execute_web_search(ctx, "AI universities reworded")
    assert again["status"] == "already_searched" and state.counters.searches == 1  # not run, not counted


async def test_one_reworded_search_only_after_no_results(state, limits):
    ctx = SearchRunContext(state=state, limits=limits, query="q", mock=True)
    assert (await execute_web_search(ctx, "q __empty__"))["status"] == "empty"
    assert (await execute_web_search(ctx, "q reworded __empty__"))["status"] == "empty"
    assert (await execute_web_search(ctx, "q third try"))["status"] == "already_searched"
    assert state.counters.searches == 2


async def test_injected_mock_faults_follow_the_query(state, limits):
    state.mock_faults = ["fail", "empty"]
    first = SearchRunContext(state=state, limits=limits, query="query one", mock=True)
    second = SearchRunContext(state=state, limits=limits, query="query two", mock=True)
    third = SearchRunContext(state=state, limits=limits, query="query three", mock=True)
    assert (await execute_web_search(first, "query one"))["status"] == "failed"
    assert (await execute_web_search(second, "query two"))["status"] == "empty"
    assert (await execute_web_search(third, "query three"))["status"] == "ok"
    retry = SearchRunContext(state=state, limits=limits, query="query one", mock=True)
    assert (await execute_web_search(retry, "query one"))["status"] == "failed"  # the fault stays on retry


async def test_no_second_search_after_a_failure(state, limits):
    ctx = SearchRunContext(state=state, limits=limits, query="q", mock=True)
    assert (await execute_web_search(ctx, "q __fail__"))["status"] == "failed"
    assert (await execute_web_search(ctx, "q reworded"))["status"] == "already_searched"
    assert state.counters.searches == 1  # the failure is retried by search_web, not by the search agent


async def test_an_answer_without_a_search_is_a_failure_not_an_empty_result(monkeypatch, state, limits):
    # Seen in a real run: the search agent answered "no results" without calling web_search.
    async def no_search_run(*args, **kwargs):
        return NS(context_wrapper=NS(usage=NS(input_tokens=1, output_tokens=1)), final_output=None)

    monkeypatch.setattr(search_agent.Runner, "run", no_search_run)
    result = await search_agent.run_search(state, "q", "r", limits, mock=True)
    assert result.status == "failed" and "no web search" in result.error
    assert state.counters.searches == 0
