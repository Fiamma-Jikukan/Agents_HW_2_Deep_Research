from conftest import make_plan
from deep_research.contracts import ClarificationRequest, ReportData, ReportFinding, UserAnswer
from deep_research.planner_agent import build_planner_input
from deep_research.writer_agent import build_writer_input, render_report, validate_citations


def report(text, cited=()):
    return ReportData(
        short_summary="תקציר",
        markdown_report=text,
        follow_up_questions=[],
        findings=[ReportFinding(claim="טענה", source_ids=list(cited))],
    )


def test_citations_are_checked_against_stored_sources(state):
    s1 = state.add_source("Real study", "https://a.org/study", "q1")
    valid, unknown = validate_citations(report(f"טענה [{s1}] ועוד [S7]"), state)
    assert valid == [s1] and unknown == ["S7"]


def test_rendered_report_uses_only_stored_urls(state):
    s1 = state.add_source("Real study", "https://a.org/study", "q1")
    state.add_source("Mock", "https://mock.example/x/1", "q2", mock=True)
    md = render_report(report(f"טענה [{s1}] וגם [S7]", cited=["S2"]), state)
    assert "[S7]" not in md.split("## מקורות")[0]
    assert "https://a.org/study" in md and "https://mock.example/x/1" in md and "**[MOCK]**" in md
    assert "S7" in md.split("## מקורות")[1]  # the removed id is reported


def test_writer_input_carries_clarifications_assumptions_and_mock_labels(state):
    state.add_plan(make_plan())
    state.register_question(ClarificationRequest(kind="pre_plan", questions=["איזה קהל?"]))
    state.record_answer(UserAnswer(question_id="Q1", free_text="השכלה גבוהה"))
    state.assumptions.append("אזור: ישראל")
    sid = state.add_source("Mock", "https://mock.example/x/1", "q", mock=True)
    state.add_finding("q", "נמצא משהו", [sid], mock=True)
    text = build_writer_input(state)
    assert "איזה קהל? -> השכלה גבוהה" in text
    assert "אזור: ישראל" in text and "[MOCK]" in text and f"[{sid}]" in text
    assert "https://" not in text  # the writer never sees URLs


def test_planner_input_includes_previous_plan_and_change(state):
    v1 = state.add_plan(make_plan())
    text = build_planner_input(state.original_request, state.refined_request, ["קהל: השכלה גבוהה"], [],
                               v1, "להתמקד בתוצאות מדידות")
    assert "Previous plan (v1)" in text and "להתמקד בתוצאות מדידות" in text and "קהל: השכלה גבוהה" in text
