"""VBA-compatible d_st=3 Box Type Opening Part calculation.

Ported from python_calc ``calculation/opening_part/standard_3/box.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from math import atan, cos, sin, sqrt

from app.engine.calculation.rounding import DecimalRoundingPolicy
from app.engine.calculation.significant_figure import SignificantFigureRounder
from app.engine.domain.opening_part import OpeningPartType

from .base import Standard3OpeningTypeCalculator


_PI_VBA = 3.141592654
@dataclass(frozen=True)
class BoxTypeOpeningPartInput:
    """Internal input derived by the d_st=3 structural workflow."""

    pole_diameter_mm: float
    pole_thickness_mm: float
    box_width_mm: float
    opening_width_mm: float
    box_dehaba_mm: float
    box_thickness_mm: float
    max_bending_moment_nm: float
    allowable_bending_n_mm2: float


@dataclass(frozen=True)
class BoxTypeOpeningPartGeometry:
    """Intermediate geometry corresponding to VBA R/R0, theta and c-h."""

    outer_radius_mm: float
    inner_radius_mm: float
    opening_half_angle_rad: float
    box_edge_half_angle_rad: float
    opening_angle_sin: float
    opening_angle_cos: float
    box_edge_angle_sin: float
    box_edge_angle_cos: float
    c_mm: float
    d_mm: float
    e_mm: float
    f_mm: float
    g_mm: float
    h_mm: float


@dataclass(frozen=True)
class BoxTypeOpeningPartSectionProperties:
    """VBA section-property intermediates and combined properties."""

    box_groove_ix_cm4: float
    box_after_opening_ix_cm4: float
    pole_after_opening_ix_cm4: float
    combined_ix_cm4: float
    box_groove_iy_cm4: float
    box_after_opening_iy_cm4: float
    pole_after_opening_iy_cm4: float
    combined_iy_cm4: float
    section_modulus_zx_cm3: float
    section_modulus_zy1_cm3: float
    section_modulus_zy2_cm3: float
    governing_section_modulus_cm3: float
    governing_section_modulus_name: str


@dataclass(frozen=True)
class BoxTypeOpeningPartResult:
    """Complete d_st=3 Box Type strength result."""

    calculation_input: BoxTypeOpeningPartInput
    geometry: BoxTypeOpeningPartGeometry
    section_properties: BoxTypeOpeningPartSectionProperties
    bending_stress_n_mm2: float
    allowable_bending_n_mm2: float
    safety_factor: float
    status: str


class BoxTypeOpeningPartCalculator(Standard3OpeningTypeCalculator):
    """Translate ``Opening_Part_Box_Type.bas`` without changing its sequence."""

    def __init__(self) -> None:
        self._decimal = DecimalRoundingPolicy()
        self._three_significant_figures = SignificantFigureRounder(3)

    @property
    def opening_type(self) -> OpeningPartType:
        return OpeningPartType.BOX

    def calculate(
        self,
        calculation_input: BoxTypeOpeningPartInput,
    ) -> BoxTypeOpeningPartResult:
        if not isinstance(calculation_input, BoxTypeOpeningPartInput):
            raise TypeError(
                "calculation_input must be BoxTypeOpeningPartInput"
            )
        self._validate(calculation_input)

        value = calculation_input
        radius = self._round(value.pole_diameter_mm / 2.0, 2)
        inner_radius = self._round(radius - value.pole_thickness_mm, 2)

        opening_radicand = (
            4.0 * (radius - value.pole_thickness_mm) ** 2
            - value.opening_width_mm**2
        )
        box_edge_width = value.box_width_mm - 2.0 * value.box_thickness_mm
        box_edge_radicand = 4.0 * radius**2 - box_edge_width**2
        if opening_radicand <= 0:
            raise ValueError(
                "Opening width must be smaller than the inner pole diameter"
            )
        if box_edge_radicand <= 0:
            raise ValueError(
                "Box inner width must be smaller than the pole diameter"
            )

        theta1 = self._round(
            atan(value.opening_width_mm / sqrt(opening_radicand)),
            3,
        )
        theta2 = self._round(
            atan(box_edge_width / sqrt(box_edge_radicand)),
            3,
        )

        opening_sin = self._round(sin(theta1), 3)
        opening_cos = self._round(cos(theta1), 3)
        box_edge_sin = self._round(sin(theta2), 3)
        box_edge_cos = self._round(cos(theta2), 3)

        # Keep c through h as full-precision calculation values. Decimal
        # formatting for drawings/reports belongs to the output mapper and
        # must not feed rounded geometry back into the engineering chain.
        c_value = (
            value.box_dehaba_mm
            + radius
            - 0.5 * sqrt(4.0 * radius**2 - box_edge_width**2)
        )
        box_area_before_cut = (
            2.0 * (c_value - value.box_thickness_mm) * value.box_thickness_mm
            + value.box_width_mm * value.box_thickness_mm
        )
        d_denominator = (
            2.0 * value.box_thickness_mm * c_value
            + box_edge_width * value.box_thickness_mm
        )
        if d_denominator == 0:
            raise ValueError("Box centroid denominator for d is zero")
        d_value = c_value - 0.5 * (
            2.0 * value.box_thickness_mm * c_value**2
            + box_edge_width * value.box_thickness_mm**2
        ) / d_denominator

        box_area_after_cut = (
            box_area_before_cut
            - value.opening_width_mm * value.box_thickness_mm
        )
        if box_area_after_cut <= 0:
            raise ValueError(
                "Box cross-section area after the opening must be positive"
            )
        e_value = (
            box_area_before_cut * d_value
            - value.opening_width_mm
            * value.box_thickness_mm
            * (c_value - value.box_thickness_mm * 0.5)
        ) / box_area_after_cut

        pole_area_after_opening = (
            (_PI_VBA - theta1) * (radius**2 - inner_radius**2)
        )
        if pole_area_after_opening <= 0:
            raise ValueError(
                "Pole cross-section area after the opening must be positive"
            )
        g_value = radius - (
            2.0
            * (radius**3 - inner_radius**3)
            * sin(theta1)
            / (
                3.0
                * (_PI_VBA - theta1)
                * (radius**2 - inner_radius**2)
            )
        )
        f_value = radius + radius * cos(theta2) - g_value
        h_value = (
            box_area_after_cut * (e_value + f_value)
            / (box_area_after_cut + pole_area_after_opening)
        )

        ix_box = self._round(
            (
                c_value * value.box_width_mm**3
                - (c_value - value.box_thickness_mm)
                * box_edge_width**3
            )
            / 12.0
            / 10**4,
            2,
        )
        ix_box_after_opening = self._round(
            ix_box
            - (
                value.box_thickness_mm * value.opening_width_mm**3 / 12.0
            )
            / 10**4,
            2,
        )
        ix_pole = self._round(
            (
                (radius**4 - inner_radius**4)
                * (
                    _PI_VBA
                    - theta1
                    + sin(theta1) * cos(theta1)
                )
                / 4.0
            )
            / 10**4,
            2,
        )
        combined_ix = self._round(ix_box_after_opening + ix_pole, 2)

        iy_box = self._round(
            (
                value.box_width_mm * (c_value - d_value) ** 3
                - box_edge_width
                * (c_value - d_value - value.box_thickness_mm) ** 3
                + 2.0 * value.box_thickness_mm * d_value**3
            )
            / 3.0
            / 10**4,
            2,
        )
        iy_box_after_opening = self._round(
            iy_box
            + (
                box_area_before_cut * (d_value - e_value) ** 2
                - value.opening_width_mm * value.box_thickness_mm**3 / 12.0
                - (c_value - e_value - value.box_thickness_mm / 2.0) ** 2
                * value.opening_width_mm
                * value.box_thickness_mm
            )
            / 10**4,
            2,
        )
        iy_pole = self._round(
            (
                (radius**4 - inner_radius**4)
                * (
                    _PI_VBA
                    - theta1
                    - sin(theta1) * cos(theta1)
                )
                / 4.0
                - 4.0
                * (radius**3 - inner_radius**3) ** 2
                * sin(theta1) ** 2
                / (
                    9.0
                    * (_PI_VBA - theta1)
                    * (radius**2 - inner_radius**2)
                )
            )
            / 10**4,
            2,
        )
        combined_iy = self._round(
            iy_box_after_opening
            + iy_pole
            + (
                pole_area_after_opening * h_value**2
                + box_area_after_cut * (e_value + f_value - h_value) ** 2
            )
            / 10**4,
            2,
        )

        zx = self._round(combined_ix / (radius / 10.0), 2)
        zy1_denominator = (c_value + f_value - h_value) / 10.0
        zy2_denominator = (g_value + h_value) / 10.0
        if zy1_denominator <= 0 or zy2_denominator <= 0:
            raise ValueError("Section modulus denominator must be positive")
        zy1 = self._round(combined_iy / zy1_denominator, 2)
        zy2 = self._three_significant_figures.apply(
            combined_iy / zy2_denominator
        )
        governing_section_modulus = min(zx, zy1, zy2)

        bending_stress = self._round(
            value.max_bending_moment_nm / governing_section_modulus,
            1,
        )
        safety_factor = self._round(
            bending_stress / value.allowable_bending_n_mm2,
            3,
        )

        return BoxTypeOpeningPartResult(
            calculation_input=value,
            geometry=BoxTypeOpeningPartGeometry(
                outer_radius_mm=radius,
                inner_radius_mm=inner_radius,
                opening_half_angle_rad=theta1,
                box_edge_half_angle_rad=theta2,
                opening_angle_sin=opening_sin,
                opening_angle_cos=opening_cos,
                box_edge_angle_sin=box_edge_sin,
                box_edge_angle_cos=box_edge_cos,
                c_mm=c_value,
                d_mm=d_value,
                e_mm=e_value,
                f_mm=f_value,
                g_mm=g_value,
                h_mm=h_value,
            ),
            section_properties=BoxTypeOpeningPartSectionProperties(
                box_groove_ix_cm4=ix_box,
                box_after_opening_ix_cm4=ix_box_after_opening,
                pole_after_opening_ix_cm4=ix_pole,
                combined_ix_cm4=combined_ix,
                box_groove_iy_cm4=iy_box,
                box_after_opening_iy_cm4=iy_box_after_opening,
                pole_after_opening_iy_cm4=iy_pole,
                combined_iy_cm4=combined_iy,
                section_modulus_zx_cm3=zx,
                section_modulus_zy1_cm3=zy1,
                section_modulus_zy2_cm3=zy2,
                governing_section_modulus_cm3=governing_section_modulus,
                governing_section_modulus_name=(
                    "Zx"
                    if governing_section_modulus == zx
                    else "Zy1"
                    if governing_section_modulus == zy1
                    else "Zy2"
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
    def _validate(value: BoxTypeOpeningPartInput) -> None:
        positive = {
            "pole_diameter_mm": value.pole_diameter_mm,
            "pole_thickness_mm": value.pole_thickness_mm,
            "box_width_mm": value.box_width_mm,
            "opening_width_mm": value.opening_width_mm,
            "box_dehaba_mm": value.box_dehaba_mm,
            "box_thickness_mm": value.box_thickness_mm,
            "allowable_bending_n_mm2": value.allowable_bending_n_mm2,
        }
        for name, number in positive.items():
            if number <= 0:
                raise ValueError(f"{name} must be greater than zero")
        if value.max_bending_moment_nm < 0:
            raise ValueError("max_bending_moment_nm cannot be negative")
        if value.pole_thickness_mm >= value.pole_diameter_mm / 2.0:
            raise ValueError(
                "pole_thickness_mm must be smaller than the pole radius"
            )
        if value.box_thickness_mm * 2.0 >= value.box_width_mm:
            raise ValueError(
                "box_thickness_mm must be smaller than half the box width"
            )
