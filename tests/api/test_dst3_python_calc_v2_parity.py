"""Every value of the python_calc_V2 d_st 3 output is in the API response, unchanged.

The calculation service forwards python_calc_V2: its response has its own
layout, but it may not drop a V2 value, change its formula or its rounding.
tests/fixtures/python_calc_v2/dst3_expected.json is V2's own output
(application/output/standard_3.py) for the requests in dst3_requests.json,
written by tools/make_python_calc_v2_fixtures.py. Values are compared exactly,
except the few V2 leaves unrounded: every number the service sends is final (the
gateway does not round, decided 2026-12-03), so those are compared after rounding
them with the d_st 3 rounding profile (V2_ROUNDED_BY_CALC).

Every V2 leaf must be compared here or be listed in V2_NOT_CARRIED; a new V2
field fails the test until it is mapped.
"""

import json
from pathlib import Path

import pytest

from app.engine import PYTHON_CALC_COMMIT
from app.engine.calculation.rounding import CalculationValueType, rounding_profile_for
from app.engine.domain.standards import DesignStandardCode
from tests.api.python_calc_equations import equation_differences

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "python_calc_v2"
REQUESTS = json.loads((FIXTURES / "dst3_requests.json").read_text())
EXPECTED = json.loads((FIXTURES / "dst3_expected.json").read_text())

# V2 values the API does not carry, each with the reason (decided 2026-12-02).
V2_NOT_CARRIED = {
    "schema_version": "V2 output schema (1.0), not a calculation value",
    "status": "V2 output state (READY), not a calculation value",
    "conditions.standard_label": 'text constant "JIL"; design_standard is reported',
    "arms[].arm_type": "text; not a numbered slot, always the engine default",
    "arms[].material": "text; slot 19, the gateway sends it in the request",
    "arms[].totals.status_display": 'text "O.K"/"N.G"; checks[].status carries it',
    "evaluated_positions[].totals.status_display": 'text "O.K"/"N.G"; checks[].status carries it',
    "arms[].objects[].unit_fix_load_n": "fix_load_n / quantity; equations terms carry it",
    "arms[].objects[].unit_front_wind_load_n": "front_wind_load_n / quantity; equations terms carry it",
    "arms[].objects[].unit_wind_load_n": "wind_load_n / quantity",
    "evaluated_positions[].load_rows[].unit_fix_load_n": "fix_load_n / quantity",
    "evaluated_positions[].load_rows[].unit_wind_load_n": "wind_load_n / quantity; equations terms carry it",
    "evaluated_positions[].load_rows[].elevation_m": "input value; only used to order V2's rows",
}

ROUNDING = rounding_profile_for(DesignStandardCode.OLD_LIGHTING_POLE)

# V2 values V2 leaves unrounded; the API sends them rounded with the d_st 3
# profile (decided 2026-12-03, gateway-reply-2026-12-03.md K-2). Only float
# noise or input digits past the 3rd place differ.
V2_ROUNDED_BY_CALC = {
    "arms[].specification.wind_coefficient": lambda v: ROUNDING.policy.apply(v, 3),
    "arms[].objects[].wind_coefficient": lambda v: ROUNDING.policy.apply(v, 3),
    "arms[].totals.wind_load_n": lambda v: ROUNDING.apply(v, CalculationValueType.LOAD),
    "evaluated_positions[].totals.moment_due_to_arm_fix_load_nm":
        lambda v: ROUNDING.apply(v, CalculationValueType.MOMENT),
}


def leaf_paths(value, path: str = "") -> set[str]:
    """Paths of every leaf, list indices written as []. An equations block is one leaf."""
    if path.endswith(".equations"):
        return {path}
    if isinstance(value, dict):
        return {p for key, item in value.items() for p in leaf_paths(item, f"{path}.{key}" if path else key)}
    if isinstance(value, list):
        return {p for item in value for p in leaf_paths(item, f"{path}[]")}
    return {path}


class Parity:
    def __init__(self) -> None:
        self.compared: set[str] = set()
        self.errors: list[str] = []

    def same(self, path: str, v2_value, api_value, where: str = "") -> None:
        self.compared.add(path)
        if path in V2_ROUNDED_BY_CALC:
            v2_value = V2_ROUNDED_BY_CALC[path](v2_value)
        if v2_value != api_value or isinstance(v2_value, bool) is not isinstance(api_value, bool):
            self.errors.append(f"{path}{where}: V2 {v2_value!r} != API {api_value!r}")


    def same_equations(self, path: str, v2_value: dict, api_value: dict, where: str = "") -> None:
        self.compared.add(path)
        self.errors += [f"{path}{where}: {item}" for item in equation_differences(v2_value, api_value)]


