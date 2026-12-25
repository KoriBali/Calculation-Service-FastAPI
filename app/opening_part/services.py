from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.domain.arm import ArmAssembly
from app.engine.domain.opening_part import BoxTypeOpeningPart, RTypeOpeningPart, SmartOpeningPart
from app.opening_part.mappers import map_opening_parts
from app.opening_part.schemas import OpeningPartRequest
from app.shared.errors import CalculationInputError
from app.shared.moment_equations import pole_moment_equations
from app.shared.pole_inputs import PoleEngineInputs, pole_engine_inputs


def calculate_opening_parts(request: OpeningPartRequest) -> dict:
    pole = request.pole_request
    _check_heights(request)
    openings = tuple(_to_opening_part(item) for item in request.opening_parts)
    try:
        inputs = pole_engine_inputs(pole, include_oblique=pole.include_oblique_wind)
    except ValueError as error:
        raise CalculationInputError(str(error)) from error
    try:
        bundle = _workflow(inputs, openings).calculate_with_opening_parts(pole.evaluated_positions_m)
    except ValueError as error:
        raise _located(inputs, openings, pole.evaluated_positions_m, error) from error
    positions = bundle.evaluated_position_results
    equations = pole_moment_equations(
        standard=inputs.standard,
        poles=inputs.poles,
        direct_objects=inputs.direct_objects,
        wires=inputs.wires,
        arm_parts=inputs.arm_parts,
        base_elevation_m=pole.base_elevation_m,
        positions=positions,
        opening_heights_m=[item.evaluation_height_m for item in request.opening_parts],
    )
    return map_opening_parts(
        standard=inputs.standard,
        request=request,
        bundle=bundle,
        equations_by_height={
            position.evaluated_position_m: item for position, item in zip(positions, equations, strict=True)
        },
    )


def _workflow(inputs: PoleEngineInputs, openings: tuple) -> Standard34CalculationWorkflow:
    return Standard34CalculationWorkflow(
        **inputs.workflow_kwargs(),
        arm_assembly=ArmAssembly(inputs.arm_parts) if inputs.arm_parts else None,
        opening_parts=openings,
    )


def _check_heights(request: OpeningPartRequest) -> None:
    """The engine rule base <= height < top of the highest pole, on the field."""
    pole = request.pole_request
    top = max(item.top_elevation_m for item in pole.poles)
    for index, item in enumerate(request.opening_parts):
        if not pole.base_elevation_m <= item.evaluation_height_m < top:
            raise CalculationInputError(
                f"Opening Part {item.name!r} height must be within the Pole assembly "
                f"({pole.base_elevation_m} <= evaluation_height_m < {top})",
                field=f"opening_parts.{index}.evaluation_height_m",
            )


def _located(inputs, openings: tuple, positions, error: ValueError) -> CalculationInputError:
    """The engine error, on the opening that raises it when it is one opening's."""
    try:
        _workflow(inputs, ()).calculate_with_opening_parts(positions)
    except ValueError as pole_error:
        # A pole rule (e.g. a position above every pole top), as in pole/calculate.
        return CalculationInputError(str(pole_error))
    for index, opening in enumerate(openings):
        try:
            _workflow(inputs, (opening,)).calculate_with_opening_parts(positions)
        except ValueError as own_error:
            return CalculationInputError(str(own_error), field=f"opening_parts.{index}")
    return CalculationInputError(str(error))


def _to_opening_part(item) -> BoxTypeOpeningPart | RTypeOpeningPart | SmartOpeningPart:
    shared = {
        "name": item.name,
        "evaluation_height_m": item.evaluation_height_m,
        "opening_width_mm": item.opening_width_mm,
        "moment_source": item.moment_source,
    }
    if item.opening_type == "BOX":
        return BoxTypeOpeningPart(
            **shared,
            box_width_mm=item.box_width_mm,
            box_dehaba_mm=item.box_dehaba_mm,
            box_thickness_mm=item.box_thickness_mm,
        )
    if item.opening_type == "SMART":
        return SmartOpeningPart(
            **shared,
            flat_bar_thickness_mm=item.flat_bar_thickness_mm,
            flat_bar_length_mm=item.flat_bar_length_mm,
            flat_bar_distance_mm=item.flat_bar_distance_mm,
        )
    return RTypeOpeningPart(**shared)
