"""Render TruthTableQuestion as ReportLab flowables."""
from __future__ import annotations

from reportlab.platypus import Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.units import cm

from expressions.evaluator import evaluate
from expressions.formatter import to_symbol
from generators.truth_tables import TruthTableQuestion
from .shared import (
    STYLE_QUESTION, STYLE_SMALL, STYLE_MARKS, TABLE_STYLE_BASE,
    _FB, marks_str,
)

# Output column is labelled 'Z' to keep the header narrow.
# The full expression is shown in the question/answer text as Z ≡ <expr>.
_OUTPUT_COL_LABEL = 'Z'


def render_truth_table(
    q: TruthTableQuestion,
    is_answer: bool,
) -> list:
    """Return a list of ReportLab flowables for one truth table question."""
    flowables = []

    expr_text = to_symbol(q.expr)
    if not is_answer:
        flowables.append(Paragraph(
            f"Complete the truth table for <b>Z</b>, "
            f"where <b>Z ≡ {expr_text}</b>",
            STYLE_QUESTION,
        ))
        flowables.append(Paragraph(marks_str(q.marks), STYLE_MARKS))
    else:
        flowables.append(Paragraph(
            f"Truth Table — <b>Z ≡ {expr_text}</b>",
            STYLE_QUESTION,
        ))

    flowables.append(Spacer(1, 0.2 * cm))
    flowables.append(_build_table(q, is_answer))
    flowables.append(Spacer(1, 0.4 * cm))
    return flowables


def _build_table(q: TruthTableQuestion, is_answer: bool) -> Table:
    inter_syms = [to_symbol(e) for e in q.intermediate_exprs]

    # ── header ────────────────────────────────────────────────────────────────
    header = q.variables + inter_syms + [_OUTPUT_COL_LABEL]

    # ── data rows ─────────────────────────────────────────────────────────────
    rows = [header]
    for i, row_vals in enumerate(q.rows):
        cells = [_fmt(row_vals[v]) for v in q.variables]
        if is_answer:
            for e in q.intermediate_exprs:
                cells.append(_fmt(evaluate(e, row_vals)))
            cells.append(_fmt(q.outputs[i]))
        else:
            cells += [''] * len(inter_syms)
            cells.append('')
        rows.append(cells)

    # ── column widths ─────────────────────────────────────────────────────────
    n_vars  = len(q.variables)
    n_inter = len(inter_syms)
    var_w   = 1.1 * cm
    inter_w = max(2.2 * cm, min(3.5 * cm, 14 * cm / max(1, n_inter + 1)))
    out_w   = 1.2 * cm    # 'Z' is always one character — keep it narrow
    col_widths = [var_w] * n_vars + [inter_w] * n_inter + [out_w]

    style_cmds = list(TABLE_STYLE_BASE)
    if n_vars > 0:
        style_cmds.append(('BACKGROUND', (0, 0), (n_vars - 1, 0), colors.HexColor('#b0bcd8')))
    style_cmds.append(('BACKGROUND', (-1, 0), (-1, 0), colors.HexColor('#c8d8b0')))
    if is_answer:
        style_cmds.append(('TEXTCOLOR', (n_vars, 1), (-1, -1), colors.HexColor('#1a3a6e')))
        style_cmds.append(('FONTNAME',  (n_vars, 1), (-1, -1), _FB))
    else:
        style_cmds.append(('BACKGROUND', (n_vars, 1), (-1, -1), colors.HexColor('#fffde7')))

    return Table(rows, colWidths=col_widths, style=TableStyle(style_cmds))


def _fmt(v: bool) -> str:
    return '1' if v else '0'
