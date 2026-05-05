from __future__ import annotations
import random
from .base import Difficulty, Question, QuestionGenerator


# Inclusive [lo, hi] range of clock cycles per difficulty level.
# Different values produce visually different-speed clocks.
_CYCLES_RANGE: dict[Difficulty, tuple[int, int]] = {
    Difficulty.EASY:   (3, 4),
    Difficulty.MEDIUM: (5, 6),
    Difficulty.HARD:   (7, 8),
}


class FlipFlopQuestion(Question):
    def __init__(
        self,
        *,
        difficulty: Difficulty,
        marks: int,
        n_cycles: int,
        d_values: list[bool],   # 4*n_cycles quarter-cycle values
        q_values: list[bool],   # same length
    ):
        super().__init__(difficulty, marks)
        self.n_cycles = n_cycles
        self.d_values = d_values
        self.q_values = q_values


def _compute_q(d_values: list[bool], n_cycles: int) -> list[bool]:
    """Q=D at rising edges (tick indices where i%4==2); Q holds otherwise.

    Quarter-cycle layout per clock cycle:
      tick 0,1 → CLK LOW    (ticks 4k, 4k+1)
      tick 2,3 → CLK HIGH   (ticks 4k+2, 4k+3)
    Rising edge is the entry to tick 4k+2, so Q captures D[4k+2].
    """
    n_ticks = 4 * n_cycles
    q: list[bool] = []
    for i in range(n_ticks):
        if i == 0:
            q.append(False)
        elif i % 4 == 2:   # rising edge — capture D
            q.append(d_values[i])
        else:
            q.append(q[-1])
    return q


class FlipFlopGenerator(QuestionGenerator):

    @property
    def topic_name(self) -> str:
        return "D-Type Flip-Flops"

    def generate(
        self,
        n: int,
        difficulty: Difficulty,
        rng: random.Random,
    ) -> list[Question]:
        lo, hi = _CYCLES_RANGE[difficulty]
        questions: list[Question] = []
        seen: set[tuple] = set()

        for _ in range(n * 500):
            if len(questions) == n:
                break

            n_cycles = rng.randint(lo, hi)
            n_ticks = 4 * n_cycles

            # D can only change at ODD tick positions — these are the midpoints
            # of each half-clock-phase, never coinciding with a clock edge.
            d: list[bool] = [rng.random() < 0.5]
            for i in range(1, n_ticks):
                if i % 2 == 0:               # clock edge — D frozen
                    d.append(d[-1])
                else:                         # midpoint — ~35 % chance to toggle
                    d.append(not d[-1] if rng.random() < 0.35 else d[-1])

            d_trans = sum(1 for i in range(1, n_ticks) if d[i] != d[i - 1])
            if d_trans < 2:
                continue

            q = _compute_q(d, n_cycles)
            q_trans = sum(1 for i in range(1, n_ticks) if q[i] != q[i - 1])
            if q_trans < 1:
                continue

            key = (n_cycles,) + tuple(d)
            if key in seen:
                continue
            seen.add(key)

            marks = n_cycles // 2
            questions.append(FlipFlopQuestion(
                difficulty=difficulty,
                marks=marks,
                n_cycles=n_cycles,
                d_values=d,
                q_values=q,
            ))

        return questions
