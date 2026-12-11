"""d_st=3 N Base calculation extension point.

Ported from python_calc ``calculation/baseplate/standard_3/n_base.py`` (commit dc0913e).
"""

from typing import Any

from app.engine.domain.baseplate import BaseplateType

from .base import Standard3BaseplateTypeCalculator


class NBaseCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.N_BASE

    def calculate(self, calculation_input: Any) -> Any:
        self._formula_not_supplied()
