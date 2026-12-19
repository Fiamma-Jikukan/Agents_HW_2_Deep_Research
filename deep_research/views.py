"""Pure functions that turn a ResearchState into what the UI shows (testable without Gradio)."""

from __future__ import annotations

import html

from .config import Limits
from .state import ResearchState, ResearchStatus

STATUS_LABELS = {
    ResearchStatus.WORKING: "עובד · working",
    ResearchStatus.WAITING: "ממתין לתשובה · waiting",
    ResearchStatus.COMPLETED: "הושלם · completed",
    ResearchStatus.CANCELLED: "בוטל · cancelled",
    ResearchStatus.FAILED: "נכשל · failed",
}
KIND_LABELS = {
    "pre_plan": "שאלות הבהרה לפני התכנון",
    "plan_approval": "אישור תוכנית המחקר",
    "mid_research": "שאלה במהלך המחקר",
}


def _cell(text: str, limit: int = 160) -> str:
    text = " ".join(str(text).split())
    text = text if len(text) <= limit else text[: limit - 1] + "…"
    return text.replace("|", "\\|")


def status_html(state: ResearchState | None) -> str:
    if state is None:
        return '<div class="dr-status idle"><span class="dot"></span>אין מחקר פעיל · idle</div>'
    mock = ' <span class="dr-mock">MOCK SEARCH</span>' if state.mock_search else ""
    return (f'<div class="dr-status {state.status.value}"><span class="dot"></span>'
            f"{STATUS_LABELS[state.status]} · {html.escape(state.research_id)}{mock}</div>")


def research_label(state: ResearchState) -> str:
    request = state.original_request if len(state.original_request) <= 40 else state.original_request[:39] + "…"
    return f"{state.research_id} · {state.status.value} · {request}"


def chat_messages(state: ResearchState | None) -> list[dict]:
    """The conversation: the request, each clarification round and its answer, and the ending."""
    if state is None:
        return []
    messages = [{"role": "user", "content": state.original_request}]
    for c in state.clarifications:
        lines = [f"**{c.question_id} · {KIND_LABELS.get(c.kind, c.kind)}**"]
        if c.context:
            lines.append(c.context)
        lines += [f"- {q.text}" for q in c.questions]
        for q in c.questions:
            if q.options:
                lines.append("אפשרויות: " + " / ".join(q.options))
        messages.append({"role": "assistant", "content": "\n".join(lines)})
        if c.answer is not None:
            action = {"approve_plan": "✅ אישור התוכנית", "proceed_with_assumptions": "➡️ המשך לפי הנחות מפורשות",
                      "cancel": "⛔ ביטול המחקר"}.get(c.answer.action, "")
            text = " ".join(x for x in (action, c.answer.as_text()) if x)
            messages.append({"role": "user", "content": text or "(ללא טקסט)"})
    if state.status is ResearchStatus.COMPLETED:
        summary = state.report.short_summary if state.report else ""
        messages.append({"role": "assistant", "content": f"הדוח מוכן. {summary}"})
    elif state.status in (ResearchStatus.CANCELLED, ResearchStatus.FAILED):
        messages.append({"role": "assistant", "content": f"המחקר הסתיים ({state.status.value}): {state.end_note}"})
    return messages


def question_markdown(state: ResearchState | None) -> str:
    if state is None or state.pending_question is None:
        return ""
    p = state.pending_question
    lines = [f"### {KIND_LABELS.get(p.kind, p.kind)} ({p.question_id})"]
    if p.kind == "plan_approval" and p.plan_version is not None:
        lines.append(f"תוכנית v{p.plan_version} מוצגת בחלק **תוכנית**. לאישור לחצו **אשר תוכנית**; "
                     "לשינוי או לצמצום כתבו מה לשנות ולחצו **שלח תשובה**.")
    if p.context:
        lines.append(p.context)
    lines += [f"{i}. {q.text}" for i, q in enumerate(p.questions, 1)]
    return "\n\n".join(lines)


def question_options(state: ResearchState | None) -> list[str]:
    if state is None or state.pending_question is None or state.pending_question.kind == "plan_approval":
        return []
    return [option for q in state.pending_question.questions for option in q.options]