def by_code(cases: list[dict], code: str) -> dict:
    return next(case for case in cases if case["code"] == code)


def compare(v2: dict, data: dict) -> Parity:
    p = Parity()
    p.same("design_standard", v2["design_standard"], data["design_standard"]["code"])
    p.same("design_standard_name", v2["design_standard_name"], data["design_standard"]["name"])

    conditions, api_conditions = v2["conditions"], data["conditions"]
    code = conditions["wind_case"]["code"]
    for key in (
        "wind_speed_m_s", "air_density_kg_m3", "wind_pressure_n_m2",
        "pole_shape_factor", "arm_object_shape_factor", "overhead_wire_shape_factor",
        "short_term_allowable_bending_stress_n_mm2",
    ):
        p.same(f"conditions.{key}", conditions[key], api_conditions.get(key))
    api_case = by_code(api_conditions["wind_cases"], code)
    p.same("conditions.wind_case.code", code, api_case["code"])
    p.same("conditions.wind_case.direction_deg", conditions["wind_case"]["direction_deg"], api_case["angle_deg"])

    api_wires = {item["name"]: item for item in data["overhead_wires"]}
    for wire in v2["overhead_wires"]:
        api = api_wires[wire["name"]]
        at = f" ({wire['name']})"
        for key in (
            "name", "diameter_mm", "mass_per_length_kg_m", "elevation_m", "span_length_m",
            "sag_ratio_percent", "wind_coefficient", "fix_load_per_length_n_m", "fixed_tension_n",
        ):
            p.same(f"overhead_wires[].{key}", wire[key], api.get(key), at)
        for key in ("combined_wind_line_load_n_m", "wind_tension_n"):
            p.same(f"overhead_wires[].{key}", wire[key], by_code(api["wind_cases"], code)[key], at)

    api_arms = {item["name"]: item for item in data["arms"]}
    for arm in v2["arms"]:
        api = api_arms[arm["name"]]
        at = f" ({arm['name']})"
        for key in (
            "name", "diameter_mm", "thickness_mm", "total_length_m", "exposed_length_m",
            "installation_height_m", "fixed_angle_deg", "quantity",
        ):
            p.same(f"arms[].{key}", arm[key], api.get(key), at)
        spec, api_spec = arm["specification"], api["specification"]
        for key in ("section_area_cm2", "section_modulus_cm3", "moment_of_inertia_cm4", "radius_of_gyration_cm", "fix_load_n"):
            p.same(f"arms[].specification.{key}", spec[key], api_spec[key], at)
        p.same("arms[].specification.projected_area_m2", spec["projected_area_m2"], api_spec["front_projected_area_m2"], at)
        # The arm body is objects[0].
        p.same("arms[].specification.wind_coefficient", spec["wind_coefficient"], api["objects"][0]["wind_coefficient"], at)

        assert len(arm["objects"]) == len(api["objects"])
        for item, api_item in zip(arm["objects"], api["objects"]):
            at_item = f" ({arm['name']}/{item['name']})"
            for key in ("index", "name", "object_type", "quantity", "fix_load_n", "wind_coefficient", "horizontal_load_distance_m", "wind_load_distance_m"):
                p.same(f"arms[].objects[].{key}", item[key], api_item[key], at_item)
            api_case = by_code(api_item["wind_cases"], code)
            for key in ("projected_area_m2", "wind_load_n"):
                p.same(f"arms[].objects[].{key}", item[key], api_case[key], at_item)
            p.same("arms[].objects[].moment_due_to_fix_load_nm", item["moment_due_to_fix_load_nm"], api_item["fix_load_moment_nm"], at_item)
            p.same("arms[].objects[].moment_due_to_wind_load_nm", item["moment_due_to_wind_load_nm"], api_item["wind_moment_nm"], at_item)

        totals, api_totals = arm["totals"], api["totals"]
        (check,) = api["checks"]
        p.same("arms[].totals.fix_load_n", totals["fix_load_n"], api_totals["fix_load_n"], at)
        p.same("arms[].totals.wind_load_n", totals["wind_load_n"], by_code(api["wind_cases"], code)["wind_load_n"], at)
        p.same("arms[].totals.moment_due_to_fix_load_nm", totals["moment_due_to_fix_load_nm"], api_totals["fix_load_moment_nm"], at)
        p.same("arms[].totals.moment_due_to_wind_load_nm", totals["moment_due_to_wind_load_nm"], api_totals["wind_moment_nm"], at)
        _check(p, "arms[].totals", totals, check, at)
        p.same_equations("arms[].equations", arm["equations"], api["equations"], at)

    assert len(v2["evaluated_positions"]) == len(data["evaluated_positions"])
    for position, api in zip(v2["evaluated_positions"], data["evaluated_positions"]):
        at = f" ({position['evaluated_position_m']} m)"
        p.same("evaluated_positions[].evaluated_position_m", position["evaluated_position_m"], api["evaluated_position_m"], at)
        p.same("evaluated_positions[].evaluated_pole_name", position["evaluated_pole_name"], api["pole_name"], at)
        for key in ("material", "diameter_mm", "thickness_mm", "section_modulus_cm3"):
            p.same(f"evaluated_positions[].{key}", position[key], api["section"][key], at)
        api_case = by_code(api["wind_cases"], code)
        api_totals = api_case["totals"]
        rows = {(row["kind"], row["name"]): row for row in api_case["load_rows"]}
        for row in position["load_rows"]:
            kind = row["source_type"]
            at_row = f"{at[:-1]}, {kind} {row['name']})"
            api_row = rows[(kind, row["name"])]
            p.same("evaluated_positions[].load_rows[].source_type", kind, api_row["kind"], at_row)
            for key, value in row.items():
                path = f"evaluated_positions[].load_rows[].{key}"
                if key == "source_type" or path in V2_NOT_CARRIED:
                    continue
                if kind == "ARM" and key == "wind_moment_nm":
                    # The API keeps it null on ARM rows; the equation term carries it.
                    terms = {term["name"]: term for term in api["equations"]["wind"]["terms"]}
                    p.same(path, value, terms[row["name"]]["moment_nm"], at_row)
                else:
                    p.same(f"evaluated_positions[].load_rows[].{key}", value, api_row[key], at_row)

        totals = position["totals"]
        (check,) = api_case["checks"]
        p.same("evaluated_positions[].totals.vertical_fix_load_n", totals["vertical_fix_load_n"], api["vertical_fix_load_n"], at)
        for key, api_key in (
            ("ordinary_wind_load_n", "wind_load_n"),
            ("wire_wind_tension_n", "wind_tension_n"),
            ("resultant_horizontal_load_n", "resultant_horizontal_load_n"),
            ("moment_due_to_arm_fix_load_nm", "arm_fix_load_moment_nm"),
            ("ordinary_wind_moment_nm", "ordinary_wind_moment_nm"),
            ("wire_tension_moment_nm", "wire_tension_moment_nm"),
            ("combined_moment_nm", "combined_moment_nm"),
        ):
            p.same(f"evaluated_positions[].totals.{key}", totals[key], api_totals[api_key], at)
        _check(p, "evaluated_positions[].totals", totals, check, at, moment=False)
        p.same_equations("evaluated_positions[].equations", position["equations"], api["equations"], at)
    return p


