import copy

import pytest

from app.foundation_caisson.docs import REQUEST_EXAMPLES

URL = "/api/foundation-caisson/calculate"


def example() -> dict:
    return copy.deepcopy(REQUEST_EXAMPLES["case3_round_and_square"]["value"])


def calculate(client, body: dict) -> dict:
    response = client.post(URL, json=body)
    assert response.status_code == 200, response.json()
    return response.json()["data"]


def error_fields(response) -> set[str]:
    return {item["field"] for item in response.json().get("errors", [])}


def test_example(client):
    data = calculate(client, example())

    assert data["schema_version"] == "1.0"
    assert data["design_standard"] == {"code": 3, "name": "Old Lighting Pole"}
    round_caisson, square = data["foundation_caissons"]
    # The moment and horizontal load at 0 m of Case 3.
    for caisson in (round_caisson, square):
        assert (caisson["combined_moment_nm"], caisson["horizontal_load_n"]) == (13992.1, 2623.7)
        assert caisson["wind_case"] == {"code": "STRAIGHT", "angle_deg": 90.0}
        assert caisson["status"] == "OK"
    assert round_caisson["calculation_method"] == "TRAPEZOIDAL"
    assert square["calculation_method"] == "TRIANGULAR"
    assert data["summary"] == {
        "status": "OK",
        "governing": {"name": "F-2", "utilization_ratio": square["utilization_ratio"]},
    }


def test_python_calc_defaults_are_used_and_echoed(client):
    caisson = calculate(client, example())["foundation_caissons"][0]

    assert caisson["soil_n_value"] == 10
    assert caisson["soil_unit_weight_kn_m3"] == 17
    assert caisson["foundation_unit_weight_kn_m3"] == 23
    assert caisson["ground_reaction_coefficient_factor"] == 2


def test_loads_come_from_the_lowest_requested_position(client):
    body = example()
    body["pole_request"]["evaluated_positions_m"] = [5.0, 2.0]

    data = calculate(client, body)

    assert [item["evaluation_height_m"] for item in data["foundation_caissons"]] == [2.0, 2.0]
    assert data["foundation_caissons"][0]["combined_moment_nm"] < 13992.1


def test_one_ng_caisson_makes_the_summary_ng(client):
    body = example()
    body["foundation_caissons"][0].update(width_a_mm=500, width_b_mm=500, depth_mm=1000)

    data = calculate(client, body)

    assert [item["status"] for item in data["foundation_caissons"]] == ["NG", "OK"]
    assert (data["summary"]["status"], data["summary"]["governing"]["name"]) == ("NG", "F-1")


@pytest.mark.parametrize(
    ("change", "field"),
    [
        (lambda b: b["foundation_caissons"][0].update(caisson_type="RECTANGULAR"), "foundation_caissons.0.caisson_type"),
        (lambda b: b["foundation_caissons"][0].pop("caisson_type"), "foundation_caissons.0.caisson_type"),
        (lambda b: b["foundation_caissons"][0].pop("width_b_mm"), "foundation_caissons.0.width_b_mm"),
        (lambda b: b["foundation_caissons"][1].update(depth_mm=0), "foundation_caissons.1.depth_mm"),
        (lambda b: b["foundation_caissons"][1].update(soil_n_value=-1), "foundation_caissons.1.soil_n_value"),
        (lambda b: b["foundation_caissons"][1].update(horizontal_load_n=1), "foundation_caissons.1.horizontal_load_n"),
        (lambda b: b["foundation_caissons"][1].update(name=" "), "foundation_caissons.1.name"),
        (lambda b: b.update(foundation_caissons=[]), "foundation_caissons"),
        (lambda b: b["pole_request"].update(design_standard=7), "pole_request.design_standard"),
    ],
)
def test_schema_errors_return_422_on_the_field(client, change, field):
    body = example()
    change(body)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert field in error_fields(response)


def test_duplicate_names_return_422(client):
    body = example()
    body["foundation_caissons"][1]["name"] = body["foundation_caissons"][0]["name"]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "name must be unique" in response.json()["errors"][0]["message"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"width_b_mm": 800}, "width_a_mm == width_b_mm"),
        ({"depth_mm": 349}, "at least one-half"),
        ({"depth_mm": 4061}, "must not exceed 5.8 times"),
    ],
)
def test_engine_size_rules_point_at_the_caisson(client, change, message):
    body = example()
    body["foundation_caissons"][1].update(change)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert error_fields(response) == {"foundation_caissons.1"}
    assert message in response.json()["message"]


def test_engine_error_of_the_pole_has_only_a_message(client):
    body = example()
    body["pole_request"]["evaluated_positions_m"] = [11.0]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "errors" not in response.json()
