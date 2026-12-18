"""The manager loop end to end, offline: a scripted model, mock search, no API calls."""

import asyncio

import pytest
from agents import RunConfig

from deep_research.config import Limits
from deep_research.logging_utils import RunLogger
from deep_research.manager_agent import build_manager
from deep_research.service import ResearchBusyError, ResearchService
from deep_research.state import DuplicateAnswerError, ResearchStatus
from scripted_model import ScriptedModel, plan_json, report_json

ASK_PRE = ("ask_user", {"kind": "pre_plan", "questions": ["בתי ספר או השכלה גבוהה?", "מה מטרת הדוח?"],
                        "reason": "audience and purpose missing"})
PLAN = ("plan_research", {"reason": "answers received", "refined_request": "AI agents in higher education"})
ASK_APPROVAL = ("ask_user", {"kind": "plan_approval", "questions": ["לאשר את התוכנית?"], "reason": "approval",
                             "context": "תוכנית v1"})
SEARCH = ("search_web", {"queries": ["AI tutors higher education", "AI assessment universities"],
                         "reason": "approved plan"})
WRITE = ("write_report", {"reason": "every topic has findings", "focus": "השכלה גבוהה"})


def make_service(tmp_path, steps, plans=None, report=None, limits=None):
    model = ScriptedModel(steps, plans=plans or [plan_json()], report=report or report_json())
    service = ResearchService(
        limits=limits or Limits(search_timeout_s=5.0),
        mock=True,
        manager=build_manager(model=model),
        run_config=RunConfig(model=model),
        logger=RunLogger(tmp_path),
    )
    return service, model


async def test_full_path_with_three_stops(tmp_path):
    service, model = make_service(tmp_path, [ASK_PRE, PLAN, ASK_APPROVAL, SEARCH, WRITE])
    state = await service.start("session-a", "חקור סוכני AI בחינוך")
    assert state.status is ResearchStatus.WAITING and state.pending_question.kind == "pre_plan"
    assert model.search_queries == []  # nothing searched while waiting

    await service.answer(state.research_id, "Q1", free_text="השכלה גבוהה, המלצה על פיילוט")
    assert state.status is ResearchStatus.WAITING and state.pending_question.kind == "plan_approval"
    assert state.current_plan.version == 1 and not state.is_plan_approved
    assert model.search_queries == []  # still nothing before approval

    await service.answer(state.research_id, "Q2", action="approve_plan")
    assert state.status is ResearchStatus.COMPLETED
    assert sorted(model.search_queries) == ["AI assessment universities", "AI tutors higher education"]
    assert state.counters.searches == 2 and state.counters.clarification_rounds == 2
    assert all(s.mock for s in state.sources.values())
    assert "[S99]" not in state.final_markdown.split("## מקורות")[0]  # invented citation removed
    assert "https://mock.example/" in state.final_markdown
    assert (tmp_path / "logs" / f"{state.research_id}.jsonl").exists()
    assert (tmp_path / "states" / f"{state.research_id}.json").exists()


async def test_search_before_approval_is_blocked(tmp_path):
    steps = [PLAN, SEARCH, lambda last: ("ask_user", {"kind": "plan_approval", "questions": [last["status"]],
                                                       "reason": "blocked, ask"})]
    service, model = make_service(tmp_path, steps)
    state = await service.start("s", "detailed request")
    assert model.search_queries == []
    assert state.pending_question.questions[0].text == "blocked"  # the manager saw the gate's status


async def test_search_in_same_response_as_question_is_blocked(tmp_path):
    both = [("ask_user", {"kind": "mid_research", "questions": ["באיזה כיוון?"], "reason": "x"}),
            ("search_web", {"queries": ["sneaky query"], "reason": "y"})]
    service, model = make_service(tmp_path, [PLAN, ASK_APPROVAL, SEARCH, both])
    state = await service.start("s", "r")
    await service.answer(state.research_id, "Q1", action="approve_plan")
    assert state.status is ResearchStatus.WAITING
    assert "sneaky query" not in model.search_queries
    blocked = [e for e in state.tool_log if e.tool == "search_web" and e.status == "blocked"]
    assert blocked, "the same-turn search must be blocked"


