"""The six acceptance scenarios of the assignment, offline and deterministic.

A scripted model stands in for Claude (it plays the manager, planner, search agent and writer) and the
search is mock, so these tests prove what code enforces: the stops, the approval gate, the resume point,
the separation of conversations, the limits and the failure endings. How the real model behaves in the
same scenarios is shown by scripts/run_acceptance.py (real Claude, mock search).
"""

import asyncio

from agents import RunConfig

from deep_research.config import Limits
from deep_research.contracts import UserAnswer
from deep_research.logging_utils import RunLogger
from deep_research.manager_agent import build_manager
from deep_research.service import ResearchBusyError, ResearchService
from deep_research.state import DuplicateAnswerError, ResearchStatus, UnknownQuestionError
from deep_research.tools import ManagerContext, do_ask_user
from deep_research.views import question_options
from scripted_model import RoutedModel, ScriptedModel, plan_json, report_json

GENERAL = "חקור סוכני AI בחינוך"
ASK_PRE = ("ask_user", {"kind": "pre_plan", "reason": "audience, purpose and geography are missing",
                        "questions": ["בתי ספר או השכלה גבוהה?", "מה מטרת המחקר?", "באיזה אזור?"]})
PLAN = ("plan_research", {"reason": "answers received", "refined_request": "סוכני AI בהשכלה גבוהה בישראל"})
ASK_APPROVAL = ("ask_user", {"kind": "plan_approval", "questions": ["לאשר את התוכנית, או מה לשנות?"],
                             "reason": "approval before the first search", "context": "תוכנית v1",
                             "options": ["לאשר את כל התוכנית", "לצמצם"]})
SEARCH = ("search_web", {"queries": ["AI tutors higher education", "AI assessment universities"],
                         "reason": "approved plan"})
WRITE = ("write_report", {"reason": "every topic has findings", "focus": "השכלה גבוהה"})


def make_service(tmp_path, model, limits=None):
    return ResearchService(limits=limits or Limits(search_timeout_s=5.0), mock=True, manager=build_manager(model),
                           run_config=RunConfig(model=model), logger=RunLogger(tmp_path))


def scripted(steps, plans=None, report=None):
    return ScriptedModel(steps, plans=plans or [plan_json()], report=report or report_json())


def kinds_asked(state):
    return [c.kind for c in state.clarifications]


# ----------------------------------------------------------------------------- 1. general request


async def test_scenario_1_general_request_asks_and_the_plan_uses_the_answers(tmp_path):
    model = scripted([ASK_PRE, PLAN, ASK_APPROVAL])
    service = make_service(tmp_path, model)
    state = await service.start("s", GENERAL)

    assert state.status is ResearchStatus.WAITING and state.pending_question.kind == "pre_plan"
    assert 1 <= len(state.pending_question.questions) <= 3
    assert state.current_plan is None and state.counters.searches == 0  # nothing runs while waiting

    await service.answer(state.research_id, "Q1", free_text="השכלה גבוהה; החלטה על פיילוט; ישראל")
    assert "השכלה גבוהה; החלטה על פיילוט; ישראל" in model.inputs["ResearchPlan"][-1]  # the answer reached the planner
    assert state.current_plan.version == 1 and not state.is_plan_approved
    assert state.pending_question.kind == "plan_approval" and state.counters.searches == 0


async def test_scenario_1_question_rules_are_enforced_in_code(tmp_path):
    state = await make_service(tmp_path, scripted([ASK_PRE])).start("s", GENERAL)
    state.record_answer(UserAnswer(question_id="Q1", free_text="השכלה גבוהה"))
    state.tools_locked = False
    ctx = ManagerContext(state=state, limits=Limits())
    too_many = await do_ask_user(ctx, "pre_plan", ["א?", "ב?", "ג?", "ד?"], "too many")
    repeated = await do_ask_user(ctx, "pre_plan", ["בתי ספר או השכלה גבוהה?"], "again")
    assert '"error"' in too_many and "already asked" in repeated
    assert state.pending_question is None and state.counters.clarification_rounds == 1


# ----------------------------------------------------------------------------- 2. plan change


