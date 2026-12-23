"""Every value of python_calc's Foundation Caisson output is in the API response.

tests/fixtures/python_calc_v2/dst3_foundation_caisson_expected.json holds
python_calc's own output (``foundation_caissons`` of
application/output/standard_3.py) for the requests in
dst3_foundation_caisson_requests.json, written by
tools/make_python_calc_v2_fixtures.py. Values are compared exactly: the API does
not round them. Only the texts and labels of the legacy report are left out.
"""

import json
from pathlib import Path

import pytest

from app.engine import PYTHON_CALC_COMMIT

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "python_calc_v2"
REQUESTS = json.loads((FIXTURES / "dst3_foundation_caisson_requests.json").read_text())
EXPECTED = json.loads((FIXTURES / "dst3_foundation_caisson_expected.json").read_text())
URL = "/api/foundation-caisson/calculate"

REPORT_ONLY = {
    "mapping_status",
    "report_profile",
    "safety.formula",
    "safety.comparison_operator",
    "safety.engineering_note",
}
_COMMON_SLOTS = (
    "width_a_mm", "width_b_mm", "horizontal_load_n", "combined_moment_nm", "depth_mm",
    "soil_n_value", "soil_unit_weight_kn_m3", "passive_earth_pressure_coefficient",
    "internal_friction_angle_deg", "internal_friction_angle_rad", "wall_friction_angle_rad",
    "passive_pressure_angle_rad", "foundation_unit_weight_kn_m3", "ground_reaction_coefficient_factor",
    "horizontal_ground_reaction_coefficient_n_cm3", "horizontal_base_coefficient_n_cm3",
    "deformation_modulus_n_cm2", "horizontal_reference_width_cm",
    "vertical_ground_reaction_coefficient_n_cm3", "vertical_base_coefficient_n_cm3",
    "deformation_modulus_n_cm2", "vertical_reference_width_cm",
)
# The slots after the common ones. None: a report text (solver check, engineering note).
_METHOD_SLOTS = {
    "TRIANGULAR": (
        "foundation_weight_left_value_kn", "beta_deg", "beta_rad", "half_width_ratio_n", "beta_v1", "beta_v2",
        "k1", "k2", "k3", "rotation_angle_rad", "beta_equation_right_value_kn", "beta_accuracy_percent", None,
        "stability_demand", "stability_capacity", None,
    ),
    "TRAPEZOIDAL": ("k1", "k2", "k3", "rotation_angle_rad", "stability_demand", "stability_capacity", None),
}


def leaves(value, path: str = ""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from leaves(item, f"{path}.{key}" if path else key)
    else:
        yield path, value


def carried(api: dict) -> dict:
    """python_calc output path -> the API value that carries it."""
    flat = {**api, **api["soil_coefficients"], **api["beta_solver"], **api["calculation_values"]}
    error = api["beta_solver"]["relative_error"]
    flat["beta_accuracy_percent"] = None if error is None else error * 100.0
    values = {
        "name": api["name"],
        "caisson_type": api["caisson_type"],
        "calculation_method": api["calculation_method"],
        "evaluation_height_m": api["evaluation_height_m"],
        "source_wind_case": api["wind_case"]["code"],
        "source_wind_direction_deg": api["wind_case"]["angle_deg"],
        "safety.safety_factor": api["utilization_ratio"],
        "safety.limit": api["limit_ratio"],
        "safety.status": api["status"],
        "calculation_values.stability_demand": api["stability_demand"],
        "calculation_values.stability_capacity": api["stability_capacity"],
    }
    for name in ("horizontal_load_n", "combined_moment_nm", "width_a_mm", "width_b_mm", "depth_mm"):
        values[f"input.{name}"] = api[name]
    for block in ("soil_coefficients", "beta_solver", "calculation_values"):
        values |= {f"{block}.{key}": value for key, value in api[block].items()}
    slots = (*_COMMON_SLOTS, *_METHOD_SLOTS[api["calculation_method"]])
    values |= {
        f"numbered_output.{number}": flat[name] for number, name in enumerate(slots, start=1) if name is not None
    }
    return values


def report_text_slots(method: str) -> set[str]:
    slots = (*_COMMON_SLOTS, *_METHOD_SLOTS[method])
    return {f"numbered_output.{number}" for number, name in enumerate(slots, start=1) if name is None}


def test_fixtures_come_from_the_ported_python_calc_commit():
    assert EXPECTED["python_calc_v2_commit"] == PYTHON_CALC_COMMIT
    assert set(EXPECTED["scenarios"]) == set(REQUESTS)


def test_fixtures_cover_every_shape_and_method():
    profiles = {item["report_profile"] for items in EXPECTED["scenarios"].values() for item in items}
    assert profiles == {"ROUND_TRIANGULAR", "ROUND_TRAPEZOIDAL", "SQUARE_TRIANGULAR", "SQUARE_TRAPEZOIDAL"}


@pytest.mark.parametrize("name", REQUESTS)
def test_every_python_calc_caisson_value_is_in_the_response(client, name):
    response = client.post(URL, json=REQUESTS[name])
    assert response.status_code == 200, response.json()
    caissons = response.json()["data"]["foundation_caissons"]
    expected = EXPECTED["scenarios"][name]
    assert [item["name"] for item in caissons] == [item["name"] for item in expected]

    errors = []
    for item, api in zip(expected, caissons, strict=True):
        values = carried(api)
        skipped = REPORT_ONLY | report_text_slots(item["calculation_method"])
        for path, value in leaves(item):
            if path in skipped:
                continue
            if path not in values:
                errors.append(f"{path} ({item['name']}): not in the API response")
            elif values[path] != value:
                errors.append(f"{path} ({item['name']}): python_calc {value!r} != API {values[path]!r}")
    assert not errors, "\n".join(errors)
