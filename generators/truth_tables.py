from __future__ import annotations
import random
import itertools
from typing import Callable

from expressions.ast import Expr, Var, Not, And, Or, Xor
from expressions.evaluator import evaluate
from .base import Difficulty, Question, QuestionGenerator


class TruthTableQuestion(Question):
    def __init__(
        self,
        *,
        difficulty: Difficulty,
        marks: int,
        expr: Expr,
        variables: list[str],
        rows: list[dict[str, bool]],
        intermediate_exprs: list[Expr],
        outputs: list[bool],
    ):
        super().__init__(difficulty, marks)
        self.expr = expr
        self.variables = variables
        self.rows = rows
        self.intermediate_exprs = intermediate_exprs
        self.outputs = outputs


# ── expression templates ──────────────────────────────────────────────────────
# All templates produce expressions that are already fully simplified.
# Each callable takes a list of variable-name strings and returns an Expr.
# v[0], v[1], … are the variable slots — the caller shuffles them for variety.

def _v(s: list[str], i: int) -> Var:
    return Var(s[i])

def _n(s: list[str], i: int) -> Not:
    return Not(Var(s[i]))

# EASY — 2 variables, 4 rows, no intermediate columns
_TEMPLATES_EASY: list[Callable[[list[str]], Expr]] = [
    lambda v: And(_v(v, 0), _v(v, 1)),           # A ∧ B
    lambda v: Or(_v(v, 0), _v(v, 1)),             # A ∨ B
    lambda v: And(_v(v, 0), _n(v, 1)),            # A ∧ ¬B
    lambda v: And(_n(v, 0), _v(v, 1)),            # ¬A ∧ B
    lambda v: Or(_n(v, 0), _v(v, 1)),             # ¬A ∨ B
    lambda v: Or(_v(v, 0), _n(v, 1)),             # A ∨ ¬B
    lambda v: Or(_n(v, 0), _n(v, 1)),             # ¬A ∨ ¬B
    lambda v: And(_n(v, 0), _n(v, 1)),            # ¬A ∧ ¬B
    lambda v: Xor(_v(v, 0), _v(v, 1)),            # A ⊻ B
    lambda v: Xor(_n(v, 0), _v(v, 1)),            # ¬A ⊻ B
    lambda v: Xor(_v(v, 0), _n(v, 1)),            # A ⊻ ¬B
]

# MEDIUM — 3 variables, 8 rows, 2 intermediate columns
_TEMPLATES_MEDIUM: list[Callable[[list[str]], Expr]] = [
    lambda v: Or(And(_v(v, 0), _v(v, 1)), _v(v, 2)),         # (A ∧ B) ∨ C
    lambda v: And(Or(_v(v, 0), _v(v, 1)), _v(v, 2)),         # (A ∨ B) ∧ C
    lambda v: Or(_v(v, 0), And(_v(v, 1), _v(v, 2))),         # A ∨ (B ∧ C)
    lambda v: And(_v(v, 0), Or(_v(v, 1), _v(v, 2))),         # A ∧ (B ∨ C)
    lambda v: Or(And(_v(v, 0), _n(v, 1)), _v(v, 2)),         # (A ∧ ¬B) ∨ C
    lambda v: And(Or(_v(v, 0), _n(v, 1)), _v(v, 2)),         # (A ∨ ¬B) ∧ C
    lambda v: Or(_v(v, 0), And(_n(v, 1), _v(v, 2))),         # A ∨ (¬B ∧ C)
    lambda v: And(_v(v, 0), Or(_n(v, 1), _v(v, 2))),         # A ∧ (¬B ∨ C)
    lambda v: Or(And(_n(v, 0), _v(v, 1)), _v(v, 2)),         # (¬A ∧ B) ∨ C
    lambda v: And(Or(_n(v, 0), _v(v, 1)), _v(v, 2)),         # (¬A ∨ B) ∧ C
    lambda v: Or(_n(v, 0), And(_v(v, 1), _v(v, 2))),         # ¬A ∨ (B ∧ C)
    lambda v: And(_n(v, 0), Or(_v(v, 1), _v(v, 2))),         # ¬A ∧ (B ∨ C)
    lambda v: And(Xor(_v(v, 0), _v(v, 1)), _v(v, 2)),        # (A ⊻ B) ∧ C
    lambda v: And(Xor(_n(v, 0), _v(v, 1)), _v(v, 2)),        # (¬A ⊻ B) ∧ C
    lambda v: Xor(_v(v, 0), Or(_v(v, 1), _v(v, 2))),         # A ⊻ (B ∨ C)
]

