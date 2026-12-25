"""Foundation Caisson policies selected explicitly by design standard.

Ported from python_calc ``calculation/foundation_caisson/policies.py`` (commit f247ef0).
"""

from typing import Any

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.foundation_caisson import FoundationCaissonType
from app.engine.domain.standards.codes import DesignStandardCode

from .base import FoundationCaissonMethodStatus, FoundationCaissonPolicy
from .standard_3 import (
    Standard3FoundationCaissonTypeCalculator,
    Standard3RoundFoundationCaissonCalculator,
    Standard3SquareFoundationCaissonCalculator,
)
from .standard_7 import (
    NewJILFoundationCaissonTypeCalculator,
    NewJILRoundFoundationCaissonCalculator,
    NewJILSquareFoundationCaissonCalculator,
)


class Standard3FoundationCaissonPolicy(FoundationCaissonPolicy):
    """Route d_st=3 Caisson input to its shape-specific calculator."""

    def __init__(self, rounding_policy: RoundingPolicy) -> None:
        self._rounding_policy = rounding_policy
        calculators = (
            Standard3RoundFoundationCaissonCalculator(rounding_policy),
            Standard3SquareFoundationCaissonCalculator(rounding_policy),
        )
        self._calculators = {
            calculator.caisson_type: calculator for calculator in calculators
        }

    @property
    def design_standard_code(self) -> DesignStandardCode:
        return DesignStandardCode.OLD_LIGHTING_POLE

    @property
    def status(self) -> FoundationCaissonMethodStatus:
        return FoundationCaissonMethodStatus.IMPLEMENTED

    @property
    def rounding_policy(self) -> RoundingPolicy:
        return self._rounding_policy

    def calculator_for(
        self,
        caisson_type: FoundationCaissonType | str,
    ) -> Standard3FoundationCaissonTypeCalculator:
        return self._calculators[FoundationCaissonType(caisson_type)]

    def calculate(self, calculation_input: Any) -> Any:
        return self.calculator_for(calculation_input.caisson_type).calculate(
            calculation_input
        )

    def recommend(self, calculation_input: Any) -> Any:
        """Return recommended d_st=3 dimensions for the same shape."""

        return self.calculator_for(calculation_input.caisson_type).recommend(
            calculation_input
        )


class NewJILFoundationCaissonPolicy(FoundationCaissonPolicy):
    """Significant-figure d_st=7 router; formulas remain deferred."""

    def __init__(self, rounding_policy: RoundingPolicy) -> None:
        self._rounding_policy = rounding_policy
        calculators = (
            NewJILRoundFoundationCaissonCalculator(rounding_policy),
            NewJILSquareFoundationCaissonCalculator(rounding_policy),
        )
        self._calculators = {
            calculator.caisson_type: calculator for calculator in calculators
        }

    @property
    def design_standard_code(self) -> DesignStandardCode:
        return DesignStandardCode.NEW_JIL

    @property
    def status(self) -> FoundationCaissonMethodStatus:
        return FoundationCaissonMethodStatus.AWAITING_FORMULA

    @property
    def rounding_policy(self) -> RoundingPolicy:
        return self._rounding_policy

    def calculator_for(
        self,
        caisson_type: FoundationCaissonType | str,
    ) -> NewJILFoundationCaissonTypeCalculator:
        return self._calculators[FoundationCaissonType(caisson_type)]

    def calculate(self, calculation_input: Any) -> Any:
        raise NotImplementedError(
            "Foundation Caisson calculation for d_st = 7 is awaiting "
            "confirmed engineering formulas"
        )


class UnconfiguredFoundationCaissonPolicy(FoundationCaissonPolicy):
    """Placeholder for a standard not yet enabled for Foundation Caisson."""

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
    def status(self) -> FoundationCaissonMethodStatus:
        return FoundationCaissonMethodStatus.NOT_CONFIGURED

    @property
    def rounding_policy(self) -> RoundingPolicy:
        return self._rounding_policy

    def calculate(self, calculation_input: Any) -> Any:
        raise NotImplementedError(
            "Foundation Caisson calculation has not been configured for "
            f"d_st = {int(self.design_standard_code)}"
        )


def foundation_caisson_policy_for(
    design_standard: int | DesignStandardCode,
    *,
    rounding_policy: RoundingPolicy,
) -> FoundationCaissonPolicy:
    """Select a policy without borrowing formulas from another standard."""

    standard = DesignStandardCode(design_standard)
    if standard is DesignStandardCode.OLD_LIGHTING_POLE:
        return Standard3FoundationCaissonPolicy(rounding_policy)
    if standard is DesignStandardCode.NEW_JIL:
        return NewJILFoundationCaissonPolicy(rounding_policy)
    return UnconfiguredFoundationCaissonPolicy(standard, rounding_policy)
