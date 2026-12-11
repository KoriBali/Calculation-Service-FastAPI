"""Shared contract for one d_st=3 Baseplate type.

Ported from python_calc ``calculation/baseplate/standard_3/base.py`` (commit dc0913e).
"""

from abc import ABC, abstractmethod
from typing import Any

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.baseplate import BaseplateType

from .models import (
    AnchorBoltCalculationResult,
    BaseplateStressCheck,
)


_PI_VBA = 3.141592654
_ANCHOR_ALLOWABLE_TENSILE_N_MM2 = 180.0
_PLATE_ALLOWABLE_BENDING_N_MM2 = 235.0


class Standard3BaseplateTypeCalculator(ABC):
    """Extension point for one confirmed d_st=3 Baseplate formula."""

    def __init__(self, rounding_policy: RoundingPolicy) -> None:
        self.rounding_policy = rounding_policy

    @property
    @abstractmethod
    def baseplate_type(self) -> BaseplateType:
        """Return the Baseplate type handled by this calculator."""

    @abstractmethod
    def calculate(self, calculation_input: Any) -> Any:
        """Run the type-specific formula after it is supplied."""

    def _formula_not_supplied(self) -> None:
        raise NotImplementedError(
            f"{self.baseplate_type.value} Baseplate formula for d_st = 3 "
            "has not been supplied yet"
        )

    def _round(self, value: float, digits: int = 1) -> float:
        return self.rounding_policy.apply(value, digits)

    def _stress_check(
        self,
        stress_n_mm2: float,
        allowable_stress_n_mm2: float,
    ) -> BaseplateStressCheck:
        stress = self._round(stress_n_mm2, 1)
        utilization = self._round(stress / allowable_stress_n_mm2, 3)
        return BaseplateStressCheck(
            stress_n_mm2=stress,
            allowable_stress_n_mm2=allowable_stress_n_mm2,
            utilization_ratio=utilization,
            status="O.K" if utilization < 1.0 else "N.G",
        )

    def _anchor_result(
        self,
        *,
        bolt_diameter_mm: float,
        total_bolt_count: int,
        tension_side_bolt_count: int,
        concrete_strength_n_mm2: float,
        tension_force_n: float,
    ) -> AnchorBoltCalculationResult:
        area = self._round(
            _PI_VBA * (bolt_diameter_mm / 10.0) ** 2 / 4.0,
            2,
        )
        tension = self._round(tension_force_n, 1)
        tensile_check = self._stress_check(tension / (area * 100.0), 180.0)
        adhesion = self._round(
            6.0 * concrete_strength_n_mm2 * 1.5 / 100.0,
            2,
        )
        calculated_length = self._round(
            tension / (_PI_VBA * bolt_diameter_mm * adhesion),
            1,
        )
        minimum_20d = self._round(20.0 * bolt_diameter_mm, 1)
        return AnchorBoltCalculationResult(
            total_bolt_count=total_bolt_count,
            tension_side_bolt_count=tension_side_bolt_count,
            cross_section_area_per_bolt_cm2=area,
            tension_force_per_bolt_n=tension,
            tensile_check=tensile_check,
            allowable_adhesion_stress_n_mm2=adhesion,
            calculated_adhesion_length_mm=calculated_length,
            minimum_20d_length_mm=minimum_20d,
            required_minimum_anchor_length_mm=max(
                calculated_length,
                minimum_20d,
            ),
        )

    def _plate_check(self, bending_stress_n_mm2: float) -> BaseplateStressCheck:
        return self._stress_check(
            bending_stress_n_mm2,
            _PLATE_ALLOWABLE_BENDING_N_MM2,
        )

    @staticmethod
    def _overall_status(
        anchor_check: BaseplateStressCheck,
        plate_check: BaseplateStressCheck,
    ) -> str:
        return (
            "O.K"
            if anchor_check.status == "O.K" and plate_check.status == "O.K"
            else "N.G"
        )
