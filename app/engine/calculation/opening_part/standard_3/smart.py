"""VBA-compatible d_st=3 Smart Opening calculation.

Ported from python_calc ``calculation/opening_part/standard_3/smart.py`` (commit 1023882).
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
    """Calculate a d_st=3 Smart Opening using the confirmed VBA sequence.

    The public input and result objects intentionally mirror the existing API.
    Private helpers separate geometry, section properties, and strength so the
    engineering sequence can be reviewed one stage at a time.
    """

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
        geometry = self._calculate_geometry(calculation_input)
        section_properties = self._calculate_section_properties(
            calculation_input,
            geometry,
        )
        return self._calculate_strength(
            calculation_input,
            geometry,
            section_properties,
        )

    def _calculate_geometry(
        self,
        value: SmartOpeningPartInput,
    ) -> SmartOpeningPartGeometry:
        """Locate the cut Pole and both flat bars about the new centroid."""

        outer_radius_mm = self._round(value.pole_diameter_mm / 2.0, 2)
        inner_radius_mm = self._round(
            outer_radius_mm - value.pole_thickness_mm,
            2,
        )
        upper_flat_bar_crossing_y_mm = (
            value.flat_bar_distance_mm - 2.0 * value.flat_bar_thickness_mm
        ) / 2.0
        lower_flat_bar_crossing_y_mm = -upper_flat_bar_crossing_y_mm

        crossing_radicand = (
            outer_radius_mm**2 - upper_flat_bar_crossing_y_mm**2
        )
        opening_radicand = (
            4.0 * inner_radius_mm**2 - value.opening_width_mm**2
        )
        if crossing_radicand <= 0:
            raise ValueError("Flat-bar position must intersect the outer Pole")
        if opening_radicand <= 0:
            raise ValueError("Opening width must be smaller than inner Pole diameter")

        flat_bar_crossing_x_mm = -sqrt(crossing_radicand)
        opening_half_angle_rad = atan(
            value.opening_width_mm / sqrt(opening_radicand)
        )
        pole_after_cut_centroid_x_mm = (
            2.0
            * (outer_radius_mm**3 - inner_radius_mm**3)
            * sin(opening_half_angle_rad)
            / (
                3.0
                * (pi - opening_half_angle_rad)
                * (outer_radius_mm**2 - inner_radius_mm**2)
            )
        )
        flat_bar_centroid_x_mm = (
            flat_bar_crossing_x_mm - value.flat_bar_length_mm / 2.0
        )
        upper_flat_bar_centroid_y_mm = (
            upper_flat_bar_crossing_y_mm
            + value.flat_bar_thickness_mm / 2.0
        )
        lower_flat_bar_centroid_y_mm = (
            lower_flat_bar_crossing_y_mm
            - value.flat_bar_thickness_mm / 2.0
        )
        pole_after_cut_area_mm2 = (
            (pi - opening_half_angle_rad)
            * (outer_radius_mm**2 - inner_radius_mm**2)
        )
        flat_bar_area_mm2 = (
            value.flat_bar_thickness_mm * value.flat_bar_length_mm
        )
        combined_centroid_x_mm = (
            2.0 * flat_bar_area_mm2 * flat_bar_centroid_x_mm
            + pole_after_cut_area_mm2 * pole_after_cut_centroid_x_mm
        ) / (2.0 * flat_bar_area_mm2 + pole_after_cut_area_mm2)

        return SmartOpeningPartGeometry(
            outer_radius_mm=outer_radius_mm,
            inner_radius_mm=inner_radius_mm,
            flat_bar_crossing_x_mm=flat_bar_crossing_x_mm,
            upper_flat_bar_crossing_y_mm=upper_flat_bar_crossing_y_mm,
            lower_flat_bar_crossing_y_mm=lower_flat_bar_crossing_y_mm,
            opening_half_angle_rad=opening_half_angle_rad,
            pole_after_cut_centroid_x_mm=pole_after_cut_centroid_x_mm,
            flat_bar_centroid_x_mm=flat_bar_centroid_x_mm,
            upper_flat_bar_centroid_y_mm=upper_flat_bar_centroid_y_mm,
            lower_flat_bar_centroid_y_mm=lower_flat_bar_centroid_y_mm,
            pole_after_cut_area_mm2=pole_after_cut_area_mm2,
            flat_bar_area_mm2=flat_bar_area_mm2,
            combined_centroid_x_mm=combined_centroid_x_mm,
            distance_to_flat_bar_edge_mm=(
                flat_bar_crossing_x_mm
                - value.flat_bar_length_mm
                - combined_centroid_x_mm
            ),
            distance_to_pole_edge_mm=(
                outer_radius_mm - combined_centroid_x_mm
            ),
        )

    def _calculate_section_properties(
        self,
        value: SmartOpeningPartInput,
        geometry: SmartOpeningPartGeometry,
    ) -> SmartOpeningPartSectionProperties:
        """Calculate Ix, Iy and the three candidate section moduli."""

        outer_radius_cm = geometry.outer_radius_mm / 10.0
        inner_radius_cm = geometry.inner_radius_mm / 10.0
        opening_angle = geometry.opening_half_angle_rad

        pole_inertia_x_cm4 = self._round(
            (outer_radius_cm**4 - inner_radius_cm**4)
            * (pi - opening_angle + sin(opening_angle) * cos(opening_angle))
            / 4.0,
            2,
        )
        pole_inertia_y_cm4 = (
            (outer_radius_cm**4 - inner_radius_cm**4)
            * (pi - opening_angle - sin(opening_angle) * cos(opening_angle))
            / 4.0
            - 4.0
            * (outer_radius_cm**3 - inner_radius_cm**3) ** 2
            * sin(opening_angle) ** 2
            / (
                9.0
                * (pi - opening_angle)
                * (outer_radius_cm**2 - inner_radius_cm**2)
            )
        )
        flat_bar_inertia_x_cm4 = (
            (value.flat_bar_length_mm / 10.0)
            * (value.flat_bar_thickness_mm / 10.0) ** 3
            / 12.0
        )
        flat_bar_inertia_y_cm4 = (
            (value.flat_bar_thickness_mm / 10.0)
            * (value.flat_bar_length_mm / 10.0) ** 3
            / 12.0
        )
        combined_inertia_x_raw_cm4 = pole_inertia_x_cm4 + 2.0 * (
            # `/ 10` is retained from the confirmed VBA formula.
            flat_bar_inertia_x_cm4 / 10.0
            + (geometry.flat_bar_area_mm2 / 100.0)
            * (geometry.upper_flat_bar_centroid_y_mm / 10.0) ** 2
        )
        combined_inertia_y_raw_cm4 = (
            pole_inertia_y_cm4
            + (geometry.pole_after_cut_area_mm2 / 100.0)
            * (
                geometry.pole_after_cut_centroid_x_mm / 10.0
                - geometry.combined_centroid_x_mm / 10.0
            ) ** 2
            + 2.0
            * (
                flat_bar_inertia_y_cm4
                + (geometry.flat_bar_area_mm2 / 100.0)
                * (
                    geometry.flat_bar_centroid_x_mm / 10.0
                    - geometry.combined_centroid_x_mm / 10.0
                ) ** 2
            )
        )

        # Updated VBA convention: Y1 is the far flat-bar edge and Y2 is the
        # outer Pole edge. This ordering must not be reversed.
        outer_distance_x_cm = abs(geometry.outer_radius_mm / 10.0)
        outer_distance_y1_cm = abs(
            geometry.distance_to_flat_bar_edge_mm / 10.0
        )
        outer_distance_y2_cm = abs(
            geometry.distance_to_pole_edge_mm / 10.0
        )
        combined_inertia_x_cm4 = self._round(
            combined_inertia_x_raw_cm4,
            2,
        )
        combined_inertia_y_cm4 = self._round(
            combined_inertia_y_raw_cm4,
            2,
        )
        # VBA keeps the combined inertia at full precision for the next
        # calculation; two decimals are the stored/report values only.
        section_modulus_zx_cm3 = self._round(
            combined_inertia_x_raw_cm4 / outer_distance_x_cm,
            2,
        )
        section_modulus_zy1_cm3 = self._round(
            combined_inertia_y_raw_cm4 / outer_distance_y1_cm,
            2,
        )
        section_modulus_zy2_cm3 = self._round(
            combined_inertia_y_raw_cm4 / outer_distance_y2_cm,
            2,
        )
        governing_name, governing_section_modulus_cm3 = (
            self._governing_section_modulus(
                Zx=section_modulus_zx_cm3,
                Zy1=section_modulus_zy1_cm3,
                Zy2=section_modulus_zy2_cm3,
            )
        )

        return SmartOpeningPartSectionProperties(
            outer_distance_x_mm=self._round(outer_distance_x_cm * 10.0, 2),
            outer_distance_y1_mm=self._round(outer_distance_y1_cm * 10.0, 2),
            outer_distance_y2_mm=self._round(outer_distance_y2_cm * 10.0, 2),
            moment_of_inertia_x_cm4=combined_inertia_x_cm4,
            moment_of_inertia_y_cm4=combined_inertia_y_cm4,
            section_modulus_zx_cm3=section_modulus_zx_cm3,
            section_modulus_zy1_cm3=section_modulus_zy1_cm3,
            section_modulus_zy2_cm3=section_modulus_zy2_cm3,
            governing_section_modulus_cm3=governing_section_modulus_cm3,
            governing_section_modulus_name=governing_name,
        )

    def _calculate_strength(
        self,
        value: SmartOpeningPartInput,
        geometry: SmartOpeningPartGeometry,
        section: SmartOpeningPartSectionProperties,
    ) -> SmartOpeningPartResult:
        """Check bending stress using the weakest calculated section modulus."""

        bending_stress = self._round(
            value.max_bending_moment_nm
            / section.governing_section_modulus_cm3,
            1,
        )
        safety_factor = self._round(
            bending_stress / value.allowable_bending_n_mm2,
            3,
        )
        return SmartOpeningPartResult(
            calculation_input=value,
            geometry=geometry,
            section_properties=section,
            bending_stress_n_mm2=bending_stress,
            allowable_bending_n_mm2=value.allowable_bending_n_mm2,
            safety_factor=safety_factor,
            status=self._status_from_safety_factor(safety_factor),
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

