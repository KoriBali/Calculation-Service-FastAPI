"""Baseplate request: a design standard 3 pole request and the baseplates under it.

Each baseplate is a union discriminated by ``baseplate_type``. The types without
a formula in python_calc yet (TAFUBASE, STRONGBASE, N_BASE) have their own model
so they are refused on ``baseplate_type`` with a clear message. The size rules
of python_calc's baseplate input are checked here, so each one points at its field.
"""

from typing import Annotated, Literal

from pydantic import Field, PositiveFloat, field_validator, model_validator

from app.shared.schemas.base import ApiModel
from app.shared.schemas.pole_request import PoleStandard3Request

CONCRETE_STRENGTHS = (18, 21, 24)


class _BaseplateBase(ApiModel):
    name: str = Field(min_length=1, description="Nama baseplate, unik dalam satu request.")
    plate_thickness_mm: PositiveFloat = Field(description="Tebal plate (mm).")
    bolt_diameter_mm: PositiveFloat = Field(description="Diameter anchor bolt (mm).")
    concrete_strength_n_mm2: float = Field(
        default=18,
        description="Kuat tekan beton Fc (N/mm²): 18, 21, atau 24. Tidak dikirim = 18 (default python_calc).",
    )

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name cannot be blank")
        return value.strip()

    @field_validator("concrete_strength_n_mm2")
    @classmethod
    def _known_concrete(cls, value: float) -> float:
        if value not in CONCRETE_STRENGTHS:
            raise ValueError("concrete_strength_n_mm2 must be 18, 21, or 24")
        return value


class _SquareBaseplate(_BaseplateBase):
    width_mm: PositiveFloat = Field(description="Lebar plate persegi (mm).")
    bolt_pitch_mm: PositiveFloat = Field(description="Jarak antar anchor bolt (mm), lebih kecil dari lebar plate.")

    @model_validator(mode="after")
    def _bolts_inside_the_plate(self):
        if self.bolt_pitch_mm >= self.width_mm:
            raise ValueError("bolt_pitch_mm must be smaller than width_mm")
        return self


class Square4Rib4BoltInput(_SquareBaseplate):
    baseplate_type: Literal["SQUARE_4_RIB_4_BOLT"] = Field(description="Persegi, 4 rib, 4 bolt.")


class _Square8RibBaseplate(_SquareBaseplate):
    rib_angle_deg: float = Field(
        default=45,
        gt=0,
        lt=180,
        description="Sudut rib (derajat), 0 < sudut < 180. Tidak dikirim = 45 (default python_calc).",
    )


class Square8Rib4BoltInput(_Square8RibBaseplate):
    baseplate_type: Literal["SQUARE_8_RIB_4_BOLT"] = Field(description="Persegi, 8 rib, 4 bolt.")


class Square8Rib8BoltInput(_Square8RibBaseplate):
    baseplate_type: Literal["SQUARE_8_RIB_8_BOLT"] = Field(description="Persegi, 8 rib, 8 bolt.")


class Round4Rib4BoltInput(_BaseplateBase):
    baseplate_type: Literal["ROUND_4_RIB_4_BOLT"] = Field(description="Bulat, 4 rib, 4 bolt.")
    diameter_mm: PositiveFloat = Field(
        description="Diameter plate (mm), harus lebih besar dari diameter tiang di 0 m."
    )
    pitch_circle_diameter_mm: PositiveFloat = Field(
        description="Diameter lingkaran bolt / PCD (mm), lebih kecil dari diameter plate."
    )

    @model_validator(mode="after")
    def _bolts_inside_the_plate(self):
        if self.pitch_circle_diameter_mm >= self.diameter_mm:
            raise ValueError("pitch_circle_diameter_mm must be smaller than diameter_mm")
        return self


class UnsupportedBaseplateInput(ApiModel):
    """Baseplate types python_calc has no formula for yet: always refused."""

    model_config = {**ApiModel.model_config, "extra": "allow"}

    baseplate_type: Literal["TAFUBASE", "STRONGBASE", "N_BASE"]

    @field_validator("baseplate_type")
    @classmethod
    def _not_supported(cls, value: str) -> str:
        raise ValueError(
            f"baseplate_type {value} has no formula yet; use SQUARE_4_RIB_4_BOLT, "
            "SQUARE_8_RIB_4_BOLT, SQUARE_8_RIB_8_BOLT or ROUND_4_RIB_4_BOLT"
        )


BaseplateInput = Annotated[
    Square4Rib4BoltInput
    | Square8Rib4BoltInput
    | Square8Rib8BoltInput
    | Round4Rib4BoltInput
    | UnsupportedBaseplateInput,
    Field(discriminator="baseplate_type"),
]


class BaseplateRequest(ApiModel):
    pole_request: PoleStandard3Request = Field(
        description=(
            "Body POST /api/pole/calculate design standard 3, persis seperti yang dikirim "
            "untuk run tiang. Tiang dihitung ulang di request ini; momen dan diameter "
            "tiang di 0 m diambil dari hasil itu."
        )
    )
    baseplates: Annotated[list[BaseplateInput], Field(min_length=1)] = Field(
        description="Baseplate, minimal satu. Hanya tipe SQUARE_* dan ROUND_4_RIB_4_BOLT yang sudah punya rumus."
    )

    @model_validator(mode="after")
    def _names_are_unique(self):
        names = [item.name for item in self.baseplates]
        if len(names) != len(set(names)):
            raise ValueError("baseplates: name must be unique")
        return self