async def test_scenario_2_plan_change_needs_new_approval_and_the_search_follows_it(tmp_path):
    narrowed = plan_json(topics=("תוצאות מדידות",), queries=("AI tutors universities measured learning outcomes",),
                         scope_change=True, refined="סוכני AI בהשכלה גבוהה, תוצאות מדידות")
    model = scripted(
        [ASK_PRE, PLAN, ASK_APPROVAL,
         ("plan_research", {"reason": "the user narrowed the plan",
                            "requested_change": "להתמקד בהשכלה גבוהה ובתוצאות מדידות"}),
         ("ask_user", {"kind": "plan_approval", "questions": ["לאשר את גרסה 2?"], "reason": "scope changed"}),
         ("search_web", {"queries": ["AI tutors universities measured learning outcomes"], "reason": "v2 approved"}),
         WRITE],
        plans=[plan_json(), narrowed])
    service = make_service(tmp_path, model)
    state = await service.start("s", GENERAL)
    await service.answer(state.research_id, "Q1", free_text="השכלה גבוהה")
    assert question_options(state) == []  # no "approve" option button: approval is the button's job
    assert state.pending_question.questions[0].options == []

    await service.answer(state.research_id, "Q2", free_text="להתמקד בהשכלה גבוהה ובתוצאות מדידות")
    assert state.current_plan.version == 2 and not state.is_plan_approved
    assert state.pending_question.kind == "plan_approval" and state.counters.searches == 0  # no search while waiting
    assert "להתמקד בהשכלה גבוהה ובתוצאות מדידות" in model.inputs["ResearchPlan"][-1]

    await service.answer(state.research_id, "Q3", action="approve_plan")
    assert state.status is ResearchStatus.COMPLETED and state.approved_plan_version == 2
    assert model.search_queries == ["AI tutors universities measured learning outcomes"]


async def test_scenario_2_a_written_yes_is_not_an_approval(tmp_path):
    model = scripted([PLAN, ASK_APPROVAL, SEARCH,
                      lambda last: ("ask_user", {"kind": "plan_approval", "questions": [last["status"]],
                                                 "reason": "search was blocked"})])
    service = make_service(tmp_path, model)
    state = await service.start("s", "detailed request")
    await service.answer(state.research_id, "Q1", free_text="לאשר את כל התוכנית")
    assert not state.is_plan_approved and model.search_queries == []
    assert any("NOT an approval" in str(item) for item in state.history)
    assert state.pending_question.questions[0].text == "blocked"  # the gate refused the search


# ----------------------------------------------------------------------------- 3. change during the research


ASK_MID = ("ask_user", {"kind": "mid_research", "reason": "the findings split into two fields",
                        "questions": ["באיזה תחום להעמיק?"], "context": "נמצאו שני תחומים נפרדים",
                        "options": ["קליני", "אדמיניסטרטיבי"]})
HOSPITAL_PLAN = plan_json(topics=("שימושים",), queries=("AI agents hospitals",), refined="סוכני AI בבתי חולים")


async def test_scenario_3_mid_research_answer_changes_the_plan_and_the_search(tmp_path):
    admin = plan_json(topics=("תפעול",), queries=("hospital scheduling AI agents no-show",), scope_change=True,
                      refined="סוכני AI אדמיניסטרטיביים בבתי חולים")
    model = scripted(
        [PLAN, ASK_APPROVAL, ("search_web", {"queries": ["AI agents hospitals"], "reason": "approved plan"}),
         ASK_MID,
         ("plan_research", {"reason": "user chose administrative", "requested_change": "רק אדמיניסטרטיבי"}),
         ("ask_user", {"kind": "plan_approval", "questions": ["לאשר את הצמצום?"], "reason": "scope changed"}),
         ("search_web", {"queries": ["hospital scheduling AI agents no-show"], "reason": "narrowed plan"}),
         ("write_report", {"reason": "the narrowed topic is covered", "focus": "סוכנים אדמיניסטרטיביים"})],
        plans=[HOSPITAL_PLAN, admin])
    service = make_service(tmp_path, model)
    state = await service.start("s", "חקור סוכני AI בבתי חולים")
    await service.answer(state.research_id, "Q1", action="approve_plan")

    assert state.status is ResearchStatus.WAITING and state.pending_question.kind == "mid_research"
    assert "two separate fields" in state.findings[0].summary  # the mock findings that need a direction
    assert question_options(state) == ["קליני", "אדמיניסטרטיבי"]
    searches_at_question = state.counters.searches
    await asyncio.sleep(0.05)
    assert state.counters.searches == searches_at_question  # the manager waits

    await service.answer(state.research_id, "Q2", answers=["אדמיניסטרטיבי"], free_text="רק תורים, חיוב ותיעוד")
    assert state.current_plan.version == 2 and not state.is_plan_approved  # scope changed: approval again
    await service.answer(state.research_id, "Q3", action="approve_plan")
    assert state.status is ResearchStatus.COMPLETED
    assert model.search_queries == ["AI agents hospitals", "hospital scheduling AI agents no-show"]
    assert kinds_asked(state) == ["plan_approval", "mid_research", "plan_approval"]


