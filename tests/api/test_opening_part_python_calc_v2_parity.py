"""Every value of python_calc_V2's opening part result is in the API response.

tests/fixtures/python_calc_v2/dst3_opening_expected.json holds V2's own
``calculate_with_opening_parts()`` results (dataclass fields; V2 has no JSON
output for the opening part yet) for the requests in dst3_opening_requests.json,
written by tools/make_python_calc_v2_fixtures.py. Values are compared exactly,
except the ones V2 keeps at full precision, which the API rounds to 2 decimals
for display (V2_ROUNDED_BY_CALC). Every V2 leaf must be compared here.
"""

import json
from pathlib import Path

import pytest

from app.engine.calculation.rounding import DecimalRoundingPolicy

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "python_calc_v2"
REQUESTS = json.loads((FIXTURES / "dst3_opening_requests.json").read_text())
EXPECTED = json.loads((FIXTURES / "dst3_opening_expected.json").read_text())
URL = "/api/opening-part/calculate"

_TWO_DECIMALS = lambda value: DecimalRoundingPolicy().apply(value, 2)  # noqa: E731
# V2 values kept at full precision on purpose (report formatting is the
# mapper's job); the API sends them rounded to 2 decimals.
V2_ROUNDED_BY_CALC = {
    f"calculation.geometry.{key}": _TWO_DECIMALS
    for key in ("c_mm", "d_mm", "e_mm", "f_mm", "g_mm", "h_mm", "centroid_offset_h_mm")
} | {"calculation.section_properties.moment_of_inertia_y_cm4": _TWO_DECIMALS}

_STATUS = {"O.K": "OK", "N.G": "NG"}
_GOVERNING = ("governing_section_modulus_cm3", "governing_section_modulus_name")


def leaf_paths(value, path: str = "") -> set[str]:
    if isinstance(value, dict):
        return {p for key, item in value.items() for p in leaf_paths(item, f"{path}.{key}" if path else key)}
    return {path}


class Parity:
    def __init__(self) -> None:
        self.compared: set[str] = set()
        self.errors: list[str] = []

    def same(self, path: str, v2_value, api_value, where: str) -> None:
        self.compared.add(path)
        if path in V2_ROUNDED_BY_CALC:
            v2_value = V2_ROUNDED_BY_CALC[path](v2_value)
        if v2_value != api_value or isinstance(v2_value, bool) is not isinstance(api_value, bool):
            self.errors.append(f"{path}{where}: V2 {v2_value!r} != API {api_value!r}")


def compare(v2: dict, api: dict) -> Parity:
    p = Parity()
    at = f" ({v2['opening_part_name']})"
    p.same("opening_part_name", v2["opening_part_name"], api["name"], at)
    p.same("evaluated_pole_name", v2["evaluated_pole_name"], api["pole_name"], at)
    p.same("material_name", v2["material_name"], api["material"], at)
    for key in (
        "evaluation_height_m", "moment_source", "moment_evaluation_height_m", "max_bending_moment_nm",
        "pole_diameter_mm", "pole_thickness_mm", "engineering_note",
    ):
        p.same(key, v2[key], api[key], at)

    calculation = v2["calculation"]
    for key, value in calculation["calculation_input"].items():
        api_key = {"allowable_bending_n_mm2": "allowable_stress_n_mm2"}.get(key, key)
        p.same(f"calculation.calculation_input.{key}", value, api[api_key], at)
    for key, value in calculation["geometry"].items():
        p.same(f"calculation.geometry.{key}", value, api["geometry"].get(key), at)
    for key, value in calculation["section_properties"].items():
        api_value = api[key] if key in _GOVERNING else api["section_properties"].get(key)
        p.same(f"calculation.section_properties.{key}", value, api_value, at)
    p.same("calculation.bending_stress_n_mm2", calculation["bending_stress_n_mm2"], api["bending_stress_n_mm2"], at)
    p.same("calculation.allowable_bending_n_mm2", calculation["allowable_bending_n_mm2"], api["allowable_stress_n_mm2"], at)
    p.same("calculation.safety_factor", calculation["safety_factor"], api["utilization_ratio"], at)
    p.same("calculation.status", _STATUS[calculation["status"]], api["status"], at)
    return p


def test_fixtures_come_from_the_ported_python_calc_commit():
    assert EXPECTED["python_calc_v2_commit"] == "b6ca120"
    assert set(EXPECTED["scenarios"]) == set(REQUESTS)


@pytest.mark.parametrize("name", REQUESTS)
def test_every_python_calc_v2_opening_value_is_in_the_response(client, name):
    response = client.post(URL, json=REQUESTS[name])
    assert response.status_code == 200, response.json()
    openings = response.json()["data"]["opening_parts"]
    expected = EXPECTED["scenarios"][name]
    assert [item["name"] for item in openings] == [item["opening_part_name"] for item in expected]

    for v2, api in zip(expected, openings, strict=True):
        parity = compare(v2, api)
        assert not parity.errors, "\n".join(parity.errors)
        unmapped = leaf_paths(v2) - parity.compared
        assert not unmapped, f"V2 values not compared: {sorted(unmapped)}"
