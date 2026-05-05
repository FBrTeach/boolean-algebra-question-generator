from __future__ import annotations
import random
from typing import Callable

from expressions.ast import Expr, Var, Const, Not, And, Or
from .base import Difficulty, Question, QuestionGenerator


# ── simplification rules ─────────────────────────────────────────────────────
# Each takes a single Expr node and returns the simplified result or None.
# Rules are applied at ONE node; the engine handles tree traversal.

def _double_negation(e: Expr) -> Expr | None:
    if isinstance(e, Not) and isinstance(e.operand, Not):
        return e.operand.operand
    return None

def _idempotent_and(e: Expr) -> Expr | None:
    if isinstance(e, And) and e.left == e.right:
        return e.left
    return None

def _idempotent_or(e: Expr) -> Expr | None:
    if isinstance(e, Or) and e.left == e.right:
        return e.left
    return None

def _complement_and(e: Expr) -> Expr | None:
    if isinstance(e, And):
        if isinstance(e.right, Not) and e.left == e.right.operand:
            return Const(False)
        if isinstance(e.left, Not) and e.right == e.left.operand:
            return Const(False)
    return None

def _complement_or(e: Expr) -> Expr | None:
    if isinstance(e, Or):
        if isinstance(e.right, Not) and e.left == e.right.operand:
            return Const(True)
        if isinstance(e.left, Not) and e.right == e.left.operand:
            return Const(True)
    return None

def _identity_and_true(e: Expr) -> Expr | None:
    if isinstance(e, And):
        if e.right == Const(True): return e.left
        if e.left == Const(True):  return e.right
    return None

def _identity_or_false(e: Expr) -> Expr | None:
    if isinstance(e, Or):
        if e.right == Const(False): return e.left
        if e.left == Const(False):  return e.right
    return None

def _annihilator_and(e: Expr) -> Expr | None:
    if isinstance(e, And) and (e.left == Const(False) or e.right == Const(False)):
        return Const(False)
    return None

def _annihilator_or(e: Expr) -> Expr | None:
    if isinstance(e, Or) and (e.left == Const(True) or e.right == Const(True)):
        return Const(True)
    return None

def _absorption_or(e: Expr) -> Expr | None:
    # A ˅ (A Ʌ B) = A
    if isinstance(e, Or):
        if isinstance(e.right, And) and (e.left == e.right.left or e.left == e.right.right):
            return e.left
        if isinstance(e.left, And) and (e.right == e.left.left or e.right == e.left.right):
            return e.right
    return None

def _absorption_and(e: Expr) -> Expr | None:
    # A Ʌ (A ˅ B) = A
    if isinstance(e, And):
        if isinstance(e.right, Or) and (e.left == e.right.left or e.left == e.right.right):
            return e.left
        if isinstance(e.left, Or) and (e.right == e.left.left or e.right == e.left.right):
            return e.right
    return None

def _demorgan_not_and(e: Expr) -> Expr | None:
    # ¬(A Ʌ B) → ¬A ˅ ¬B
    if isinstance(e, Not) and isinstance(e.operand, And):
        return Or(Not(e.operand.left), Not(e.operand.right))
    return None

def _demorgan_not_or(e: Expr) -> Expr | None:
    # ¬(A ˅ B) → ¬A Ʌ ¬B
    if isinstance(e, Not) and isinstance(e.operand, Or):
        return And(Not(e.operand.left), Not(e.operand.right))
    return None

def _factoring_and_or(e: Expr) -> Expr | None:
    """(p Ʌ q) ˅ (p Ʌ r) → p Ʌ (q ˅ r)  — factor common AND term (Distribution)."""
    if not isinstance(e, Or): return None
    l, r = e.left, e.right
    if not (isinstance(l, And) and isinstance(r, And)): return None
    if l.left == r.left:   return And(l.left,  Or(l.right, r.right))
    if l.right == r.right: return And(Or(l.left, r.left),  l.right)
    if l.left == r.right:  return And(l.left,  Or(l.right, r.left))
    if l.right == r.left:  return And(l.right, Or(l.left,  r.right))
    return None

def _factoring_or_and(e: Expr) -> Expr | None:
    """(p ˅ q) Ʌ (p ˅ r) → p ˅ (q Ʌ r)  — factor common OR term (Distribution)."""
    if not isinstance(e, And): return None
    l, r = e.left, e.right
    if not (isinstance(l, Or) and isinstance(r, Or)): return None
    if l.left == r.left:   return Or(l.left,  And(l.right, r.right))
    if l.right == r.right: return Or(And(l.left, r.left),  l.right)
    if l.left == r.right:  return Or(l.left,  And(l.right, r.left))
    if l.right == r.left:  return Or(l.right, And(l.left,  r.right))
    return None

