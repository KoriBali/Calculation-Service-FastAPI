"""Baseplate identities and user inputs shared by standard workflows.

Ported from python_calc ``domain/baseplate.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from enum import Enum


class BaseplateType(str, Enum):
    """Confirmed baseplate variants; formulas remain standard-specific."""

    SQUARE_4_RIB_4_BOLT = "SQUARE_4_RIB_4_BOLT"
    SQUARE_8_RIB_4_BOLT = "SQUARE_8_RIB_4_BOLT"
    SQUARE_8_RIB_8_BOLT = "SQUARE_8_RIB_8_BOLT"
    ROUND_4_RIB_4_BOLT = "ROUND_4_RIB_4_BOLT"
    TAFUBASE = "TAFUBASE"
    STRONGBASE = "STRONGBASE"
    N_BASE = "N_BASE"


_ALLOWED_CONCRETE_STRENGTHS = frozenset({18.0, 21.0, 24.0})


def _normalize_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise ValueError("Baseplate name cannot be empty")
    return name


def _normalize_concrete_strength(value: float | None) -> float:
    strength = 18.0 if value is None else float(value)
    if strength not in _ALLOWED_CONCRETE_STRENGTHS:
        raise ValueError("concrete_strength_n_mm2 must be 18, 21, or 24")
    return strength


def _validate_positive(**values: float) -> None:
    for field_name, value in values.items():
        if value <= 0:
            raise ValueError(f"{field_name} must be greater than zero")


@dataclass(frozen=True)
class Square4Rib4BoltBaseplate:
    """User input for one d_st=3 Square, 4-rib, 4-bolt Baseplate."""

    name: str
    width_mm: float
    bolt_pitch_mm: float
    plate_thickness_mm: float
    bolt_diameter_mm: float
    concrete_strength_n_mm2: float | None = 18.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _normalize_name(self.name))
        object.__setattr__(
            self,
            "concrete_strength_n_mm2",
            _normalize_concrete_strength(self.concrete_strength_n_mm2),
        )
        _validate_positive(
            width_mm=self.width_mm,
            bolt_pitch_mm=self.bolt_pitch_mm,
            plate_thickness_mm=self.plate_thickness_mm,
            bolt_diameter_mm=self.bolt_diameter_mm,
        )
        if self.bolt_pitch_mm >= self.width_mm:
            raise ValueError("bolt_pitch_mm must be smaller than width_mm")


@dataclass(frozen=True)
class Square8Rib4BoltBaseplate:
    """User input for one d_st=3 Square, 8-rib, 4-bolt Baseplate."""

    name: str
    width_mm: float
    bolt_pitch_mm: float
    plate_thickness_mm: float
    bolt_diameter_mm: float
    concrete_strength_n_mm2: float | None = 18.0
    rib_angle_deg: float = 45.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _normalize_name(self.name))
        object.__setattr__(
            self,
            "concrete_strength_n_mm2",
            _normalize_concrete_strength(self.concrete_strength_n_mm2),
        )
        _validate_positive(
            width_mm=self.width_mm,
            bolt_pitch_mm=self.bolt_pitch_mm,
            plate_thickness_mm=self.plate_thickness_mm,
            bolt_diameter_mm=self.bolt_diameter_mm,
            rib_angle_deg=self.rib_angle_deg,
        )
        if self.bolt_pitch_mm >= self.width_mm:
            raise ValueError("bolt_pitch_mm must be smaller than width_mm")
        if self.rib_angle_deg >= 180:
            raise ValueError("rib_angle_deg must be smaller than 180")


@dataclass(frozen=True)
class Square8Rib8BoltBaseplate(Square8Rib4BoltBaseplate):
    """User input for one d_st=3 Square, 8-rib, 8-bolt Baseplate."""


@dataclass(frozen=True)
class Round4Rib4BoltBaseplate:
    """User input for one d_st=3 Round, 4-rib, 4-bolt Baseplate."""

    name: str
    diameter_mm: float
    pitch_circle_diameter_mm: float
    plate_thickness_mm: float
    bolt_diameter_mm: float
    concrete_strength_n_mm2: float | None = 18.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _normalize_name(self.name))
        object.__setattr__(
            self,
            "concrete_strength_n_mm2",
            _normalize_concrete_strength(self.concrete_strength_n_mm2),
        )
        _validate_positive(
            diameter_mm=self.diameter_mm,
            pitch_circle_diameter_mm=self.pitch_circle_diameter_mm,
            plate_thickness_mm=self.plate_thickness_mm,
            bolt_diameter_mm=self.bolt_diameter_mm,
        )
        if self.pitch_circle_diameter_mm >= self.diameter_mm:
            raise ValueError(
                "pitch_circle_diameter_mm must be smaller than diameter_mm"
            )


ImplementedStandard3Baseplate = (
    Square4Rib4BoltBaseplate
    | Square8Rib4BoltBaseplate
    | Square8Rib8BoltBaseplate
    | Round4Rib4BoltBaseplate
)
