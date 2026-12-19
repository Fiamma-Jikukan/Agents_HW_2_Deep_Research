"""The Gradio handlers and views, offline (scripted model, mock search)."""

from agents import RunConfig

from deep_research.app import ResearchUI, build_ui
from deep_research.config import Limits
from deep_research.logging_utils import RunLogger
from deep_research.manager_agent import build_manager
from deep_research.service import ResearchService
from deep_research.state import ResearchStatus
from deep_research.views import chat_messages, plan_markdown, sources_markdown, status_html
from scripted_model import ScriptedModel, plan_json, report_json
from test_service import ASK_APPROVAL, ASK_PRE, PLAN, SEARCH, WRITE

ORDER = ResearchUI.OUTPUT_ORDER


def make_ui(tmp_path, steps):
    model = ScriptedModel(steps, plans=[plan_json()], report=report_json())
    service = ResearchService(limits=Limits(search_timeout_s=5.0), mock=True, manager=build_manager(model),
                              run_config=RunConfig(model=model), logger=RunLogger(tmp_path))
    return ResearchUI(service), service, model


async def collect(gen):
    return [update async for update in gen]


def field(update, name):
    return update[ORDER.index(name)]


def test_ui_builds_without_launching(tmp_path):
    ui, service, _ = make_ui(tmp_path, [])
    blocks = build_ui(service)
    assert blocks is not None


async def test_full_flow_through_the_handlers(tmp_path):
    ui, service, model = make_ui(tmp_path, [ASK_PRE, PLAN, ASK_APPROVAL, SEARCH, WRITE])
    updates = await collect(ui.on_start("חקור סוכני AI בחינוך", True, "S-1", None))
    last = updates[-1]
    rid = field(last, "current")
    state = service.get(rid)
    assert state.status is ResearchStatus.WAITING and state.mock_search
    assert field(last, "question").visible and field(last, "answer_btn").interactive
    assert not field(last, "approve_btn").visible  # not a plan-approval question

    # an empty answer is refused without touching the research
    refused = await collect(ui.on_answer("S-1", rid, "", None))
    assert "כתבו תשובה" in field(refused[-1], "notice") and state.pending_question.question_id == "Q1"

    await collect(ui.on_answer("S-1", rid, "השכלה גבוהה", None))
    assert state.pending_question.kind == "plan_approval"
    update = ui.render("S-1", rid)
    assert field(update, "approve_btn").visible and field(update, "approve_btn").interactive

    final = (await collect(ui.on_approve("S-1", rid, "")))[-1]
    assert state.status is ResearchStatus.COMPLETED
    assert "## מקורות" in field(final, "report")
    assert not field(final, "cancel_btn").interactive

    # a second click on the old approval only shows a notice
    again = (await collect(ui.on_approve("S-1", rid, "")))[-1]
    assert "אין שאלה שממתינה" in field(again, "notice")


async def test_two_sessions_have_separate_lists(tmp_path):
    ui, service, _ = make_ui(tmp_path, [ASK_PRE, ASK_PRE])
    a = field((await collect(ui.on_start("A", True, "S-a", None)))[-1], "current")
    b = field((await collect(ui.on_start("B", True, "S-b", None)))[-1], "current")
    choices_a = field(ui.render("S-a", a), "research_select").choices
    assert [value for _, value in choices_a] == [a] and a != b


async def test_cancel_from_the_ui(tmp_path):
    ui, service, _ = make_ui(tmp_path, [ASK_PRE])
    rid = field((await collect(ui.on_start("A", True, "S-a", None)))[-1], "current")
    update = await ui.on_cancel("S-a", rid)
    assert service.get(rid).status is ResearchStatus.CANCELLED
    assert "בוטל" in field(update, "status") and "Done:" in field(update, "report")


def test_views_show_plan_sources_and_status(tmp_path):
    from deep_research.contracts import ResearchPlan
    from deep_research.state import ResearchState

    state = ResearchState(session_id="s", original_request="r", mock_search=True)
    state.add_plan(ResearchPlan.model_validate(plan_json()))
    sid = state.add_source("Mock", "https://mock.example/x/1", "q", mock=True)
    state.add_finding("q", "s", [sid], mock=True)
    assert "v1" in plan_markdown(state) and "ממתינה לאישור" in plan_markdown(state)
    assert "[MOCK]" in sources_markdown(state) and "https://mock.example/x/1" in sources_markdown(state)
    assert "MOCK SEARCH" in status_html(state) and "working" in status_html(state)
    assert chat_messages(state)[0] == {"role": "user", "content": "r"}
