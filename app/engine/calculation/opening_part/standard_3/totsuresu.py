"""d_st=3 Totsuresu Opening calculation.

Ported from python_calc ``calculation/opening_part/standard_3/totsuresu.py`` (commit b6ca120).
"""

from typing import Any

from app.engine.domain.opening_part import OpeningPartType

from .base import Standard3OpeningTypeCalculator


class TotsuresuOpeningPartCalculator(Standard3OpeningTypeCalculator):
    """Formula extension point for Totsuresu Opening."""

    @property
    def opening_type(self) -> OpeningPartType:
        return OpeningPartType.TOTSURESU

    def calculate(self, calculation_input: Any) -> Any:
        self._formula_not_supplied()