async def test_plan_change_needs_new_approval_then_search_follows_it(tmp_path):
    narrowed = plan_json(topics=("הוראה",), queries=("AI tutors universities measurable outcomes",),
                         scope_change=True, refined="השכלה גבוהה, תוצאות מדידות")
    steps = [PLAN, ASK_APPROVAL,
             ("plan_research", {"reason": "user narrowed", "requested_change": "higher ed, measurable outcomes"}),
             ("ask_user", {"kind": "plan_approval", "questions": ["לאשר את v2?"], "reason": "scope changed"}),
             ("search_web", {"queries": ["AI tutors universities measurable outcomes"], "reason": "v2 approved"}),
             WRITE]
    service, model = make_service(tmp_path, steps, plans=[plan_json(), narrowed])
    state = await service.start("s", "r")
    await service.answer(state.research_id, "Q1", free_text="להתמקד בהשכלה גבוהה ובתוצאות מדידות")
    assert state.current_plan.version == 2 and not state.is_plan_approved
    assert model.search_queries == []
    await service.answer(state.research_id, "Q2", action="approve_plan")
    assert state.status is ResearchStatus.COMPLETED
    assert model.search_queries == ["AI tutors universities measurable outcomes"]
    assert state.refined_request == "השכלה גבוהה, תוצאות מדידות"


async def test_two_conversations_stay_separate_and_resume(tmp_path):
    service, _ = make_service(tmp_path, [])
    model_a = ScriptedModel([PLAN, ASK_APPROVAL, SEARCH, WRITE], plans=[plan_json()], report=report_json())
    model_b = ScriptedModel([ASK_PRE], plans=[], report=None)
    service_a = ResearchService(limits=Limits(), mock=True, manager=build_manager(model_a),
                                run_config=RunConfig(model=model_a), logger=RunLogger(tmp_path))
    a = await service_a.start("tab-1", "A")
    service_a.manager, service_a.run_config = build_manager(model_b), RunConfig(model=model_b)
    b = await service_a.start("tab-2", "B")
    service_a.manager, service_a.run_config = build_manager(model_a), RunConfig(model=model_a)
    await service_a.answer(a.research_id, "Q1", action="approve_plan")
    assert a.status is ResearchStatus.COMPLETED and b.status is ResearchStatus.WAITING
    assert b.findings == [] and b.sources == {} and b.counters.searches == 0
    assert [s.research_id for s in service_a.list_for_session("tab-1")] == [a.research_id]


async def test_double_click_runs_once(tmp_path):
    service, model = make_service(tmp_path, [PLAN, ASK_APPROVAL, SEARCH, WRITE])
    state = await service.start("s", "r")
    first, second = await asyncio.gather(
        service.answer(state.research_id, "Q1", action="approve_plan"),
        service.answer(state.research_id, "Q1", action="approve_plan"),
        return_exceptions=True,
    )
    errors = [r for r in (first, second) if isinstance(r, Exception)]
    assert len(errors) == 1 and isinstance(errors[0], (ResearchBusyError, DuplicateAnswerError))
    assert state.status is ResearchStatus.COMPLETED and len(model.search_queries) == 2
    with pytest.raises(DuplicateAnswerError):
        await service.answer(state.research_id, "Q1", action="approve_plan")


async def test_failed_ask_user_does_not_pause(tmp_path):
    bad = ("ask_user", {"kind": "pre_plan", "questions": ["1", "2", "3", "4"], "reason": "too many"})
    service, _ = make_service(tmp_path, [bad, ASK_PRE])
    state = await service.start("s", "r")
    assert state.pending_question is not None and len(state.pending_question.questions) == 2
    assert state.counters.clarification_rounds == 1  # the failed call is not a round


