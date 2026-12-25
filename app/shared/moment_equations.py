"""Moment equations of design standard 3: engine results -> symbols, terms and text.

app/engine/equations.py, copied from python_calc, owns the notation. This module
feeds it this service's results and gives the response layout. Shared because
the opening part response carries the equation of the position its moment comes
from.

The terms follow the row order of the response, so P1 is the first load row.
Loads and moments come from the engine; the text is never evaluated.
"""

from collections.abc import Iterable
from math import fsum
from types import SimpleNamespace

from app.engine.calculation.result import ArmPartCalculationResult, Standard34CalculationResult
from app.engine.calculation.rounding import CalculationValueType, rounding_profile_for
from app.engine.domain.arm import ArmPart
from app.engine.domain.direct_object import DirectObject
from app.engine.domain.overhead_wire import OverheadWire
from app.engine.domain.pole import PoleObject
from app.engine.domain.standards import DesignStandard
from app.engine.equations import ArmEquations, PoleEquations


def pole_moment_equations(
    *,
    standard: DesignStandard,
    poles: tuple[PoleObject, ...],
    direct_objects: tuple[DirectObject, ...],
    wires: tuple[OverheadWire, ...],
    arm_parts: tuple[ArmPart, ...],
    base_elevation_m: float,
    positions: tuple[Standard34CalculationResult, ...],
    opening_heights_m: Iterable[float],
) -> list[dict]:
    """One entry per evaluated position: the ordinary wind moment, STRAIGHT wind.

    H symbols are numbered once for the whole structure, so the opening heights
    are needed whenever the structure has openings.
    """
    rounding = rounding_profile_for(standard.code)
    equations = PoleEquations(SimpleNamespace(
        poles=poles,
        base_elevation_m=base_elevation_m,
        direct_objects=direct_objects,
        overhead_wires=wires,
        arm_assembly=SimpleNamespace(arm_parts=arm_parts),
        opening_part_results=[SimpleNamespace(evaluation_height_m=height) for height in opening_heights_m],
        calculation_results=positions,
    ))
    return [_layout(equations.build(result, _load_rows(rounding, result))) for result in positions]


def arm_moment_equations(
    standard: DesignStandard,
    arm_parts: tuple[ArmPart, ...],
    arm_results: tuple[ArmPartCalculationResult, ...],
) -> list[dict]:
    """One entry per arm: the fix load and wind moment at the arm support.

    L symbols are numbered on from arm to arm; W and P start again on each arm.
    """
    rounding = rounding_profile_for(standard.code)
    equations = ArmEquations()
    return [
        _layout(equations.build(_arm(rounding, part, result), number))
        for number, (part, result) in enumerate(zip(arm_parts, arm_results, strict=True), 1)
    ]


def _layout(equations: dict) -> dict:
    # A list, because a JSON object may lose its key order when it is stored.
    dimensions = equations.pop("dimensions_m")
    return {
        "dimensions": [{"symbol": symbol, "value_m": value} for symbol, value in dimensions.items()],
        **equations,
    }


def _load_rows(rounding, result: Standard34CalculationResult) -> list[dict]:
    """The loads at one position, in the order of the response's load_rows."""
    def row(source_type, name, elevation_m, quantity, wind_load_n, load_center_height_m, wind_moment_nm):
        return {
            "source_type": source_type,
            "name": name,
            "elevation_m": elevation_m,
            "quantity": quantity,
            "unit_wind_load_n": rounding.apply(wind_load_n / quantity, CalculationValueType.LOAD),
            "load_center_height_m": load_center_height_m,
            "wind_moment_nm": wind_moment_nm,
        }

    rows = []
    # The first direction is STRAIGHT.
    for item in result.direct_object_aggregation.direct_object_results:
        wind = item.directional_results[0]
        rows.append(row(
            "DIRECT_OBJECT", item.object_name, item.elevation_m, item.quantity,
            wind.wind_load_n, item.load_center_height_m, wind.wind_moment_nm,
        ))
    for item in result.overhead_wire_aggregation.wire_results:
        wind = item.directional_results[0]
        rows.append(row(
            "OVERHEAD_WIRE", item.wire_name, item.elevation_m, 1,
            wind.wind_load_n, item.load_center_height_m, wind.wind_moment_nm,
        ))
    for arm in result.arm_aggregation.arm_results if result.arm_aggregation else ():
        winds = [item.directional_results[0] for item in arm.object_results]
        rows.append(row(
            "ARM", arm.arm_name, arm.installation_height_m, 1,
            rounding.apply(fsum(wind.wind_load_n for wind in winds), CalculationValueType.LOAD),
            arm.object_results[0].load_center_height_m,
            rounding.apply(fsum(wind.wind_moment_at_pole_x_nm for wind in winds), CalculationValueType.MOMENT),
        ))
    # pole_results starts at the evaluated (lowest active) segment.
    for item in reversed(result.pole_aggregation.pole_results):
        rows.append(row(
            "POLE", item.geometry.pole_name, item.geometry.active_top_m, 1,
            item.wind_load_n, item.geometry.load_center_height_m, item.wind_moment_nm,
        ))
    return rows


def _arm(rounding, part: ArmPart, result: ArmPartCalculationResult) -> dict:
    objects = []
    for item in result.object_results:
        # objects[0] is the arm body.
        quantity = 1 if item.object_index == 0 else part.mounted_objects[item.object_index - 1].quantity
        objects.append({
            "index": item.object_index,
            "name": item.object_name,
            "quantity": quantity,
            "unit_fix_load_n": rounding.apply(item.fix_load_n / quantity, CalculationValueType.LOAD),
            "unit_front_wind_load_n": rounding.apply(
                item.front_wind_load_n / quantity, CalculationValueType.LOAD
            ),
            "horizontal_load_distance_m": item.horizontal_load_distance_m,
            "wind_load_distance_m": item.wind_load_distance_m,
            "moment_due_to_fix_load_nm": item.fix_load_moment_at_arm_support_nm,
            "moment_due_to_wind_load_nm": item.wind_moment_at_arm_support_nm,
        })
    return {
        "total_length_m": part.arm.total_length_m,
        "exposed_length_m": part.arm.exposed_length_m,
        "objects": objects,
        "totals": {
            "moment_due_to_fix_load_nm": result.total_fix_load_moment_at_arm_support_nm,
            "moment_due_to_wind_load_nm": result.total_wind_moment_at_arm_support_nm,
        },
    }
