"""d_st=3 R-Type Opening Part calculation.

Ported from python_calc ``calculation/opening_part/standard_3/r_type.py`` (commit f247ef0).
"""

from dataclasses import dataclass
from math import atan, cos, pi, sin, sqrt

from app.engine.calculation.rounding import DecimalRoundingPolicy
from app.engine.domain.opening_part import OpeningPartType

from .base import Standard3OpeningTypeCalculator


@dataclass(frozen=True)
class RTypeOpeningPartInput:
    """Internal input derived by the d_st=3 structural workflow."""

    pole_diameter_mm: float
    pole_thickness_mm: float
    opening_width_mm: float
    max_bending_moment_nm: float
    allowable_bending_n_mm2: float


@dataclass(frozen=True)
class RTypeOpeningPartGeometry:
    """Intermediate R-Type geometry corresponding to the VBA variables."""

    outer_radius_mm: float
    inner_radius_mm: float
    opening_half_angle_rad: float
    centroid_offset_h_mm: float
    g_mm: float


@dataclass(frozen=True)
class RTypeOpeningPartSectionProperties:
    """Moment of inertia and section modulus of the opened round pole."""

    moment_of_inertia_x_cm4: float
    moment_of_inertia_y_cm4: float
    section_modulus_x_cm3: float
    section_modulus_y1_cm3: float
    section_modulus_y2_cm3: float
    governing_section_modulus_cm3: float
    governing_section_modulus_name: str


@dataclass(frozen=True)
class RTypeOpeningPartResult:
    """Complete d_st=3 R-Type strength result."""

    calculation_input: RTypeOpeningPartInput
    geometry: RTypeOpeningPartGeometry
    section_properties: RTypeOpeningPartSectionProperties
    bending_stress_n_mm2: float
    allowable_bending_n_mm2: float
    safety_factor: float
    status: str


