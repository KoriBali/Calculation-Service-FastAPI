"""Opening part engine results -> response ``data`` (opening part schema 1.0).

The layout is this service's own (schema 1.0, fixed before python_calc had a
JSON mapping for the opening part). Every value of python_calc's own opening
part output is carried with python_calc's formula. Every number leaves this service final
(the gateway does not round):

- the calculators already round R, R0, the angles and their sin/cos, Ix/Iy, Zx,
  Zy1, Zy2, the stress and the ratio at the VBA boundaries; those values are
  sent as they are;
- the values python_calc keeps at full precision on purpose (Box c..h, R-Type h
  and g, R-Type Iy, the Smart Opening geometry) are rounded here for display
  only: lengths and areas to 2 decimals, the precision of R/R0 (mm) and Ix/Iy
  (cm4), and the Smart angle to 3, like the Box and R-Type angles. They are
  never fed back into a calculation; Z, stress and ratio come from the engine.

Status is OK/NG as in the pole response; python_calc's ``safety_factor`` is
stress / allowable, so it is sent as ``utilization_ratio``.
"""

from dataclasses import asdict

from app.engine.calculation.result import (
    Standard3CalculationBundle,
    Standard3OpeningPartEvaluationResult,
)
from app.engine.calculation.rounding import DecimalRoundingPolicy
from app.engine.domain.standards import DesignStandard

SCHEMA_VERSION = "1.0"

OK = "OK"
NG = "NG"
_STATUS = {"O.K": OK, "N.G": NG}
# python_calc: the opening is O.K when stress / allowable <= 1.0.
_LIMIT_RATIO = 1.0

_DECIMAL = DecimalRoundingPolicy()
# Values python_calc leaves at full precision, per result section, and the
# decimals they are shown with.
_SMART_GEOMETRY = (
    "flat_bar_crossing_x_mm", "upper_flat_bar_crossing_y_mm", "lower_flat_bar_crossing_y_mm",
    "pole_after_cut_centroid_x_mm", "flat_bar_centroid_x_mm", "upper_flat_bar_centroid_y_mm",
    "lower_flat_bar_centroid_y_mm", "pole_after_cut_area_mm2", "flat_bar_area_mm2",
    "combined_centroid_x_mm", "distance_to_flat_bar_edge_mm", "distance_to_pole_edge_mm",
)
_DISPLAY_DECIMALS = {
    "geometry": {
        **dict.fromkeys(("c_mm", "d_mm", "e_mm", "f_mm", "g_mm", "h_mm", "centroid_offset_h_mm"), 2),
        **dict.fromkeys(_SMART_GEOMETRY, 2),
        # Smart only; python_calc already rounds the Box and R-Type angle to 3.
        "opening_half_angle_rad": 3,
    },
    "section_properties": {"moment_of_inertia_y_cm4": 2},
}
_GOVERNING = ("governing_section_modulus_cm3", "governing_section_modulus_name")
# python_calc's report note per moment source; the governing section ends it.
_ENGINEERING_NOTE = {
    "LOWEST_EVALUATED_HEIGHT": "安全側として、地際部の応力を採用し最弱断面方向にて検討する。",
    "ACTUAL_OPENING_HEIGHT": "開口部下端での応力を採用し最弱断面方向にて検討する。",
}


def map_opening_parts(
    *,
    standard: DesignStandard,
    request,
    bundle: Standard3CalculationBundle,
    equations_by_height: dict[float, dict],
) -> dict:
    """``equations_by_height`` has the moment equations of every evaluated position."""
    openings = [
        {
            **_opening_part(item, result),
            # The wind moment alone; max_bending_moment_nm is the combined moment.
            "equations": equations_by_height[result.moment_evaluation_height_m],
        }
        for item, result in zip(request.opening_parts, bundle.opening_part_results, strict=True)
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "design_standard": {"code": int(standard.code), "name": standard.name},
        "summary": _summary(openings),
        "opening_parts": openings,
    }


def _summary(openings: list[dict]) -> dict:
    """NG if any opening is NG. Governing = highest ratio; on a tie, the first.

    Only the openings of this request: the pole's own status is not part of it.
    """
    governing = max(openings, key=lambda item: item["utilization_ratio"])
    return {
        "status": NG if any(item["status"] == NG for item in openings) else OK,
        "governing": {
            "name": governing["name"],
            "utilization_ratio": governing["utilization_ratio"],
        },
    }


def _opening_part(item, result: Standard3OpeningPartEvaluationResult) -> dict:
    calculation = result.calculation
    section = _section(calculation.section_properties)
    return {
        "name": result.opening_part_name,
        "opening_type": item.opening_type,
        "evaluation_height_m": result.evaluation_height_m,
        "moment_source": result.moment_source,
        **_opening_input(item),
        "moment_evaluation_height_m": result.moment_evaluation_height_m,
        "max_bending_moment_nm": result.max_bending_moment_nm,
        "pole_name": result.evaluated_pole_name,
        "material": result.material_name,
        "pole_diameter_mm": result.pole_diameter_mm,
        "pole_thickness_mm": result.pole_thickness_mm,
        "geometry": _rounded_for_display("geometry", asdict(calculation.geometry)),
        "section_properties": section,
        "governing_section_modulus_name": calculation.section_properties.governing_section_modulus_name,
        "governing_section_modulus_cm3": calculation.section_properties.governing_section_modulus_cm3,
        "bending_stress_n_mm2": calculation.bending_stress_n_mm2,
        "allowable_stress_n_mm2": calculation.allowable_bending_n_mm2,
        "utilization_ratio": calculation.safety_factor,
        "limit_ratio": _LIMIT_RATIO,
        "status": _STATUS[calculation.status],
        "engineering_note": f"{_ENGINEERING_NOTE[result.moment_source]}({result.critical_section_axis})",
    }


def _opening_input(item) -> dict:
    """The opening's own input, echoed for the report."""
    values = {"opening_width_mm": item.opening_width_mm}
    if item.opening_type == "BOX":
        values.update(
            box_width_mm=item.box_width_mm,
            box_dehaba_mm=item.box_dehaba_mm,
            box_thickness_mm=item.box_thickness_mm,
        )
    if item.opening_type == "SMART":
        values.update(
            flat_bar_thickness_mm=item.flat_bar_thickness_mm,
            flat_bar_length_mm=item.flat_bar_length_mm,
            flat_bar_distance_mm=item.flat_bar_distance_mm,
        )
    return values


def _section(section_properties) -> dict:
    values = asdict(section_properties)
    for key in _GOVERNING:
        values.pop(key)
    return _rounded_for_display("section_properties", values)


def _rounded_for_display(part: str, values: dict) -> dict:
    decimals = _DISPLAY_DECIMALS[part]
    return {
        key: _DECIMAL.apply(value, decimals[key]) if key in decimals else value
        for key, value in values.items()
    }
