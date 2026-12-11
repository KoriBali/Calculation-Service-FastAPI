from typing import Annotated

from fastapi import APIRouter, Body

from app.shared.response import success_response
from app.structure.docs import DESCRIPTION, REQUEST_EXAMPLES, RESPONSES
from app.structure.schemas import StructureRequest
from app.structure.services import calculate_structure

structure_router = APIRouter(prefix="/api/structure", tags=["structure"])


# Plain def: the engine is CPU-bound, so FastAPI runs it in its thread pool.
@structure_router.post(
    "/calculate",
    summary="Hitung tiang, opening part, dan baseplate design standard 3 sekaligus",
    description=DESCRIPTION,
    responses=RESPONSES,
)
def calculate(data: Annotated[StructureRequest, Body(openapi_examples=REQUEST_EXAMPLES)]):
    # ValidationError and CalculationInputError become 422 in app/shared/errors.py.
    return success_response(calculate_structure(data))
