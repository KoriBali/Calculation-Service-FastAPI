"""Every value of python_calc's opening part output is in the API response.

tests/fixtures/python_calc_v2/dst3_opening_expected.json holds python_calc's own
opening part output (``opening_parts`` of application/output/standard_3.py) for
the requests in dst3_opening_requests.json, written by
tools/make_python_calc_v2_fixtures.py. The API keeps its own layout (schema
1.0), so each python_calc key is compared with the API key that carries it.
Values are compared exactly, except the ones python_calc keeps at full
precision, which the API rounds for display (ROUNDED_BY_CALC). Every python_calc
leaf must be compared here.
"""

import json
from pathlib import Path

import pytest

from app.engine import PYTHON_CALC_COMMIT
from app.engine.calculation.rounding import DecimalRoundingPolicy
from tests.api.python_calc_equations import equation_differences

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "python_calc_v2"
REQUESTS = json.loads((FIXTURES / "dst3_opening_requests.json").read_text())
EXPECTED = json.loads((FIXTURES / "dst3_opening_expected.json").read_text())
URL = "/api/opening-part/calculate"

_TWO_DECIMALS = lambda value: DecimalRoundingPolicy().apply(value, 2)  # noqa: E731
_THREE_DECIMALS = lambda value: DecimalRoundingPolicy().apply(value, 3)  # noqa: E731
_SMART_GEOMETRY = (
    "flat_bar_crossing_x_mm", "upper_flat_bar_crossing_y_mm", "lower_flat_bar_crossing_y_mm",
    "pole_after_cut_centroid_x_mm", "flat_bar_centroid_x_mm", "upper_flat_bar_centroid_y_mm",
    "lower_flat_bar_centroid_y_mm", "pole_after_cut_area_mm2", "flat_bar_area_mm2",
    "combined_centroid_x_mm", "distance_to_flat_bar_edge_mm", "distance_to_pole_edge_mm",
)
# Values python_calc keeps at full precision on purpose (report formatting is
# the mapper's job); the API sends them rounded: lengths and areas to 2
# decimals, the Smart angle to 3 (the Box and R-Type angle already are).
ROUNDED_BY_CALC = {
    f"geometry.{key}": _TWO_DECIMALS
    for key in ("c_mm", "d_mm", "e_mm", "f_mm", "g_mm", "h_mm", "centroid_offset_h_mm", *_SMART_GEOMETRY)
} | {
    "geometry.opening_half_angle_rad": _THREE_DECIMALS,
    "section_properties.moment_of_inertia_y_cm4": _TWO_DECIMALS,
}

_STATUS = {"O.K": "OK", "N.G": "NG"}
# python_calc key -> the API key that carries the same value.
_RENAMED = {
    "evaluated_pole_name": "pole_name",
    "critical_section_axis": "governing_section_modulus_name",
    "section_modulus_cm3": "governing_section_modulus_cm3",
    "safety_factor": "utilization_ratio",
    "allowable_bending_n_mm2": "allowable_stress_n_mm2",
}
_NESTED = ("calculation_input", "geometry", "section_properties")
_GOVERNING = ("governing_section_modulus_cm3", "governing_section_modulus_name")


def leaf_paths(value, path: str = "") -> set[str]:
    """Paths of every leaf. The equations block is one leaf."""
    if path == "equations":
        return {path}
    if isinstance(value, dict):
        return {p for key, item in value.items() for p in leaf_paths(item, f"{path}.{key}" if path else key)}
    return {path}


class Parity:
    def __init__(self) -> None:
        self.compared: set[str] = set()
        self.errors: list[str] = []

    def same(self, path: str, expected, api_value, where: str) -> None:
        self.compared.add(path)
        if path in ROUNDED_BY_CALC:
            expected = ROUNDED_BY_CALC[path](expected)
        if expected != api_value or isinstance(expected, bool) is not isinstance(api_value, bool):
            self.errors.append(f"{path}{where}: python_calc {expected!r} != API {api_value!r}")


def compare(expected: dict, api: dict) -> Parity:
    p = Parity()
    at = f" ({expected['name']})"
    for key, value in expected.items():
        if key == "status":
            p.same(key, _STATUS[value], api["status"], at)
        elif key == "equations":
            p.compared.add(key)
            p.errors += [f"{item}{at}" for item in equation_differences(value, api["equations"])]
        elif key not in _NESTED:
            p.same(key, value, api.get(_RENAMED.get(key, key)), at)
    # The opening's own input and the pole values are at the top of the API item.
    for key, value in expected["calculation_input"].items():
        p.same(f"calculation_input.{key}", value, api.get(_RENAMED.get(key, key)), at)
    for key, value in expected["geometry"].items():
        p.same(f"geometry.{key}", value, api["geometry"].get(key), at)
    for key, value in expected["section_properties"].items():
        api_value = api[key] if key in _GOVERNING else api["section_properties"].get(key)
        p.same(f"section_properties.{key}", value, api_value, at)
    return p


def test_fixtures_come_from_the_ported_python_calc_commit():
    assert EXPECTED["python_calc_v2_commit"] == PYTHON_CALC_COMMIT
    assert set(EXPECTED["scenarios"]) == set(REQUESTS)


@pytest.mark.parametrize("name", REQUESTS)
def test_every_python_calc_v2_opening_value_is_in_the_response(client, name):
    response = client.post(URL, json=REQUESTS[name])
    assert response.status_code == 200, response.json()
    openings = response.json()["data"]["opening_parts"]
    expected = EXPECTED["scenarios"][name]
    assert [item["name"] for item in openings] == [item["name"] for item in expected]

    for item, api in zip(expected, openings, strict=True):
        parity = compare(item, api)
        assert not parity.errors, "\n".join(parity.errors)
        unmapped = leaf_paths(item) - parity.compared
        assert not unmapped, f"python_calc values not compared: {sorted(unmapped)}"
