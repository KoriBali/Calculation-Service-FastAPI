"""One call for the pole, its opening parts and its baseplates.

Each part is the ``data`` of its own endpoint, built by that endpoint's own
service from the same pole request, so it is identical to calling the three
endpoints one by one. This feature is the only one that imports other
features; no feature imports it.
"""

from app.baseplate.schemas import BaseplateRequest
from app.baseplate.services import calculate_baseplates
from app.opening_part.schemas import OpeningPartRequest
from app.opening_part.services import calculate_opening_parts
from app.pole.services import calculate_pole
from app.structure.schemas import StructureRequest

SCHEMA_VERSION = "1.0"

OK = "OK"
NG = "NG"


def calculate_structure(request: StructureRequest) -> dict:
    pole_request = request.pole_request
    pole = calculate_pole(pole_request)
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
    return {
        "schema_version": SCHEMA_VERSION,
        "design_standard": pole["design_standard"],
        "summary": _summary(pole, opening_part, baseplate),
        "pole": pole,
        "opening_part": opening_part,
        "baseplate": baseplate,
    }


def _summary(pole: dict, opening_part: dict | None, baseplate: dict | None) -> dict:
    """NG if any part is NG, from each part's own status (the limits differ per part).

    Governing = highest ratio of the parts' own governing checks; on a tie, the
    pole first, then the opening part, then the baseplate.
    """
    candidates = [pole["summary"]["governing"]]
    statuses = [pole["summary"]["status"]]
    for component, part in (("opening_part", opening_part), ("baseplate", baseplate)):
        if part is not None:
            candidates.append({"component": component, **part["summary"]["governing"]})
            statuses.append(part["summary"]["status"])
    return {
        "status": NG if NG in statuses else OK,
        "governing": max(candidates, key=lambda item: item["utilization_ratio"]),
    }
