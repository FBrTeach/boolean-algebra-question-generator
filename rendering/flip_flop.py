"""Render FlipFlopQuestion as ReportLab flowables."""
from __future__ import annotations

from reportlab.platypus import Flowable, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.units import cm

from generators.flip_flop import FlipFlopQuestion
from .shared import STYLE_QUESTION, STYLE_MARKS, _FB, marks_str


_LABEL_W   = 1.2 * cm   # width of the signal-name column
_SIGNAL_W  = 14.0 * cm  # fixed signal area — clock pulse width scales with n_cycles
_SIG_H     = 0.45 * cm  # signal amplitude (LOW level → HIGH level)
_ROW_H   = 0.85 * cm   # height band allocated per signal row
_ROW_GAP = 0.30 * cm   # vertical gap between adjacent rows
_PAD_V   = 0.20 * cm   # top/bottom padding
_SIG_LOW = 0.15 * cm   # offset from row bottom to the LOW signal level

_COL_ANSWER      = colors.HexColor('#0055cc')
_COL_BLANK_FILL  = colors.HexColor('#f0f4ff')
_COL_BLANK_EDGE  = colors.HexColor('#bbbbbb')
_COL_GRID_CYCLE  = colors.HexColor('#cccccc')   # at full-cycle boundaries
_COL_GRID_HALF   = colors.HexColor('#e8e8e8')   # at half-cycle boundaries


class _TimingDiagram(Flowable):

    def __init__(
        self,
        n_cycles: int,
        d_values: list[bool],
        q_values: list[bool] | None,  # None → blank answer row (question mode)
    ):
        super().__init__()
        self.n_cycles = n_cycles
        self.d_values = d_values
        self.q_values = q_values
        self._n_ticks = 4 * n_cycles
        # Quarter-cycle width shrinks as n_cycles grows → same space, faster clock
        self._qc_w = _SIGNAL_W / self._n_ticks

    # ── Flowable sizing ───────────────────────────────────────────────────────

    def _total_w(self) -> float:
        return _LABEL_W + _SIGNAL_W

    def _total_h(self) -> float:
        return _PAD_V * 2 + 3 * _ROW_H + 2 * _ROW_GAP

    def wrap(self, aW, aH):
        return (self._total_w(), self._total_h())

    def _row_bottoms(self) -> tuple[float, float, float]:
        """Bottom y-coordinate of each signal row (measured from flowable bottom)."""
        th = self._total_h()
        clk = th - _PAD_V - _ROW_H
        d   = clk - _ROW_GAP - _ROW_H
        q   = d   - _ROW_GAP - _ROW_H
        return clk, d, q

    # ── drawing ───────────────────────────────────────────────────────────────

    def draw(self):
        c = self.canv
        clk_bot, d_bot, q_bot = self._row_bottoms()

        # CLK: LOW for quarter-cycles 0,1 of each cycle; HIGH for 2,3
        clk_vals = [(i % 4) >= 2 for i in range(self._n_ticks)]

        self._draw_label(c, 'CLK', clk_bot)
        self._draw_signal(c, clk_vals, clk_bot, colors.black)

        self._draw_label(c, 'D', d_bot)
        self._draw_signal(c, self.d_values, d_bot, colors.black)

        self._draw_label(c, 'Q', q_bot)
        if self.q_values is not None:
            self._draw_signal(c, self.q_values, q_bot, _COL_ANSWER)
        else:
            self._draw_blank(c, q_bot)

        # Vertical grid lines: heavier at full-cycle boundaries, lighter at half
        top_y = clk_bot + _SIG_LOW + _SIG_H + 0.06 * cm
        bot_y = q_bot   + _SIG_LOW          - 0.06 * cm
        for i in range(1, self._n_ticks):
            x = _LABEL_W + i * self._qc_w
            if i % 4 == 0:
                c.setStrokeColor(_COL_GRID_CYCLE)
                c.setLineWidth(0.6)
            elif i % 2 == 0:
                c.setStrokeColor(_COL_GRID_HALF)
                c.setLineWidth(0.4)
            else:
                continue   # skip quarter-cycle-only boundaries (too busy)
            c.line(x, bot_y, x, top_y)

    def _draw_label(self, c, text: str, row_bot: float) -> None:
        c.setFont(_FB, 9)
        c.setFillColor(colors.black)
        c.drawRightString(
            _LABEL_W - 0.1 * cm,
            row_bot + _SIG_LOW + _SIG_H * 0.28,
            text,
        )

    def _draw_signal(self, c, values: list[bool], row_bot: float, colour) -> None:
        y_low  = row_bot + _SIG_LOW
        y_high = y_low + _SIG_H

        def _y(v: bool) -> float:
            return y_high if v else y_low

        c.setStrokeColor(colour)
        c.setLineWidth(1.2)
        p = c.beginPath()
        p.moveTo(_LABEL_W, _y(values[0]))
        for i, val in enumerate(values):
            x1 = _LABEL_W + (i + 1) * self._qc_w
            p.lineTo(x1, _y(val))
            if i + 1 < len(values) and values[i + 1] != val:
                p.lineTo(x1, _y(values[i + 1]))
        c.drawPath(p)

    def _draw_blank(self, c, row_bot: float) -> None:
        y_low  = row_bot + _SIG_LOW
        y_high = y_low + _SIG_H
        x0 = _LABEL_W
        x1 = _LABEL_W + self._n_ticks * self._qc_w

        c.setFillColor(_COL_BLANK_FILL)
        c.setStrokeColor(_COL_BLANK_EDGE)
        c.setLineWidth(0.5)
        c.rect(x0, y_low, x1 - x0, _SIG_H, stroke=1, fill=1)

        # Dashed guide at HIGH level so students know where to draw
        c.setStrokeColor(_COL_BLANK_EDGE)
        c.setLineWidth(0.3)
        c.setDash(3, 3)
        c.line(x0, y_high, x1, y_high)
        c.setDash()


# ── public render function ─────────────────────────────────────────────────────

def render_flip_flop(q: FlipFlopQuestion, is_answer: bool) -> list:
    """Return a list of ReportLab flowables for one D-type flip-flop question."""
    flowables = []

    if not is_answer:
        flowables.append(Paragraph(
            "The timing diagram below shows the Clock (CLK) and D input signals "
            "for a D-type flip-flop. Complete the diagram by drawing the Q output signal.",
            STYLE_QUESTION,
        ))
        flowables.append(Paragraph(marks_str(q.marks), STYLE_MARKS))
        flowables.append(Spacer(1, 0.25 * cm))
        flowables.append(_TimingDiagram(q.n_cycles, q.d_values, None))
    else:
        flowables.append(Paragraph(
            "D-type flip-flop — Q output (shown in blue):",
            STYLE_QUESTION,
        ))
        flowables.append(Spacer(1, 0.15 * cm))
        flowables.append(_TimingDiagram(q.n_cycles, q.d_values, q.q_values))

    flowables.append(Spacer(1, 0.5 * cm))
    return flowables
