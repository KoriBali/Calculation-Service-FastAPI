"""d_st=3 R-Type Opening Part calculation.

Ported from python_calc ``calculation/opening_part/standard_3/r_type.py`` (commit b6ca120).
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
    """Calculate R-Type properties using Opening_Part_R_Type.bas."""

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
        value = calculation_input

        radius = self._round(value.pole_diameter_mm / 2.0, 2)
        inner_radius = self._round(radius - value.pole_thickness_mm, 2)
        radicand = (
            4.0 * (radius - value.pole_thickness_mm) ** 2
            - value.opening_width_mm**2
        )
        if radicand <= 0:
            raise ValueError(
                "Opening width must be smaller than the inner pole diameter"
            )
        angle = self._round(
            atan(value.opening_width_mm / sqrt(radicand)),
            3,
        )

        # h and g remain full-precision calculation values. Formatting them
        # for a drawing/report is an output-mapper responsibility.
        h_value = (
            2.0
            * (radius**3 - inner_radius**3)
            * sin(angle)
            / (
                3.0
                * (pi - angle)
                * (radius**2 - inner_radius**2)
            )
        )
        g_value = radius - h_value

        radius_cm = radius / 10.0
        inner_radius_cm = inner_radius / 10.0
        inertia_x = self._round(
            (radius_cm**4 - inner_radius_cm**4)
            * (pi - angle + sin(angle) * cos(angle))
            / 4.0,
            2,
        )
        # VBA keeps Iy at full precision. Section-modulus values establish the
        # confirmed rounded calculation boundary used by the stress check.
        inertia_y = (
            (radius_cm**4 - inner_radius_cm**4)
            * (pi - angle - sin(angle) * cos(angle))
            / 4.0
            - 4.0
            * (radius_cm**3 - inner_radius_cm**3) ** 2
            * sin(angle) ** 2
            / (
                9.0
                * (pi - angle)
                * (radius_cm**2 - inner_radius_cm**2)
            )
        )

        zx = self._round(inertia_x / radius_cm, 2)
        zy1 = self._round(inertia_y / (g_value / 10.0), 2)
        zy2_denominator = (h_value + radius * cos(angle)) / 10.0
        if zy2_denominator <= 0:
            raise ValueError("Section modulus denominator must be positive")
        zy2 = self._round(inertia_y / zy2_denominator, 2)
        governing = min(zx, zy1, zy2)

        bending_stress = self._round(
            value.max_bending_moment_nm / governing,
            1,
        )
        safety_factor = self._round(
            bending_stress / value.allowable_bending_n_mm2,
            3,
        )

        return RTypeOpeningPartResult(
            calculation_input=value,
            geometry=RTypeOpeningPartGeometry(
                outer_radius_mm=radius,
                inner_radius_mm=inner_radius,
                opening_half_angle_rad=angle,
                centroid_offset_h_mm=h_value,
                g_mm=g_value,
            ),
            section_properties=RTypeOpeningPartSectionProperties(
                moment_of_inertia_x_cm4=inertia_x,
                moment_of_inertia_y_cm4=inertia_y,
                section_modulus_x_cm3=zx,
                section_modulus_y1_cm3=zy1,
                section_modulus_y2_cm3=zy2,
                governing_section_modulus_cm3=governing,
                governing_section_modulus_name=(
                    "Zx" if governing == zx else "Zy1" if governing == zy1 else "Zy2"
                ),
            ),
            bending_stress_n_mm2=bending_stress,
            allowable_bending_n_mm2=value.allowable_bending_n_mm2,
            safety_factor=safety_factor,
            status="O.K" if safety_factor <= 1.0 else "N.G",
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

