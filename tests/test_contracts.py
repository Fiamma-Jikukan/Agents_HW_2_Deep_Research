import pytest
from agents import AgentOutputSchema
from pydantic import ValidationError

from deep_research.contracts import (
    as_str_list,
    ClarificationRequest,
    ReportData,
    ResearchPlan,
    SearchRequest,
    SearchSummary,
    UserAnswer,
)


@pytest.mark.parametrize("model", [ResearchPlan, ReportData, SearchSummary])
def test_output_types_build_a_strict_schema(model):
    # The SDK must accept every agent output type in strict mode.
    schema = AgentOutputSchema(model).json_schema()
    assert schema["type"] == "object"
    assert set(schema["required"]) == set(schema["properties"])


def test_lists_sent_as_json_strings_are_accepted():
    # Seen on Claude Haiku: a list argument arrives as a JSON string.
    request = SearchRequest.model_validate({"queries": '["a", "b"]'})
    assert request.queries == ["a", "b"]
    assert SearchRequest.model_validate({"queries": "single query"}).queries == ["single query"]


def test_clarification_questions_from_strings_and_json_string():
    req = ClarificationRequest.model_validate(
        {"kind": "pre_plan", "questions": '["Which audience?", "Which region?"]'}
    )
    assert [q.text for q in req.questions] == ["Which audience?", "Which region?"]
    assert req.context == ""  # missing context gets a default


def test_clarification_allows_at_most_three_questions():
    with pytest.raises(ValidationError):
        ClarificationRequest(kind="pre_plan", questions=["1", "2", "3", "4"])
    with pytest.raises(ValidationError):
        ClarificationRequest(kind="pre_plan", questions=["  "])


def test_user_answer_text():
    answer = UserAnswer(question_id="Q1", answers=["השכלה גבוהה", ""], free_text="תוצאות מדידות")
    assert answer.as_text() == "השכלה גבוהה | תוצאות מדידות"


def test_leaked_tool_markup_after_a_list_is_dropped():
    # Seen in a real run: the questions list arrived with the next parameter's markup appended.
    raw = '["מה המטרה?", "איזה אזור?"]</questions>\n<parameter name="context">הבקשה רחבה'
    assert as_str_list(raw) == ["מה המטרה?", "איזה אזור?"]
    assert as_str_list('מה המטרה?</questions>\n<parameter name="context">x') == ["מה המטרה?"]
    assert as_str_list("השוואה בין א<ב") == ["השוואה בין א<ב"]
