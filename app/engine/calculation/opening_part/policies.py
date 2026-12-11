"""Opening Part policy skeletons selected by design standard.

Ported from python_calc ``calculation/opening_part/policies.py`` (commit dc0913e).
"""

from typing import Any

from app.engine.domain.opening_part import OpeningPartType
from app.engine.domain.standards.codes import DesignStandardCode

from .base import OpeningPartMethodStatus, OpeningPartPolicy
from .standard_3 import (
    BoxTypeOpeningPartCalculator,
    BoxTypeOpeningPartInput,
    RTypeOpeningPartCalculator,
    RTypeOpeningPartInput,
    SmartOpeningPartCalculator,
    SmartOpeningPartInput,
    Standard3OpeningTypeCalculator,
    StressReliefOpeningPartCalculator,
    TotsuresuOpeningPartCalculator,
)


class Standard3OpeningPartPolicy(OpeningPartPolicy):
    """Dedicated d_st=3 extension point awaiting confirmed formulas."""

    def __init__(self) -> None:
        calculators = (
            BoxTypeOpeningPartCalculator(),
            RTypeOpeningPartCalculator(),
            SmartOpeningPartCalculator(),
            TotsuresuOpeningPartCalculator(),
            StressReliefOpeningPartCalculator(),
        )
        self._calculators = {
            calculator.opening_type: calculator for calculator in calculators
        }

    @property
    def design_standard_code(self) -> DesignStandardCode:
        return DesignStandardCode.OLD_LIGHTING_POLE

    @property
    def status(self) -> OpeningPartMethodStatus:
        return OpeningPartMethodStatus.PARTIALLY_IMPLEMENTED

    def calculator_for(
        self,
        opening_type: OpeningPartType | str,
    ) -> Standard3OpeningTypeCalculator:
        """Return the dedicated implementation point for one opening type."""

        return self._calculators[OpeningPartType(opening_type)]

    def calculate(self, calculation_input: Any) -> Any:
        if isinstance(calculation_input, BoxTypeOpeningPartInput):
            return self.calculator_for(OpeningPartType.BOX).calculate(
                calculation_input
            )
        if isinstance(calculation_input, RTypeOpeningPartInput):
            return self.calculator_for(OpeningPartType.R_TYPE).calculate(
                calculation_input
            )
        if isinstance(calculation_input, SmartOpeningPartInput):
            return self.calculator_for(OpeningPartType.SMART).calculate(
                calculation_input
            )
        raise NotImplementedError(
            "Only Box Type, R-Type, and Smart Opening formulas are implemented for "
            "d_st = 3"
        )


class UnconfiguredOpeningPartPolicy(OpeningPartPolicy):
    """Explicit placeholder; never substitutes another standard's method."""

    def __init__(self, design_standard_code: DesignStandardCode) -> None:
        self._design_standard_code = DesignStandardCode(design_standard_code)

    @property
    def design_standard_code(self) -> DesignStandardCode:
        return self._design_standard_code

    @property
    def status(self) -> OpeningPartMethodStatus:
        return OpeningPartMethodStatus.NOT_CONFIGURED

    def calculate(self, calculation_input: Any) -> Any:
        raise NotImplementedError(
            "Opening Part calculation has not been configured for "
            f"d_st = {int(self.design_standard_code)}"
        )


def opening_part_policy_for(
    design_standard: int | DesignStandardCode,
) -> OpeningPartPolicy:
    """Return an explicit policy without a cross-standard fallback."""

    standard = DesignStandardCode(design_standard)
    if standard is DesignStandardCode.OLD_LIGHTING_POLE:
        return Standard3OpeningPartPolicy()
    return UnconfiguredOpeningPartPolicy(standard)

