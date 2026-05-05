from __future__ import annotations
import re
from enum import Enum, auto
from dataclasses import dataclass
from .ast import Expr, Var, Const, Not, And, Or, Xor


class ParseError(ValueError):
    pass


class _T(Enum):
    VAR    = auto()
    CONST  = auto()
    NOT    = auto()
    AND    = auto()
    OR     = auto()
    XOR    = auto()
    LPAREN = auto()
    RPAREN = auto()
    EOF    = auto()


@dataclass
class _Token:
    type: _T
    value: str
    pos: int


# Rules tried in order; first match wins.
# Keyword rules use a negative lookahead so "XORA" doesn't lex as XOR + A.
_RULES: list[tuple[re.Pattern, _T | None]] = [
    (re.compile(r'\s+'),                                      None),
    (re.compile(r'XNOR(?![A-Za-z0-9_])', re.IGNORECASE),     None),   # ignore XNOR for now
    (re.compile(r'XOR(?![A-Za-z0-9_])',  re.IGNORECASE),     _T.XOR),
    (re.compile(r'NOT(?![A-Za-z0-9_])',  re.IGNORECASE),     _T.NOT),
    (re.compile(r'AND(?![A-Za-z0-9_])',  re.IGNORECASE),     _T.AND),
    (re.compile(r'OR(?![A-Za-z0-9_])',   re.IGNORECASE),     _T.OR),
    (re.compile(r'[¬~!]'),                                    _T.NOT),
    (re.compile(r'[.·*&∧]'),                                  _T.AND),
    (re.compile(r'[+|∨]'),                                    _T.OR),
    (re.compile(r'[⊻⊕^]'),                                   _T.XOR),
    (re.compile(r'\('),                                       _T.LPAREN),
    (re.compile(r'\)'),                                       _T.RPAREN),
    (re.compile(r'[01](?![A-Za-z0-9_])'),                     _T.CONST),
    (re.compile(r'[A-Za-z][A-Za-z0-9_]*'),                    _T.VAR),
]


def _tokenize(text: str) -> list[_Token]:
    tokens: list[_Token] = []
    pos = 0
    while pos < len(text):
        for pattern, tok_type in _RULES:
            m = pattern.match(text, pos)
            if m:
                if tok_type is not None:
                    tokens.append(_Token(tok_type, m.group(), pos))
                pos = m.end()
                break
        else:
            raise ParseError(f"Unexpected character {text[pos]!r} at position {pos}")
    tokens.append(_Token(_T.EOF, '', pos))
    return tokens


class _Parser:
    def __init__(self, tokens: list[_Token]):
        self._tokens = tokens
        self._pos = 0

    def _peek(self) -> _Token:
        return self._tokens[self._pos]

    def _consume(self, expected: _T | None = None) -> _Token:
        tok = self._tokens[self._pos]
        if expected is not None and tok.type != expected:
            raise ParseError(
                f"Expected {expected.name} but got {tok.type.name} "
                f"{tok.value!r} at position {tok.pos}"
            )
        self._pos += 1
        return tok

    def parse(self) -> Expr:
        expr = self._or_xor()
        if self._peek().type != _T.EOF:
            tok = self._peek()
            raise ParseError(f"Unexpected {tok.value!r} at position {tok.pos}")
        return expr

    # Grammar (highest precedence last in recursive descent):
    #   or_xor  := and_expr ((OR | XOR) and_expr)*   — OR and XOR at same level
    #   and_expr := not_expr (AND not_expr)*
    #   not_expr := NOT not_expr | atom
    #   atom     := VAR | CONST | '(' or_xor ')'

    def _or_xor(self) -> Expr:
        left = self._and()
        while self._peek().type in (_T.OR, _T.XOR):
            op_type = self._peek().type
            self._consume()
            right = self._and()
            left = Or(left, right) if op_type == _T.OR else Xor(left, right)
        return left

    def _and(self) -> Expr:
        left = self._not()
        while self._peek().type == _T.AND:
            self._consume()
            left = And(left, self._not())
        return left

    def _not(self) -> Expr:
        if self._peek().type == _T.NOT:
            self._consume()
            return Not(self._not())
        return self._atom()

    def _atom(self) -> Expr:
        tok = self._peek()
        if tok.type == _T.VAR:
            self._consume()
            return Var(tok.value.upper())
        if tok.type == _T.CONST:
            self._consume()
            return Const(tok.value == '1')
        if tok.type == _T.LPAREN:
            self._consume()
            expr = self._or_xor()
            self._consume(_T.RPAREN)
            return expr
        raise ParseError(
            f"Expected variable, constant, or '(' "
            f"but got {tok.type.name} {tok.value!r} at position {tok.pos}"
        )


def parse(text: str) -> Expr:
    """Parse a boolean expression string into an Expr AST.

    Operators (highest precedence first):
        NOT  /  ¬  /  ~  /  !
        AND  /  .  /  ·  /  *  /  &  /  ∧
        OR   /  +  /  |  /  ∨
        XOR  /  ⊻  /  ⊕  /  ^

    OR and XOR share the same precedence level.
    Variable names are normalised to uppercase.
    Constants: 0 → False, 1 → True.
    """
    return _Parser(_tokenize(text)).parse()
