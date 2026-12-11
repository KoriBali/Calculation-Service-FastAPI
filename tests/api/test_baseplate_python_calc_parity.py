"""Every value of python_calc's baseplate output is in the API response.

tests/fixtures/python_calc_v2/dst3_baseplate_expected.json holds python_calc's
own baseplate output (``baseplates`` of application/output/standard_3.py,
without its numbered report slots) for the requests in
dst3_baseplate_requests.json, written by tools/make_python_calc_v2_fixtures.py.
The API keeps its own layout, so each python_calc value is looked up where the
API carries it. Values are compared exactly; every python_calc leaf must be found.
"""

import json
from pathlib import Path

import pytest

from app.engine import PYTHON_CALC_COMMIT

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "python_calc_v2"
REQUESTS = json.loads((FIXTURES / "dst3_baseplate_requests.json").read_text())
EXPECTED = json.loads((FIXTURES / "dst3_baseplate_expected.json").read_text())
URL = "/api/baseplate/calculate"

_STATUS = {"O.K": "OK", "N.G": "NG"}
_STATUS_PATHS = {"overall_status", "anchor_bolt.status", "plate.status"}


def leaves(value, path: str = ""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from leaves(item, f"{path}.{key}" if path else key)
    else:
        yield path, value


def carried(api: dict) -> dict:
    """python_calc output path -> the API value that carries it."""
    checks = {check["check"]: check for check in api["checks"]}
    anchor, plate = checks["anchor_tension"], checks["plate_bending"]
    round_plate = api["baseplate_type"] == "ROUND_4_RIB_4_BOLT"
    values = {
        "name": api["name"],
        "baseplate_type": api["baseplate_type"],
        "evaluation_height_m": api["evaluation_height_m"],
        "source_wind_case": api["wind_case"]["code"],
        "source_wind_direction_deg": api["wind_case"]["angle_deg"],
        "evaluated_pole_name": api["pole_name"],
        "pole_diameter_at_base_mm": api["pole_diameter_mm"],
        "max_combined_moment_nm": api["max_combined_moment_nm"],
        "overall_status": api["status"],
        "input.primary_plate_size_mm": api["diameter_mm" if round_plate else "width_mm"],
        "input.bolt_pitch_or_pcd_mm": api["pitch_circle_diameter_mm" if round_plate else "bolt_pitch_mm"],
        "input.plate_thickness_mm": api["plate_thickness_mm"],
        "input.bolt_diameter_mm": api["bolt_diameter_mm"],
        "input.concrete_strength_n_mm2": api["concrete_strength_n_mm2"],
        # Only the 8-rib types have a rib angle; python_calc sends null for the others.
        "input.rib_angle_deg": api.get("rib_angle_deg"),
        "anchor_bolt.tensile_stress_n_mm2": anchor["stress_n_mm2"],
        "anchor_bolt.allowable_tensile_stress_n_mm2": anchor["allowable_stress_n_mm2"],
        "anchor_bolt.utilization_ratio": anchor["utilization_ratio"],
        "anchor_bolt.status": anchor["status"],
        "plate.bending_stress_n_mm2": plate["stress_n_mm2"],
        "plate.allowable_bending_stress_n_mm2": plate["allowable_stress_n_mm2"],
        "plate.utilization_ratio": plate["utilization_ratio"],
        "plate.status": plate["status"],
    }
    values |= {f"geometry.{key}": value for key, value in api["geometry"].items()}
    values |= {f"anchor_bolt.{key}": value for key, value in api["anchor_bolt"].items()}
    values |= {f"plate.{key}": value for key, value in api["plate"].items()}
    return values


def test_fixtures_come_from_the_ported_python_calc_commit():
    assert EXPECTED["python_calc_v2_commit"] == PYTHON_CALC_COMMIT
    assert set(EXPECTED["scenarios"]) == set(REQUESTS)


@pytest.mark.parametrize("name", REQUESTS)
def test_every_python_calc_baseplate_value_is_in_the_response(client, name):
    response = client.post(URL, json=REQUESTS[name])
    assert response.status_code == 200, response.json()
    baseplates = response.json()["data"]["baseplates"]
    expected = EXPECTED["scenarios"][name]
    assert [item["name"] for item in baseplates] == [item["name"] for item in expected]

    errors = []
    for item, api in zip(expected, baseplates, strict=True):
        values = carried(api)
        for path, value in leaves(item):
            if path in _STATUS_PATHS:
                value = _STATUS[value]
            if path not in values:
                errors.append(f"{path} ({item['name']}): not in the API response")
            elif values[path] != value:
                errors.append(f"{path} ({item['name']}): python_calc {value!r} != API {values[path]!r}")
    assert not errors, "\n".join(errors)
