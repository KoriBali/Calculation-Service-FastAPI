"""Compare moment equations with python_calc's, for the parity tests.

The API lists the dimensions instead of using an object, rounds the load per
unit, and follows the row order of its own response. python_calc sorts its rows
by elevation, so the P numbers and the text are compared only when both orders
are the same; every term is always compared.
"""

from app.engine.calculation.rounding import CalculationValueType, rounding_profile_for
from app.engine.domain.standards import DesignStandardCode

_ROUNDING = rounding_profile_for(DesignStandardCode.OLD_LIGHTING_POLE)


def equation_differences(expected: dict, api: dict) -> list[str]:
    """Empty when the API carries every value of python_calc's ``equations`` block."""
    differences = []

    def same(what, expected_value, api_value):
        if expected_value != api_value:
            differences.append(f"equations.{what}: python_calc {expected_value!r} != API {api_value!r}")

    same("keys", set(expected) - {"dimensions_m"}, set(api) - {"dimensions"})
    same("dimensions", list(expected["dimensions_m"].items()), [(d["symbol"], d["value_m"]) for d in api["dimensions"]])
    for key in set(expected) - {"dimensions_m"}:
        expected_terms = [
            {**term, "unit_load_n": _ROUNDING.apply(term["unit_load_n"], CalculationValueType.LOAD)}
            for term in expected[key]["terms"]
        ]
        api_terms = api[key]["terms"]
        same(f"{key}.moment_nm", expected[key]["moment_nm"], api[key]["moment_nm"])
        if [term["name"] for term in expected_terms] == [term["name"] for term in api_terms]:
            same(f"{key}.text", expected[key]["text"], api[key]["text"])
            same(f"{key}.terms", expected_terms, api_terms)
        else:
            same(f"{key}.terms", _by_name(expected_terms), _by_name(api_terms))
    return differences


def _by_name(terms: list[dict]) -> list[dict]:
    numbered = ("symbol", "text")
    return sorted(
        ({key: value for key, value in term.items() if key not in numbered} for term in terms),
        key=lambda term: term["name"],
    )
