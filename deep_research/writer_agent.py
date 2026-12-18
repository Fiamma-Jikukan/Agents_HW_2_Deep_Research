"""The writer agent (from the lab): writes the report in Hebrew from the stored findings.

The writer cites sources only by id ([S1], [S2]...). Code checks every cited id against the sources that
were actually received, and builds the reference list (titles and URLs) from the state.
"""

from __future__ import annotations

import re

from agents import Agent, ModelSettings

from .config import AGENT_MODEL
from .contracts import ReportData
from .models import chat_model
from .state import ResearchState

INSTRUCTIONS = """
You are a senior researcher tasked with writing a cohesive report for a research query.
You will be provided with the refined research question, the user's clarifications and assumptions,
and the research findings, each with the ids of its sources.

Write the whole report in Hebrew, in markdown. It should be detailed (at least 1000 words) and must
keep these sections apart:
- ממצאים (findings): what the sources say, each claim followed by its source ids, e.g. [S2][S5].
- מסקנות (conclusions): what follows from the findings for the user's purpose and audience.
- הנחות (assumptions): every assumption the research relied on.
- מגבלות ופערי מידע (limitations and information gaps): what the sources do not cover, weak or
  conflicting evidence. Where sources conflict, show the uncertainty; do not pick a side without evidence.

Rules:
- Use only the findings you were given. Cite only the source ids you were given. Never write URLs and
  never add a reference list: the reference list is added automatically.
- Fill the structured fields too: findings (claim + source ids), conclusions, limitations, assumptions,
  gaps, cited_source_ids, a short_summary and follow_up_questions, all in Hebrew.
- Findings marked [MOCK] come from simulated searches: keep the [MOCK] label on anything taken from them.
"""

writer_agent = Agent(
    name="Writer Agent",
    instructions=INSTRUCTIONS,
    model=chat_model(AGENT_MODEL),
    output_type=ReportData,
    model_settings=ModelSettings(max_tokens=16000),
)

_CITATION = re.compile(r"\[(S\d+)\]")


def build_writer_input(state: ResearchState, focus: str = "") -> str:
    """The message the write_report tool sends to the writer."""
    lines = [f"Research question: {state.refined_request or state.original_request}"]
    lines.append(f"Original request: {state.original_request}")
    answered = [c for c in state.clarifications if c.answer is not None]
    if answered:
        lines.append("User clarifications:")
        for c in answered:
            questions = " / ".join(q.text for q in c.questions)
            lines.append(f"- {c.kind}: {questions} -> {c.answer.as_text() or c.answer.action}")
    if state.assumptions:
        lines.append("Assumptions:")
        lines += [f"- {a}" for a in state.assumptions]
    if focus:
        lines.append(f"Focus requested by the manager: {focus}")
    lines.append("Findings:")
    for f in state.findings:
        ids = "".join(f"[{sid}]" for sid in f.source_ids)
        label = " [MOCK]" if f.mock else ""
        lines.append(f"- {f.finding_id}{label} (query: {f.query}) {ids}\n  {f.summary}")
    lines.append("Sources you may cite (id: title):")
    lines += [f"- {s.source_id}: {s.title}" for s in state.sources.values()]
    return "\n".join(lines)


def validate_citations(report: ReportData, state: ResearchState) -> tuple[list[str], list[str]]:
    """Return (valid cited ids in order of first use, unknown ids the writer made up)."""
    found = _CITATION.findall(report.markdown_report)
    for finding in report.findings:
        found += finding.source_ids
    found += report.cited_source_ids
    ordered = list(dict.fromkeys(found))
    valid = [sid for sid in ordered if sid in state.sources]
    unknown = [sid for sid in ordered if sid not in state.sources]
    return valid, unknown


def render_report(report: ReportData, state: ResearchState) -> str:
    """The final markdown: the writer's report, with unknown citations removed, plus the reference list."""
    valid, unknown = validate_citations(report, state)
    body = report.markdown_report
    for sid in unknown:
        body = body.replace(f"[{sid}]", "")
    lines = [body.rstrip(), "", "## מקורות", ""]
    for sid in valid:
        source = state.sources[sid]
        mock = " **[MOCK]**" if source.mock else ""
        lines.append(f"- **[{sid}]** [{source.title}]({source.url}){mock}  \n  שאילתה: `{source.query}`")
    if not valid:
        lines.append("- לא צוטטו מקורות.")
    if unknown:
        lines += ["", f"> הוסרו הפניות למקורות שלא התקבלו במחקר: {', '.join(unknown)}"]
    return "\n".join(lines)