async def test_scenario_3_answer_can_change_only_the_report_when_findings_suffice(tmp_path):
    model = scripted(
        [PLAN, ASK_APPROVAL, ("search_web", {"queries": ["AI agents hospitals"], "reason": "approved plan"}),
         ASK_MID, ("write_report", {"reason": "findings already cover it", "focus": "דגש אדמיניסטרטיבי"})],
        plans=[HOSPITAL_PLAN])
    service = make_service(tmp_path, model)
    state = await service.start("s", "חקור סוכני AI בבתי חולים")
    await service.answer(state.research_id, "Q1", action="approve_plan")
    await service.answer(state.research_id, "Q2", answers=["אדמיניסטרטיבי"])
    assert state.status is ResearchStatus.COMPLETED and state.counters.searches == 1  # no new search
    assert "דגש אדמיניסטרטיבי" in model.inputs["ReportData"][-1]  # the answer shaped the report


# ----------------------------------------------------------------------------- 4. findings are enough


async def test_scenario_4_enough_findings_go_to_the_report_without_a_mid_question(tmp_path):
    model = scripted([PLAN, ASK_APPROVAL, SEARCH, WRITE])
    service = make_service(tmp_path, model)
    state = await service.start("s", "השווה סוכני AI לייעוץ אקדמי באוניברסיטאות בישראל ובאירופה, 2024-2026")
    assert kinds_asked(state) == ["plan_approval"]  # detailed request: no pre-plan question
    await service.answer(state.research_id, "Q1", action="approve_plan")
    assert state.status is ResearchStatus.COMPLETED and state.report is not None
    assert kinds_asked(state) == ["plan_approval"]  # and no mid-research question
    assert [c for calls in model.manager_calls for c in calls] == [
        "plan_research", "ask_user", "search_web", "write_report"]


# ----------------------------------------------------------------------------- 5. two conversations and resume


async def test_scenario_5_two_conversations_resume_and_repeated_click(tmp_path):
    a_model = scripted([ASK_PRE, PLAN, ASK_APPROVAL, SEARCH, WRITE])
    b_model = scripted([ASK_PRE], plans=[], report=None)
    service = make_service(tmp_path, RoutedModel({"בקשה א": a_model, "בקשה ב": b_model}))

    a = await service.start("tab-1", "בקשה א: " + GENERAL)
    b = await service.start("tab-2", "בקשה ב: השפעת עבודה מרחוק על פריון")
    assert a.status is b.status is ResearchStatus.WAITING
    assert a.pending_question.question_id == b.pending_question.question_id == "Q1"  # ids are per research

    # repeated click on A's answer: one run only
    results = await asyncio.gather(service.answer(a.research_id, "Q1", free_text="השכלה גבוהה"),
                                   service.answer(a.research_id, "Q1", free_text="השכלה גבוהה"),
                                   return_exceptions=True)
    errors = [r for r in results if isinstance(r, Exception)]
    assert len(errors) == 1 and isinstance(errors[0], (ResearchBusyError, DuplicateAnswerError))
    assert a.pending_question.kind == "plan_approval" and a.counters.manager_runs == 2

    # A resumed at the right point: it planned next, it did not start over
    assert [c for calls in a_model.manager_calls for c in calls] == ["ask_user", "plan_research", "ask_user"]
    try:
        await service.answer(a.research_id, "Q1", free_text="again")
        raise AssertionError("a stale answer must be refused")
    except (DuplicateAnswerError, UnknownQuestionError):
        pass

    await service.answer(a.research_id, "Q2", action="approve_plan")
    assert a.status is ResearchStatus.COMPLETED
    assert b.status is ResearchStatus.WAITING and b.pending_question.question_id == "Q1"  # B untouched
    assert b.findings == [] and b.sources == {} and b.counters.searches == 0
    assert all(s.query in {"AI tutors higher education", "AI assessment universities"} for s in a.sources.values())
    assert [s.research_id for s in service.list_for_session("tab-1")] == [a.research_id]
    assert [s.research_id for s in service.list_for_session("tab-2")] == [b.research_id]


# ----------------------------------------------------------------------------- 6. failure or limit, and cancel


