"""Baseplate policies selected by design standard.

Ported from python_calc ``calculation/baseplate/policies.py`` (commit dc0913e).
"""

from typing import Any

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.baseplate import BaseplateType
from app.engine.domain.baseplate import (
    Round4Rib4BoltBaseplate,
    Square4Rib4BoltBaseplate,
    Square8Rib4BoltBaseplate,
    Square8Rib8BoltBaseplate,
)
from app.engine.domain.standards.codes import DesignStandardCode

from .base import BaseplateMethodStatus, BaseplatePolicy
from .standard_3 import (
    NBaseCalculator,
    Round4Rib4BoltBaseplateCalculator,
    Square4Rib4BoltBaseplateCalculator,
    Square8Rib4BoltBaseplateCalculator,
    Square8Rib8BoltBaseplateCalculator,
    Standard3BaseplateTypeCalculator,
    Standard3BaseplateCalculationInput,
    StrongbaseCalculator,
    TafubaseCalculator,
)


class Standard3BaseplatePolicy(BaseplatePolicy):
    """d_st=3 router whose seven formulas are intentionally pending."""

    def __init__(self, rounding_policy: RoundingPolicy) -> None:
        self._rounding_policy = rounding_policy
        calculators = (
            Square4Rib4BoltBaseplateCalculator(rounding_policy),
            Square8Rib4BoltBaseplateCalculator(rounding_policy),
            Square8Rib8BoltBaseplateCalculator(rounding_policy),
            Round4Rib4BoltBaseplateCalculator(rounding_policy),
            TafubaseCalculator(rounding_policy),
            StrongbaseCalculator(rounding_policy),
            NBaseCalculator(rounding_policy),
        )
        self._calculators = {
            calculator.baseplate_type: calculator for calculator in calculators
        }

    @property
    def design_standard_code(self) -> DesignStandardCode:
        return DesignStandardCode.OLD_LIGHTING_POLE

    @property
    def status(self) -> BaseplateMethodStatus:
        return BaseplateMethodStatus.PARTIALLY_IMPLEMENTED

    @property
    def rounding_policy(self) -> RoundingPolicy:
        return self._rounding_policy

    def calculator_for(
        self,
        baseplate_type: BaseplateType | str,
    ) -> Standard3BaseplateTypeCalculator:
        """Return the dedicated formula location for one Baseplate type."""

        return self._calculators[BaseplateType(baseplate_type)]

    def calculate(self, calculation_input: Any) -> Any:
        if not isinstance(calculation_input, Standard3BaseplateCalculationInput):
            raise TypeError(
                "calculation_input must be Standard3BaseplateCalculationInput"
            )
        routes = (
            (Square8Rib8BoltBaseplate, BaseplateType.SQUARE_8_RIB_8_BOLT),
            (Square8Rib4BoltBaseplate, BaseplateType.SQUARE_8_RIB_4_BOLT),
            (Square4Rib4BoltBaseplate, BaseplateType.SQUARE_4_RIB_4_BOLT),
            (Round4Rib4BoltBaseplate, BaseplateType.ROUND_4_RIB_4_BOLT),
        )
        for input_type, baseplate_type in routes:
            if isinstance(calculation_input.baseplate, input_type):
                return self.calculator_for(baseplate_type).calculate(
                    calculation_input
                )
        raise NotImplementedError(
            "This d_st = 3 Baseplate formula has not been supplied yet"
        )


class UnconfiguredBaseplatePolicy(BaseplatePolicy):
    """Explicit placeholder; never borrows another standard's method."""

    def __init__(
        self,
        design_standard_code: DesignStandardCode,
        rounding_policy: RoundingPolicy,
    ) -> None:
        self._design_standard_code = DesignStandardCode(design_standard_code)
        self._rounding_policy = rounding_policy

    @property
    def design_standard_code(self) -> DesignStandardCode:
        return self._design_standard_code

    @property
    def status(self) -> BaseplateMethodStatus:
        return BaseplateMethodStatus.NOT_CONFIGURED

    @property
    def rounding_policy(self) -> RoundingPolicy:
        return self._rounding_policy

    def calculate(self, calculation_input: Any) -> Any:
        raise NotImplementedError(
            "Baseplate calculation has not been configured for "
            f"d_st = {int(self.design_standard_code)}"
        )


def baseplate_policy_for(
    design_standard: int | DesignStandardCode,
    *,
    rounding_policy: RoundingPolicy,
) -> BaseplatePolicy:
    """Return a standard-owned Baseplate policy without fallback."""

    standard = DesignStandardCode(design_standard)
    if standard is DesignStandardCode.OLD_LIGHTING_POLE:
        return Standard3BaseplatePolicy(rounding_policy)
    return UnconfiguredBaseplatePolicy(standard, rounding_policy)
