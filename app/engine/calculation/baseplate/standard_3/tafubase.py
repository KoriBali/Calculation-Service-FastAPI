"""d_st=3 Tafubase calculation extension point.

Ported from python_calc ``calculation/baseplate/standard_3/tafubase.py`` (commit dc0913e).
"""

from typing import Any

from app.engine.domain.baseplate import BaseplateType

from .base import Standard3BaseplateTypeCalculator


class TafubaseCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.TAFUBASE

    def calculate(self, calculation_input: Any) -> Any:
        self._formula_not_supplied()
