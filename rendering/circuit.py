"""Render LogicGateQuestion as ReportLab flowables using schemdraw."""
from __future__ import annotations

import os
import tempfile

# Must be set before any schemdraw/matplotlib import to suppress GUI windows.
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import warnings
warnings.filterwarnings('ignore', message='FigureCanvasAgg is non-interactive')

from reportlab.platypus import Paragraph, Spacer, Image
from reportlab.lib.units import cm

import schemdraw
import schemdraw.elements as elm
import schemdraw.logic as lg

from expressions.ast import Expr, Var, Const, Not, And, Or, Xor
from expressions.formatter import to_symbol
from generators.logic_gates import LogicGateQuestion
from .shared import STYLE_QUESTION, STYLE_BODY, STYLE_MARKS, marks_str


# ── geometry constants ────────────────────────────────────────────────────────
# Derived empirically from schemdraw 0.22 anchor data.
# AND at (3,2): out=(4.85,2)  → out_x offset = 1.85
# OR  at (0,0): out=(1.90,0)  → out_x offset = 1.90
# NOT at (1,2): start=(1,2), out=(2.945,2) → out_x offset from start = 1.945
# AND/OR in1 = (at_x, at_y+0.25), in2 = (at_x, at_y-0.25)
# NOT: .at() sets 'start'; gate draws own stub from start to its visual input.

GATE_OUT_X: dict[str, float] = {'and': 1.85, 'or': 1.90, 'xor': 1.90, 'not': 1.945}
Y_GAP     = 1.4    # vertical gap between leaf inputs
LEVEL_W   = 3.5    # horizontal distance per column
LABEL_STUB = 0.8   # wire stub to the left of the leftmost column for input labels


# ── position computation ──────────────────────────────────────────────────────

def _depth(expr: Expr) -> int:
    """Column from the inputs side (0 = inputs/leaves, max = root output)."""
    match expr:
        case Var() | Const():       return 0
        case Not(operand=op):       return _depth(op) + 1
        case And(left=l, right=r) | Or(left=l, right=r) | Xor(left=l, right=r):
            return max(_depth(l), _depth(r)) + 1
        case _:                     return 0


def _compute_positions(expr: Expr) -> dict[int, tuple[float, float]]:
    """Map id(node) → (x, y) in schemdraw units.

    x = depth * LEVEL_W  (leftmost = 0, root = rightmost)
    y = assigned top-to-bottom via leaf enumeration, then midpoints for gates.
    """
    leaf_ctr: list[int] = [0]
    positions: dict[int, tuple[float, float]] = {}

    def _place(e: Expr) -> float:
        eid = id(e)
        x = _depth(e) * LEVEL_W
        match e:
            case Var() | Const():
                y = leaf_ctr[0] * Y_GAP
                leaf_ctr[0] += 1
            case Not(operand=op):
                y = _place(op)
            case And(left=l, right=r) | Or(left=l, right=r) | Xor(left=l, right=r):
                y_l = _place(l)
                y_r = _place(r)
                y = (y_l + y_r) / 2.0
            case _:
                y = 0.0
        positions[eid] = (x, y)
        return y

    _place(expr)
    return positions


def _gate_out(
    e: Expr,
    positions: dict[int, tuple[float, float]],
    gate_objs: dict[int, object] | None = None,
) -> tuple[float, float]:
    """Return the (x, y) of the output pin for expression node e.

    Uses the real schemdraw .out anchor when gate_objs is available (preferred),
    falls back to the empirical offsets otherwise.
    """
    x, y = positions[id(e)]
    match e:
        case Var() | Const():
            return (x, y)
        case _:
            if gate_objs is not None:
                obj = gate_objs.get(id(e))
                if obj is not None:
                    anch = obj.out
                    return (float(anch.x), float(anch.y))
            match e:
                case Not():  return (x + GATE_OUT_X['not'], y)
                case And():  return (x + GATE_OUT_X['and'], y)
                case Or():   return (x + GATE_OUT_X['or'],  y)
                case Xor():  return (x + GATE_OUT_X['xor'], y)
                case _:      return (x + 2.0, y)


