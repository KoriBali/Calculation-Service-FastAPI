import copy

import pytest

from app.opening_part.docs import REQUEST_EXAMPLES

URL = "/api/opening-part/calculate"


def example() -> dict:
    return copy.deepcopy(REQUEST_EXAMPLES["case3_box_and_r_type"]["value"])


def calculate(client, body: dict) -> dict:
    response = client.post(URL, json=body)
    assert response.status_code == 200, response.json()
    return response.json()["data"]


def error_fields(response) -> set[str]:
    return {item["field"] for item in response.json().get("errors", [])}


def floats(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from floats(item)
    elif isinstance(value, list):
        for item in value:
            yield from floats(item)
    elif isinstance(value, float):
        yield value


def test_example_matches_python_calc_manual_check(client):
    data = calculate(client, example())

    assert data["schema_version"] == "1.0"
    assert data["design_standard"] == {"code": 3, "name": "Old Lighting Pole"}
    box, r_type = data["opening_parts"]
    # python_calc_V2 manual_check.py --d-st 3 (Case 3 + Box).
    assert box["max_bending_moment_nm"] == 13992.1
    assert box["pole_diameter_mm"] == 171.5
    assert (box["governing_section_modulus_name"], box["governing_section_modulus_cm3"]) == ("Zy1", 70.59)
    assert box["bending_stress_n_mm2"] == 198.2
    assert box["utilization_ratio"] == 0.843
    assert box["status"] == "OK"
    # ACTUAL_OPENING_HEIGHT: the moment at the opening itself.
    assert r_type["moment_evaluation_height_m"] == r_type["evaluation_height_m"] == 1.2
    assert r_type["status"] == "NG"
    assert data["summary"] == {
        "status": "NG",
        "governing": {"name": "R-Type Opening Part", "utilization_ratio": r_type["utilization_ratio"]},
    }


def test_every_number_is_final(client):
    data = calculate(client, example())

    noisy = [value for value in floats(data) if len(repr(value).split(".")[-1]) > 3]
    assert not noisy


def test_box_dimensions_are_echoed_and_r_type_has_none(client):
    box, r_type = calculate(client, example())["opening_parts"]

    assert (box["box_width_mm"], box["box_dehaba_mm"], box["box_thickness_mm"]) == (150, 15, 4.5)
    assert "box_width_mm" not in r_type
    assert set(r_type["geometry"]) == {
        "outer_radius_mm", "inner_radius_mm", "opening_half_angle_rad", "centroid_offset_h_mm", "g_mm",
    }


def test_opening_always_takes_the_straight_wind(client):
    plain = calculate(client, example())
    body = example()
    body["pole_request"]["include_oblique_wind"] = True

    assert calculate(client, body)["opening_parts"] == plain["opening_parts"]


def test_lowest_evaluated_height_is_the_lowest_position_in_any_order(client):
    body = example()
    body["pole_request"]["evaluated_positions_m"] = [5.0, 0.0]

    box = calculate(client, body)["opening_parts"][0]

    assert box["moment_evaluation_height_m"] == 0.0
    assert box["max_bending_moment_nm"] == 13992.1


@pytest.mark.parametrize(
    ("change", "field"),
    [
        (lambda b: b["opening_parts"][0].update(opening_type="SMART"), "opening_parts.0.opening_type"),
        (lambda b: b["opening_parts"][1].update(opening_type="STRESS_RELIEF"), "opening_parts.1.opening_type"),
        (lambda b: b["opening_parts"][0].update(opening_type="ROUND"), "opening_parts.0.opening_type"),
        (lambda b: b["opening_parts"][0].pop("opening_type"), "opening_parts.0.opening_type"),
        (lambda b: b["opening_parts"][0].pop("box_width_mm"), "opening_parts.0.box_width_mm"),
        (lambda b: b["opening_parts"][0].update(box_thickness_mm=0), "opening_parts.0.box_thickness_mm"),
        (lambda b: b["opening_parts"][0].update(box_thickness_mm=75), "opening_parts.0"),
        (lambda b: b["opening_parts"][1].update(box_width_mm=150), "opening_parts.1.box_width_mm"),
        (lambda b: b["opening_parts"][1].update(moment_source="TOP"), "opening_parts.1.moment_source"),
        (lambda b: b["opening_parts"][1].update(name=" "), "opening_parts.1.name"),
        (lambda b: b["opening_parts"][1].update(evaluation_height_m=-1), "opening_parts.1.evaluation_height_m"),
        (lambda b: b.update(opening_parts=[]), "opening_parts"),
        (lambda b: b["pole_request"].update(design_standard=7), "pole_request.design_standard"),
        (lambda b: b["pole_request"].update(poles=[]), "pole_request.poles"),
        (lambda b: b["pole_request"].pop("wind_speed_m_s"), "pole_request.wind_speed_m_s"),
    ],
)
def test_schema_errors_return_422_on_the_field(client, change, field):
    body = example()
    change(body)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert field in error_fields(response)


def test_duplicate_opening_names_return_422(client):
    body = example()
    body["opening_parts"][1]["name"] = body["opening_parts"][0]["name"]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "name must be unique" in response.json()["errors"][0]["message"]


@pytest.mark.parametrize("height", [10.1, 12.0])
def test_opening_above_the_pole_returns_422_on_its_height(client, height):
    body = example()
    body["opening_parts"][1]["evaluation_height_m"] = height

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert error_fields(response) == {"opening_parts.1.evaluation_height_m"}


def test_engine_error_of_one_opening_points_at_it(client):
    body = example()
    # Wider than the inner pole diameter at 1.2 m (164 - 2 x 4 mm).
    body["opening_parts"][1]["opening_width_mm"] = 200

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert error_fields(response) == {"opening_parts.1"}
    assert "Opening width" in response.json()["message"]


def test_engine_error_of_the_pole_has_only_a_message(client):
    body = example()
    body["pole_request"]["evaluated_positions_m"] = [11.0]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "errors" not in response.json()
