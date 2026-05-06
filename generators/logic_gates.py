from __future__ import annotations
import random
from typing import Literal

from expressions.ast import Expr, Var, Const, Not, And, Or, Xor
from .base import Difficulty, Question, QuestionGenerator


Direction = Literal['expr_to_circuit', 'circuit_to_expr']


# ── helpers ───────────────────────────────────────────────────────────────────

def count_gates(expr: Expr) -> int:
    """Count operator nodes — each one becomes a gate in the circuit diagram."""
    match expr:
        case Var() | Const():
            return 0
        case Not(operand=op):
            return 1 + count_gates(op)
        case And(left=l, right=r) | Or(left=l, right=r) | Xor(left=l, right=r):
            return 1 + count_gates(l) + count_gates(r)
        case _:
            return 0


def _random_gate_expr(
    variables: list[str],
    rng: random.Random,
    gate_range: tuple[int, int] = (2, 99),
) -> Expr:
    """Build a circuit expression where each variable appears exactly once.

    Leaves are one Var per variable (optionally negated).  They are then
    combined bottom-up with random AND/OR gates until a single root remains.
    Intermediate results may also be negated, subject to avoiding NOT-NOT.
    The gate count is checked against gate_range; the loop retries until it
    fits (up to 300 attempts) then falls back to a guaranteed simple tree.
    """
    gate_lo, gate_hi = gate_range

    for _ in range(300):
        # One leaf per variable, with ~35 % chance of negation
        nodes: list[Expr] = [
            Not(Var(v)) if rng.random() < 0.35 else Var(v)
            for v in variables
        ]

        # Randomly combine pairs until one root remains
        while len(nodes) > 1:
            rng.shuffle(nodes)
            right = nodes.pop()
            left  = nodes.pop()
            op    = rng.choices([And, Or, Xor], weights=[3, 3, 2])[0]
            merged: Expr = op(left, right)
            # Occasionally negate the merged result (but never NOT-NOT)
            if rng.random() < 0.2 and not isinstance(merged, Not):
                merged = Not(merged)
            nodes.append(merged)

        expr  = nodes[0]
        gates = count_gates(expr)
        if gate_lo <= gates <= gate_hi:
            return expr

    # Guaranteed fallback: plain binary tree, no NOTs (N-1 gates)
    vlist = list(variables)
    rng.shuffle(vlist)
    result: Expr = Var(vlist[0])
    for v in vlist[1:]:
        result = rng.choice([And, Or, Xor])(result, Var(v))
    return result


# ── question class ────────────────────────────────────────────────────────────

class LogicGateQuestion(Question):
    """A logic gate question, in one of two directions:

    'expr_to_circuit': student is given the boolean expression and must draw
                       the corresponding gate circuit.
    'circuit_to_expr': student is shown the gate circuit and must write the
                       boolean expression.

    The PDF builder uses self.expr to render the circuit diagram (schemdraw)
    and self.direction to decide which representation is the question vs. answer.
    """

    def __init__(
        self,
        *,
        difficulty: Difficulty,
        marks: int,
        expr: Expr,
        direction: Direction,
    ):
        super().__init__(difficulty, marks)
        self.expr      = expr
        self.direction = direction


# ── per-difficulty settings ───────────────────────────────────────────────────

_VARS: dict[Difficulty, list[str]] = {
    Difficulty.EASY:   ['A', 'B'],
    Difficulty.MEDIUM: ['A', 'B', 'C'],
    Difficulty.HARD:   ['A', 'B', 'C', 'D'],
}

# Gate counts appropriate for an exam circuit diagram
_GATE_RANGE: dict[Difficulty, tuple[int, int]] = {
    Difficulty.EASY:   (2, 4),
    Difficulty.MEDIUM: (3, 6),
    Difficulty.HARD:   (4, 8),
}


# ── generator ─────────────────────────────────────────────────────────────────

class LogicGateGenerator(QuestionGenerator):

    @property
    def topic_name(self) -> str:
        return "Logic Gates"

    def generate(
        self,
        n: int,
        difficulty: Difficulty,
        rng: random.Random,
    ) -> list[Question]:
        # Guarantee an even split; expr_to_circuit gets the extra if n is odd
        n_circuit = n // 2
        n_expr    = n - n_circuit
        directions = ['circuit_to_expr'] * n_circuit + ['expr_to_circuit'] * n_expr
        rng.shuffle(directions)
        return [self._make_one(difficulty, rng, d) for d in directions]

    def _make_one(
        self,
        difficulty: Difficulty,
        rng: random.Random,
        direction: Direction,
    ) -> LogicGateQuestion:
        variables = list(_VARS[difficulty])
        rng.shuffle(variables)
        expr = _random_gate_expr(variables, rng, _GATE_RANGE[difficulty])
        return LogicGateQuestion(
            difficulty=difficulty,
            marks=max(1, count_gates(expr) // 2),
            expr=expr,
            direction=direction,
        )
