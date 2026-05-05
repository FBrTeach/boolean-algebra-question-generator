from __future__ import annotations
import random
from itertools import combinations

from expressions.ast import Expr, Var, Const, Not, And, Or
from .base import Difficulty, Question, QuestionGenerator


# ── K-map layout ─────────────────────────────────────────────────────────────
# Cells are addressed by minterm index (0 … 2^n - 1).
# The Gray-code ordering used for rows/columns is standard:
#   2-var  cols: AB  00 01 11 10   (A=row, B=col for a 1×4 strip — done as 2×2)
#   3-var  cols: ABC rows: A=0,1; cols: BC = 00 01 11 10
#   4-var  rows: AB = 00 01 11 10; cols: CD = 00 01 11 10

_GRAY: dict[int, list[int]] = {
    2: [0, 1, 3, 2],           # 2-variable ordering
    3: [0, 1, 3, 2,            # 3-variable: row A=0 then A=1
        4, 5, 7, 6],
    4: [0,  1,  3,  2,         # 4-variable: standard 4×4
        4,  5,  7,  6,
        12, 13, 15, 14,
        8,  9,  11, 10],
}

# (n_vars → (n_rows, n_cols, row_var_labels, col_var_labels))
_LAYOUT: dict[int, tuple[int, int, list[str], list[str]]] = {
    2: (2, 2,  ['A'],     ['B']),
    3: (2, 4,  ['A'],     ['B', 'C']),
    4: (4, 4,  ['A', 'B'],['C', 'D']),
}

_GRAY_CODES_2 = [0b00, 0b01, 0b11, 0b10]  # 2-bit Gray


def _gray_sequence(n: int) -> list[int]:
    """Return the n-bit Gray code sequence used for K-map axis ordering."""
    if n == 1: return [0, 1]
    if n == 2: return [0, 1, 3, 2]
    raise ValueError(f"Only 1 or 2 bit Gray sequences needed; got {n}")


def minterm_to_cell(minterm: int, n_vars: int) -> tuple[int, int]:
    """Convert a minterm index to (row, col) in the K-map grid."""
    n_rows, n_cols, row_vars, col_vars = _LAYOUT[n_vars]
    r_bits = len(row_vars)
    c_bits = len(col_vars)
    row_gray = _gray_sequence(r_bits)
    col_gray = _gray_sequence(c_bits)
    row_val = (minterm >> c_bits) & ((1 << r_bits) - 1)
    col_val = minterm & ((1 << c_bits) - 1)
    return row_gray.index(row_val), col_gray.index(col_val)


def cell_to_minterm(row: int, col: int, n_vars: int) -> int:
    """Convert a (row, col) K-map position back to a minterm index."""
    n_rows, n_cols, row_vars, col_vars = _LAYOUT[n_vars]
    r_bits = len(row_vars)
    c_bits = len(col_vars)
    row_val = _gray_sequence(r_bits)[row]
    col_val = _gray_sequence(c_bits)[col]
    return (row_val << c_bits) | col_val


# ── grouping / minimisation ───────────────────────────────────────────────────

def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def _all_groups(minterms: frozenset[int], n_vars: int) -> list[frozenset[int]]:
    """Return all valid K-map groups (size 2^k, rectangular, wrapping allowed)
    that consist entirely of minterms from the given set.

    A group is a set of minterms that differ only in some subset of variable
    bits — equivalent to a standard K-map rectangle.
    """
    valid: list[frozenset[int]] = []
    minterm_list = sorted(minterms)
    max_size = 1 << n_vars

    for size in [1, 2, 4, 8, 16]:
        if size > max_size:
            break
        if not _is_power_of_two(size):
            continue
        # A valid group: a set S of `size` minterms where |S|=size and
        # the minterms share a common bit pattern on (n_vars - log2(size)) bits.
        # Equivalently, AND of all minterms = OR of all minterms on the fixed bits.
        for combo in combinations(minterm_list, size):
            group = frozenset(combo)
            and_val = combo[0]
            or_val  = combo[0]
            for m in combo[1:]:
                and_val &= m
                or_val  |= m
            # The bits that vary must form a power-of-two mask
            varying = and_val ^ or_val
            if not _is_power_of_two(varying | 1) or bin(varying).count('1') != (size - 1).bit_length():
                # varying must have exactly log2(size) bits set
                if bin(varying).count('1') != (size).bit_length() - 1:
                    continue
            # All varying bits together must cover exactly `size` combinations
            n_varying = bin(varying).count('1')
            if (1 << n_varying) != size:
                continue
            # All 2^n_varying combinations of the varying bits must be in the group
            base = and_val  # fixed bits stay the same
            expected = frozenset(base | v for v in range(max_size) if (v & ~varying) == 0)
            if expected == group and group <= minterms:
                valid.append(group)

    return valid


