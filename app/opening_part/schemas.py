"""Opening part request: a design standard 3 pole request and the openings in it.

Each opening part is a union discriminated by ``opening_type``. The types
without a formula in python_calc yet (TOTSURESU, STRESS_RELIEF) have their own
model so they are refused on ``opening_type`` with a clear message.
"""

from typing import Annotated, Literal

from pydantic import Field, NonNegativeFloat, PositiveFloat, field_validator, model_validator

from app.shared.schemas.base import ApiModel
from app.shared.schemas.pole_request import PoleStandard3Request

MomentSource = Literal["LOWEST_EVALUATED_HEIGHT", "ACTUAL_OPENING_HEIGHT"]


class _OpeningPartBase(ApiModel):
    name: str = Field(min_length=1, description="Nama opening part, unik dalam satu request.")
    evaluation_height_m: NonNegativeFloat = Field(
        description=(
            "Tinggi bukaan (m), diukur seperti evaluated_positions_m. Harus "
            "base_elevation_m ≤ tinggi < puncak tiang tertinggi. Diameter, tebal, "
            "material, dan allowable diambil dari tiang di tinggi ini."
        )
    )
    moment_source: MomentSource = Field(
        description=(
            "Asal momen lentur (angin lurus 90°): LOWEST_EVALUATED_HEIGHT = posisi cek "
            "terendah di pole_request (sisi aman); ACTUAL_OPENING_HEIGHT = di tinggi bukaan."
        )
    )
    opening_width_mm: PositiveFloat = Field(description="Lebar bukaan (mm).")

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name cannot be blank")
        return value.strip()


class BoxOpeningPartInput(_OpeningPartBase):
    opening_type: Literal["BOX"] = Field(description="Box Type.")
    box_width_mm: PositiveFloat = Field(description="Lebar box (mm).")
    box_dehaba_mm: PositiveFloat = Field(description="Dehaba box (mm).")
    box_thickness_mm: PositiveFloat = Field(description="Tebal plat box (mm). 2 × tebal < lebar box.")

    @model_validator(mode="after")
    def _box_wider_than_its_plates(self):
        if self.box_thickness_mm * 2 >= self.box_width_mm:
            raise ValueError("box_thickness_mm × 2 must be smaller than box_width_mm")
        return self


class RTypeOpeningPartInput(_OpeningPartBase):
    opening_type: Literal["R_TYPE"] = Field(description="R-Type.")


class SmartOpeningPartInput(_OpeningPartBase):
    opening_type: Literal["SMART"] = Field(description="Smart Opening (bukaan dengan dua flat bar).")
    flat_bar_thickness_mm: PositiveFloat = Field(description="Tebal flat bar (mm).")
    flat_bar_length_mm: PositiveFloat = Field(description="Panjang flat bar (mm).")
    flat_bar_distance_mm: PositiveFloat = Field(
        description="Jarak antar flat bar (mm), harus lebih dari 2 × tebal flat bar."
    )

    @model_validator(mode="after")
    def _flat_bars_apart(self):
        if self.flat_bar_distance_mm <= self.flat_bar_thickness_mm * 2:
            raise ValueError("flat_bar_distance_mm must be greater than flat_bar_thickness_mm × 2")
        return self


class UnsupportedOpeningPartInput(ApiModel):
    """Opening types python_calc has no formula for yet: always refused."""

    model_config = {**ApiModel.model_config, "extra": "allow"}

    opening_type: Literal["TOTSURESU", "STRESS_RELIEF"]

    @field_validator("opening_type")
    @classmethod
    def _not_supported(cls, value: str) -> str:
        raise ValueError(f"opening_type {value} has no formula yet; use BOX, R_TYPE or SMART")


OpeningPartInput = Annotated[
    BoxOpeningPartInput | RTypeOpeningPartInput | SmartOpeningPartInput | UnsupportedOpeningPartInput,
    Field(discriminator="opening_type"),
]


class OpeningPartRequest(ApiModel):
    pole_request: PoleStandard3Request = Field(
        description=(
            "Body POST /api/pole/calculate design standard 3, persis seperti yang dikirim "
            "untuk run tiang. Tiang dihitung ulang di request ini; momen dan penampang "
            "bukaan diambil dari hasil itu."
        )
    )
    opening_parts: Annotated[list[OpeningPartInput], Field(min_length=1)] = Field(
        description="Bukaan, minimal satu. Hanya BOX, R_TYPE, dan SMART yang sudah punya rumus."
    )

    @model_validator(mode="after")
    def _names_are_unique(self):
        names = [item.name for item in self.opening_parts]
        if len(names) != len(set(names)):
            raise ValueError("opening_parts: name must be unique")
        return self
