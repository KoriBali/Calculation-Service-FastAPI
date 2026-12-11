"""Tests for the formula-free Baseplate architecture skeleton.

Ported from python_calc ``tests/test_baseplate_policies.py`` (commit dc0913e).
"""

import unittest

from app.engine.calculation.baseplate import (
    BaseplateMethodStatus,
    Standard3BaseplatePolicy,
    UnconfiguredBaseplatePolicy,
    baseplate_policy_for,
)
from app.engine.calculation.baseplate.standard_3 import (
    NBaseCalculator,
    Round4Rib4BoltBaseplateCalculator,
    Square4Rib4BoltBaseplateCalculator,
    Square8Rib4BoltBaseplateCalculator,
    Square8Rib8BoltBaseplateCalculator,
    StrongbaseCalculator,
    TafubaseCalculator,
)
from app.engine.calculation.rounding import rounding_policy_for
from app.engine.domain.baseplate import BaseplateType
from app.engine.domain.standards import DesignStandardCode, DesignStandardFactory


class BaseplatePolicyTests(unittest.TestCase):
    def test_seven_confirmed_baseplate_type_identities_are_available(self):
        self.assertEqual(
            set(BaseplateType),
            {
                BaseplateType.SQUARE_4_RIB_4_BOLT,
                BaseplateType.SQUARE_8_RIB_4_BOLT,
                BaseplateType.SQUARE_8_RIB_8_BOLT,
                BaseplateType.ROUND_4_RIB_4_BOLT,
                BaseplateType.TAFUBASE,
                BaseplateType.STRONGBASE,
                BaseplateType.N_BASE,
            },
        )

    def test_standard_three_routes_each_type_to_a_dedicated_calculator(self):
        policy = baseplate_policy_for(3, rounding_policy=rounding_policy_for(3))
        expected = {
            BaseplateType.SQUARE_4_RIB_4_BOLT: Square4Rib4BoltBaseplateCalculator,
            BaseplateType.SQUARE_8_RIB_4_BOLT: Square8Rib4BoltBaseplateCalculator,
            BaseplateType.SQUARE_8_RIB_8_BOLT: Square8Rib8BoltBaseplateCalculator,
            BaseplateType.ROUND_4_RIB_4_BOLT: Round4Rib4BoltBaseplateCalculator,
            BaseplateType.TAFUBASE: TafubaseCalculator,
            BaseplateType.STRONGBASE: StrongbaseCalculator,
            BaseplateType.N_BASE: NBaseCalculator,
        }
        self.assertIsInstance(policy, Standard3BaseplatePolicy)
        self.assertEqual(policy.status, BaseplateMethodStatus.PARTIALLY_IMPLEMENTED)
        pending = {
            BaseplateType.TAFUBASE,
            BaseplateType.STRONGBASE,
            BaseplateType.N_BASE,
        }
        for baseplate_type, calculator_type in expected.items():
            with self.subTest(baseplate_type=baseplate_type):
                calculator = policy.calculator_for(baseplate_type)
                self.assertIsInstance(calculator, calculator_type)
                self.assertIs(calculator.rounding_policy, policy.rounding_policy)
                if baseplate_type in pending:
                    with self.assertRaisesRegex(
                        NotImplementedError,
                        baseplate_type.value,
                    ):
                        calculator.calculate(object())

    def test_design_standard_uses_one_shared_rounding_policy(self):
        standard = DesignStandardFactory.create(3, structure_height_m=10.0)

        self.assertIsInstance(standard.baseplate_policy, Standard3BaseplatePolicy)
        self.assertIs(
            standard.baseplate_policy.rounding_policy,
            standard.rounding_policy,
        )

    def test_other_standards_are_explicitly_unconfigured(self):
        for code in (1, 2, 4, 5, 6, 7, 8, 9):
            with self.subTest(code=code):
                rounding = rounding_policy_for(code)
                policy = baseplate_policy_for(code, rounding_policy=rounding)
                self.assertIsInstance(policy, UnconfiguredBaseplatePolicy)
                self.assertEqual(policy.design_standard_code, DesignStandardCode(code))
                self.assertEqual(policy.status, BaseplateMethodStatus.NOT_CONFIGURED)
                self.assertIs(policy.rounding_policy, rounding)
                with self.assertRaisesRegex(NotImplementedError, f"d_st = {code}"):
                    policy.calculate(object())

    def test_invalid_standard_is_rejected_without_fallback(self):
        rounding = rounding_policy_for(3)
        for code in (0, 10, 99):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    baseplate_policy_for(code, rounding_policy=rounding)


if __name__ == "__main__":
    unittest.main()
