"""d_st=3 Square Baseplate, 4 ribs and 4 bolts.

Ported from python_calc ``calculation/baseplate/standard_3/square_4_rib_4_bolt.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from math import sqrt

from app.engine.domain.baseplate import BaseplateType, Square4Rib4BoltBaseplate

from .base import Standard3BaseplateTypeCalculator
from .models import (
    Standard3BaseplateCalculationInput,
    Standard3BaseplateCalculationResult,
)


@dataclass(frozen=True)
class Square4Rib4BoltGeometry:
    distance_bolt_to_plate_side_mm: float
    tension_bolt_to_compression_edge_mm: float
    plate_lever_arm_l1_mm: float
    effective_width_b1_mm: float
    diagonal_width_b2_mm: float


class Square4Rib4BoltBaseplateCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.SQUARE_4_RIB_4_BOLT

    def calculate(
        self,
        calculation_input: Standard3BaseplateCalculationInput,
    ) -> Standard3BaseplateCalculationResult:
        if not isinstance(calculation_input, Standard3BaseplateCalculationInput):
            raise TypeError("calculation_input must be Standard3BaseplateCalculationInput")
        value = calculation_input.baseplate
        if not isinstance(value, Square4Rib4BoltBaseplate):
            raise TypeError("baseplate must be Square4Rib4BoltBaseplate")
        moment = self._round(abs(calculation_input.max_combined_moment_nm), 1)
        lbs = self._round((value.width_mm - value.bolt_pitch_mm) / 2.0, 1)
        s_value = self._round(value.width_mm - lbs, 0)
        l1 = self._round(
            value.width_mm / 2.0 / sqrt(2.0) - lbs * sqrt(2.0),
            1,
        )
        b1 = self._round(2.0 * lbs * sqrt(2.0), 1)
        b2 = self._round(value.width_mm / sqrt(2.0), 1)
        if l1 <= 0 or b1 <= 0 or s_value <= 0:
            raise ValueError("Square 4-rib Baseplate geometry is not valid")
        anchor = self._anchor_result(
            bolt_diameter_mm=value.bolt_diameter_mm,
            total_bolt_count=4,
            tension_side_bolt_count=2,
            concrete_strength_n_mm2=value.concrete_strength_n_mm2,
            tension_force_n=(
                8.0 * moment / (7.0 * 2.0 * (s_value / 1000.0))
            ),
        )
        plate_moment_nmm = self._round(
            anchor.tension_force_per_bolt_n * l1,
            1,
        )
        plate_check = self._plate_check(
            6.0
            * plate_moment_nmm
            / (b1 * value.plate_thickness_mm**2)
        )
        geometry = Square4Rib4BoltGeometry(lbs, s_value, l1, b1, b2)
        return Standard3BaseplateCalculationResult(
            baseplate_name=value.name,
            baseplate_type=self.baseplate_type,
            baseplate_input=value,
            max_combined_moment_nm=moment,
            geometry=geometry,
            anchor_bolt=anchor,
            plate_bending_effect_value=plate_moment_nmm,
            plate_bending_effect_unit="N.mm",
            plate_check=plate_check,
            overall_status=self._overall_status(anchor.tensile_check, plate_check),
        )
