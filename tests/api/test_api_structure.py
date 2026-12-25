import copy

import pytest

from app.structure.docs import REQUEST_EXAMPLES
from app.structure.services import _summary

URL = "/api/structure/calculate"


def example(name="case3_box_smart_square_round") -> dict:
    return copy.deepcopy(REQUEST_EXAMPLES[name]["value"])


def calculate(client, url: str, body: dict) -> dict:
    response = client.post(url, json=body)
    assert response.status_code == 200, response.json()
    return response.json()["data"]


def error_fields(response) -> set[str]:
    return {item["field"] for item in response.json().get("errors", [])}


def test_each_block_is_the_data_of_its_own_endpoint(client):
    body = example("case3_all_parts")

    data = calculate(client, URL, body)

    pole = calculate(client, "/api/pole/calculate", body["pole_request"])
    # Only the symbols of the moment equations know the openings here.
    for item in (data["pole"], pole):
        for position in item["evaluated_positions"]:
            position.pop("equations")
    assert data["pole"] == pole
    assert data["opening_part"] == calculate(
        client,
        "/api/opening-part/calculate",
        {"pole_request": body["pole_request"], "opening_parts": body["opening_parts"]},
    )
    assert data["baseplate"] == calculate(
        client,
        "/api/baseplate/calculate",
        {"pole_request": body["pole_request"], "baseplates": body["baseplates"]},
    )
    assert data["foundation_caisson"] == calculate(
        client,
        "/api/foundation-caisson/calculate",
        {"pole_request": body["pole_request"], "foundation_caissons": body["foundation_caissons"]},
    )


def test_summary_takes_the_highest_ratio_of_the_blocks(client):
    data = calculate(client, URL, example())

    assert data["schema_version"] == "1.0"
    assert data["design_standard"] == {"code": 3, "name": "Old Lighting Pole"}
    # Pole 0.663, Box opening 0.843, BP-1 plate 0.408.
    assert data["summary"] == {
        "status": "OK",
        "governing": {"component": "opening_part", "name": "Box Type Opening Part", "utilization_ratio": 0.843},
    }


def test_a_foundation_caisson_counts_in_the_summary(client):
    body = example("case3_all_parts")
    body["foundation_caissons"][0].update(width_a_mm=500, width_b_mm=500, depth_mm=1000)

    data = calculate(client, URL, body)

    assert [data[part]["summary"]["status"] for part in ("pole", "opening_part", "baseplate")] == ["OK"] * 3
    assert data["summary"] == {
        "status": "NG",
        "governing": {"component": "foundation_caisson", **data["foundation_caisson"]["summary"]["governing"]},
    }


def test_a_request_without_caissons_gives_a_null_block(client):
    assert calculate(client, URL, example())["foundation_caisson"] is None


def test_no_opening_parts_or_baseplates_gives_null_blocks(client):
    data = calculate(client, URL, example("case3_pole_only"))

    assert (data["opening_part"], data["baseplate"]) == (None, None)
    assert data["summary"] == data["pole"]["summary"]


def test_status_is_copied_from_each_block(client):
    body = example()
    body["baseplates"][0]["plate_thickness_mm"] = 14

    data = calculate(client, URL, body)

    # Only BP-1 is NG; the pole and the opening parts are OK.
    assert (data["pole"]["summary"]["status"], data["opening_part"]["summary"]["status"]) == ("OK", "OK")
    assert data["summary"] == {
        "status": "NG",
        "governing": {"component": "baseplate", "name": "BP-1", "check": "plate_bending", "utilization_ratio": 1.301},
    }


def test_opening_parts_and_baseplates_are_calculated_when_the_pole_is_ng(client):
    body = example()
    for pole in body["pole_request"]["poles"]:
        pole["thickness_lower_mm"] = 1.2
        if pole["pole_type"] == "Taper":
            pole["thickness_upper_mm"] = 1.2

    data = calculate(client, URL, body)

    assert data["summary"]["status"] == data["pole"]["summary"]["status"] == "NG"
    assert data["opening_part"] is not None
    assert data["baseplate"]["summary"]["status"] == "OK"


def block(ratio: float, **governing) -> dict:
    return {"summary": {"status": "OK", "governing": {**governing, "utilization_ratio": ratio}}}


def test_a_tie_goes_to_the_pole_then_the_opening_part():
    pole = block(0.5, component="pole", name="Pole-1")
    opening_part = block(0.5, name="O-1")
    baseplate = block(0.5, name="BP-1", check="plate_bending")

    assert _summary(pole, opening_part, baseplate)["governing"]["component"] == "pole"
    assert _summary(block(0.4, component="pole"), opening_part, baseplate)["governing"]["component"] == "opening_part"


@pytest.mark.parametrize(
    ("change", "field"),
    [
        (lambda b: b["pole_request"].update(design_standard=7), "pole_request.design_standard"),
        (lambda b: b["opening_parts"][0].update(opening_type="TOTSURESU"), "opening_parts.0.opening_type"),
        (lambda b: b["opening_parts"][1].pop("flat_bar_thickness_mm"), "opening_parts.1.flat_bar_thickness_mm"),
        (lambda b: b["baseplates"][0].update(concrete_strength_n_mm2=20), "baseplates.0.concrete_strength_n_mm2"),
        (lambda b: b["baseplates"][1].update(pitch_circle_diameter_mm=450), "baseplates.1"),
        (lambda b: b["foundation_caissons"][0].pop("depth_mm"), "foundation_caissons.0.depth_mm"),
    ],
)
def test_schema_errors_return_422_on_the_field(client, change, field):
    body = example("case3_all_parts")
    change(body)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert field in error_fields(response)


@pytest.mark.parametrize("items", ["opening_parts", "baseplates", "foundation_caissons"])
def test_duplicate_names_return_422(client, items):
    body = example("case3_all_parts")
    body[items][1]["name"] = body[items][0]["name"]

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert f"{items}: name must be unique" in response.json()["errors"][0]["message"]


@pytest.mark.parametrize(
    ("change", "field", "message"),
    [
        (lambda b: b["opening_parts"][1].update(flat_bar_distance_mm=400), "opening_parts.1",
         "Flat-bar position must intersect the outer Pole"),
        (lambda b: b["baseplates"][1].update(diameter_mm=170, pitch_circle_diameter_mm=150), "baseplates.1",
         "Pole diameter must be smaller than Baseplate diameter"),
        (lambda b: b["foundation_caissons"][1].update(depth_mm=100), "foundation_caissons.1",
         "Caisson depth_mm must be at least one-half of the shortest plan size"),
    ],
)
def test_an_engine_error_rejects_the_whole_request(client, change, field, message):
    body = example("case3_all_parts")
    change(body)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert "data" not in response.json()
    assert error_fields(response) == {field}
    assert message in response.json()["message"]
