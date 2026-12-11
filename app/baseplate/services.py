from app.baseplate.mappers import map_baseplates
from app.baseplate.schemas import BaseplateRequest
from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.domain.arm import ArmAssembly
from app.engine.domain.baseplate import (
    Round4Rib4BoltBaseplate,
    Square4Rib4BoltBaseplate,
    Square8Rib4BoltBaseplate,
    Square8Rib8BoltBaseplate,
)
from app.shared.errors import CalculationInputError
from app.shared.pole_inputs import PoleEngineInputs, pole_engine_inputs

# The request type of each baseplate_type. Square 8-rib 8-bolt is a subclass of
# 8-rib 4-bolt in python_calc, so the exact class matters.
_ENGINE_BASEPLATE = {
    "SQUARE_4_RIB_4_BOLT": Square4Rib4BoltBaseplate,
    "SQUARE_8_RIB_4_BOLT": Square8Rib4BoltBaseplate,
    "SQUARE_8_RIB_8_BOLT": Square8Rib8BoltBaseplate,
    "ROUND_4_RIB_4_BOLT": Round4Rib4BoltBaseplate,
}


def calculate_baseplates(request: BaseplateRequest) -> dict:
    pole = request.pole_request
    baseplates = tuple(_to_baseplate(item) for item in request.baseplates)
    try:
        inputs = pole_engine_inputs(pole, include_oblique=pole.include_oblique_wind)
    except ValueError as error:
        raise CalculationInputError(str(error)) from error
    try:
        bundle = _workflow(inputs, baseplates).calculate_with_baseplates(pole.evaluated_positions_m)
    except ValueError as error:
        raise _located(inputs, baseplates, pole.evaluated_positions_m, error) from error
    return map_baseplates(standard=inputs.standard, bundle=bundle)


def _workflow(inputs: PoleEngineInputs, baseplates: tuple) -> Standard34CalculationWorkflow:
    return Standard34CalculationWorkflow(
        **inputs.workflow_kwargs(),
        arm_assembly=ArmAssembly(inputs.arm_parts) if inputs.arm_parts else None,
        baseplates=baseplates,
    )


def _located(inputs, baseplates: tuple, positions, error: ValueError) -> CalculationInputError:
    """The engine error, on the baseplate that raises it when it is one baseplate's."""
    try:
        _workflow(inputs, ()).calculate_with_baseplates(positions)
    except ValueError as pole_error:
        # A pole rule (e.g. a position above every pole top), as in pole/calculate.
        return CalculationInputError(str(pole_error))
    for index, baseplate in enumerate(baseplates):
        try:
            _workflow(inputs, (baseplate,)).calculate_with_baseplates(positions)
        except ValueError as own_error:
            return CalculationInputError(str(own_error), field=f"baseplates.{index}")
    return CalculationInputError(str(error))


def _to_baseplate(item):
    return _ENGINE_BASEPLATE[item.baseplate_type](**item.model_dump(exclude={"baseplate_type"}))
