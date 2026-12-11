"""d_st=3 Round Baseplate, 4 ribs and 4 bolts.

Ported from python_calc ``calculation/baseplate/standard_3/round_4_rib_4_bolt.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from math import sqrt

from app.engine.domain.baseplate import BaseplateType, Round4Rib4BoltBaseplate

from .base import Standard3BaseplateTypeCalculator
from .models import (
    Standard3BaseplateCalculationInput,
    Standard3BaseplateCalculationResult,
)


@dataclass(frozen=True)
class Round4Rib4BoltGeometry:
    pole_diameter_at_base_mm: float
    bolt_to_center_l2_mm: float
    bolt_to_center_dt_mm: float
    bolt_to_rib_edge_l1_mm: float
    rib_edge_width_b1_mm: float
    rib_to_plate_edge_b2_mm: float
    plate_outer_radius_a_mm: float


class Round4Rib4BoltBaseplateCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.ROUND_4_RIB_4_BOLT

    def calculate(
        self,
        calculation_input: Standard3BaseplateCalculationInput,
    ) -> Standard3BaseplateCalculationResult:
        if not isinstance(calculation_input, Standard3BaseplateCalculationInput):
            raise TypeError("calculation_input must be Standard3BaseplateCalculationInput")
        value = calculation_input.baseplate
        if not isinstance(value, Round4Rib4BoltBaseplate):
            raise TypeError("baseplate must be Round4Rib4BoltBaseplate")
        if calculation_input.pole_diameter_at_base_mm is None:
            raise ValueError("pole_diameter_at_base_mm is required for Round Baseplate")
        pole_diameter = self._round(
            calculation_input.pole_diameter_at_base_mm,
            1,
        )
        if pole_diameter >= value.diameter_mm:
            raise ValueError("Pole diameter must be smaller than Baseplate diameter")
        moment = self._round(abs(calculation_input.max_combined_moment_nm), 1)
        l2 = self._round(
            value.pitch_circle_diameter_mm / (2.0 * sqrt(2.0)),
            1,
        )
        dt = l2
        l1 = self._round(
            value.pitch_circle_diameter_mm / 2.0
            - pole_diameter / (2.0 * sqrt(2.0)),
            1,
        )
        b1 = self._round(pole_diameter / sqrt(2.0), 1)
        b2 = self._round((value.diameter_mm - pole_diameter) / 2.0, 1)
        outer_radius = self._round(value.diameter_mm / 2.0, 1)
        if min(l1, l2, b1, b2, outer_radius) <= 0:
            raise ValueError("Round 4-rib Baseplate geometry is not valid")
        anchor = self._anchor_result(
            bolt_diameter_mm=value.bolt_diameter_mm,
            total_bolt_count=4,
            tension_side_bolt_count=2,
            concrete_strength_n_mm2=value.concrete_strength_n_mm2,
            tension_force_n=(
                moment
                * 1000.0
                / (2.0 * (dt + 0.61 * outer_radius))
            ),
        )
        denominator = b1 / l1**3 + 2.0 * b2 / l2**3
        plate_effect = self._round(
            (anchor.tension_force_per_bolt_n / l2**2) / denominator,
            1,
        )
        plate_check = self._plate_check(
            6.0 * plate_effect / value.plate_thickness_mm**2
        )
        geometry = Round4Rib4BoltGeometry(
            pole_diameter,
            l2,
            dt,
            l1,
            b1,
            b2,
            outer_radius,
        )
        return Standard3BaseplateCalculationResult(
            baseplate_name=value.name,
            baseplate_type=self.baseplate_type,
            baseplate_input=value,
            max_combined_moment_nm=moment,
            geometry=geometry,
            anchor_bolt=anchor,
            plate_bending_effect_value=plate_effect,
            plate_bending_effect_unit="N.m/m",
            plate_check=plate_check,
            overall_status=self._overall_status(anchor.tensile_check, plate_check),
        )
