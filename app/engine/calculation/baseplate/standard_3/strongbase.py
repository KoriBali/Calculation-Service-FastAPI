"""d_st=3 Strongbase calculation extension point.

Ported from python_calc ``calculation/baseplate/standard_3/strongbase.py`` (commit dc0913e).
"""

from typing import Any

from app.engine.domain.baseplate import BaseplateType

from .base import Standard3BaseplateTypeCalculator


class StrongbaseCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.STRONGBASE

    def calculate(self, calculation_input: Any) -> Any:
        self._formula_not_supplied()
