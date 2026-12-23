from typing import Annotated

from fastapi import APIRouter, Body

from app.foundation_caisson.docs import DESCRIPTION, REQUEST_EXAMPLES, RESPONSES
from app.foundation_caisson.schemas import FoundationCaissonRequest
from app.foundation_caisson.services import calculate_foundation_caissons
from app.shared.response import success_response

foundation_caisson_router = APIRouter(prefix="/api/foundation-caisson", tags=["foundation-caisson"])


# Plain def: the engine is CPU-bound, so FastAPI runs it in its thread pool.
@foundation_caisson_router.post(
    "/calculate",
    summary="Hitung Foundation Caisson tiang design standard 3",
    description=DESCRIPTION,
    responses=RESPONSES,
)
def calculate(data: Annotated[FoundationCaissonRequest, Body(openapi_examples=REQUEST_EXAMPLES)]):
    # ValidationError and CalculationInputError become 422 in app/shared/errors.py.
    return success_response(calculate_foundation_caissons(data))
