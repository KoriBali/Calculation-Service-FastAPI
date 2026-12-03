"""d_st=3 Smart Opening calculation.

Ported from python_calc ``calculation/opening_part/standard_3/smart.py`` (commit b6ca120).
"""

from typing import Any

from app.engine.domain.opening_part import OpeningPartType

from .base import Standard3OpeningTypeCalculator


class SmartOpeningPartCalculator(Standard3OpeningTypeCalculator):
    """Formula extension point for Smart Opening."""

    @property
    def opening_type(self) -> OpeningPartType:
        return OpeningPartType.SMART

    def calculate(self, calculation_input: Any) -> Any:
        self._formula_not_supplied()

