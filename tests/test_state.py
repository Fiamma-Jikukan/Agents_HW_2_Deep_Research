import pytest

from conftest import make_plan
from deep_research.contracts import ClarificationRequest, UserAnswer
from deep_research.state import (
    DuplicateAnswerError,
    ResearchClosedError,
    ResearchState,
    ResearchStatus,
    UnknownQuestionError,
)


def ask(state, kind="pre_plan", plan_version=None):
    return state.register_question(ClarificationRequest(kind=kind, questions=["q?"], plan_version=plan_version))


def test_new_plan_needs_approval(state):
    v1 = state.add_plan(make_plan())
    assert v1.version == 1
    assert not state.is_plan_approved
    assert state.refined_request == "סוכני AI בהשכלה גבוהה"


def test_query_refinement_keeps_approval(state):
    state.add_plan(make_plan())
    state.approve_plan(1)
    v2 = state.add_plan(make_plan(queries=("AI tutors universities measurable outcomes",)))
    assert state.is_plan_approved and state.approved_plan_version == 2
    assert "carried over" in v2.approval_note


@pytest.mark.parametrize(
    "changed",
    [make_plan(topics=("הוראה",)), make_plan(audience="בתי ספר"), make_plan(scope_change=True)],
)
def test_scope_change_needs_new_approval(state, changed):
    state.add_plan(make_plan())
    state.approve_plan(1)
    state.add_plan(changed)
    assert not state.is_plan_approved
    assert state.approved_plan_version == 1


def test_question_moves_to_waiting_and_counts_a_round(state):
    pending = ask(state)
    assert pending.question_id == "Q1"
    assert state.status is ResearchStatus.WAITING
    assert state.tools_locked
    assert state.counters.clarification_rounds == 1
    with pytest.raises(ValueError):
        ask(state)  # only one pending question at a time


def test_plan_approval_answer_approves_the_asked_version(state):
    state.add_plan(make_plan())
    pending = ask(state, kind="plan_approval")
    assert pending.plan_version == 1
    clarification = state.record_answer(UserAnswer(question_id="Q1", action="approve_plan"))
    assert state.is_plan_approved
    assert state.status is ResearchStatus.WORKING and not state.tools_locked
    assert "APPROVED plan v1" in state.answer_message(clarification)


def test_free_text_answer_does_not_approve(state):
    state.add_plan(make_plan())
    ask(state, kind="plan_approval")
    clarification = state.record_answer(UserAnswer(question_id="Q1", free_text="להתמקד בהשכלה גבוהה"))
    assert not state.is_plan_approved
    assert "להתמקד בהשכלה גבוהה" in state.answer_message(clarification)


def test_duplicate_and_unknown_answers_are_rejected(state):
    ask(state)
    state.record_answer(UserAnswer(question_id="Q1", free_text="a"))
    with pytest.raises(DuplicateAnswerError):
        state.record_answer(UserAnswer(question_id="Q1", free_text="a again"))
    with pytest.raises(UnknownQuestionError):
        state.record_answer(UserAnswer(question_id="Q9", free_text="?"))


def test_cancel_answer_closes_the_research(state):
    ask(state)
    state.record_answer(UserAnswer(question_id="Q1", action="cancel"))
    assert state.status is ResearchStatus.CANCELLED and state.cancel_requested
    with pytest.raises(ResearchClosedError):
        ask(state)


def test_sources_keep_one_id_per_url_and_findings_drop_unknown_ids(state):
    s1 = state.add_source("A", "https://a.org/x", "q1")
    s2 = state.add_source("B", "https://b.org/y", "q1")
    assert state.add_source("A again", "https://a.org/x", "q2") == s1
    finding = state.add_finding("q1", "summary", [s2, "S99", s1, s2])
    assert finding.source_ids == [s2, s1]


def test_two_conversations_are_separate():
    a = ResearchState(session_id="a", original_request="x")
    b = ResearchState(session_id="b", original_request="y")
    a.add_source("A", "https://a.org", "q")
    a.counters.searches += 3
    assert a.research_id != b.research_id
    assert b.sources == {} and b.counters.searches == 0


def test_snapshot_excludes_history(state):
    state.history.append({"role": "user", "content": "x"})
    snap = state.snapshot()
    assert "history" not in snap and snap["status"] == "working"
