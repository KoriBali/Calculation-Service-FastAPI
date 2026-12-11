"""VBA-compatible d_st=3 Smart Opening calculation.

Ported from python_calc ``calculation/opening_part/standard_3/smart.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from math import atan, cos, pi, sin, sqrt

from app.engine.calculation.rounding import DecimalRoundingPolicy
from app.engine.domain.opening_part import OpeningPartType

from .base import Standard3OpeningTypeCalculator


@dataclass(frozen=True)
class SmartOpeningPartInput:
    pole_diameter_mm: float
    pole_thickness_mm: float
    opening_width_mm: float
    flat_bar_thickness_mm: float
    flat_bar_length_mm: float
    flat_bar_distance_mm: float
    max_bending_moment_nm: float
    allowable_bending_n_mm2: float


@dataclass(frozen=True)
class SmartOpeningPartGeometry:
    outer_radius_mm: float
    inner_radius_mm: float
    flat_bar_crossing_x_mm: float
    upper_flat_bar_crossing_y_mm: float
    lower_flat_bar_crossing_y_mm: float
    opening_half_angle_rad: float
    pole_after_cut_centroid_x_mm: float
    flat_bar_centroid_x_mm: float
    upper_flat_bar_centroid_y_mm: float
    lower_flat_bar_centroid_y_mm: float
    pole_after_cut_area_mm2: float
    flat_bar_area_mm2: float
    combined_centroid_x_mm: float
    distance_to_flat_bar_edge_mm: float
    distance_to_pole_edge_mm: float


@dataclass(frozen=True)
class SmartOpeningPartSectionProperties:
    outer_distance_x_mm: float
    outer_distance_y1_mm: float
    outer_distance_y2_mm: float
    moment_of_inertia_x_cm4: float
    moment_of_inertia_y_cm4: float
    section_modulus_zx_cm3: float
    section_modulus_zy1_cm3: float
    section_modulus_zy2_cm3: float
    governing_section_modulus_cm3: float
    governing_section_modulus_name: str


@dataclass(frozen=True)
class SmartOpeningPartResult:
    calculation_input: SmartOpeningPartInput
    geometry: SmartOpeningPartGeometry
    section_properties: SmartOpeningPartSectionProperties
    bending_stress_n_mm2: float
    allowable_bending_n_mm2: float
    safety_factor: float
    status: str


class SmartOpeningPartCalculator(Standard3OpeningTypeCalculator):
    """Translate the confirmed Smart Opening VBA calculation."""

    def __init__(self) -> None:
        self._decimal = DecimalRoundingPolicy()

    @property
    def opening_type(self) -> OpeningPartType:
        return OpeningPartType.SMART

    def calculate(
        self,
        calculation_input: SmartOpeningPartInput,
    ) -> SmartOpeningPartResult:
        if not isinstance(calculation_input, SmartOpeningPartInput):
            raise TypeError("calculation_input must be SmartOpeningPartInput")
        self._validate(calculation_input)
        value = calculation_input
        radius = self._round(value.pole_diameter_mm / 2.0, 2)
        inner_radius = self._round(radius - value.pole_thickness_mm, 2)
        upper_y = (
            value.flat_bar_distance_mm
            - 2.0 * value.flat_bar_thickness_mm
        ) / 2.0
        lower_y = -upper_y
        crossing_radicand = radius**2 - upper_y**2
        opening_radicand = 4.0 * inner_radius**2 - value.opening_width_mm**2
        if crossing_radicand <= 0:
            raise ValueError("Flat-bar position must intersect the outer Pole")
        if opening_radicand <= 0:
            raise ValueError("Opening width must be smaller than inner Pole diameter")
        crossing_x = -sqrt(crossing_radicand)
        angle = atan(value.opening_width_mm / sqrt(opening_radicand))
        pole_centroid_x = (
            2.0 * (radius**3 - inner_radius**3) * sin(angle)
            / (3.0 * (pi - angle) * (radius**2 - inner_radius**2))
        )
        flat_bar_centroid_x = crossing_x - value.flat_bar_length_mm / 2.0
        upper_centroid_y = upper_y + value.flat_bar_thickness_mm / 2.0
        lower_centroid_y = lower_y - value.flat_bar_thickness_mm / 2.0
        pole_area = (pi - angle) * (radius**2 - inner_radius**2)
        flat_bar_area = value.flat_bar_thickness_mm * value.flat_bar_length_mm
        combined_centroid_x = (
            2.0 * flat_bar_area * flat_bar_centroid_x
            + pole_area * pole_centroid_x
        ) / (2.0 * flat_bar_area + pole_area)
        distance_to_flat_bar_edge = (
            crossing_x - value.flat_bar_length_mm - combined_centroid_x
        )
        distance_to_pole_edge = radius - combined_centroid_x

        pole_ix = self._round(
            ((radius / 10.0) ** 4 - (inner_radius / 10.0) ** 4)
            * (pi - angle + sin(angle) * cos(angle))
            / 4.0,
            2,
        )
        pole_iy = (
            ((radius / 10.0) ** 4 - (inner_radius / 10.0) ** 4)
            * (pi - angle - sin(angle) * cos(angle))
            / 4.0
            - 4.0
            * ((radius / 10.0) ** 3 - (inner_radius / 10.0) ** 3) ** 2
            * sin(angle) ** 2
            / (
                9.0
                * (pi - angle)
                * ((radius / 10.0) ** 2 - (inner_radius / 10.0) ** 2)
            )
        )
        flat_bar_ix = (
            (value.flat_bar_length_mm / 10.0)
            * (value.flat_bar_thickness_mm / 10.0) ** 3
            / 12.0
        )
        flat_bar_iy = (
            (value.flat_bar_thickness_mm / 10.0)
            * (value.flat_bar_length_mm / 10.0) ** 3
            / 12.0
        )
        combined_ix_raw = pole_ix + 2.0 * (
            flat_bar_ix / 10.0
            + (flat_bar_area / 100.0) * (upper_centroid_y / 10.0) ** 2
        )
        combined_iy_raw = (
            pole_iy
            + (pole_area / 100.0)
            * (pole_centroid_x / 10.0 - combined_centroid_x / 10.0) ** 2
            + 2.0
            * (
                flat_bar_iy
                + (flat_bar_area / 100.0)
                * (flat_bar_centroid_x / 10.0 - combined_centroid_x / 10.0) ** 2
            )
        )

        # Updated VBA convention: Y1 is the far flat-bar edge and Y2 is the
        # outer Pole edge. This ordering must not be reversed.
        ex_cm = abs(radius / 10.0)
        ey1_cm = abs(distance_to_flat_bar_edge / 10.0)
        ey2_cm = abs(distance_to_pole_edge / 10.0)
        combined_ix = self._round(combined_ix_raw, 2)
        combined_iy = self._round(combined_iy_raw, 2)
        # VBA keeps the combined inertia at full precision for the next
        # calculation; two decimals are the stored/report values only.
        zx = self._round(combined_ix_raw / ex_cm, 2)
        zy1 = self._round(combined_iy_raw / ey1_cm, 2)
        zy2 = self._round(combined_iy_raw / ey2_cm, 2)
        candidates = {"Zx": zx, "Zy1": zy1, "Zy2": zy2}
        governing_name = min(candidates, key=candidates.get)
        governing = candidates[governing_name]
        stress = self._round(value.max_bending_moment_nm / governing, 1)
        safety_factor = self._round(
            stress / value.allowable_bending_n_mm2,
            3,
        )
        geometry = SmartOpeningPartGeometry(
            radius,
            inner_radius,
            crossing_x,
            upper_y,
            lower_y,
            angle,
            pole_centroid_x,
            flat_bar_centroid_x,
            upper_centroid_y,
            lower_centroid_y,
            pole_area,
            flat_bar_area,
            combined_centroid_x,
            distance_to_flat_bar_edge,
            distance_to_pole_edge,
        )
        section = SmartOpeningPartSectionProperties(
            outer_distance_x_mm=self._round(ex_cm * 10.0, 2),
            outer_distance_y1_mm=self._round(ey1_cm * 10.0, 2),
            outer_distance_y2_mm=self._round(ey2_cm * 10.0, 2),
            moment_of_inertia_x_cm4=combined_ix,
            moment_of_inertia_y_cm4=combined_iy,
            section_modulus_zx_cm3=zx,
            section_modulus_zy1_cm3=zy1,
            section_modulus_zy2_cm3=zy2,
            governing_section_modulus_cm3=governing,
            governing_section_modulus_name=governing_name,
        )
        return SmartOpeningPartResult(
            calculation_input=value,
            geometry=geometry,
            section_properties=section,
            bending_stress_n_mm2=stress,
            allowable_bending_n_mm2=value.allowable_bending_n_mm2,
            safety_factor=safety_factor,
            status="O.K" if safety_factor <= 1.0 else "N.G",
        )

    def _validate(self, value: SmartOpeningPartInput) -> None:
        positive = {
            "pole_diameter_mm": value.pole_diameter_mm,
            "pole_thickness_mm": value.pole_thickness_mm,
            "opening_width_mm": value.opening_width_mm,
            "flat_bar_thickness_mm": value.flat_bar_thickness_mm,
            "flat_bar_length_mm": value.flat_bar_length_mm,
            "flat_bar_distance_mm": value.flat_bar_distance_mm,
            "allowable_bending_n_mm2": value.allowable_bending_n_mm2,
        }
        for field_name, number in positive.items():
            if number <= 0:
                raise ValueError(f"{field_name} must be greater than zero")
        if value.max_bending_moment_nm < 0:
            raise ValueError("max_bending_moment_nm cannot be negative")
        if value.pole_thickness_mm * 2.0 >= value.pole_diameter_mm:
            raise ValueError("Pole thickness must be smaller than Pole radius")
        if value.flat_bar_distance_mm <= 2.0 * value.flat_bar_thickness_mm:
            raise ValueError(
                "flat_bar_distance_mm must exceed twice flat_bar_thickness_mm"
            )

    def _round(self, value: float, digits: int) -> float:
        return self._decimal.apply(value, digits)

