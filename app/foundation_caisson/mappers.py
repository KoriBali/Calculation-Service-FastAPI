"""Foundation Caisson engine results -> response ``data`` (foundation caisson schema 1.0).

Every number is the engine value as it is: python_calc rounds the ground reaction
coefficients and keeps the other values at full precision, and so does the API.

Status is the engine's own: OK only when the ratio is below 1.0, as for the
baseplate. The gateway copies ``status``, it never compares the ratio.

``recommendation`` never changes the caisson's own values, its status or the summary.
"""

from dataclasses import asdict

from app.engine.calculation.result import (
    Standard3FoundationCaissonCalculationBundle,
    Standard3FoundationCaissonEvaluationResult,
)
from app.engine.domain.foundation_caisson import FoundationCaissonRecommendation
from app.engine.domain.standards import DesignStandard

SCHEMA_VERSION = "1.0"

OK = "OK"
NG = "NG"
_LIMIT_RATIO = 1.0

_INPUT = (
    "width_a_mm",
    "width_b_mm",
    "depth_mm",
    "soil_n_value",
    "soil_unit_weight_kn_m3",
    "foundation_unit_weight_kn_m3",
    "ground_reaction_coefficient_factor",
)
_SOIL_COEFFICIENTS = (
    "internal_friction_angle_deg",
    "internal_friction_angle_rad",
    "wall_friction_angle_rad",
    "passive_pressure_angle_rad",
    "passive_earth_pressure_coefficient",
    "deformation_modulus_n_cm2",
    "horizontal_reference_width_cm",
    "vertical_reference_width_cm",
    "horizontal_base_coefficient_n_cm3",
    "vertical_base_coefficient_n_cm3",
    "horizontal_ground_reaction_coefficient_n_cm3",
    "vertical_ground_reaction_coefficient_n_cm3",
)
_CALCULATION_VALUES = (
    "half_width_ratio_n",
    "foundation_weight_left_value_kn",
    "beta_v1",
    "beta_v2",
    "beta_equation_right_value_kn",
    "trapezoidal_shape_factor",
    "k1",
    "k2",
    "k3",
    "rotation_angle_rad",
)


def map_foundation_caissons(
    *,
    standard: DesignStandard,
    bundle: Standard3FoundationCaissonCalculationBundle,
    recommendations: list[FoundationCaissonRecommendation | None],
) -> dict:
    """``recommendations`` has one entry per caisson result, in the same order."""
    caissons = [
        {**_caisson(item), "recommendation": _recommendation(recommendation)}
        for item, recommendation in zip(bundle.foundation_caisson_results, recommendations, strict=True)
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "design_standard": {"code": int(standard.code), "name": standard.name},
        "summary": _summary(caissons),
        "foundation_caissons": caissons,
    }


def _summary(caissons: list[dict]) -> dict:
    """NG if any caisson is NG. Governing = highest ratio; on a tie, the first."""
    governing = max(caissons, key=lambda item: item["utilization_ratio"])
    return {
        "status": NG if any(item["status"] == NG for item in caissons) else OK,
        "governing": {"name": governing["name"], "utilization_ratio": governing["utilization_ratio"]},
    }


def _caisson(item: Standard3FoundationCaissonEvaluationResult) -> dict:
    result = item.calculation

    def values(names: tuple[str, ...]) -> dict:
        return {name: getattr(result, name) for name in names}

    return {
        "name": result.name,
        "caisson_type": result.caisson_type.value,
        # The input as the engine used it, defaults included.
        **values(_INPUT),
        "evaluation_height_m": item.evaluated_position_m,
        "wind_case": {"code": item.source_wind_case_name, "angle_deg": item.source_wind_direction_deg},
        "horizontal_load_n": result.horizontal_load_n,
        "combined_moment_nm": result.combined_moment_nm,
        "calculation_method": result.calculation_method.value,
        "soil_coefficients": values(_SOIL_COEFFICIENTS),
        "beta_solver": asdict(result.beta_solver),
        "calculation_values": values(_CALCULATION_VALUES),
        "stability_demand": result.stability_demand,
        "stability_capacity": result.stability_capacity,
        "utilization_ratio": result.safety_factor,
        "limit_ratio": _LIMIT_RATIO,
        "status": result.status,
    }


def _recommendation(recommendation: FoundationCaissonRecommendation | None) -> dict | None:
    if recommendation is None:
        return None
    result = recommendation.result
    return {
        "width_a_mm": result.width_a_mm,
        "width_b_mm": result.width_b_mm,
        "depth_mm": result.depth_mm,
        "utilization_ratio": result.safety_factor,
        "target_ratio": recommendation.target_safety_factor,
        "status": result.status,
    }
