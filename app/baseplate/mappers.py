"""Baseplate engine results -> response ``data`` (baseplate schema 1.0).

Every value of python_calc's own baseplate output (application/output/standard_3.py)
is carried; its numbered report slots hold the same values and are not sent.
python_calc rounds every baseplate value, so the numbers are sent as they are.

Status is OK/NG as in the pole response. python_calc passes a check only when
its ratio is below 1.0: a ratio of exactly 1.0 is NG here, unlike the pole and
the opening part. The gateway copies ``status``, it never compares the ratio.
"""

from dataclasses import asdict

from app.engine.calculation.result import (
    Standard3BaseplateCalculationBundle,
    Standard3BaseplateEvaluationResult,
)
from app.engine.domain.standards import DesignStandard

SCHEMA_VERSION = "1.0"

OK = "OK"
NG = "NG"
_STATUS = {"O.K": OK, "N.G": NG}
_LIMIT_RATIO = 1.0


def map_baseplates(*, standard: DesignStandard, bundle: Standard3BaseplateCalculationBundle) -> dict:
    baseplates = [_baseplate(item) for item in bundle.baseplate_results]
    return {
        "schema_version": SCHEMA_VERSION,
        "design_standard": {"code": int(standard.code), "name": standard.name},
        "summary": _summary(baseplates),
        "baseplates": baseplates,
    }


def _summary(baseplates: list[dict]) -> dict:
    """NG if any baseplate is NG. Governing = highest check ratio; on a tie, the first."""
    item, check = max(
        ((item, check) for item in baseplates for check in item["checks"]),
        key=lambda pair: pair[1]["utilization_ratio"],
    )
    return {
        "status": NG if any(item["status"] == NG for item in baseplates) else OK,
        "governing": {
            "name": item["name"],
            "check": check["check"],
            "utilization_ratio": check["utilization_ratio"],
        },
    }


def _baseplate(item: Standard3BaseplateEvaluationResult) -> dict:
    result = item.calculation
    # The input as the engine used it, defaults included.
    baseplate_input = asdict(result.baseplate_input)
    baseplate_input.pop("name")
    anchor_bolt = asdict(result.anchor_bolt)
    anchor_bolt.pop("tensile_check")
    return {
        "name": result.baseplate_name,
        "baseplate_type": result.baseplate_type.value,
        **baseplate_input,
        "evaluation_height_m": item.evaluated_position_m,
        "wind_case": {"code": item.source_wind_case_name, "angle_deg": item.source_wind_direction_deg},
        "pole_name": item.evaluated_pole_name,
        "pole_diameter_mm": item.pole_diameter_at_base_mm,
        "max_combined_moment_nm": result.max_combined_moment_nm,
        "geometry": asdict(result.geometry),
        "anchor_bolt": anchor_bolt,
        "plate": {
            "bending_effect_value": result.plate_bending_effect_value,
            "bending_effect_unit": result.plate_bending_effect_unit,
        },
        "checks": [
            _check("anchor_tension", result.anchor_bolt.tensile_check),
            _check("plate_bending", result.plate_check),
        ],
        "status": _STATUS[result.overall_status],
    }


def _check(name: str, check) -> dict:
    return {
        "check": name,
        "stress_n_mm2": check.stress_n_mm2,
        "allowable_stress_n_mm2": check.allowable_stress_n_mm2,
        "utilization_ratio": check.utilization_ratio,
        "limit_ratio": _LIMIT_RATIO,
        "status": _STATUS[check.status],
    }
