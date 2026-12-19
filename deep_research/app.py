"""Gradio UI for the deep-research manager.

Run from the project root:   uv run python -m deep_research.app

Each browser tab gets its own session id; a session can hold several researches (the dropdown switches
between them). While the manager runs, the page refreshes the status, plan, sources, counters and tool
log every second. A question from the manager pauses the research until the user answers it.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import gradio as gr

from .service import ResearchBusyError, ResearchService, UnknownResearchError
from .state import (
    DuplicateAnswerError,
    ResearchClosedError,
    ResearchState,
    ResearchStatus,
    UnknownQuestionError,
)
from .styles import CSS, EXAMPLES, HEADER_HTML, JS
from .views import (
    chat_messages,
    counters_markdown,
    log_markdown,
    plan_markdown,
    question_markdown,
    question_options,
    report_markdown,
    research_label,
    sources_markdown,
    status_html,
)

POLL_SECONDS = 1.0
FRIENDLY_ERRORS = {
    ResearchBusyError: "המחקר כבר רץ, הלחיצה הנוספת לא הופעלה.",
    DuplicateAnswerError: "התשובה לשאלה הזאת כבר התקבלה.",
    UnknownQuestionError: "השאלה הזאת כבר לא ממתינה לתשובה.",
    ResearchClosedError: "המחקר כבר הסתיים.",
    UnknownResearchError: "המחקר לא נמצא.",
}


def new_session_id() -> str:
    return f"S-{uuid.uuid4().hex[:8]}"


class ResearchUI:
    """The UI handlers. Each returns or yields one value per output component (see OUTPUT_ORDER)."""

    OUTPUT_ORDER = ("current", "research_select", "status", "notice", "chat", "question", "options", "answer_box",
                    "answer_btn", "approve_btn", "assume_btn", "cancel_btn", "run_btn", "plan", "sources",
                    "counters", "log", "report")

    def __init__(self, service: ResearchService) -> None:
        self.service = service

    # ------------------------------------------------------------------ rendering

    def render(self, session_id: str | None, research_id: str | None, notice: str = "",
               clear_answer: bool = False) -> tuple:
        state: ResearchState | None = None
        if research_id:
            try:
                state = self.service.get(research_id)
            except UnknownResearchError:
                research_id = None
        running = state is not None and (self.service.is_running(state.research_id)
                                         or state.status is ResearchStatus.WORKING)
        waiting = state is not None and state.status is ResearchStatus.WAITING and not running
        kind = state.pending_question.kind if waiting and state.pending_question else None
        options = question_options(state) if waiting else []
        researches = self.service.list_for_session(session_id) if session_id else []
        values = {
            "current": research_id,
            "research_select": gr.Dropdown(choices=[(research_label(s), s.research_id) for s in researches],
                                           value=research_id),
            "status": status_html(state),
            "notice": notice,
            "chat": chat_messages(state),
            "question": gr.Markdown(value=question_markdown(state), visible=waiting),
            "options": gr.Radio(choices=options, value=None, visible=bool(options)),
            "answer_box": gr.Textbox(value="", interactive=waiting) if clear_answer else gr.Textbox(interactive=waiting),
            "answer_btn": gr.Button(interactive=waiting),
            "approve_btn": gr.Button(interactive=waiting and kind == "plan_approval", visible=kind == "plan_approval"),
            "assume_btn": gr.Button(interactive=waiting and kind not in (None, "plan_approval"),
                                    visible=kind not in (None, "plan_approval")),
            "cancel_btn": gr.Button(interactive=state is not None and not state.is_closed),
            "run_btn": gr.Button(interactive=not running),
            "plan": plan_markdown(state),
            "sources": sources_markdown(state),
            "counters": counters_markdown(state, self.service.limits),
            "log": log_markdown(state),
            "report": report_markdown(state),
        }
        return tuple(values[name] for name in self.OUTPUT_ORDER)

    async def _stream(self, session_id: str, research_id: str,
                      action: Callable[[], Awaitable[Any]]) -> AsyncIterator[tuple]:
        """Run a service call and refresh the page every second until it returns."""
        task = asyncio.create_task(action())
        yield self.render(session_id, research_id, clear_answer=True)
        while not task.done():
            await asyncio.wait({task}, timeout=POLL_SECONDS)
            if not task.done():
                yield self.render(session_id, research_id)
        notice = ""
        if (error := task.exception()) is not None:
            notice = next((msg for cls, msg in FRIENDLY_ERRORS.items() if isinstance(error, cls)),
                          f"שגיאה: {type(error).__name__}: {error}")
        yield self.render(session_id, research_id, notice=notice)

    # ------------------------------------------------------------------ handlers

    async def on_start(self, request: str, mock: bool, session_id: str | None, research_id: str | None):
        session_id = session_id or new_session_id()
        if not (request or "").strip():
            yield self.render(session_id, research_id, notice="כתבו שאלת מחקר.")
            return
        state = self.service.create(session_id, request, mock=bool(mock))
        async for update in self._stream(session_id, state.research_id,
                                         lambda: self.service.begin(state.research_id)):
            yield update

    async def _reply(self, session_id: str | None, research_id: str | None, action: str,
                     text: str = "", option: str | None = None):
        if not research_id:
            yield self.render(session_id, research_id, notice="אין מחקר פעיל.")
            return
        state = self.service.get(research_id)
        pending = state.pending_question
        if pending is None:
            yield self.render(session_id, research_id, notice="אין שאלה שממתינה לתשובה.")
            return
        answers = [option] if option else []
        if action == "answer" and not answers and not (text or "").strip():
            yield self.render(session_id, research_id, notice="כתבו תשובה או בחרו אפשרות.")
            return
        question_id = pending.question_id
        async for update in self._stream(
            session_id, research_id,
            lambda: self.service.answer(research_id, question_id, action=action, answers=answers,
                                        free_text=text or ""),
        ):
            yield update

    async def on_answer(self, session_id, research_id, text, option):
        async for update in self._reply(session_id, research_id, "answer", text, option):
            yield update

    async def on_approve(self, session_id, research_id, text):
        async for update in self._reply(session_id, research_id, "approve_plan", text):
            yield update

    async def on_assume(self, session_id, research_id, text):
        async for update in self._reply(session_id, research_id, "proceed_with_assumptions", text):
            yield update

    async def on_cancel(self, session_id, research_id):
        if research_id:
            await self.service.cancel(research_id)
        return self.render(session_id, research_id)

    def on_select(self, session_id, research_id):
        return self.render(session_id, research_id)

    def on_new(self, session_id):
        return self.render(session_id, None)


def build_ui(service: ResearchService) -> gr.Blocks:
    ui_handlers = ResearchUI(service)
    with gr.Blocks(title="Deep Research") as ui:
        session = gr.State()
        current = gr.State()
        gr.HTML(HEADER_HTML)

        with gr.Row():
            research_select = gr.Dropdown(label="מחקרים בשיחה זו · researches in this session", choices=[],
                                          scale=4, interactive=True)
            new_btn = gr.Button("מחקר חדש · New research", scale=1)

        with gr.Row(elem_classes="dr-query-row"):
            query = gr.Textbox(placeholder="כתבו שאלת מחקר...", show_label=False, container=False, autofocus=True,
                               elem_id="dr-query", scale=5, rtl=True)
            run_btn = gr.Button("Investigate", variant="primary", elem_id="dr-run", scale=1)
        mock_box = gr.Checkbox(label="חיפוש מדומה (mock) - תוצאות מסומנות, לבדיקות בלבד", value=service.mock)
        gr.HTML('<div class="dr-examples-label">Try one</div>')
        gr.Examples(examples=[[example] for example in EXAMPLES], inputs=query, elem_id="dr-examples")

        status = gr.HTML(status_html(None))
        notice = gr.Markdown(elem_id="dr-notice")

        with gr.Row():
            with gr.Column(scale=3):
                chat = gr.Chatbot(value=[], label="שיחה", rtl=True, height=420)
                question = gr.Markdown(elem_id="dr-question", visible=False, rtl=True)
                options = gr.Radio(label="בחירה", choices=[], visible=False, rtl=True)
                answer_box = gr.Textbox(label="תשובה חופשית · free answer", lines=2, rtl=True, interactive=False)
                with gr.Row():
                    answer_btn = gr.Button("שלח תשובה · Answer", variant="primary", interactive=False)
                    approve_btn = gr.Button("אשר תוכנית · Approve plan", interactive=False, visible=False)
                    assume_btn = gr.Button("המשך לפי הנחות · Proceed with assumptions", interactive=False,
                                           visible=False)
                    cancel_btn = gr.Button("בטל מחקר · Cancel", variant="stop", interactive=False)
            with gr.Column(scale=2):
                # Accordions, not Tabs: Gradio's tab overflow menu can loop forever (flicker, frozen page)
                # when the labels almost fit the column width.
                with gr.Accordion("תוכנית · Plan", open=True):
                    plan_md = gr.Markdown("_עדיין אין תוכנית._", elem_id="dr-plan", rtl=True)
                with gr.Accordion("ממצאים ומקורות · Sources", open=False):
                    sources_md = gr.Markdown("_עדיין אין ממצאים._", elem_id="dr-sources", rtl=True)
                with gr.Accordion("מונים · Counters", open=False):
                    counters_md = gr.Markdown(rtl=True)
                with gr.Accordion("יומן כלים · Tool log", open=False):
                    log_md = gr.Markdown()

        report = gr.Markdown(elem_id="dr-report", rtl=True)

        outputs = [current, research_select, status, notice, chat, question, options, answer_box, answer_btn,
                   approve_btn, assume_btn, cancel_btn, run_btn, plan_md, sources_md, counters_md, log_md, report]
        # No concurrency limit: two researches (two tabs) run side by side. Double runs of one research are
        # stopped by the service's per-research lock and by the duplicate-answer check.
        events = dict(outputs=outputs, concurrency_limit=None, trigger_mode="once")

        ui.load(new_session_id, outputs=session)
        run_btn.click(ui_handlers.on_start, inputs=[query, mock_box, session, current], **events)
        query.submit(ui_handlers.on_start, inputs=[query, mock_box, session, current], **events)
        answer_btn.click(ui_handlers.on_answer, inputs=[session, current, answer_box, options], **events)
        answer_box.submit(ui_handlers.on_answer, inputs=[session, current, answer_box, options], **events)
        approve_btn.click(ui_handlers.on_approve, inputs=[session, current, answer_box], **events)
        assume_btn.click(ui_handlers.on_assume, inputs=[session, current, answer_box], **events)
        cancel_btn.click(ui_handlers.on_cancel, inputs=[session, current], **events)
        research_select.input(ui_handlers.on_select, inputs=[session, research_select], **events)
        new_btn.click(ui_handlers.on_new, inputs=[session], **events)
    return ui


def main() -> None:
    service = ResearchService()
    build_ui(service).queue(default_concurrency_limit=None).launch(css=CSS, js=JS, theme=gr.themes.Base())


if __name__ == "__main__":
    main()
