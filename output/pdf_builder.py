"""Assemble question and answer PDFs from a list of Question objects."""
from __future__ import annotations

import random
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
    KeepTogether, HRFlowable, PageBreak,
)
from reportlab.platypus.tableofcontents import TableOfContents

from generators.base import Difficulty, Question
from generators.truth_tables import TruthTableQuestion
from generators.boolean_algebra import BooleanAlgebraQuestion
from generators.karnaugh_maps import KarnaughMapQuestion
from generators.logic_gates import LogicGateQuestion
from generators.flip_flop import FlipFlopQuestion
from generators import (
    TruthTableGenerator, BooleanAlgebraGenerator,
    KarnaughMapGenerator, LogicGateGenerator, FlipFlopGenerator,
)
from rendering import (
    render_truth_table, render_boolean_algebra,
    render_kmap, render_circuit, render_flip_flop,
)
from rendering.shared import (
    STYLE_HEADING, STYLE_QNUM, STYLE_BODY, STYLE_MARKS,
    HEADING_BG, HEADING_FG, marks_str,
)


# ── page layout ───────────────────────────────────────────────────────────────

_LEFT   = 2.0 * cm
_RIGHT  = 2.0 * cm
_TOP    = 2.5 * cm
_BOTTOM = 2.0 * cm
_W, _H  = A4


def _make_doc(path: str, title: str) -> BaseDocTemplate:
    doc = BaseDocTemplate(
        path,
        pagesize=A4,
        leftMargin=_LEFT,
        rightMargin=_RIGHT,
        topMargin=_TOP,
        bottomMargin=_BOTTOM,
        title=title,
        author='Boolean Algebra Question Generator',
    )
    frame = Frame(_LEFT, _BOTTOM, _W - _LEFT - _RIGHT, _H - _TOP - _BOTTOM,
                  id='main')
    doc.addPageTemplates([
        PageTemplate(id='main', frames=[frame],
                     onPage=_draw_page_header)
    ])
    return doc


def _draw_page_header(canvas, doc):
    canvas.saveState()
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(colors.grey)
    # Footer: page number
    canvas.drawCentredString(_W / 2, _BOTTOM * 0.5,
                              f"Page {doc.page}")
    canvas.restoreState()


# ── question-to-flowable dispatch ─────────────────────────────────────────────

def _render(q: Question, is_answer: bool) -> list:
    if isinstance(q, TruthTableQuestion):
        return render_truth_table(q, is_answer)
    if isinstance(q, BooleanAlgebraQuestion):
        return render_boolean_algebra(q, is_answer)
    if isinstance(q, KarnaughMapQuestion):
        return render_kmap(q, is_answer)
    if isinstance(q, LogicGateQuestion):
        return render_circuit(q, is_answer)
    if isinstance(q, FlipFlopQuestion):
        return render_flip_flop(q, is_answer)
    return [Paragraph(f"[Unknown question type: {type(q).__name__}]", STYLE_BODY)]


# ── topic-section header ──────────────────────────────────────────────────────

def _topic_header(topic_name: str, is_answer: bool) -> list:
    suffix = " — Answers" if is_answer else ""
    return [
        Spacer(1, 0.3 * cm),
        Paragraph(f"{topic_name}{suffix}", STYLE_HEADING),
        Spacer(1, 0.2 * cm),
    ]


def _question_header(q_num: int, marks: int) -> list:
    return [
        Paragraph(f"Question {q_num}", STYLE_QNUM),
    ]


# ── paper-level builder ───────────────────────────────────────────────────────

def _build_story(
    questions_by_topic: list[tuple[str, list[Question]]],
    is_answer: bool,
    paper_title: str,
) -> list:
    story: list = []

    # ── title page block ──────────────────────────────────────────────────────
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph(paper_title, STYLE_HEADING))
    story.append(HRFlowable(width='100%', thickness=2, color=HEADING_BG))
    story.append(Spacer(1, 0.4 * cm))

    total_marks = sum(
        sum(q.marks for q in qs) for _, qs in questions_by_topic
    )
    story.append(Paragraph(f"Total marks: <b>{total_marks}</b>", STYLE_BODY))
    story.append(Spacer(1, 0.6 * cm))

    q_num = 1
    for topic_name, questions in questions_by_topic:
        if not questions:
            continue
        story += _topic_header(topic_name, is_answer)

        for q in questions:
            flowables = _question_header(q_num, q.marks) + _render(q, is_answer)
            story.append(KeepTogether(flowables))
            story.append(HRFlowable(width='100%', thickness=0.3,
                                    color=colors.HexColor('#dddddd')))
            story.append(Spacer(1, 0.2 * cm))
            q_num += 1

        story.append(PageBreak())

    return story


# ── public entry point ────────────────────────────────────────────────────────

_GENERATORS = {
    'truth_tables':    TruthTableGenerator(),
    'boolean_algebra': BooleanAlgebraGenerator(),
    'karnaugh_maps':   KarnaughMapGenerator(),
    'logic_gates':     LogicGateGenerator(),
    'flip_flops':      FlipFlopGenerator(),
}


def build_paper(
    config: dict,
    questions_path: str,
    answers_path: str,
    seed: int = 42,
) -> None:
    """Generate questions.pdf and answers.pdf.

    config format::

        {
            'truth_tables':    {'easy': 2, 'medium': 1, 'hard': 0},
            'boolean_algebra': {'easy': 1, 'medium': 2, 'hard': 1},
            'karnaugh_maps':   {'easy': 1, 'medium': 1, 'hard': 0},
            'logic_gates':     {'easy': 1, 'medium': 1, 'hard': 1},
        }
    """
    rng = random.Random(seed)

    diff_map = {
        'easy':   Difficulty.EASY,
        'medium': Difficulty.MEDIUM,
        'hard':   Difficulty.HARD,
    }

    questions_by_topic: list[tuple[str, list[Question]]] = []
    for topic_key, gen in _GENERATORS.items():
        topic_config = config.get(topic_key, {})
        questions: list[Question] = []
        for diff_name, n in topic_config.items():
            if n <= 0:
                continue
            diff = diff_map[diff_name]
            questions += gen.generate(n, diff, rng)
        questions_by_topic.append((gen.topic_name, questions))

    title = f"Boolean Algebra Practice Paper  (Seed: {seed})"

    # ── questions PDF ─────────────────────────────────────────────────────────
    q_doc  = _make_doc(questions_path, title)
    q_story = _build_story(questions_by_topic, is_answer=False, paper_title=title)
    q_doc.build(q_story)

    # ── answers PDF ───────────────────────────────────────────────────────────
    a_doc   = _make_doc(answers_path, title + " — Answers")
    a_story = _build_story(questions_by_topic, is_answer=True,
                           paper_title=title + " — Answers")
    a_doc.build(a_story)
