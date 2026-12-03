from typing import Annotated

from fastapi import APIRouter, Body

from app.opening_part.docs import DESCRIPTION, REQUEST_EXAMPLES, RESPONSES
from app.opening_part.schemas import OpeningPartRequest
from app.opening_part.services import calculate_opening_parts
from app.shared.response import success_response

opening_part_router = APIRouter(prefix="/api/opening-part", tags=["opening-part"])


# Plain def: the engine is CPU-bound, so FastAPI runs it in its thread pool.
@opening_part_router.post(
    "/calculate",
    summary="Hitung bukaan (opening part) tiang design standard 3",
    description=DESCRIPTION,
    responses=RESPONSES,
)
def calculate(data: Annotated[OpeningPartRequest, Body(openapi_examples=REQUEST_EXAMPLES)]):
    # ValidationError and CalculationInputError become 422 in app/shared/errors.py.
    return success_response(calculate_opening_parts(data))
