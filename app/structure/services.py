"""One call for the pole, its opening parts, its baseplates and its caissons.

Each part is the ``data`` of its own endpoint, built by that endpoint's own
service from the same pole request, so it is identical to calling those
endpoints one by one. One difference: the pole's moment equations also have the
opening heights among their H symbols, so one schematic fits the whole report.
This feature is the only one that imports other
features; no feature imports it.
"""

from app.baseplate.schemas import BaseplateRequest
from app.baseplate.services import calculate_baseplates
from app.foundation_caisson.schemas import FoundationCaissonRequest
from app.foundation_caisson.services import calculate_foundation_caissons
from app.opening_part.schemas import OpeningPartRequest
from app.opening_part.services import calculate_opening_parts
from app.pole.services import calculate_pole
from app.structure.schemas import StructureRequest

SCHEMA_VERSION = "1.0"

OK = "OK"
NG = "NG"


def calculate_structure(request: StructureRequest) -> dict:
    pole_request = request.pole_request
    pole = calculate_pole(
        pole_request, opening_heights_m=tuple(item.evaluation_height_m for item in request.opening_parts)
    )
    opening_part = None
    if request.opening_parts:
        opening_part = calculate_opening_parts(
            OpeningPartRequest(pole_request=pole_request, opening_parts=request.opening_parts)
        )
    baseplate = None
    if request.baseplates:
        baseplate = calculate_baseplates(
            BaseplateRequest(pole_request=pole_request, baseplates=request.baseplates)
        )
    foundation_caisson = None
    if request.foundation_caissons:
        foundation_caisson = calculate_foundation_caissons(
            FoundationCaissonRequest(pole_request=pole_request, foundation_caissons=request.foundation_caissons)
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "design_standard": pole["design_standard"],
        "summary": _summary(pole, opening_part, baseplate, foundation_caisson),
        "pole": pole,
        "opening_part": opening_part,
        "baseplate": baseplate,
        "foundation_caisson": foundation_caisson,
    }


def _summary(
    pole: dict,
    opening_part: dict | None,
    baseplate: dict | None,
    foundation_caisson: dict | None = None,
) -> dict:
    """NG if any part is NG, from each part's own status (the limits differ per part).

    Governing = highest ratio of the parts' own governing checks; on a tie, the
    pole first, then the opening part, the baseplate and the foundation caisson.
    """
    candidates = [pole["summary"]["governing"]]
    statuses = [pole["summary"]["status"]]
    for component, part in (
        ("opening_part", opening_part),
        ("baseplate", baseplate),
        ("foundation_caisson", foundation_caisson),
    ):
        if part is not None:
            candidates.append({"component": component, **part["summary"]["governing"]})
            statuses.append(part["summary"]["status"])
    return {
        "status": NG if NG in statuses else OK,
        "governing": max(candidates, key=lambda item: item["utilization_ratio"]),
    }
