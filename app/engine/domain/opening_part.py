"""Engineering-neutral identities for Pole Opening Parts.

Geometry and formula inputs intentionally do not live here yet.  They will be
added only after the engineering method for each opening type is confirmed.
"""

from dataclasses import dataclass
from enum import Enum


class OpeningPartType(str, Enum):
    """Opening types confirmed by the product requirements."""

    BOX = "BOX"
    R_TYPE = "R_TYPE"
    SMART = "SMART"
    TOTSURESU = "TOTSURESU"
    STRESS_RELIEF = "STRESS_RELIEF"


class OpeningPartMomentSource(str, Enum):
    """Confirmed d_st=3 source of Opening Part bending moment."""

    LOWEST_EVALUATED_HEIGHT = "LOWEST_EVALUATED_HEIGHT"
    ACTUAL_OPENING_HEIGHT = "ACTUAL_OPENING_HEIGHT"


@dataclass(frozen=True)
class BoxTypeOpeningPart:
    """Frontend/domain input for one d_st=3 Box Type Opening Part.

    Pole diameter, Pole thickness, material, allowable and bending moment are
    deliberately absent. The standard workflow derives them from the Pole at
    ``evaluation_height_m`` and the selected moment source.
    """

    name: str
    evaluation_height_m: float
    box_width_mm: float
    opening_width_mm: float
    box_dehaba_mm: float
    box_thickness_mm: float
    moment_source: OpeningPartMomentSource | str

    def __post_init__(self) -> None:
        normalized_name = self.name.strip()
        if not normalized_name:
            raise ValueError("Opening Part name cannot be empty")
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(
            self,
            "moment_source",
            OpeningPartMomentSource(self.moment_source),
        )
        if self.evaluation_height_m < 0:
            raise ValueError("evaluation_height_m cannot be negative")
        positive = {
            "box_width_mm": self.box_width_mm,
            "opening_width_mm": self.opening_width_mm,
            "box_dehaba_mm": self.box_dehaba_mm,
            "box_thickness_mm": self.box_thickness_mm,
        }
        for field_name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{field_name} must be greater than zero")


@dataclass(frozen=True)
class RTypeOpeningPart:
    """Frontend/domain input for one d_st=3 R-Type Opening Part."""

    name: str
    evaluation_height_m: float
    opening_width_mm: float
    moment_source: OpeningPartMomentSource | str

    def __post_init__(self) -> None:
        normalized_name = self.name.strip()
        if not normalized_name:
            raise ValueError("Opening Part name cannot be empty")
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(
            self,
            "moment_source",
            OpeningPartMomentSource(self.moment_source),
        )
        if self.evaluation_height_m < 0:
            raise ValueError("evaluation_height_m cannot be negative")
        if self.opening_width_mm <= 0:
            raise ValueError("opening_width_mm must be greater than zero")


@dataclass(frozen=True)
class SmartOpeningPart:
    """Frontend/domain input for one d_st=3 Smart Opening."""

    name: str
    evaluation_height_m: float
    opening_width_mm: float
    flat_bar_thickness_mm: float
    flat_bar_length_mm: float
    flat_bar_distance_mm: float
    moment_source: OpeningPartMomentSource | str

    def __post_init__(self) -> None:
        normalized_name = self.name.strip()
        if not normalized_name:
            raise ValueError("Opening Part name cannot be empty")
        object.__setattr__(self, "name", normalized_name)
        object.__setattr__(
            self,
            "moment_source",
            OpeningPartMomentSource(self.moment_source),
        )
        if self.evaluation_height_m < 0:
            raise ValueError("evaluation_height_m cannot be negative")
        positive = {
            "opening_width_mm": self.opening_width_mm,
            "flat_bar_thickness_mm": self.flat_bar_thickness_mm,
            "flat_bar_length_mm": self.flat_bar_length_mm,
            "flat_bar_distance_mm": self.flat_bar_distance_mm,
        }
        for field_name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{field_name} must be greater than zero")
        if self.flat_bar_distance_mm <= 2.0 * self.flat_bar_thickness_mm:
            raise ValueError(
                "flat_bar_distance_mm must exceed twice flat_bar_thickness_mm"
            )