# HARD — 4 variables, 16 rows, up to 3 intermediate columns
# Templates with a NOT on a leaf produce 3 sub-expressions; others produce 2.
_TEMPLATES_HARD: list[Callable[[list[str]], Expr]] = [
    lambda v: Or(And(_v(v, 0), _v(v, 1)), And(_v(v, 2), _v(v, 3))),    # (A ∧ B) ∨ (C ∧ D)
    lambda v: And(Or(_v(v, 0), _v(v, 1)), Or(_v(v, 2), _v(v, 3))),     # (A ∨ B) ∧ (C ∨ D)
    lambda v: Or(And(_v(v, 0), _n(v, 1)), And(_v(v, 2), _v(v, 3))),    # (A ∧ ¬B) ∨ (C ∧ D)
    lambda v: And(Or(_v(v, 0), _n(v, 1)), Or(_v(v, 2), _v(v, 3))),     # (A ∨ ¬B) ∧ (C ∨ D)
    lambda v: Or(And(_v(v, 0), _v(v, 1)), And(_n(v, 2), _v(v, 3))),    # (A ∧ B) ∨ (¬C ∧ D)
    lambda v: And(Or(_v(v, 0), _v(v, 1)), Or(_n(v, 2), _v(v, 3))),     # (A ∨ B) ∧ (¬C ∨ D)
    lambda v: And(_v(v, 0), Or(_v(v, 1), And(_v(v, 2), _v(v, 3)))),    # A ∧ (B ∨ (C ∧ D))
    lambda v: Or(_v(v, 0), And(_v(v, 1), Or(_v(v, 2), _v(v, 3)))),     # A ∨ (B ∧ (C ∨ D))
    lambda v: Or(And(_v(v, 0), _n(v, 1)), And(_n(v, 2), _v(v, 3))),    # (A ∧ ¬B) ∨ (¬C ∧ D)
    lambda v: And(Or(_v(v, 0), _n(v, 1)), Or(_n(v, 2), _v(v, 3))),     # (A ∨ ¬B) ∧ (¬C ∨ D)
    lambda v: And(Xor(_v(v, 0), _v(v, 1)), Or(_v(v, 2), _v(v, 3))),   # (A ⊻ B) ∧ (C ∨ D)
    lambda v: And(Xor(_v(v, 0), _n(v, 1)), Or(_v(v, 2), _v(v, 3))),   # (A ⊻ ¬B) ∧ (C ∨ D)
    lambda v: And(Xor(_n(v, 0), _v(v, 1)), Or(_n(v, 2), _v(v, 3))),   # (¬A ⊻ B) ∧ (¬C ∨ D)
]

_TEMPLATES: dict[Difficulty, list[Callable[[list[str]], Expr]]] = {
    Difficulty.EASY:   _TEMPLATES_EASY,
    Difficulty.MEDIUM: _TEMPLATES_MEDIUM,
    Difficulty.HARD:   _TEMPLATES_HARD,
}


# ── row / column helpers ──────────────────────────────────────────────────────

def _generate_rows(variables: list[str]) -> list[dict[str, bool]]:
    """All 2^n input combinations in standard order (False before True)."""
    return [
        dict(zip(variables, combo))
        for combo in itertools.product([False, True], repeat=len(variables))
    ]


def _collect_subexprs(expr: Expr) -> list[Expr]:
    """Non-trivial sub-expressions in post-order (inside-out), excluding root."""
    result: list[Expr] = []

    def _walk(e: Expr) -> None:
        match e:
            case Var():
                return
            case Not(operand=op):
                _walk(op)
                if not isinstance(op, Var):   # ¬(compound) only; ¬A is trivial
                    result.append(e)
            case And(left=l, right=r) | Or(left=l, right=r) | Xor(left=l, right=r):
                _walk(l)
                _walk(r)
                result.append(e)

    _walk(expr)
    if result and result[-1] is expr:
        result.pop()
    return result


# ── per-difficulty settings ───────────────────────────────────────────────────

_VARS: dict[Difficulty, list[str]] = {
    Difficulty.EASY:   ['A', 'B'],
    Difficulty.MEDIUM: ['A', 'B', 'C'],
    Difficulty.HARD:   ['A', 'B', 'C', 'D'],
}

_N_INTERMEDIATES: dict[Difficulty, int] = {
    Difficulty.EASY:   0,
    Difficulty.MEDIUM: 2,
    Difficulty.HARD:   3,
}


# ── generator ─────────────────────────────────────────────────────────────────

class TruthTableGenerator(QuestionGenerator):

    @property
    def topic_name(self) -> str:
        return "Truth Tables"

    def generate(
        self,
        n: int,
        difficulty: Difficulty,
        rng: random.Random,
    ) -> list[Question]:
        seen: set[tuple[bool, ...]] = set()
        questions: list[Question] = []
        for _ in range(n * 50):
            if len(questions) == n:
                break
            q = self._make_one(difficulty, rng)
            key = tuple(q.outputs)
            if key not in seen:
                seen.add(key)
                questions.append(q)
        return questions

    def _make_one(self, difficulty: Difficulty, rng: random.Random) -> TruthTableQuestion:
        # Table columns are always alphabetical so students see A, B, C in order.
        variables = list(_VARS[difficulty])

        # Pick a template and shuffle the variable slots for variety.
        template = rng.choice(_TEMPLATES[difficulty])
        slots = list(variables)
        rng.shuffle(slots)
        expr = template(slots)

        rows = _generate_rows(variables)

        seen: set[Expr] = set()
        unique_candidates: list[Expr] = []
        for e in _collect_subexprs(expr):
            if e not in seen:
                seen.add(e)
                unique_candidates.append(e)

        n_inter = min(_N_INTERMEDIATES[difficulty], len(unique_candidates))
        intermediate_exprs = unique_candidates[:n_inter]

        outputs = [evaluate(expr, row) for row in rows]
        marks = 1 + len(intermediate_exprs)

        return TruthTableQuestion(
            difficulty=difficulty,
            marks=marks,
            expr=expr,
            variables=variables,
            rows=rows,
            intermediate_exprs=intermediate_exprs,
            outputs=outputs,
        )
