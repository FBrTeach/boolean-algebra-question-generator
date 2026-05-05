from __future__ import annotations
from abc import ABC
from dataclasses import dataclass


class Expr(ABC):
    """Marker base class for all boolean expression nodes."""
    __slots__ = ()


@dataclass(frozen=True)
class Var(Expr):
    name: str


@dataclass(frozen=True)
class Const(Expr):
    value: bool


@dataclass(frozen=True)
class Not(Expr):
    operand: Expr


@dataclass(frozen=True)
class And(Expr):
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Or(Expr):
    left: Expr
    right: Expr


@dataclass(frozen=True)
class Xor(Expr):
    left: Expr
    right: Expr