def _simplification_or(e: Expr) -> Expr | None:
    """A ˅ (¬A Ʌ B) = A ˅ B  — Simplification Law (and symmetric forms)."""
    if not isinstance(e, Or): return None
    # A ˅ (¬A Ʌ B)  or  A ˅ (B Ʌ ¬A)
    if isinstance(e.right, And):
        if isinstance(e.right.left, Not) and e.right.left.operand == e.left:
            return Or(e.left, e.right.right)
        if isinstance(e.right.right, Not) and e.right.right.operand == e.left:
            return Or(e.left, e.right.left)
    # (¬A Ʌ B) ˅ A  or  (B Ʌ ¬A) ˅ A
    if isinstance(e.left, And):
        if isinstance(e.left.left, Not) and e.left.left.operand == e.right:
            return Or(e.right, e.left.right)
        if isinstance(e.left.right, Not) and e.left.right.operand == e.right:
            return Or(e.right, e.left.left)
    return None


# Rule order matters: simpler / less-expansive rules run first so the engine
# finds the most natural simplification path (e.g. double negation before De Morgan's).
_RULES: list[tuple[str, Callable[[Expr], Expr | None]]] = [
    ("Double Negation",    _double_negation),
    ("Idempotent Law (AND)", _idempotent_and),
    ("Idempotent Law (OR)",  _idempotent_or),
    ("Complement Law",     _complement_and),
    ("Complement Law",     _complement_or),
    ("Identity Law (AND)", _identity_and_true),
    ("Identity Law (OR)",  _identity_or_false),
    ("Annihilator Law",   _annihilator_and),
    ("Annihilator Law",   _annihilator_or),
    ("Absorption Law",    _absorption_or),
    ("Absorption Law",    _absorption_and),
    ("Simplification Law", _simplification_or),
    ("De Morgan's Law",   _demorgan_not_and),
    ("De Morgan's Law",   _demorgan_not_or),
    ("Distribution Law",  _factoring_and_or),
    ("Distribution Law",  _factoring_or_and),
]


# ── simplification engine ────────────────────────────────────────────────────

def _apply_once(
    expr: Expr,
    rules: list[tuple[str, Callable]],
) -> tuple[Expr, str] | None:
    """Try to apply any rule at any node (depth-first, children before parent).
    Returns (new_expr, rule_name) on the first match, or None if nothing applies.
    """
    match expr:
        case Not(operand=op):
            result = _apply_once(op, rules)
            if result:
                new_op, rule = result
                return Not(new_op), rule
        case And(left=l, right=r) | Or(left=l, right=r):
            result = _apply_once(l, rules)
            if result:
                new_l, rule = result
                return type(expr)(new_l, r), rule
            result = _apply_once(r, rules)
            if result:
                new_r, rule = result
                return type(expr)(l, new_r), rule

    for rule_name, rule_fn in rules:
        simplified = rule_fn(expr)
        if simplified is not None:
            return simplified, rule_name

    return None


def simplify_with_steps(expr: Expr) -> list[tuple[str, Expr]]:
    """Simplify fully, returning [(rule_name, expression_after_step), ...].

    Stops when no rule applies or when a repeated expression is detected
    (guards against the theoretical possibility of a cycle).
    """
    steps: list[tuple[str, Expr]] = []
    current = expr
    seen: set[Expr] = {current}

    while True:
        result = _apply_once(current, _RULES)
        if result is None:
            break
        new_expr, rule_name = result
        if new_expr in seen:
            break
        steps.append((rule_name, new_expr))
        seen.add(new_expr)
        current = new_expr

    return steps


# ── question class ───────────────────────────────────────────────────────────

class BooleanAlgebraQuestion(Question):
    def __init__(
        self,
        *,
        difficulty: Difficulty,
        marks: int,
        expression: Expr,
        steps: list[tuple[str, Expr]],
        answer: Expr,
    ):
        super().__init__(difficulty, marks)
        self.expression = expression
        self.steps = steps     # [(rule_name, expr_after_step), ...]
        self.answer = answer   # = steps[-1][1] when steps is non-empty


# ── question templates ───────────────────────────────────────────────────────
# Each template is a function v → Expr, where v is a list of variable name strings.
# Required minimum variables: EASY=1, MEDIUM=2, HARD=3.

# EASY: one or two variables, one to two steps
def _t_double_neg(v):           return Not(Not(Var(v[0])))
def _t_idempotent_and(v):       return And(Var(v[0]), Var(v[0]))
def _t_idempotent_or(v):        return Or(Var(v[0]), Var(v[0]))
def _t_complement_and(v):       return And(Var(v[0]), Not(Var(v[0])))
def _t_complement_or(v):        return Or(Var(v[0]), Not(Var(v[0])))
def _t_identity_and(v):         return And(Var(v[0]), Const(True))
def _t_identity_or(v):          return Or(Var(v[0]), Const(False))
def _t_demorgan_and(v):         return Not(And(Var(v[0]), Var(v[1])))
def _t_demorgan_or(v):          return Not(Or(Var(v[0]), Var(v[1])))

