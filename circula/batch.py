"""Simplified compost batch lifecycle: ACTIVE -> MATURING -> FINISHED."""

from dataclasses import dataclass
from enum import Enum

from .config import ACTIVE_SHARE, COMPOST_YIELD, QUALITY_PENALTY


class Stage(str, Enum):
    ACTIVE = "active"
    MATURING = "maturing"
    FINISHED = "finished"


@dataclass
class CompostBatch:
    facility: str
    start_day: int
    feedstock_kg: float
    contamination: float
    maturity_days: int
    age: int = 0

    @property
    def stage(self):
        if self.age >= self.maturity_days:
            return Stage.FINISHED
        if self.age < ACTIVE_SHARE * self.maturity_days:
            return Stage.ACTIVE
        return Stage.MATURING

    def advance(self):
        self.age += 1

    def compost_kg(self):
        return self.feedstock_kg * (1.0 - self.contamination) * COMPOST_YIELD

    def quality(self):
        """Simulation quality index (0-100). NOT a laboratory measurement."""
        return 100.0 * max(0.0, 1.0 - QUALITY_PENALTY * self.contamination)
