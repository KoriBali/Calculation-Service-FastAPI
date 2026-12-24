from dataclasses import fields

from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.domain.arm import ArmAssembly
from app.engine.domain.foundation_caisson import (
    FoundationCaisson,
    FoundationCaissonInput,
    FoundationCaissonRecommendation,
    FoundationCaissonResult,
)
from app.engine.domain.standards import DesignStandard
from app.foundation_caisson.mappers import map_foundation_caissons
from app.foundation_caisson.schemas import FoundationCaissonRequest
from app.shared.errors import CalculationInputError
from app.shared.pole_inputs import PoleEngineInputs, pole_engine_inputs

# Sizes tried per caisson before giving up, about one second of work. The engine checks it
# before each new width, so the depths of the last width are still all tried.
# Ordinary input needs under 300; the engine's own limit takes over ten seconds.
MAX_RECOMMENDATION_CALCULATIONS = 1_000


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
    recommendations = [_recommend(inputs.standard, item.calculation) for item in bundle.foundation_caisson_results]
    return map_foundation_caissons(standard=inputs.standard, bundle=bundle, recommendations=recommendations)


def _recommend(standard: DesignStandard, result: FoundationCaissonResult) -> FoundationCaissonRecommendation | None:
    """The engine's recommended size under the same loads and soil, or None when it finds none.

    The recommendation is extra information: a failed search never rejects a caisson
    that was calculated.
    """
    calculation_input = FoundationCaissonInput(
        **{field.name: getattr(result, field.name) for field in fields(FoundationCaissonInput)}
    )
    calculator = standard.foundation_caisson_policy.calculator_for(result.caisson_type)
    try:
        return calculator.recommend(calculation_input, maximum_calculations=MAX_RECOMMENDATION_CALCULATIONS)
    except (RuntimeError, ValueError, ArithmeticError):
        return None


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