# MEDIUM: two variables, two to four steps
def _t_demorgan_and_dblneg(v):
    A, B = Var(v[0]), Var(v[1])
    return Not(And(Not(A), Not(B)))           # ¬(¬A Ʌ ¬B) → A ˅ B

def _t_demorgan_or_dblneg(v):
    A, B = Var(v[0]), Var(v[1])
    return Not(Or(Not(A), Not(B)))            # ¬(¬A ˅ ¬B) → A Ʌ B

def _t_factor_complement_and(v):
    A, B = Var(v[0]), Var(v[1])
    return Or(And(A, B), And(A, Not(B)))      # (AʌB)˅(Aʌ¬B) → A

def _t_factor_complement_or(v):
    A, B = Var(v[0]), Var(v[1])
    return Or(And(A, B), And(Not(A), B))      # (AʌB)˅(¬AʌB) → B

def _t_absorption_or(v):
    A, B = Var(v[0]), Var(v[1])
    return Or(A, And(A, B))                   # A˅(AʌB) → A

def _t_absorption_and(v):
    A, B = Var(v[0]), Var(v[1])
    return And(A, Or(A, B))                   # Aʌ(A˅B) → A

# HARD: three variables, three to five steps
def _t_triple_factor(v):
    A, B, C = Var(v[0]), Var(v[1]), Var(v[2])
    return Or(                                # (AʌBʌC)˅(AʌBʌ¬C) → AʌB
        And(And(A, B), C),
        And(And(A, B), Not(C)),
    )

def _t_demorgan_then_factor(v):
    A, B = Var(v[0]), Var(v[1])
    return Or(                                # ¬(¬A˅B)˅(AʌB) → A
        Not(Or(Not(A), B)),
        And(A, B),
    )

def _t_pos_to_sop(v):
    A, B, C = Var(v[0]), Var(v[1]), Var(v[2])
    return And(Or(A, B), Or(A, C))            # (A˅B)Ʌ(A˅C) → A˅(BʌC)

def _t_three_term_or(v):
    A, B = Var(v[0]), Var(v[1])
    return Or(                                # (AʌB)˅(Aʌ¬B)˅(¬AʌB) → A˅B
        Or(And(A, B), And(A, Not(B))),
        And(Not(A), B),
    )


_TEMPLATES: dict[Difficulty, list[Callable[[list[str]], Expr]]] = {
    Difficulty.EASY: [
        _t_double_neg,
        _t_idempotent_and,
        _t_idempotent_or,
        _t_complement_and,
        _t_complement_or,
        _t_identity_and,
        _t_identity_or,
        _t_demorgan_and,
        _t_demorgan_or,
    ],
    Difficulty.MEDIUM: [
        _t_demorgan_and_dblneg,
        _t_demorgan_or_dblneg,
        _t_factor_complement_and,
        _t_factor_complement_or,
        _t_absorption_or,
        _t_absorption_and,
        _t_pos_to_sop,
    ],
    Difficulty.HARD: [
        _t_triple_factor,
        _t_demorgan_then_factor,
        _t_three_term_or,
    ],
}

_VARS: dict[Difficulty, list[str]] = {
    Difficulty.EASY:   ['A', 'B', 'C', 'D'],
    Difficulty.MEDIUM: ['A', 'B', 'C', 'D'],
    Difficulty.HARD:   ['A', 'B', 'C', 'D'],
}


# ── generator ────────────────────────────────────────────────────────────────

class BooleanAlgebraGenerator(QuestionGenerator):

    @property
    def topic_name(self) -> str:
        return "Boolean Algebra"

    def generate(
        self,
        n: int,
        difficulty: Difficulty,
        rng: random.Random,
    ) -> list[Question]:
        templates = _TEMPLATES[difficulty]
        all_vars = list(_VARS[difficulty])
        seen_exprs: set[Expr] = set()
        seen_seqs: set[tuple[str, ...]] = set()
        # Reset the sequence-seen set after this many consecutive seq-hits,
        # which signals that all available law-sequences have been used once.
        reset_after = len(templates) * 10
        consecutive_seq_hits = 0
        questions: list[Question] = []

        for _ in range(n * len(templates) * 30):
            if len(questions) == n:
                break

            template = rng.choice(templates)
            rng.shuffle(all_vars)
            expr = template(all_vars)

            if expr in seen_exprs:
                continue

            steps = simplify_with_steps(expr)
            seq = tuple(rule_name for rule_name, _ in steps)

            if seq in seen_seqs:
                consecutive_seq_hits += 1
                if consecutive_seq_hits >= reset_after:
                    seen_seqs.clear()
                    consecutive_seq_hits = 0
                continue

            consecutive_seq_hits = 0
            seen_exprs.add(expr)
            seen_seqs.add(seq)
            answer = steps[-1][1] if steps else expr
            marks = max(1, len(steps))
            questions.append(BooleanAlgebraQuestion(
                difficulty=difficulty,
                marks=marks,
                expression=expr,
                steps=steps,
                answer=answer,
            ))
        return questions