# ── wire drawing ──────────────────────────────────────────────────────────────

def _wire(d, sx: float, sy: float, dx: float, dy: float) -> None:
    """Draw an L-shaped (or straight) wire from (sx,sy) to (dx,dy)."""
    EPS = 1e-4
    horiz = abs(dy - sy) < EPS
    if horiz:
        length = dx - sx
        if length > EPS:
            d.add(elm.Line().at((sx, sy)).right(length))
        return
    # L-shaped: go ~75 % of the way horizontally, then vertical, then short stub.
    # Keeping the vertical close to the destination looks like standard circuit style.
    mid_x = sx + 0.75 * (dx - sx)
    if mid_x - sx > EPS:
        d.add(elm.Line().at((sx, sy)).right(mid_x - sx))
    if dy > sy:
        d.add(elm.Line().at((mid_x, sy)).up(dy - sy))
    else:
        d.add(elm.Line().at((mid_x, sy)).down(sy - dy))
    if dx - mid_x > EPS:
        d.add(elm.Line().at((mid_x, dy)).right(dx - mid_x))


# ── full circuit draw ─────────────────────────────────────────────────────────

def _draw_full_circuit(d, expr: Expr, positions: dict[int, tuple[float, float]]) -> None:
    """Draw all gates, wires, input labels, and output label onto drawing d."""
    gate_objs: dict[int, object] = {}

    # --- pass 1: place gate elements -----------------------------------------
    def _add_gates(e: Expr) -> None:
        eid = id(e)
        x, y = positions[eid]
        match e:
            case Var() | Const():
                pass
            case Not(operand=op):
                _add_gates(op)
                gate_objs[eid] = d.add(lg.Not().at((x, y)))
            case And(left=l, right=r):
                _add_gates(l)
                _add_gates(r)
                gate_objs[eid] = d.add(lg.And(inputs=2).at((x, y)))
            case Or(left=l, right=r):
                _add_gates(l)
                _add_gates(r)
                gate_objs[eid] = d.add(lg.Or(inputs=2).at((x, y)))
            case Xor(left=l, right=r):
                _add_gates(l)
                _add_gates(r)
                gate_objs[eid] = d.add(lg.Xor(inputs=2).at((x, y)))

    _add_gates(expr)

    # --- pass 2: draw wires ---------------------------------------------------
    def _draw_wires(e: Expr) -> None:
        eid = id(e)
        match e:
            case Var() | Const():
                pass
            case Not(operand=op):
                _draw_wires(op)
                sx, sy = _gate_out(op, positions, gate_objs)
                dx, dy = positions[eid]     # NOT .at() = 'start'; gate draws own stub
                _wire(d, sx, sy, dx, dy)
            case And(left=l, right=r) | Or(left=l, right=r) | Xor(left=l, right=r):
                _draw_wires(l)
                _draw_wires(r)
                gate = gate_objs[eid]
                in1 = gate.in1
                in2 = gate.in2
                # Assign children to top (in1) vs bottom (in2) by y
                ly, ry = positions[id(l)][1], positions[id(r)][1]
                if ly >= ry:
                    top_child, bot_child = l, r
                else:
                    top_child, bot_child = r, l
                sx_t, sy_t = _gate_out(top_child, positions, gate_objs)
                sx_b, sy_b = _gate_out(bot_child, positions, gate_objs)
                _wire(d, sx_t, sy_t, float(in1.x), float(in1.y))
                _wire(d, sx_b, sy_b, float(in2.x), float(in2.y))

    _draw_wires(expr)

    # --- pass 3: input labels + stubs ----------------------------------------
    def _add_labels(e: Expr) -> None:
        match e:
            case Var(name=n):
                x, y = positions[id(e)]
                stub_start = x - LABEL_STUB
                d.add(
                    elm.Line().at((stub_start, y)).right(LABEL_STUB)
                    .label(n, loc='start')
                )
            case Const(value=v):
                x, y = positions[id(e)]
                stub_start = x - LABEL_STUB
                d.add(
                    elm.Line().at((stub_start, y)).right(LABEL_STUB)
                    .label('1' if v else '0', loc='start')
                )
            case Not(operand=op):
                _add_labels(op)
            case And(left=l, right=r) | Or(left=l, right=r) | Xor(left=l, right=r):
                _add_labels(l)
                _add_labels(r)

    _add_labels(expr)

    # --- pass 4: output stub + label -----------------------------------------
    ox, oy = _gate_out(expr, positions, gate_objs)
    d.add(elm.Line().at((ox, oy)).right(0.8).label('Output', loc='end'))


