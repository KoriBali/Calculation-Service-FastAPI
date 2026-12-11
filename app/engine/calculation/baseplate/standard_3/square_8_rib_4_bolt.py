"""d_st=3 Square Baseplate, 8 ribs and 4 bolts.

Ported from python_calc ``calculation/baseplate/standard_3/square_8_rib_4_bolt.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from math import radians, tan

from app.engine.domain.baseplate import BaseplateType, Square8Rib4BoltBaseplate

from .base import Standard3BaseplateTypeCalculator
from .models import (
    Standard3BaseplateCalculationInput,
    Standard3BaseplateCalculationResult,
)


@dataclass(frozen=True)
class Square8RibGeometry:
    distance_bolt_to_plate_side_mm: float
    tension_bolt_to_compression_edge_mm: float
    rib_distribution_h_mm: float
    rib_distribution_g_mm: float
    rib_angle_deg: float


def calculate_square_8_rib(
    calculator: Standard3BaseplateTypeCalculator,
    calculation_input: Standard3BaseplateCalculationInput,
    *,
    expected_input_type: type,
    total_bolt_count: int,
    tension_side_bolt_count: int,
) -> Standard3BaseplateCalculationResult:
    """Shared confirmed formula; bolt-side count differs by layout."""

    if not isinstance(calculation_input, Standard3BaseplateCalculationInput):
        raise TypeError("calculation_input must be Standard3BaseplateCalculationInput")
    value = calculation_input.baseplate
    if type(value) is not expected_input_type:
        raise TypeError(f"baseplate must be {expected_input_type.__name__}")
    moment = calculator._round(abs(calculation_input.max_combined_moment_nm), 1)
    lbs = calculator._round((value.width_mm - value.bolt_pitch_mm) / 2.0, 1)
    s_value = calculator._round(value.width_mm - lbs, 0)
    h_value = calculator._round(
        value.bolt_pitch_mm / 2.0
        - value.width_mm / 2.0 * tan(radians(value.rib_angle_deg / 2.0)),
        1,
    )
    g_value = calculator._round(h_value + lbs, 1)
    if h_value <= 0 or g_value <= 0 or s_value <= 0:
        raise ValueError("Square 8-rib Baseplate geometry is not valid")
    anchor = calculator._anchor_result(
        bolt_diameter_mm=value.bolt_diameter_mm,
        total_bolt_count=total_bolt_count,
        tension_side_bolt_count=tension_side_bolt_count,
        concrete_strength_n_mm2=value.concrete_strength_n_mm2,
        tension_force_n=(
            8.0
            * moment
            / (
                7.0
                * tension_side_bolt_count
                * (s_value / 1000.0)
            )
        ),
    )
    plate_effect = calculator._round(
        (anchor.tension_force_per_bolt_n / 2.0) * h_value / g_value,
        1,
    )
    plate_check = calculator._plate_check(
        6.0 * plate_effect / value.plate_thickness_mm**2
    )
    geometry = Square8RibGeometry(
        lbs,
        s_value,
        h_value,
        g_value,
        calculator._round(value.rib_angle_deg, 1),
    )
    return Standard3BaseplateCalculationResult(
        baseplate_name=value.name,
        baseplate_type=calculator.baseplate_type,
        baseplate_input=value,
        max_combined_moment_nm=moment,
        geometry=geometry,
        anchor_bolt=anchor,
        plate_bending_effect_value=plate_effect,
        plate_bending_effect_unit="N.m/m",
        plate_check=plate_check,
        overall_status=calculator._overall_status(
            anchor.tensile_check,
            plate_check,
        ),
    )


class Square8Rib4BoltBaseplateCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.SQUARE_8_RIB_4_BOLT

    def calculate(
        self,
        calculation_input: Standard3BaseplateCalculationInput,
    ) -> Standard3BaseplateCalculationResult:
        return calculate_square_8_rib(
            self,
            calculation_input,
            expected_input_type=Square8Rib4BoltBaseplate,
            total_bolt_count=4,
            tension_side_bolt_count=2,
        )