def plan_markdown(state: ResearchState | None) -> str:
    if state is None or state.current_plan is None:
        return "_עדיין אין תוכנית._"
    current = state.current_plan
    plan = current.plan
    approved = "✅ מאושרת" if state.is_plan_approved else "⏳ ממתינה לאישור"
    scope = plan.scope
    lines = [
        f"### תוכנית v{current.version} · {approved}",
        f"_{current.approval_note}_" if current.approval_note else "",
        f"**שאלת המחקר:** {plan.refined_question}",
        f"**מטרה:** {scope.purpose or '—'} · **קהל:** {scope.audience or '—'} · "
        f"**אזור:** {scope.geography or '—'} · **טווח זמן:** {scope.time_range or '—'}",
    ]
    if scope.comparisons:
        lines.append(f"**השוואה:** {', '.join(scope.comparisons)}")
    lines.append("**נושאים:**\n" + "\n".join(f"- {t}" for t in plan.topics))
    lines.append("**שאילתות:**\n" + "\n".join(f"- `{s.query}` — {s.reason}" for s in plan.searches))
    if plan.assumptions:
        lines.append("**הנחות:**\n" + "\n".join(f"- {a}" for a in plan.assumptions))
    if plan.change_summary:
        lines.append(f"**שינוי מהגרסה הקודמת:** {plan.change_summary}")
    if len(state.plans) > 1:
        lines.append("**גרסאות קודמות:** " + ", ".join(
            f"v{p.version} ({len(p.plan.searches)} שאילתות)" for p in state.plans[:-1]))
    return "\n\n".join(line for line in lines if line)


def sources_markdown(state: ResearchState | None) -> str:
    if state is None or not state.findings:
        return "_עדיין אין ממצאים._"
    lines = ["### ממצאים", "| # | שאילתה | מקורות |", "|---|---|---|"]
    for f in state.findings:
        mock = " [MOCK]" if f.mock else ""
        lines.append(f"| {f.finding_id}{mock} | `{_cell(f.query, 80)}` | {', '.join(f.source_ids) or '—'} |")
    lines += ["", "### מקורות שהתקבלו", "| # | כותרת | שאילתה |", "|---|---|---|"]
    for s in state.sources.values():
        mock = " **[MOCK]**" if s.mock else ""
        lines.append(f"| {s.source_id} | [{_cell(s.title, 90)}]({s.url}){mock} | `{_cell(s.query, 60)}` |")
    return "\n".join(lines)


def counters_markdown(state: ResearchState | None, limits: Limits) -> str:
    if state is None:
        return ""
    c = state.counters
    rows = [
        ("חיפושים · searches", c.searches, limits.max_searches),
        ("סבבי הבהרה · clarification rounds", c.clarification_rounds, limits.max_clarification_rounds),
        ("ניסיונות חוזרים · retries", c.retries, "—"),
        ("תורות מנהל · manager turns", c.manager_turns, limits.manager_max_turns_total),
        ("הרצות מנהל · manager runs", c.manager_runs, "—"),
        ("הרצות סוכנים פנימיים · inner agent runs", c.inner_agent_runs, "—"),
        ("בקשות חיפוש ברשת · web search requests", c.web_search_requests, "—"),
        ("טוקנים (קלט/פלט) · tokens in/out", f"{c.input_tokens:,} / {c.output_tokens:,}", "—"),
    ]
    lines = ["| מונה | שימוש | מגבלה |", "|---|---|---|"]
    lines += [f"| {name} | {used} | {limit} |" for name, used, limit in rows]
    return "\n".join(lines)


def log_markdown(state: ResearchState | None) -> str:
    if state is None or not state.tool_log:
        return "_אין עדיין קריאות לכלים._"
    lines = ["### Decisions", "| time | tool | reason |", "|---|---|---|"]
    lines += [f"| {d.at[11:19]} | {d.tool} | {_cell(d.reason, 200)} |" for d in state.decisions]
    lines += ["", "### Tool calls", "| time | tool | status | research | input | output | error |",
              "|---|---|---|---|---|---|---|"]
    for e in state.tool_log:
        lines.append(f"| {e.at[11:19]} | {e.tool} | {e.status} | {e.research_status} | {_cell(e.input_summary)} | "
                     f"{_cell(e.output_summary)} | {_cell(e.error or '')} |")
    return "\n".join(lines)


def report_markdown(state: ResearchState | None) -> str:
    if state is None:
        return ""
    if state.final_markdown:
        return state.final_markdown
    if state.status in (ResearchStatus.CANCELLED, ResearchStatus.FAILED):
        return f"### המחקר הסתיים ללא דוח ({state.status.value})\n\n{state.end_note}"
    return ""