class RTypeOpeningPartCalculator(Standard3OpeningTypeCalculator):
    """Calculate R-Type properties using Opening_Part_R_Type.bas.

    Geometry, section properties, and strength are kept as separate steps so
    each formula can be traced back to the reference calculation.
    """

    def __init__(self) -> None:
        self._decimal = DecimalRoundingPolicy()

    @property
    def opening_type(self) -> OpeningPartType:
        return OpeningPartType.R_TYPE

    def calculate(
        self,
        calculation_input: RTypeOpeningPartInput,
    ) -> RTypeOpeningPartResult:
        if not isinstance(calculation_input, RTypeOpeningPartInput):
            raise TypeError("calculation_input must be RTypeOpeningPartInput")
        self._validate(calculation_input)
        geometry = self._calculate_geometry(calculation_input)
        section_properties = self._calculate_section_properties(geometry)
        return self._calculate_strength(
            calculation_input,
            geometry,
            section_properties,
        )

    def _calculate_geometry(
        self,
        value: RTypeOpeningPartInput,
    ) -> RTypeOpeningPartGeometry:
        outer_radius_mm = self._round(value.pole_diameter_mm / 2.0, 2)
        inner_radius_mm = self._round(
            outer_radius_mm - value.pole_thickness_mm,
            2,
        )
        radicand = (
            4.0 * (outer_radius_mm - value.pole_thickness_mm) ** 2
            - value.opening_width_mm**2
        )
        if radicand <= 0:
            raise ValueError(
                "Opening width must be smaller than the inner pole diameter"
            )
        opening_half_angle_rad = self._round(
            atan(value.opening_width_mm / sqrt(radicand)),
            3,
        )

        # h and g remain full-precision calculation values. Formatting them
        # for a drawing/report is an output-mapper responsibility.
        centroid_offset_h_mm = (
            2.0
            * (outer_radius_mm**3 - inner_radius_mm**3)
            * sin(opening_half_angle_rad)
            / (
                3.0
                * (pi - opening_half_angle_rad)
                * (outer_radius_mm**2 - inner_radius_mm**2)
            )
        )
        return RTypeOpeningPartGeometry(
            outer_radius_mm=outer_radius_mm,
            inner_radius_mm=inner_radius_mm,
            opening_half_angle_rad=opening_half_angle_rad,
            centroid_offset_h_mm=centroid_offset_h_mm,
            g_mm=outer_radius_mm - centroid_offset_h_mm,
        )

    def _calculate_section_properties(
        self,
        geometry: RTypeOpeningPartGeometry,
    ) -> RTypeOpeningPartSectionProperties:
        outer_radius_cm = geometry.outer_radius_mm / 10.0
        inner_radius_cm = geometry.inner_radius_mm / 10.0
        opening_angle = geometry.opening_half_angle_rad
        inertia_x = self._round(
            (outer_radius_cm**4 - inner_radius_cm**4)
            * (pi - opening_angle + sin(opening_angle) * cos(opening_angle))
            / 4.0,
            2,
        )
        # VBA keeps Iy at full precision. Section-modulus values establish the
        # confirmed rounded calculation boundary used by the stress check.
        inertia_y = (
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

        section_modulus_x = self._round(inertia_x / outer_radius_cm, 2)
        section_modulus_y1 = self._round(
            inertia_y / (geometry.g_mm / 10.0),
            2,
        )
        section_modulus_y2_denominator = (
            geometry.centroid_offset_h_mm
            + geometry.outer_radius_mm * cos(opening_angle)
        ) / 10.0
        if section_modulus_y2_denominator <= 0:
            raise ValueError("Section modulus denominator must be positive")
        section_modulus_y2 = self._round(
            inertia_y / section_modulus_y2_denominator,
            2,
        )
        governing_name, governing_value = self._governing_section_modulus(
            Zx=section_modulus_x,
            Zy1=section_modulus_y1,
            Zy2=section_modulus_y2,
        )
        return RTypeOpeningPartSectionProperties(
            moment_of_inertia_x_cm4=inertia_x,
            moment_of_inertia_y_cm4=inertia_y,
            section_modulus_x_cm3=section_modulus_x,
            section_modulus_y1_cm3=section_modulus_y1,
            section_modulus_y2_cm3=section_modulus_y2,
            governing_section_modulus_cm3=governing_value,
            governing_section_modulus_name=governing_name,
        )

    def _calculate_strength(
        self,
        value: RTypeOpeningPartInput,
        geometry: RTypeOpeningPartGeometry,
        section: RTypeOpeningPartSectionProperties,
    ) -> RTypeOpeningPartResult:
        bending_stress = self._round(
            value.max_bending_moment_nm
            / section.governing_section_modulus_cm3,
            1,
        )
        safety_factor = self._round(
            bending_stress / value.allowable_bending_n_mm2,
            3,
        )

        return RTypeOpeningPartResult(
            calculation_input=value,
            geometry=geometry,
            section_properties=section,
            bending_stress_n_mm2=bending_stress,
            allowable_bending_n_mm2=value.allowable_bending_n_mm2,
            safety_factor=safety_factor,
            status=self._status_from_safety_factor(safety_factor),
        )

    def _round(self, value: float, decimal_places: int) -> float:
        return self._decimal.apply(value, decimal_places)

    @staticmethod
    def _validate(value: RTypeOpeningPartInput) -> None:
        positive = {
            "pole_diameter_mm": value.pole_diameter_mm,
            "pole_thickness_mm": value.pole_thickness_mm,
            "opening_width_mm": value.opening_width_mm,
            "allowable_bending_n_mm2": value.allowable_bending_n_mm2,
        }
        for field_name, field_value in positive.items():
            if field_value <= 0:
                raise ValueError(f"{field_name} must be greater than zero")
        if value.max_bending_moment_nm < 0:
            raise ValueError("max_bending_moment_nm cannot be negative")
        if value.pole_thickness_mm >= value.pole_diameter_mm / 2.0:
            raise ValueError("pole_thickness_mm must be smaller than pole radius")

