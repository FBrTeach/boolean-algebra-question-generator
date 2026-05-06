"""Render KarnaughMapQuestion as ReportLab flowables."""
from __future__ import annotations

from reportlab.platypus import Paragraph, Spacer, Flowable
from reportlab.lib import colors
from reportlab.lib.units import cm

from expressions.formatter import to_symbol
from generators.karnaugh_maps import (
    KarnaughMapQuestion, _LAYOUT, _GRAY, minterm_to_cell
)
from .shared import STYLE_QUESTION, STYLE_BODY, STYLE_MARKS, GROUP_COLOURS, marks_str

CELL = 1.1 * cm      # cell size in points
LABEL_W = 0.9 * cm   # width of row/col label cells
LABEL_H = 0.5 * cm   # height of col-header row


class KMapDrawing(Flowable):
    """A custom flowable that draws a K-map grid using ReportLab canvas ops."""

    def __init__(
        self,
        n_vars: int,
        var_names: list[str],
        minterms: frozenset[int],
        groups: list[frozenset[int]] | None,   # None → question (no highlights)
    ):
        super().__init__()
        self.n_vars    = n_vars
        self.var_names = var_names
        self.minterms  = minterms
        self.groups    = groups
        n_rows, n_cols, _, _ = _LAYOUT[n_vars]
        self.n_rows = n_rows
        self.n_cols = n_cols
        self.width  = LABEL_W + n_cols * CELL + 0.3 * cm   # total drawable width
        self.height = LABEL_H + n_rows * CELL + 0.3 * cm   # total drawable height

    # ── ReportLab flowable interface ──────────────────────────────────────────

    def wrap(self, aW, aH):
        return self.width, self.height

    def draw(self):
        c = self.canv
        _, _, row_vars, col_vars = _LAYOUT[self.n_vars]
        n_rows, n_cols = self.n_rows, self.n_cols

        # Origin: bottom-left of cell grid (above LABEL_H header row, right of LABEL_W label col)
        ox = LABEL_W
        oy = 0.0    # cells grow upward in ReportLab canvas coordinates

        # ── group highlights (answer only) ────────────────────────────────────
        if self.groups:
            for idx, group in enumerate(self.groups):
                colour = GROUP_COLOURS[idx % len(GROUP_COLOURS)]
                self._draw_group(c, group, ox, oy, colour)

        # ── cell fill and values ──────────────────────────────────────────────
        for mt in range(1 << self.n_vars):
            row, col = minterm_to_cell(mt, self.n_vars)
            x = ox + col * CELL
            # ReportLab y: row 0 is top of grid → bottom of grid is row (n_rows-1)
            # We draw top row first; top of grid = oy + (n_rows-1)*CELL in canvas coords
            y = oy + (n_rows - 1 - row) * CELL
            val = 1 if mt in self.minterms else 0
            # Cell background
            c.setFillColor(colors.HexColor('#fff9e6') if val else colors.white)
            c.rect(x, y, CELL, CELL, stroke=0, fill=1)
            # Value text
            c.setFillColor(colors.black)
            c.setFont('Helvetica-Bold' if val else 'Helvetica', 11)
            c.drawCentredString(x + CELL / 2, y + CELL * 0.3, str(val))

        # ── grid lines ────────────────────────────────────────────────────────
        c.setStrokeColor(colors.grey)
        c.setLineWidth(0.5)
        for r in range(n_rows + 1):
            y = oy + r * CELL
            c.line(ox, y, ox + n_cols * CELL, y)
        for col in range(n_cols + 1):
            x = ox + col * CELL
            c.line(x, oy, x, oy + n_rows * CELL)

        # ── column headers ────────────────────────────────────────────────────
        # e.g. for 4-var: two rows of labels "CD" and "00 01 11 10"
        col_label = ''.join(col_vars)
        c.setFont('Helvetica-Bold', 9)
        c.setFillColor(colors.black)
        header_y = oy + n_rows * CELL + 0.05 * cm
        c.drawCentredString(ox + n_cols * CELL / 2, header_y + 0.1 * cm, col_label)
        n_col_bits = len(col_vars)
        gray_cols = _gray_seq(n_col_bits)
        for ci, gval in enumerate(gray_cols):
            label = format(gval, f'0{n_col_bits}b')
            c.setFont('Helvetica', 8)
            c.drawCentredString(ox + ci * CELL + CELL / 2, header_y - 0.1 * cm, label)

        # ── row headers ───────────────────────────────────────────────────────
        row_label = ''.join(row_vars)
        c.setFont('Helvetica-Bold', 9)
        n_row_bits = len(row_vars)
        gray_rows = _gray_seq(n_row_bits)
        # Label the row variable(s) rotated or to the left
        c.saveState()
        c.translate(LABEL_W * 0.25, oy + n_rows * CELL / 2)
        c.rotate(90)
        c.drawCentredString(0, 0, row_label)
        c.restoreState()
        for ri, gval in enumerate(gray_rows):
            label = format(gval, f'0{n_row_bits}b')
            c.setFont('Helvetica', 8)
            y = oy + (n_rows - 1 - ri) * CELL + CELL / 2 - 4
            c.drawRightString(ox - 3, y, label)

    def _draw_group(self, c, group, ox, oy, colour):
        """Draw a rounded rectangle highlight around a K-map group."""
        rows = []
        cols = []
        for mt in group:
            r, col = minterm_to_cell(mt, self.n_vars)
            rows.append(r)
            cols.append(col)

        min_r, max_r = min(rows), max(rows)
        min_c, max_c = min(cols), max(cols)

        # Handle wrap-around: if the group spans both column 0 and the last column,
        # it wraps — draw two rectangles instead of one.
        # For simplicity, draw a filled rounded rect over the cells.
        # Detect wrap in rows or cols
        r_wrap = (max_r - min_r + 1) < len(set(rows)) * (max_r - min_r + 1) // max(1, len(set(rows)))
        c_wrap = _is_wrapped(sorted(set(cols)), self.n_cols)
        r_wrap = _is_wrapped(sorted(set(rows)), self.n_rows)

        if not r_wrap and not c_wrap:
            self._rect_highlight(c, min_r, max_r, min_c, max_c, ox, oy, colour)
        elif c_wrap and not r_wrap:
            # Two rectangles: left side and right side
            inner_cols = sorted(c for c in set(cols) if c > 0 and c < self.n_cols - 1)
            left_cols  = [c for c in set(cols) if c >= self.n_cols // 2]
            right_cols = [c for c in set(cols) if c < self.n_cols // 2]
            if left_cols:
                self._rect_highlight(c, min_r, max_r, min(left_cols), max(left_cols), ox, oy, colour)
            if right_cols:
                self._rect_highlight(c, min_r, max_r, min(right_cols), max(right_cols), ox, oy, colour)
        elif r_wrap and not c_wrap:
            top_rows = [r for r in set(rows) if r >= self.n_rows // 2]
            bot_rows = [r for r in set(rows) if r < self.n_rows // 2]
            if top_rows:
                self._rect_highlight(c, min(top_rows), max(top_rows), min_c, max_c, ox, oy, colour)
            if bot_rows:
                self._rect_highlight(c, min(bot_rows), max(bot_rows), min_c, max_c, ox, oy, colour)
        else:
            # Both wrap — draw all four corners
            for mt in group:
                r, col = minterm_to_cell(mt, self.n_vars)
                self._rect_highlight(c, r, r, col, col, ox, oy, colour)

    def _rect_highlight(self, c, min_r, max_r, min_c, max_c, ox, oy, colour):
        pad = 3
        x = ox + min_c * CELL + pad
        y = oy + (self.n_rows - 1 - max_r) * CELL + pad
        w = (max_c - min_c + 1) * CELL - 2 * pad
        h = (max_r - min_r + 1) * CELL - 2 * pad
        c.setFillColor(colour)
        c.setStrokeColor(colours_darker(colour))
        c.setLineWidth(1.5)
        c.roundRect(x, y, w, h, radius=5, stroke=1, fill=1)


def _gray_seq(n_bits: int) -> list[int]:
    if n_bits == 1:
        return [0, 1]
    return [0, 1, 3, 2]


def _is_wrapped(sorted_vals: list[int], total: int) -> bool:
    """True if the sorted values wrap around (e.g. [0, 3] in a 4-wide grid)."""
    if len(sorted_vals) < 2:
        return False
    # Wrapping means there's a gap larger than 1 in the sequence
    for i in range(len(sorted_vals) - 1):
        if sorted_vals[i + 1] - sorted_vals[i] > 1:
            return True
    return False


def colours_darker(colour):
    """Return a slightly darker, more opaque version of a colour for borders."""
    r, g, b, _ = colour.red, colour.green, colour.blue, colour.alpha
    return colors.Color(r * 0.7, g * 0.7, b * 0.7, alpha=0.8)


# ── public render function ────────────────────────────────────────────────────

def render_kmap(q: KarnaughMapQuestion, is_answer: bool) -> list:
    flowables = []

    if not is_answer:
        flowables.append(Paragraph(
            "Use this Karnaugh map to find the simplified expression for this circuit.",
            STYLE_QUESTION,
        ))
        flowables.append(Paragraph(marks_str(q.marks), STYLE_MARKS))
        flowables.append(Spacer(1, 0.3 * cm))
        flowables.append(KMapDrawing(q.n_vars, q.var_names, q.minterms, None))
        flowables.append(Spacer(1, 0.2 * cm))
        flowables.append(Paragraph(
            "Simplified expression: ___________________________________",
            STYLE_BODY,
        ))
    else:
        flowables.append(Paragraph("Karnaugh Map — Answer", STYLE_QUESTION))
        flowables.append(Spacer(1, 0.15 * cm))
        flowables.append(KMapDrawing(q.n_vars, q.var_names, q.minterms, q.groups))
        flowables.append(Spacer(1, 0.2 * cm))
        groups_desc = _groups_text(q)
        if groups_desc:
            flowables.append(Paragraph(groups_desc, STYLE_BODY))
        answer_sym = to_symbol(q.answer_expr)
        flowables.append(Paragraph(f"Simplified expression: <b>{answer_sym}</b>", STYLE_BODY))

    flowables.append(Spacer(1, 0.5 * cm))
    return flowables


def _groups_text(q: KarnaughMapQuestion) -> str:
    parts = []
    for i, g in enumerate(q.groups):
        mts = sorted(g)
        parts.append(f"Group {i+1}: minterms {{{', '.join(str(m) for m in mts)}}}")
    return " | ".join(parts)
