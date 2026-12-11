"""Shared contract for one d_st=3 Opening Part type.

Ported from python_calc ``calculation/opening_part/standard_3/base.py`` (commit dc0913e).
"""

from abc import ABC, abstractmethod
from typing import Any

from app.engine.domain.opening_part import OpeningPartType


class Standard3OpeningTypeCalculator(ABC):
    """Implement one confirmed d_st=3 Opening Part engineering method."""

    @property
    @abstractmethod
    def opening_type(self) -> OpeningPartType:
        """Return the Opening Part type handled by this calculator."""

    @abstractmethod
    def calculate(self, calculation_input: Any) -> Any:
        """Return a result after the type-specific formula is supplied."""

    def _formula_not_supplied(self) -> None:
        raise NotImplementedError(
            f"{self.opening_type.value} Opening Part formula for d_st = 3 "
            "has not been supplied yet"
        )

