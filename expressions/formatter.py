from __future__ import annotations
from .ast import Expr, Var, Const, Not, And, Or, Xor


def _prec(expr: Expr) -> int:
    """Operator precedence: OR = 1 (lowest), XOR = 2, AND = 3, atoms/NOT = 4."""
    if isinstance(expr, Or):
        return 1
    if isinstance(expr, Xor):
        return 2
    if isinstance(expr, And):
        return 3
    return 4


def _paren_if_lower(child: Expr, parent_prec: int, fn) -> str:
    s = fn(child)
    return f"({s})" if _prec(child) < parent_prec else s


def to_symbol(expr: Expr) -> str:
    """Format using OCR notation: ¬ (NOT), ∧ (AND), ∨ (OR), ⊻ (XOR).

    Examples:
        Var('A')                    → 'A'
        Not(Var('A'))               → '¬A'
        Not(And(Var('A'),Var('B'))) → '¬(A ∧ B)'
        And(Or(Var('A'),Var('B')),Var('C')) → '(A ∨ B) ∧ C'
        Xor(Var('A'),Var('B'))      → 'A ⊻ B'
    """
    match expr:
        case Var(name=name):
            return name
        case Const(value=True):
            return "1"
        case Const(value=False):
            return "0"
        case Not(operand=operand):
            inner = _paren_if_lower(operand, 4, to_symbol)
            return f"¬{inner}"
        case And(left=left, right=right):
            l = _paren_if_lower(left, 3, to_symbol)
            r = _paren_if_lower(right, 3, to_symbol)
            return f"{l} ∧ {r}"
        case Or(left=left, right=right):
            l = _paren_if_lower(left, 1, to_symbol)
            r = _paren_if_lower(right, 1, to_symbol)
            return f"{l} ∨ {r}"
        case Xor(left=left, right=right):
            l = _paren_if_lower(left, 2, to_symbol)
            r = _paren_if_lower(right, 2, to_symbol)
            return f"{l} ⊻ {r}"
        case _:
            raise TypeError(f"Unknown expression type: {type(expr)}")


def to_latex(expr: Expr) -> str:
    r"""Format as LaTeX using OCR notation.

    Examples:
        Not(Var('A'))               → r'\overline{A}'
        Not(And(Var('A'),Var('B'))) → r'\overline{A \wedge B}'
        And(Or(Var('A'),Var('B')),Var('C')) → r'(A \vee B) \wedge C'
        Xor(Var('A'),Var('B'))      → r'A \oplus B'
    """
    match expr:
        case Var(name=name):
            return name
        case Const(value=True):
            return "1"
        case Const(value=False):
            return "0"
        case Not(operand=operand):
            return rf"\overline{{{to_latex(operand)}}}"
        case And(left=left, right=right):
            l = _paren_if_lower(left, 3, to_latex)
            r = _paren_if_lower(right, 3, to_latex)
            return rf"{l} \wedge {r}"
        case Or(left=left, right=right):
            l = _paren_if_lower(left, 1, to_latex)
            r = _paren_if_lower(right, 1, to_latex)
            return rf"{l} \vee {r}"
        case Xor(left=left, right=right):
            l = _paren_if_lower(left, 2, to_latex)
            r = _paren_if_lower(right, 2, to_latex)
            return rf"{l} \oplus {r}"
        case _:
            raise TypeError(f"Unknown expression type: {type(expr)}")
