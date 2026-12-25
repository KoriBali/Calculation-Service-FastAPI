"""The moment equations of d_st 3 agree with the numbers they are printed with."""

import copy
import json
from pathlib import Path

import pytest

from app.pole.docs import REQUEST_EXAMPLES as POLE_EXAMPLES
from app.structure.docs import REQUEST_EXAMPLES as STRUCTURE_EXAMPLES

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "python_calc_v2"
REQUESTS = json.loads((FIXTURES / "dst3_requests.json").read_text())


def calculate(client, url: str, body: dict) -> dict:
    response = client.post(url, json=body)
    assert response.status_code == 200, response.json()
    return response.json()["data"]


def pole(client, body: dict) -> dict:
    return calculate(client, "/api/pole/calculate", body)


def request_body(name: str) -> dict:
    return copy.deepcopy(REQUESTS[name])


def lever_value(lever: str, dimensions: list[dict]) -> float:
    """The lever text with every symbol replaced by its value. Longest symbol first: H1 is part of H10 and H1′."""
    expression = lever.replace("−", "-")
    values = {}
    for index, item in enumerate(sorted(dimensions, key=lambda item: len(item["symbol"]), reverse=True)):
        expression = expression.replace(item["symbol"], f"v_{index}_")
        values[f"v_{index}_"] = item["value_m"]
    return eval(expression, {"__builtins__": {}}, values)


def assert_equation_holds(equation: dict, dimensions: list[dict]) -> None:
    for term in equation["terms"]:
        assert lever_value(term["lever"], dimensions) == pytest.approx(term["lever_m"], abs=0.0016), term
    assert sum(term["moment_nm"] for term in equation["terms"]) == pytest.approx(equation["moment_nm"], abs=0.11)
    assert equation["text"].split(" = ")[1] == " + ".join(term["text"] for term in equation["terms"])


def on_higher_base(body: dict, base_m: float) -> dict:
    body["base_elevation_m"] = base_m
    body["evaluated_positions_m"] = [position + base_m for position in body["evaluated_positions_m"]]
    for key, field in (
        ("poles", "top_elevation_m"), ("direct_objects", "elevation_m"),
        ("overhead_wires", "elevation_m"), ("arms", "installation_height_m"),
    ):
        for item in body.get(key, []):
            item[field] += base_m
    return body


@pytest.mark.parametrize("base_m", [0.0, 2.0])
@pytest.mark.parametrize("name", REQUESTS)
def test_every_lever_and_total_matches_the_response(client, name, base_m):
    data = pole(client, on_higher_base(request_body(name), base_m))

    for position in data["evaluated_positions"]:
        equation = position["equations"]["wind"]
        straight = position["wind_cases"][0]
        assert straight["code"] == "STRAIGHT"
        assert_equation_holds(equation, position["equations"]["dimensions"])
        # P1 is the first load row, P2 the second, and so on.
        assert [term["symbol"] for term in equation["terms"]] == [
            f"P{number}" for number in range(1, len(straight["load_rows"]) + 1)
        ]
        assert [term["name"] for term in equation["terms"]] == [row["name"] for row in straight["load_rows"]]
        assert equation["moment_nm"] == straight["totals"]["ordinary_wind_moment_nm"]
    for arm in data["arms"]:
        for key, total in (("fix_load", "fix_load_moment_nm"), ("wind", "wind_moment_nm")):
            assert_equation_holds(arm["equations"][key], arm["equations"]["dimensions"])
            assert arm["equations"][key]["moment_nm"] == arm["totals"][total]
            assert [term["name"] for term in arm["equations"][key]["terms"]] == [o["name"] for o in arm["objects"]]


def test_covered_arm_length_shortens_only_the_wind_lever_of_the_arm_body(client):
    body = request_body("case3")
    body["arms"][0].update(total_length_m=2.7, exposed_length_m=2.37)
    body["arms"][0]["objects"][0].update(horizontal_load_distance_m=2.58, quantity=2)

    (arm,) = pole(client, body)["arms"]

    arm_body, mounted = arm["objects"]
    assert (arm_body["horizontal_load_distance_m"], arm_body["wind_load_distance_m"]) == (1.35, 1.185)
    assert (mounted["horizontal_load_distance_m"], mounted["wind_load_distance_m"]) == (2.58, 2.58)
    assert arm_body["wind_moment_nm"] == pytest.approx(arm_body["front_wind_load_n"] * 1.185, abs=0.051)
    assert arm["equations"]["fix_load"]["text"] == "Mw1 = W1·L1/2 + 2·W2·L2"
    assert arm["equations"]["wind"]["text"] == "Mp1 = P1·L1′/2 + 2·P2·L2"
    assert arm["equations"]["dimensions"] == [
        {"symbol": "L1", "value_m": 2.7}, {"symbol": "L1′", "value_m": 2.37}, {"symbol": "L2", "value_m": 2.58},
    ]


def test_wind_and_tension_moments_stay_apart_when_wires_and_arms_are_angled(client):
    body = request_body("two_arms_arm2_90")
    body["overhead_wires"][0]["fixed_angle_deg"] = 30

    (position,) = pole(client, body)["evaluated_positions"]

    totals = position["wind_cases"][0]["totals"]
    assert totals["ordinary_wind_moment_nm"] == position["equations"]["wind"]["moment_nm"]
    assert totals["ordinary_wind_moment_nm"] != totals["combined_moment_x_nm"]
    assert totals["combined_moment_x_nm"] == pytest.approx(
        totals["ordinary_wind_moment_nm"] + totals["wind_tension_moment_x_nm"] + totals["arm_fix_load_moment_x_nm"],
        abs=0.051,
    )
    assert totals["wire_tension_moment_nm"] == abs(totals["wind_tension_moment_y_nm"])


def test_one_h_numbering_for_the_pole_and_its_openings(client):
    body = copy.deepcopy(STRUCTURE_EXAMPLES["case3_box_smart_square_round"]["value"])
    body["pole_request"]["evaluated_positions_m"] = [5.0, 0.0]
    first, second = body["opening_parts"]
    first.update(evaluation_height_m=0.45, moment_source="LOWEST_EVALUATED_HEIGHT")
    second.update(evaluation_height_m=1.2, moment_source="ACTUAL_OPENING_HEIGHT")

    data = calculate(client, "/api/structure/calculate", body)

    middle, base = (position["equations"] for position in data["pole"]["evaluated_positions"])
    lowest, actual = (opening["equations"] for opening in data["opening_part"]["opening_parts"])
    # H5 and H6 are the openings, so the section in the middle of the pole is H7.
    assert "H7" in middle["wind"]["text"]
    assert lowest == base
    assert "H6" in actual["wind"]["text"]
    fixed = [
        {item["symbol"]: item["value_m"] for item in equations["dimensions"] if "′" not in item["symbol"]}
        for equations in (middle, base, lowest, actual)
    ]
    assert all(dimensions == fixed[0] for dimensions in fixed)
    assert_equation_holds(actual["wind"], actual["dimensions"])


def test_new_jil_has_no_equations(client):
    body = next(
        copy.deepcopy(item["value"]) for item in POLE_EXAMPLES.values() if item["value"]["design_standard"] == 7
    )

    data = pole(client, body)

    assert all("equations" not in item for item in data["arms"] + data["evaluated_positions"])
    assert all("wind_load_distance_m" not in item for arm in data["arms"] for item in arm["objects"])
