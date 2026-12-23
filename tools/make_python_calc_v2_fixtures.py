"""Write python_calc's d_st 3 output for the parity tests.

Usage, from the repo root, with python_calc_v3 next to this repo:

    PYTHONPATH=../python_calc_v3 python3 tools/make_python_calc_v2_fixtures.py

Reads tests/fixtures/python_calc_v2/dst3_requests.json (request bodies of
POST /api/pole/calculate, design_standard 3), runs each one with python_calc
alone (manual_check.build_workflow, CalculationService and python_calc's output
layer application/output/standard_3.py) and writes dst3_expected.json next to it.
numbered_output is left out: it only copies the structured values into the
legacy report slots.

Also reads dst3_opening_requests.json (request bodies of
POST /api/opening-part/calculate) and writes dst3_opening_expected.json:
python_calc's own opening part output (``opening_parts`` of the same output
layer, after calculate_with_opening_parts()), without the fields that only
describe the legacy report: numbered_output (report slots holding the same
values), mapping_status and report_profile.

Also reads dst3_baseplate_requests.json (request bodies of
POST /api/baseplate/calculate) and writes dst3_baseplate_expected.json:
python_calc's own ``baseplates`` output after calculate_with_baseplates(),
without its numbered_output.

Also reads dst3_foundation_caisson_requests.json (request bodies of
POST /api/foundation-caisson/calculate) and writes
dst3_foundation_caisson_expected.json: python_calc's own ``foundation_caissons``
output after calculate_with_foundation_caissons(). numbered_output is kept here,
because some values are only in its report slots. Run it again after porting a new python_calc commit.
"""

import json
import subprocess
from pathlib import Path

from application.calculation_service import CalculationService
from application.output import Standard3OutputSource, StandardOutputMapperFactory
from domain.arm import Arm, ArmAssembly, ArmLoadObject, ArmPart
from domain.baseplate import (
    Round4Rib4BoltBaseplate,
    Square4Rib4BoltBaseplate,
    Square8Rib4BoltBaseplate,
    Square8Rib8BoltBaseplate,
)
from domain.direct_object import DirectObject
from domain.foundation_caisson import FoundationCaisson
from domain.opening_part import BoxTypeOpeningPart, RTypeOpeningPart, SmartOpeningPart
from domain.overhead_wire import OverheadWire
from domain.pole import PoleObject
from manual_check import ManualScenario, build_workflow

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "python_calc_v2"


def pole(p: dict) -> PoleObject:
    straight = p["pole_type"] == "Straight"
    return PoleObject(
        name=p["name"], pole_type=p["pole_type"], material=p["material"],
        diameter_lower_mm=p["diameter_lower_mm"],
        diameter_upper_mm=p["diameter_lower_mm"] if straight else p["diameter_upper_mm"],
        thickness_lower_mm=p["thickness_lower_mm"],
        thickness_upper_mm=p["thickness_lower_mm"] if straight else p["thickness_upper_mm"],
        top_elevation_m=p["top_elevation_m"],
    )


def direct_object(item: dict) -> DirectObject:
    omni = item["object_type"] == "Omni"
    return DirectObject(
        name=item["name"], object_type=item["object_type"], front_area_m2=item["front_area_m2"],
        side_area_m2=0.0 if omni else item["side_area_m2"], mass_per_unit_kg=item["mass_per_unit_kg"],
        elevation_m=item["elevation_m"], base_wind_coefficient=item.get("base_wind_coefficient", 1.0),
        quantity=item.get("quantity", 1), fixed_angle_deg=0.0 if omni else item.get("fixed_angle_deg", 0),
    )


def wire(w: dict) -> OverheadWire:
    return OverheadWire(
        name=w["name"], mass_per_length_kg_m=w["mass_per_length_kg_m"], diameter_mm=w["diameter_mm"],
        elevation_m=w["elevation_m"], span_length_m=w["span_length_m"],
        sag_ratio_percent=w["sag_ratio_percent"], base_wind_coefficient=w.get("base_wind_coefficient", 1.0),
        fixed_angle_deg=w.get("fixed_angle_deg", 0), vertical_angle_deg=w.get("vertical_angle_deg", 0),
    )


