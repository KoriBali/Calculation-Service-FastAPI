"""Shared skeleton for one d_st=7 Foundation Caisson shape.

Ported from python_calc ``calculation/foundation_caisson/standard_7/base.py`` (commit f247ef0).
"""

from abc import ABC, abstractmethod
from typing import Any

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.foundation_caisson import FoundationCaissonType


class NewJILFoundationCaissonTypeCalculator(ABC):
    """Extension point for a New JIL significant-figure Caisson formula."""

    def __init__(self, rounding_policy: RoundingPolicy) -> None:
        self.rounding_policy = rounding_policy

    @property
    @abstractmethod
    def caisson_type(self) -> FoundationCaissonType:
        """Return the Caisson shape handled by this calculator."""

    def calculate(self, calculation_input: Any) -> Any:
        raise NotImplementedError(
            f"{self.caisson_type.value} Foundation Caisson formula for "
            "d_st = 7 has not been supplied yet"
        )
