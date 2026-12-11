import copy

import pytest

from app.baseplate.docs import REQUEST_EXAMPLES

URL = "/api/baseplate/calculate"


def example() -> dict:
    return copy.deepcopy(REQUEST_EXAMPLES["case3_square_and_round"]["value"])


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


def test_example_matches_python_calc(client):
    data = calculate(client, example())

    assert data["schema_version"] == "1.0"
    assert data["design_standard"] == {"code": 3, "name": "Old Lighting Pole"}
    square, round_plate = data["baseplates"]
    # python_calc manual_check.py --d-st 3: the moment at 0 m of Case 3.
    assert square["max_combined_moment_nm"] == round_plate["max_combined_moment_nm"] == 13992.1
    assert (square["pole_name"], square["pole_diameter_mm"]) == ("Pole-2", 175.0)
    assert square["wind_case"] == {"code": "STRAIGHT", "angle_deg": 90.0}
    assert square["anchor_bolt"]["tension_force_per_bolt_n"] == 26651.6
    assert [(c["check"], c["stress_n_mm2"], c["utilization_ratio"], c["status"]) for c in square["checks"]] == [
        ("anchor_tension", 59.0, 0.328, "OK"),
        ("plate_bending", 95.9, 0.408, "OK"),
    ]
    assert square["plate"] == {"bending_effect_value": 1412534.8, "bending_effect_unit": "N.mm"}
    assert round_plate["plate"]["bending_effect_unit"] == "N.m/m"
    assert data["summary"] == {
        "status": "OK",
        "governing": {"name": "BP-1", "check": "plate_bending", "utilization_ratio": 0.408},
    }


def test_every_number_is_final(client):
    data = calculate(client, example())

    noisy = [value for value in floats(data) if len(repr(value).split(".")[-1]) > 3]
    assert not noisy


def test_python_calc_defaults_are_used_and_echoed(client):
    body = example()
    body["baseplates"][0].pop("concrete_strength_n_mm2")
    body["baseplates"][0]["baseplate_type"] = "SQUARE_8_RIB_4_BOLT"

    square = calculate(client, body)["baseplates"][0]

    assert (square["concrete_strength_n_mm2"], square["rib_angle_deg"]) == (18, 45)
    assert square["geometry"]["rib_angle_deg"] == 45.0
    assert "rib_angle_deg" not in calculate(client, example())["baseplates"][1]


def test_baseplate_is_always_at_zero_metres(client):
    body = example()
    body["pole_request"]["evaluated_positions_m"] = [5.0]

    square = calculate(client, body)["baseplates"][0]

    assert square["evaluation_height_m"] == 0.0
    assert square["max_combined_moment_nm"] == 13992.1


def test_baseplate_is_calculated_when_the_pole_is_ng(client):
    body = example()
    for pole in body["pole_request"]["poles"]:
        pole["thickness_lower_mm"] = 1.2
        if pole["pole_type"] == "Taper":
            pole["thickness_upper_mm"] = 1.2
    pole_response = client.post("/api/pole/calculate", json=body["pole_request"])
    assert pole_response.json()["data"]["summary"]["status"] == "NG"

    assert calculate(client, body)["summary"]["status"] == "OK"


@pytest.mark.parametrize(
    ("change", "field"),
    [
        (lambda b: b["baseplates"][0].update(baseplate_type="TAFUBASE"), "baseplates.0.baseplate_type"),
        (lambda b: b["baseplates"][0].update(baseplate_type="HEX"), "baseplates.0.baseplate_type"),
        (lambda b: b["baseplates"][0].pop("baseplate_type"), "baseplates.0.baseplate_type"),
        (lambda b: b["baseplates"][0].pop("width_mm"), "baseplates.0.width_mm"),
        (lambda b: b["baseplates"][0].update(plate_thickness_mm=0), "baseplates.0.plate_thickness_mm"),
        (lambda b: b["baseplates"][0].update(concrete_strength_n_mm2=20), "baseplates.0.concrete_strength_n_mm2"),
        (lambda b: b["baseplates"][0].update(bolt_pitch_mm=350), "baseplates.0"),
        (lambda b: b["baseplates"][0].update(baseplate_type="SQUARE_8_RIB_8_BOLT", rib_angle_deg=180),
         "baseplates.0.rib_angle_deg"),
        (lambda b: b["baseplates"][0].update(rib_angle_deg=45), "baseplates.0.rib_angle_deg"),
        (lambda b: b["baseplates"][1].update(pitch_circle_diameter_mm=450), "baseplates.1"),
        (lambda b: b["baseplates"][1].update(width_mm=350), "baseplates.1.width_mm"),
        (lambda b: b["baseplates"][1].update(name=" "), "baseplates.1.name"),
        (lambda b: b.update(baseplates=[]), "baseplates"),
        (lambda b: b["pole_request"].update(design_standard=7), "pole_request.design_standard"),
    ],
)
def test_schema_errors_return_422_on_the_field(client, change, field):
    body = example()
    change(body)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert field in error_fields(response)


def test_duplicate_baseplate_names_return_422(client):
    body = example()
    body["baseplates"][1]["name"] = body["baseplates"][0]["name"]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "name must be unique" in response.json()["errors"][0]["message"]


def test_engine_error_of_one_baseplate_points_at_it(client):
    body = example()
    # Smaller than the 175 mm pole at 0 m.
    body["baseplates"][1].update(diameter_mm=170, pitch_circle_diameter_mm=150)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert error_fields(response) == {"baseplates.1"}
    assert "Pole diameter must be smaller than Baseplate diameter" in response.json()["message"]


def test_engine_error_of_the_pole_has_only_a_message(client):
    body = example()
    body["pole_request"]["evaluated_positions_m"] = [11.0]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "errors" not in response.json()
