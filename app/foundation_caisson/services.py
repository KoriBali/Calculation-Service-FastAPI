from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.domain.arm import ArmAssembly
from app.engine.domain.foundation_caisson import FoundationCaisson
from app.foundation_caisson.mappers import map_foundation_caissons
from app.foundation_caisson.schemas import FoundationCaissonRequest
from app.shared.errors import CalculationInputError
from app.shared.pole_inputs import PoleEngineInputs, pole_engine_inputs


def calculate_foundation_caissons(request: FoundationCaissonRequest) -> dict:
    pole = request.pole_request
    caissons = tuple(FoundationCaisson(**item.model_dump()) for item in request.foundation_caissons)
    try:
        inputs = pole_engine_inputs(pole, include_oblique=pole.include_oblique_wind)
    except ValueError as error:
        raise CalculationInputError(str(error)) from error
    try:
        bundle = _workflow(inputs, caissons).calculate_with_foundation_caissons(pole.evaluated_positions_m)
    except ValueError as error:
        raise _located(inputs, caissons, pole.evaluated_positions_m, error) from error
    return map_foundation_caissons(standard=inputs.standard, bundle=bundle)


def _workflow(inputs: PoleEngineInputs, caissons: tuple[FoundationCaisson, ...]) -> Standard34CalculationWorkflow:
    return Standard34CalculationWorkflow(
        **inputs.workflow_kwargs(),
        arm_assembly=ArmAssembly(inputs.arm_parts) if inputs.arm_parts else None,
        foundation_caissons=caissons,
    )


def _located(inputs, caissons: tuple, positions, error: ValueError) -> CalculationInputError:
    """The engine error, on the caisson that raises it when it is one caisson's."""
    try:
        _workflow(inputs, ()).calculate_with_foundation_caissons(positions)
    except ValueError as pole_error:
        # A pole rule (e.g. a position above every pole top), as in pole/calculate.
        return CalculationInputError(str(pole_error))
    for index, caisson in enumerate(caissons):
        try:
            _workflow(inputs, (caisson,)).calculate_with_foundation_caissons(positions)
        except ValueError as own_error:
            return CalculationInputError(str(own_error), field=f"foundation_caissons.{index}")
    return CalculationInputError(str(error))
