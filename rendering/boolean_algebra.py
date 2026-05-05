"""Render BooleanAlgebraQuestion as ReportLab flowables."""
from __future__ import annotations

from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.units import cm

from expressions.formatter import to_symbol
from generators.boolean_algebra import BooleanAlgebraQuestion
from .shared import (
    STYLE_QUESTION, STYLE_BODY, STYLE_RULE, STYLE_MARKS, STYLE_BOLD,
    STYLE_SMALL, marks_str, _F, _FB, _FI,
)

_STEP_LINE_H = 0.7 * cm   # blank line height per step in question sheet


def render_boolean_algebra(
    q: BooleanAlgebraQuestion,
    is_answer: bool,
) -> list:
    """Return a list of ReportLab flowables for one Boolean algebra question."""
    flowables = []

    expr_text = to_symbol(q.expression)

    if not is_answer:
        flowables.append(Paragraph(
            f"Simplify the following Boolean expression, "
            f"stating the law used at each step:",
            STYLE_QUESTION,
        ))
        flowables.append(Paragraph(f"<b>{expr_text}</b>", STYLE_BOLD))
        flowables.append(Paragraph(marks_str(q.marks), STYLE_MARKS))
        flowables.append(Spacer(1, 0.3 * cm))
        flowables += _blank_step_lines(len(q.steps))
    else:
        flowables.append(Paragraph(
            f"Simplify <b>{expr_text}</b>",
            STYLE_QUESTION,
        ))
        flowables.append(Spacer(1, 0.15 * cm))
        flowables += _answer_steps(q)

    flowables.append(Spacer(1, 0.5 * cm))
    return flowables


def _blank_step_lines(n_steps: int) -> list:
    """Ruled blank lines for students to fill in steps."""
    rows = []
    for _ in range(max(n_steps, 2)):
        rows.append([' ', ' '])   # expression col, law col

    style = TableStyle([
        ('FONTNAME',   (0, 0), (-1, -1), _F),
        ('FONTSIZE',   (0, 0), (-1, -1), 11),
        ('LINEBELOW',  (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWHEIGHT',  (0, 0), (-1, -1), _STEP_LINE_H),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ])
    header_row = [
        Paragraph('<i>Expression</i>', _small_italic()),
        Paragraph('<i>Law applied</i>', _small_italic()),
    ]
    return [
        Table([header_row] + rows, colWidths=[9 * cm, 5 * cm], style=style)
    ]


def _answer_steps(q: BooleanAlgebraQuestion) -> list:
    """Table of (expression, law) rows."""
    rows = [[
        Paragraph('<b>Expression</b>', STYLE_BODY),
        Paragraph('<b>Law applied</b>', STYLE_BODY),
    ]]
    for rule_name, result_expr in q.steps:
        result_sym = to_symbol(result_expr)
        rows.append([
            Paragraph(f"= {result_sym}", STYLE_BODY),
            Paragraph(rule_name, STYLE_RULE),
        ])

    style = TableStyle([
        ('FONTNAME',      (0, 0), (-1, -1), _F),
        ('FONTSIZE',      (0, 0), (-1, -1), 11),
        ('LINEBELOW',     (0, 0), (-1, -1), 0.3, colors.HexColor('#cccccc')),
        ('BACKGROUND',    (0, 0), (-1, 0),  colors.HexColor('#dde3f0')),
        ('FONTNAME',      (0, 0), (-1, 0),  _FB),
        ('TOPPADDING',    (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ])
    return [Table(rows, colWidths=[9 * cm, 5 * cm], style=style)]


def _small_italic():
    from reportlab.lib.styles import ParagraphStyle
    return ParagraphStyle(
        '_si', parent=STYLE_SMALL,
        fontName=_FI, textColor=colors.grey,
    )