def _check(p: Parity, path: str, totals: dict, check: dict, at: str, *, moment: bool = True) -> None:
    if moment:
        p.same(f"{path}.combined_moment_nm", totals["combined_moment_nm"], check["moment_nm"], at)
    p.same(f"{path}.bending_stress_n_mm2", totals["bending_stress_n_mm2"], check["stress_n_mm2"], at)
    for key in ("allowable_stress_n_mm2", "utilization_ratio", "limit_ratio"):
        p.same(f"{path}.{key}", totals[key], check[key], at)
    p.same(f"{path}.status_code", totals["status_code"], check["status"], at)


def test_fixtures_come_from_a_clean_python_calc_commit():
    assert EXPECTED["python_calc_v2_commit"] == PYTHON_CALC_COMMIT
    assert set(EXPECTED["scenarios"]) == set(REQUESTS)


@pytest.mark.parametrize("name", REQUESTS)
def test_every_python_calc_v2_value_is_in_the_response(client, name):
    response = client.post("/api/pole/calculate", json=REQUESTS[name])
    assert response.status_code == 200, response.json()
    v2 = EXPECTED["scenarios"][name]

    parity = compare(v2, response.json()["data"])

    assert not parity.errors, "\n".join(parity.errors)
    unmapped = leaf_paths(v2) - parity.compared - set(V2_NOT_CARRIED)
    assert not unmapped, f"V2 values not compared or listed in V2_NOT_CARRIED: {sorted(unmapped)}"
