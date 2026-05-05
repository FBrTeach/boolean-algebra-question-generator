from __future__ import annotations
import random
from abc import ABC, abstractmethod
from enum import IntEnum


class Difficulty(IntEnum):
    EASY   = 1  # typically 2 variables
    MEDIUM = 2  # typically 3 variables
    HARD   = 3  # typically 4 variables


class Question(ABC):
    """Base for all question types.

    Subclasses carry the topic-specific data needed by their renderer.
    The PDF builder dispatches to the correct renderer by isinstance check.
    """

    def __init__(self, difficulty: Difficulty, marks: int):
        self.difficulty = difficulty
        self.marks = marks


class QuestionGenerator(ABC):
    """Base for all topic generators.

    The main app creates a single random.Random from the user's seed and
    passes it to every generator, so the entire paper is reproducible from
    one seed value.
    """

    @property
    @abstractmethod
    def topic_name(self) -> str:
        """Human-readable name shown in the GUI and as a PDF section header."""
        ...

    @abstractmethod
    def generate(
        self,
        n: int,
        difficulty: Difficulty,
        rng: random.Random,
    ) -> list[Question]:
        """Return exactly n questions at the given difficulty."""
        ...