def arm(a: dict) -> ArmPart:
    return ArmPart(
        arm=Arm(
            name=a["name"], arm_type="SingleRoundStraight", material=a["material"],
            diameter_mm=a["diameter_mm"], thickness_mm=a["thickness_mm"],
            total_length_m=a["total_length_m"], exposed_length_m=a["exposed_length_m"],
            installation_height_m=a["installation_height_m"], fixed_angle_deg=a.get("fixed_angle_deg", 0),
        ),
        mounted_objects=tuple(
            ArmLoadObject(
                name=o["name"], object_type=o["object_type"], front_area_m2=o["front_area_m2"],
                side_area_m2=o.get("side_area_m2") or 0.0, mass_per_unit_kg=o["mass_per_unit_kg"],
                horizontal_load_distance_m=o["horizontal_load_distance_m"],
                base_wind_coefficient=o.get("base_wind_coefficient", 1.0), quantity=o.get("quantity", 1),
            )
            for o in a["objects"]
        ),
    )


def opening_part(item: dict) -> BoxTypeOpeningPart | RTypeOpeningPart | SmartOpeningPart:
    shared = {key: item[key] for key in ("name", "evaluation_height_m", "opening_width_mm", "moment_source")}
    if item["opening_type"] == "BOX":
        return BoxTypeOpeningPart(
            **shared, box_width_mm=item["box_width_mm"], box_dehaba_mm=item["box_dehaba_mm"],
            box_thickness_mm=item["box_thickness_mm"],
        )
    if item["opening_type"] == "SMART":
        return SmartOpeningPart(
            **shared, flat_bar_thickness_mm=item["flat_bar_thickness_mm"],
            flat_bar_length_mm=item["flat_bar_length_mm"], flat_bar_distance_mm=item["flat_bar_distance_mm"],
        )
    return RTypeOpeningPart(**shared)


BASEPLATES = {
    "SQUARE_4_RIB_4_BOLT": Square4Rib4BoltBaseplate,
    "SQUARE_8_RIB_4_BOLT": Square8Rib4BoltBaseplate,
    "SQUARE_8_RIB_8_BOLT": Square8Rib8BoltBaseplate,
    "ROUND_4_RIB_4_BOLT": Round4Rib4BoltBaseplate,
}


def baseplate(item: dict):
    fields = {key: value for key, value in item.items() if key != "baseplate_type"}
    return BASEPLATES[item["baseplate_type"]](**fields)


def scenario_for(body: dict, opening_parts: tuple = (), baseplates: tuple = ()) -> ManualScenario:
    poles = tuple(pole(p) for p in body["poles"])
    return ManualScenario(
        design_standard=3, title="parity",
        evaluated_positions_m=tuple(body["evaluated_positions_m"]),
        structure_height_m=max(p.top_elevation_m for p in poles), poles=poles,
        direct_objects=tuple(direct_object(i) for i in body.get("direct_objects", [])),
        overhead_wires=tuple(wire(w) for w in body.get("overhead_wires", [])),
        arm_assembly=ArmAssembly(tuple(arm(a) for a in body["arms"])) if body.get("arms") else None,
        basic_wind_speed_m_s=body["wind_speed_m_s"],
        include_oblique_wind=body.get("include_oblique_wind", False),
        opening_parts=opening_parts,
        baseplates=baseplates,
    )


def v2_output(body: dict) -> dict:
    scenario = scenario_for(body)
    results = CalculationService(build_workflow(scenario)).calculate(scenario.evaluated_positions_m)
    output = StandardOutputMapperFactory.create(3).map(Standard3OutputSource(
        calculation_results=results, poles=scenario.poles, direct_objects=scenario.direct_objects,
        overhead_wires=scenario.overhead_wires, arm_assembly=scenario.arm_assembly,
    )).to_dict()
    output.pop("numbered_output")
    # Tuples -> lists, as JSON stores them.
    return json.loads(json.dumps(output))


def v2_opening_output(body: dict) -> list[dict]:
    scenario = scenario_for(
        body["pole_request"], tuple(opening_part(item) for item in body["opening_parts"])
    )
    bundle = CalculationService(build_workflow(scenario)).calculate_with_opening_parts(
        scenario.evaluated_positions_m
    )
    output = StandardOutputMapperFactory.create(3).map(Standard3OutputSource(
        calculation_results=bundle.evaluated_position_results, poles=scenario.poles,
        direct_objects=scenario.direct_objects, overhead_wires=scenario.overhead_wires,
        arm_assembly=scenario.arm_assembly, opening_part_results=bundle.opening_part_results,
    )).to_dict()
    openings = output["opening_parts"]
    for item in openings:
        for report_field in ("numbered_output", "mapping_status", "report_profile"):
            item.pop(report_field, None)
    return json.loads(json.dumps(openings))