async def test_scenario_6_failed_and_empty_searches_end_with_a_report_that_states_gaps(tmp_path):
    three = ("search_web", {"queries": ["AI tutors higher education", "AI advising universities",
                                        "AI assessment universities"], "reason": "approved plan"})
    model = scripted([PLAN, ASK_APPROVAL, three,
                      lambda last: WRITE if last["status"] == "partial" else "unexpected batch status"])
    service = make_service(tmp_path, model)
    state = service.create("s", "detailed request", mock=True)
    state.mock_faults = ["fail", "empty"]
    await service.begin(state.research_id)
    await service.answer(state.research_id, "Q1", action="approve_plan")

    batch = next(e for e in state.tool_log if e.tool == "search_web")
    assert batch.status == "partial"
    assert sorted(state.mock_fault_by_query.values()) == ["empty", "fail"]
    assert state.counters.retries == 1 and state.counters.searches == 4  # 3 queries + 1 retry of the failure
    assert len(state.findings) == 1 and state.status is ResearchStatus.COMPLETED
    ok_query = next(q for q in state.query_attempts if q not in state.mock_fault_by_query)
    assert all(s.query == ok_query for s in state.sources.values())  # no source from a failed or empty query


async def test_scenario_6_search_limit_is_never_passed(tmp_path):
    more = ("search_web", {"queries": ["AI advising universities"], "reason": "a gap"})
    model = scripted([PLAN, ASK_APPROVAL, SEARCH, more, WRITE])
    service = make_service(tmp_path, model, Limits(max_searches=2, search_timeout_s=5.0))
    state = await service.start("s", "detailed request")
    await service.answer(state.research_id, "Q1", action="approve_plan")
    statuses = [e.status for e in state.tool_log if e.tool == "search_web"]
    assert statuses == ["ok", "limit_reached"] and state.counters.searches == 2
    assert state.status is ResearchStatus.COMPLETED


async def test_scenario_6_no_findings_ends_failed_with_an_explanation(tmp_path):
    model = scripted([PLAN, ASK_APPROVAL, SEARCH, WRITE, "לא נמצא מידע: כל החיפושים נכשלו."])
    service = make_service(tmp_path, model)
    state = service.create("s", "detailed request", mock=True)
    state.mock_faults = ["fail", "fail"]
    await service.begin(state.research_id)
    await service.answer(state.research_id, "Q1", action="approve_plan")
    write = next(e for e in state.tool_log if e.tool == "write_report")
    assert write.status == "blocked"  # no report from nothing: no simulated success
    assert state.status is ResearchStatus.FAILED and state.report is None
    assert "Done:" in state.end_note and "Missing:" in state.end_note and "findings" in state.end_note


async def test_scenario_6_a_manager_that_never_stops_is_cut_by_the_turn_limit(tmp_path):
    model = scripted([PLAN, ASK_APPROVAL] + [SEARCH] * 50)
    limits = Limits(manager_max_turns_per_segment=6, search_timeout_s=5.0)
    service = make_service(tmp_path, model, limits)
    state = await service.start("s", "detailed request")
    await service.answer(state.research_id, "Q1", action="approve_plan")
    assert state.status is ResearchStatus.FAILED and "turn limit" in state.error
    assert state.counters.searches <= limits.max_searches and "Done:" in state.end_note


async def test_scenario_6_cancel_while_searching_stops_everything(tmp_path):
    model = scripted([PLAN, ASK_APPROVAL, SEARCH, WRITE])
    service = make_service(tmp_path, model, Limits(search_timeout_s=30.0))
    state = service.create("s", "detailed request", mock=True)
    state.mock_faults = ["timeout", "timeout"]  # the searches hang until cancelled
    await service.begin(state.research_id)
    running = asyncio.create_task(service.answer(state.research_id, "Q1", action="approve_plan"))
    while state.counters.searches < 2:
        await asyncio.sleep(0.01)
    await service.cancel(state.research_id)
    await asyncio.wait_for(running, timeout=5)
    assert state.status is ResearchStatus.CANCELLED and state.report is None
    searches = state.counters.searches
    await asyncio.sleep(0.1)
    assert state.counters.searches == searches and not service.is_running(state.research_id)
    assert "Cancelled by the user" in state.end_note


async def test_scenario_6_cancel_while_waiting(tmp_path):
    service = make_service(tmp_path, scripted([ASK_PRE]))
    state = await service.start("s", GENERAL)
    await service.cancel(state.research_id)
    assert state.status is ResearchStatus.CANCELLED and state.pending_question is None
    try:
        await service.answer(state.research_id, "Q1", free_text="late")
        raise AssertionError("an answer after cancel must be refused")
    except Exception as exc:  # noqa: BLE001
        assert type(exc).__name__ in {"ResearchClosedError", "DuplicateAnswerError", "UnknownQuestionError"}