# ── image generation ──────────────────────────────────────────────────────────

def _circuit_to_png(expr: Expr, img_path: str, dpi: int = 150) -> None:
    """Render the circuit for expr to a PNG file."""
    positions = _compute_positions(expr)
    with schemdraw.Drawing() as d:
        _draw_full_circuit(d, expr, positions)
        d.save(img_path, dpi=dpi)
    plt.close('all')  # prevent figure accumulation across many circuits


def _circuit_image_flowables(expr: Expr, max_width_cm: float = 14.0) -> list:
    """Return [Image flowable] for the circuit, or [Paragraph(error)] on failure."""
    tmp_fd, img_path = tempfile.mkstemp(suffix='.png')
    os.close(tmp_fd)
    try:
        _circuit_to_png(expr, img_path)
        return [Image(img_path, width=max_width_cm * cm, height=6 * cm, kind='proportional')]
    except Exception as exc:
        try:
            os.unlink(img_path)
        except OSError:
            pass
        return [Paragraph(f"[Circuit diagram unavailable: {exc}]", STYLE_BODY)]


# ── public render function ────────────────────────────────────────────────────

def render_circuit(q: LogicGateQuestion, is_answer: bool) -> list:
    """Return a list of ReportLab flowables for one logic gate question."""
    flowables: list = []
    expr_sym = to_symbol(q.expr)

    if q.direction == 'expr_to_circuit':
        if not is_answer:
            flowables.append(Paragraph(
                f"Draw the logic gate circuit for the following Boolean expression:",
                STYLE_QUESTION,
            ))
            flowables.append(Paragraph(f"<b>{expr_sym}</b>", STYLE_QUESTION))
            flowables.append(Paragraph(marks_str(q.marks), STYLE_MARKS))
            flowables.append(Spacer(1, 3.5 * cm))   # blank space for student to draw
        else:
            flowables.append(Paragraph(
                f"Circuit for: <b>{expr_sym}</b>",
                STYLE_QUESTION,
            ))
            flowables += _circuit_image_flowables(q.expr)

    else:  # circuit_to_expr
        if not is_answer:
            flowables.append(Paragraph(
                "Write the Boolean expression for the logic gate circuit shown below:",
                STYLE_QUESTION,
            ))
            flowables.append(Paragraph(marks_str(q.marks), STYLE_MARKS))
            flowables += _circuit_image_flowables(q.expr)
            flowables.append(Spacer(1, 0.4 * cm))
            flowables.append(Paragraph(
                "Expression: ___________________________________",
                STYLE_BODY,
            ))
        else:
            flowables.append(Paragraph(
                "Logic Gate Circuit — Answer",
                STYLE_QUESTION,
            ))
            flowables += _circuit_image_flowables(q.expr)
            flowables.append(Paragraph(
                f"Expression: <b>{expr_sym}</b>",
                STYLE_BODY,
            ))

    flowables.append(Spacer(1, 0.5 * cm))
    return flowables