def v3_baseplate_output(body: dict) -> list[dict]:
    scenario = scenario_for(body["pole_request"], baseplates=tuple(baseplate(item) for item in body["baseplates"]))
    bundle = CalculationService(build_workflow(scenario)).calculate_with_baseplates(scenario.evaluated_positions_m)
    output = StandardOutputMapperFactory.create(3).map(Standard3OutputSource(
        calculation_results=bundle.evaluated_position_results, poles=scenario.poles,
        direct_objects=scenario.direct_objects, overhead_wires=scenario.overhead_wires,
        arm_assembly=scenario.arm_assembly, baseplate_results=bundle.baseplate_results,
    )).to_dict()
    baseplates = output["baseplates"]
    for item in baseplates:
        item.pop("numbered_output")
    return json.loads(json.dumps(baseplates))


def foundation_caisson_output(body: dict) -> list[dict]:
    scenario = scenario_for(body["pole_request"])
    workflow = build_workflow(scenario)
    # ManualScenario has no caissons; the workflow takes them as they are.
    workflow.foundation_caissons = tuple(FoundationCaisson(**item) for item in body["foundation_caissons"])
    bundle = CalculationService(workflow).calculate_with_foundation_caissons(scenario.evaluated_positions_m)
    output = StandardOutputMapperFactory.create(3).map(Standard3OutputSource(
        calculation_results=bundle.evaluated_position_results, poles=scenario.poles,
        direct_objects=scenario.direct_objects, overhead_wires=scenario.overhead_wires,
        arm_assembly=scenario.arm_assembly, foundation_caisson_results=bundle.foundation_caisson_results,
    )).to_dict()
    return json.loads(json.dumps(output["foundation_caissons"]))


def python_calc_commit() -> str:
    import manual_check

    root = Path(manual_check.__file__).resolve().parent

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()

    commit = git("rev-parse", "--short", "HEAD")
    # Only the code the output depends on; manual_check.py's own print helpers do not count.
    dirty = git("status", "--porcelain", "--", "domain", "calculation", "application", "BasicFunction.py")
    return f"{commit}-dirty" if dirty else commit


def main() -> None:
    requests = json.loads((FIXTURES / "dst3_requests.json").read_text())
    expected = {
        "python_calc_v2_commit": python_calc_commit(),
        "generated_by": "tools/make_python_calc_v2_fixtures.py",
        "scenarios": {name: v2_output(body) for name, body in requests.items()},
    }
    (FIXTURES / "dst3_expected.json").write_text(json.dumps(expected, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(requests)} scenarios, python_calc_V2 {expected['python_calc_v2_commit']}")

    opening_requests = json.loads((FIXTURES / "dst3_opening_requests.json").read_text())
    opening_expected = {
        "python_calc_v2_commit": expected["python_calc_v2_commit"],
        "generated_by": "tools/make_python_calc_v2_fixtures.py",
        "scenarios": {name: v2_opening_output(body) for name, body in opening_requests.items()},
    }
    (FIXTURES / "dst3_opening_expected.json").write_text(
        json.dumps(opening_expected, indent=1, ensure_ascii=False) + "\n"
    )
    print(f"{len(opening_requests)} opening part scenarios")

    baseplate_requests = json.loads((FIXTURES / "dst3_baseplate_requests.json").read_text())
    baseplate_expected = {
        "python_calc_v2_commit": expected["python_calc_v2_commit"],
        "generated_by": "tools/make_python_calc_v2_fixtures.py",
        "scenarios": {name: v3_baseplate_output(body) for name, body in baseplate_requests.items()},
    }
    (FIXTURES / "dst3_baseplate_expected.json").write_text(
        json.dumps(baseplate_expected, indent=1, ensure_ascii=False) + "\n"
    )
    print(f"{len(baseplate_requests)} baseplate scenarios")

    caisson_requests = json.loads((FIXTURES / "dst3_foundation_caisson_requests.json").read_text())
    caisson_expected = {
        "python_calc_v2_commit": expected["python_calc_v2_commit"],
        "generated_by": "tools/make_python_calc_v2_fixtures.py",
        "scenarios": {name: foundation_caisson_output(body) for name, body in caisson_requests.items()},
    }
    (FIXTURES / "dst3_foundation_caisson_expected.json").write_text(
        json.dumps(caisson_expected, indent=1, ensure_ascii=False) + "\n"
    )
    print(f"{len(caisson_requests)} foundation caisson scenarios")


if __name__ == "__main__":
    main()
