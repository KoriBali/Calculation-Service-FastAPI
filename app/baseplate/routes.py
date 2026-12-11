from typing import Annotated

from fastapi import APIRouter, Body

from app.baseplate.docs import DESCRIPTION, REQUEST_EXAMPLES, RESPONSES
from app.baseplate.schemas import BaseplateRequest
from app.baseplate.services import calculate_baseplates
from app.shared.response import success_response

baseplate_router = APIRouter(prefix="/api/baseplate", tags=["baseplate"])


# Plain def: the engine is CPU-bound, so FastAPI runs it in its thread pool.
@baseplate_router.post(
    "/calculate",
    summary="Hitung baseplate tiang design standard 3",
    description=DESCRIPTION,
    responses=RESPONSES,
)
def calculate(data: Annotated[BaseplateRequest, Body(openapi_examples=REQUEST_EXAMPLES)]):
    # ValidationError and CalculationInputError become 422 in app/shared/errors.py.
    return success_response(calculate_baseplates(data))
