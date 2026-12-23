"""Structure request: one design standard 3 pole request with its opening parts, baseplates and caissons.

The items are the items of their own endpoints, so every field and rule is the
same. Every list may be empty: the structure is then the pole alone.
"""

from pydantic import Field, model_validator

from app.baseplate.schemas import BaseplateInput
from app.foundation_caisson.schemas import FoundationCaissonInput
from app.opening_part.schemas import OpeningPartInput
from app.shared.schemas.base import ApiModel
from app.shared.schemas.pole_request import PoleStandard3Request


class StructureRequest(ApiModel):
    pole_request: PoleStandard3Request = Field(
        description="Body POST /api/pole/calculate design standard 3, persis seperti untuk run tiang."
    )
    opening_parts: list[OpeningPartInput] = Field(
        default_factory=list,
        description="Item POST /api/opening-part/calculate. Kosong = tanpa opening part.",
    )
    baseplates: list[BaseplateInput] = Field(
        default_factory=list,
        description="Item POST /api/baseplate/calculate. Kosong = tanpa baseplate.",
    )
    foundation_caissons: list[FoundationCaissonInput] = Field(
        default_factory=list,
        description="Item POST /api/foundation-caisson/calculate. Kosong = tanpa Foundation Caisson.",
    )

    @model_validator(mode="after")
    def _names_are_unique(self):
        for field, items in (
            ("opening_parts", self.opening_parts),
            ("baseplates", self.baseplates),
            ("foundation_caissons", self.foundation_caissons),
        ):
            names = [item.name for item in items]
            if len(names) != len(set(names)):
                raise ValueError(f"{field}: name must be unique")
        return self
