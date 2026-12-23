"""Foundation Caisson request: a design standard 3 pole request and its caissons.

The fields and defaults are those of python_calc's ``FoundationCaisson``. Its size
rules (equal sides, depth against the plan size) are left to the engine, which
refuses the caisson that breaks one.
"""

from typing import Annotated, Literal

from pydantic import Field, PositiveFloat, field_validator, model_validator

from app.engine.domain.foundation_caisson import FoundationCaisson
from app.shared.schemas.base import ApiModel
from app.shared.schemas.pole_request import PoleStandard3Request


class FoundationCaissonInput(ApiModel):
    name: str = Field(min_length=1, description="Nama caisson, unik dalam satu request.")
    caisson_type: Literal["ROUND", "SQUARE"] = Field(description="Bentuk denah: bulat atau persegi.")
    width_a_mm: PositiveFloat = Field(description="Ukuran denah A (mm). ROUND: diameter. SQUARE: sisi.")
    width_b_mm: PositiveFloat = Field(description="Ukuran denah B (mm). Harus sama dengan width_a_mm.")
    depth_mm: PositiveFloat = Field(description="Kedalaman (mm), 0,5 sampai 5,8 kali ukuran denah.")
    # The defaults are read from the engine, so they follow python_calc.
    soil_n_value: PositiveFloat = Field(
        default=FoundationCaisson.soil_n_value,
        description="N-value tanah. Tidak dikirim = default python_calc.",
    )
    soil_unit_weight_kn_m3: PositiveFloat = Field(
        default=FoundationCaisson.soil_unit_weight_kn_m3,
        description="Berat isi tanah γ (kN/m³). Tidak dikirim = default python_calc.",
    )
    foundation_unit_weight_kn_m3: PositiveFloat = Field(
        default=FoundationCaisson.foundation_unit_weight_kn_m3,
        description="Berat isi pondasi γc (kN/m³). Tidak dikirim = default python_calc.",
    )
    ground_reaction_coefficient_factor: PositiveFloat = Field(
        default=FoundationCaisson.ground_reaction_coefficient_factor,
        description="Faktor koefisien reaksi tanah α. Tidak dikirim = default python_calc.",
    )

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name cannot be blank")
        return value.strip()


class FoundationCaissonRequest(ApiModel):
    pole_request: PoleStandard3Request = Field(
        description=(
            "Body POST /api/pole/calculate design standard 3, persis seperti yang dikirim "
            "untuk run tiang. Tiang dihitung ulang di request ini; beban caisson diambil "
            "dari posisi terendah di evaluated_positions_m."
        )
    )
    foundation_caissons: Annotated[list[FoundationCaissonInput], Field(min_length=1)] = Field(
        description="Foundation Caisson, minimal satu."
    )

    @model_validator(mode="after")
    def _names_are_unique(self):
        names = [item.name for item in self.foundation_caissons]
        if len(names) != len(set(names)):
            raise ValueError("foundation_caissons: name must be unique")
        return self