async def test_search_failures_are_reported_and_retried(tmp_path):
    failing = ("search_web", {"queries": ["topic __fail__", "topic __empty__", "AI tutors higher education"],
                              "reason": "test"})
    seen = {}
    steps = [PLAN, ASK_APPROVAL, failing, lambda last: seen.update(last) or WRITE]
    service, _ = make_service(tmp_path, steps)
    state = await service.start("s", "r")
    await service.answer(state.research_id, "Q1", action="approve_plan")
    statuses = {r["query"]: r["status"] for r in seen["results"]}
    assert statuses == {"topic __fail__": "failed", "topic __empty__": "empty", "AI tutors higher education": "ok"}
    assert seen["status"] == "partial" and state.counters.retries == 1
    assert state.status is ResearchStatus.COMPLETED


async def test_search_limit_never_resets(tmp_path):
    many = ("search_web", {"queries": ["q1", "q2", "q3"], "reason": "x"})
    again = ("search_web", {"queries": ["q4"], "reason": "y"})
    seen = {}
    steps = [PLAN, ASK_APPROVAL, many, again, lambda last: seen.update(last) or WRITE]
    service, _ = make_service(tmp_path, steps, limits=Limits(max_searches=2, search_timeout_s=5.0))
    state = await service.start("s", "r")
    await service.answer(state.research_id, "Q1", action="approve_plan")
    assert seen["status"] == "limit_reached" and state.counters.searches == 2


async def test_manager_turn_limit_fails_with_explanation(tmp_path):
    loop = [("plan_research", {"reason": "again"})] * 10
    service, _ = make_service(tmp_path, loop, plans=[plan_json()] * 10,
                              limits=Limits(manager_max_turns_per_segment=3, search_timeout_s=5.0))
    state = await service.start("s", "r")
    assert state.status is ResearchStatus.FAILED
    assert "turn limit" in state.end_note and "Missing:" in state.end_note


async def test_manager_ending_without_report_fails_with_explanation(tmp_path):
    service, _ = make_service(tmp_path, ["I cannot do this."])
    state = await service.start("s", "r")
    assert state.status is ResearchStatus.FAILED and "without a report" in state.end_note


async def test_cancel_while_waiting_and_while_running(tmp_path):
    service, _ = make_service(tmp_path, [ASK_PRE])
    state = await service.start("s", "r")
    await service.cancel(state.research_id)
    assert state.status is ResearchStatus.CANCELLED and state.pending_question is None
    with pytest.raises(DuplicateAnswerError):
        await service.answer(state.research_id, "Q1", free_text="late")

    slow = ("search_web", {"queries": ["slow __timeout__"], "reason": "x"})
    service2, _ = make_service(tmp_path, [PLAN, ASK_APPROVAL, slow, WRITE],
                               limits=Limits(search_timeout_s=60.0))
    s2 = await service2.start("s", "r")
    running = asyncio.create_task(service2.answer(s2.research_id, "Q1", action="approve_plan"))
    while s2.counters.searches == 0:
        await asyncio.sleep(0.01)
    await service2.cancel(s2.research_id)
    await running
    assert s2.status is ResearchStatus.CANCELLED and s2.report is None
    assert "Done:" in s2.end_note


async def test_list_sent_as_json_string_passes_the_sdk(tmp_path):
    stringified = ("ask_user", {"kind": "pre_plan", "questions": '["איזה קהל?", "איזה אזור?"]', "reason": "x"})
    service, _ = make_service(tmp_path, [stringified])
    state = await service.start("s", "r")
    assert [q.text for q in state.pending_question.questions] == ["איזה קהל?", "איזה אזור?"]


async def test_write_without_findings_is_blocked(tmp_path):
    seen = {}
    service, _ = make_service(tmp_path, [WRITE, lambda last: seen.update(last) or "no findings, stopping"])
    state = await service.start("s", "r")
    assert seen["reason"] == "no_findings" and state.status is ResearchStatus.FAILED


def test_manager_sees_the_live_status():
    from types import SimpleNamespace as NS

    from deep_research.manager_agent import dynamic_instructions
    from deep_research.state import ResearchState
    from deep_research.tools import ManagerContext

    state = ResearchState(session_id="s", original_request="חקור סוכני AI בחינוך")
    text = dynamic_instructions(NS(context=ManagerContext(state=state, limits=Limits())), None)
    assert "Plan: no plan yet" in text and "Searches left: 15 of 15" in text and "חקור סוכני AI בחינוך" in text
