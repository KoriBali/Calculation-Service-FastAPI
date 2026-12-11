"""d_st=3 Stress Relief Opening calculation.

Ported from python_calc ``calculation/opening_part/standard_3/stress_relief.py`` (commit dc0913e).
"""

from typing import Any

from app.engine.domain.opening_part import OpeningPartType

from .base import Standard3OpeningTypeCalculator


class StressReliefOpeningPartCalculator(Standard3OpeningTypeCalculator):
    """Formula extension point for Stress Relief Opening."""

    @property
    def opening_type(self) -> OpeningPartType:
        return OpeningPartType.STRESS_RELIEF

    def calculate(self, calculation_input: Any) -> Any:
        self._formula_not_supplied()