def _essential_cover(
    minterms: frozenset[int],
    groups: list[frozenset[int]],
) -> list[frozenset[int]]:
    """Greedy essential prime implicant cover.

    1. Find essential groups (those that are the only group covering some minterm).
    2. Repeat with remaining uncovered minterms and remaining groups.
    """
    # Keep only prime implicants (not subsumed by a larger group)
    primes: list[frozenset[int]] = []
    for g in groups:
        if not any(g < other for other in groups):
            primes.append(g)

    covered: set[int] = set()
    chosen: list[frozenset[int]] = []
    remaining = list(primes)

    while covered < minterms:
        # Find essential: covers a minterm no other remaining group covers
        essential_found = False
        for m in minterms - covered:
            covers = [g for g in remaining if m in g]
            if len(covers) == 1:
                g = covers[0]
                if g not in chosen:
                    chosen.append(g)
                    covered |= g
                    essential_found = True

        if not essential_found:
            # Greedy: pick the largest group that covers the most uncovered minterms
            uncovered = minterms - covered
            best = max(remaining, key=lambda g: (len(g & uncovered), len(g)))
            chosen.append(best)
            covered |= best

        remaining = [g for g in remaining if g not in chosen]

    return chosen


def _group_to_expr(group: frozenset[int], n_vars: int, var_names: list[str]) -> Expr:
    """Convert a K-map group to its boolean product term (AND of literals)."""
    minterms = sorted(group)
    and_val = minterms[0]
    or_val  = minterms[0]
    for m in minterms[1:]:
        and_val &= m
        or_val  |= m
    varying = and_val ^ or_val

    literals: list[Expr] = []
    for bit_pos in range(n_vars - 1, -1, -1):  # MSB first = first variable first
        mask = 1 << bit_pos
        if varying & mask:
            continue  # this variable is free in the group
        var = Var(var_names[n_vars - 1 - bit_pos])
        if and_val & mask:
            literals.append(var)
        else:
            literals.append(Not(var))

    if not literals:
        return Const(True)   # tautology group covering all cells
    result = literals[0]
    for lit in literals[1:]:
        result = And(result, lit)
    return result


def _groups_to_sop(groups: list[frozenset[int]], n_vars: int, var_names: list[str]) -> Expr:
    """Convert a list of groups to a minimal SOP expression."""
    terms = [_group_to_expr(g, n_vars, var_names) for g in groups]
    if not terms:
        return Const(False)
    result = terms[0]
    for t in terms[1:]:
        result = Or(result, t)
    return result


# ── question class ────────────────────────────────────────────────────────────

class KarnaughMapQuestion(Question):
    def __init__(
        self,
        *,
        difficulty: Difficulty,
        marks: int,
        n_vars: int,
        var_names: list[str],
        minterms: frozenset[int],
        groups: list[frozenset[int]],   # the cover used in the answer
        answer_expr: Expr,
    ):
        super().__init__(difficulty, marks)
        self.n_vars     = n_vars
        self.var_names  = var_names
        self.minterms   = minterms      # set of minterm indices that are 1
        self.groups     = groups        # K-map rectangles for the answer PDF
        self.answer_expr = answer_expr  # minimal SOP expression


# ── per-difficulty settings ───────────────────────────────────────────────────

_N_VARS: dict[Difficulty, int] = {
    Difficulty.EASY:   2,
    Difficulty.MEDIUM: 3,
    Difficulty.HARD:   4,
}

_VAR_NAMES: list[str] = ['A', 'B', 'C', 'D']

# Sensible minterm-count ranges: enough 1s to form groups but not trivial
_MINTERM_RANGE: dict[Difficulty, tuple[int, int]] = {
    Difficulty.EASY:   (1, 3),   # 4-cell grid
    Difficulty.MEDIUM: (2, 6),   # 8-cell grid
    Difficulty.HARD:   (4, 12),  # 16-cell grid
}


# ── generator ─────────────────────────────────────────────────────────────────

class KarnaughMapGenerator(QuestionGenerator):

    @property
    def topic_name(self) -> str:
        return "Karnaugh Maps"

    def generate(
        self,
        n: int,
        difficulty: Difficulty,
        rng: random.Random,
    ) -> list[Question]:
        return [self._make_one(difficulty, rng) for _ in range(n)]

    def _make_one(self, difficulty: Difficulty, rng: random.Random) -> KarnaughMapQuestion:
        n_vars    = _N_VARS[difficulty]
        var_names = _VAR_NAMES[:n_vars]
        lo, hi    = _MINTERM_RANGE[difficulty]
        total     = 1 << n_vars

        for _ in range(200):
            count    = rng.randint(lo, hi)
            minterms = frozenset(rng.sample(range(total), count))

            if not minterms:
                continue

            groups = _all_groups(minterms, n_vars)
            if not groups:
                continue

            cover  = _essential_cover(minterms, groups)

            # Reject covers with any size-1 group or more than one size-2 group
            if any(len(g) == 1 for g in cover):
                continue
            if sum(1 for g in cover if len(g) == 2) > 1:
                continue

            answer = _groups_to_sop(cover, n_vars, var_names)
            marks  = len(cover) + 1   # 1 mark per group identified + 1 for the expression

            return KarnaughMapQuestion(
                difficulty=difficulty,
                marks=marks,
                n_vars=n_vars,
                var_names=var_names,
                minterms=minterms,
                groups=cover,
                answer_expr=answer,
            )

        raise RuntimeError(f"Could not generate a valid K-map question after 200 attempts")
