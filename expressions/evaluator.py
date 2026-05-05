from __future__ import annotations
from .ast import Expr, Var, Const, Not, And, Or, Xor


def evaluate(expr: Expr, assignment: dict[str, bool]) -> bool:
    """Evaluate a boolean expression given a variable assignment."""
    match expr:
        case Var(name=name):
            return assignment[name]
        case Const(value=value):
            return value
        case Not(operand=operand):
            return not evaluate(operand, assignment)
        case And(left=left, right=right):
            return evaluate(left, assignment) and evaluate(right, assignment)
        case Or(left=left, right=right):
            return evaluate(left, assignment) or evaluate(right, assignment)
        case Xor(left=left, right=right):
            return evaluate(left, assignment) ^ evaluate(right, assignment)
        case _:
            raise TypeError(f"Unknown expression type: {type(expr)}")


def get_variables(expr: Expr) -> frozenset[str]:
    """Return the set of all variable names appearing in the expression."""
    match expr:
        case Var(name=name):
            return frozenset({name})
        case Const():
            return frozenset()
        case Not(operand=operand):
            return get_variables(operand)
        case And(left=left, right=right) | Or(left=left, right=right) | Xor(left=left, right=right):
            return get_variables(left) | get_variables(right)
        case _:
            raise TypeError(f"Unknown expression type: {type(expr)}")


def sorted_variables(expr: Expr) -> list[str]:
    """Return variable names in sorted order — canonical for truth table columns."""
    return sorted(get_variables(expr))
