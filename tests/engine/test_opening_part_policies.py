"""Tests for the formula-free Opening Part architecture skeleton.

Ported from python_calc ``tests/test_opening_part_policies.py`` (commit dc0913e).
"""

import unittest

from app.engine.calculation.opening_part import (
    OpeningPartMethodStatus,
    Standard3OpeningPartPolicy,
    UnconfiguredOpeningPartPolicy,
    opening_part_policy_for,
)
from app.engine.calculation.opening_part.standard_3 import (
    BoxTypeOpeningPartCalculator,
    RTypeOpeningPartCalculator,
    SmartOpeningPartCalculator,
    StressReliefOpeningPartCalculator,
    TotsuresuOpeningPartCalculator,
)
from app.engine.domain.opening_part import OpeningPartType
from app.engine.domain.standards import DesignStandardCode, DesignStandardFactory


class OpeningPartPolicyTests(unittest.TestCase):
    def test_all_confirmed_opening_type_identities_are_available(self):
        self.assertEqual(
            {item.value for item in OpeningPartType},
            {"BOX", "R_TYPE", "SMART", "TOTSURESU", "STRESS_RELIEF"},
        )

    def test_standard_three_has_a_dedicated_policy_awaiting_formula(self):
        policy = opening_part_policy_for(3)

        self.assertIsInstance(policy, Standard3OpeningPartPolicy)
        self.assertEqual(policy.design_standard_code, DesignStandardCode.OLD_LIGHTING_POLE)
        self.assertEqual(
            policy.status,
            OpeningPartMethodStatus.PARTIALLY_IMPLEMENTED,
        )
        with self.assertRaisesRegex(NotImplementedError, "d_st = 3"):
            policy.calculate(object())

    def test_standard_three_routes_every_type_to_its_own_calculator(self):
        policy = opening_part_policy_for(3)
        expected = {
            OpeningPartType.BOX: BoxTypeOpeningPartCalculator,
            OpeningPartType.R_TYPE: RTypeOpeningPartCalculator,
            OpeningPartType.SMART: SmartOpeningPartCalculator,
            OpeningPartType.TOTSURESU: TotsuresuOpeningPartCalculator,
            OpeningPartType.STRESS_RELIEF: StressReliefOpeningPartCalculator,
        }

        for opening_type, calculator_type in expected.items():
            with self.subTest(opening_type=opening_type):
                calculator = policy.calculator_for(opening_type)
                self.assertIsInstance(calculator, calculator_type)
                if opening_type in {
                    OpeningPartType.BOX,
                    OpeningPartType.R_TYPE,
                    OpeningPartType.SMART,
                }:
                    continue
                with self.assertRaisesRegex(
                    NotImplementedError,
                    opening_type.value,
                ):
                    calculator.calculate(object())

    def test_other_standards_are_explicit_unconfigured_skeletons(self):
        for code in (1, 2, 4, 5, 6, 7, 8, 9):
            with self.subTest(code=code):
                policy = opening_part_policy_for(code)
                self.assertIsInstance(policy, UnconfiguredOpeningPartPolicy)
                self.assertEqual(policy.design_standard_code, DesignStandardCode(code))
                self.assertEqual(policy.status, OpeningPartMethodStatus.NOT_CONFIGURED)
                with self.assertRaisesRegex(NotImplementedError, f"d_st = {code}"):
                    policy.calculate(object())

    def test_design_standard_carries_matching_opening_part_policy(self):
        standard = DesignStandardFactory.create(3, structure_height_m=10.0)

        self.assertIsInstance(
            standard.opening_part_policy,
            Standard3OpeningPartPolicy,
        )

    def test_invalid_standard_is_rejected_without_fallback(self):
        for code in (0, 10, 99):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    opening_part_policy_for(code)


if __name__ == "__main__":
    unittest.main()
