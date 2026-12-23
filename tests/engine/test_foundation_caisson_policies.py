"""Tests for the formula-free Foundation Caisson architecture skeleton.

Ported from python_calc ``tests/test_foundation_caisson_policies.py`` (commit 1023882).
"""

import unittest

from app.engine.calculation.foundation_caisson import (
    FoundationCaissonCalculationMethod,
    FoundationCaissonInput,
    FoundationCaissonMethodStatus,
    NewJILFoundationCaissonPolicy,
    Standard3FoundationCaissonPolicy,
    UnconfiguredFoundationCaissonPolicy,
    foundation_caisson_policy_for,
)
from app.engine.calculation.rounding import (
    DecimalRoundingPolicy,
    SignificantFigureRoundingPolicy,
    rounding_policy_for,
)
from app.engine.domain.foundation_caisson import FoundationCaissonType
from app.engine.domain.standards import DesignStandardFactory


class FoundationCaissonPolicyTests(unittest.TestCase):
    def test_confirmed_shape_identities_are_available(self):
        self.assertEqual(
            {item.value for item in FoundationCaissonType},
            {"ROUND", "SQUARE"},
        )

    def test_d_st_3_implements_both_shapes(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )

        self.assertIsInstance(policy, Standard3FoundationCaissonPolicy)
        self.assertEqual(
            policy.status,
            FoundationCaissonMethodStatus.IMPLEMENTED,
        )
        self.assertIsInstance(policy.rounding_policy, DecimalRoundingPolicy)
        for caisson_type in FoundationCaissonType:
            calculator = policy.calculator_for(caisson_type)
            self.assertEqual(calculator.caisson_type, caisson_type)
            self.assertEqual(calculator.caisson_type, caisson_type)

    def test_d_st_3_calculates_round_and_square_with_report_load_units(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        for caisson_type in FoundationCaissonType:
            result = policy.calculate(
                FoundationCaissonInput(
                    name=f"Test {caisson_type.value}",
                    caisson_type=caisson_type,
                    horizontal_load_n=4854.7,
                    combined_moment_nm=23861.7,
                    width_a_mm=1000.0,
                    width_b_mm=1000.0,
                    depth_mm=2100.0,
                )
            )
            self.assertEqual(result.caisson_type, caisson_type)
            self.assertEqual(result.horizontal_load_n, 4854.7)
            self.assertEqual(result.combined_moment_nm, 23861.7)
            self.assertIn(
                result.calculation_method,
                (
                    FoundationCaissonCalculationMethod.TRIANGULAR,
                    FoundationCaissonCalculationMethod.TRAPEZOIDAL,
                ),
            )
            self.assertGreater(result.safety_factor, 0.0)

    def test_confirmed_coefficients_are_rounded_before_following_formula(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        result = policy.calculate(
            FoundationCaissonInput(
                name="Rounding check",
                caisson_type=FoundationCaissonType.ROUND,
                horizontal_load_n=4854.7,
                combined_moment_nm=23861.7,
                width_a_mm=1000.0,
                width_b_mm=1000.0,
                depth_mm=2100.0,
            )
        )
        rounded_values = (
            result.horizontal_reference_width_cm,
            result.vertical_reference_width_cm,
            result.horizontal_base_coefficient_n_cm3,
            result.vertical_base_coefficient_n_cm3,
            result.horizontal_ground_reaction_coefficient_n_cm3,
            result.vertical_ground_reaction_coefficient_n_cm3,
        )
        for value in rounded_values:
            self.assertEqual(value, round(value, 1))

    def test_report_unit_coefficients_match_reference_example(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        calculator = policy.calculator_for(FoundationCaissonType.ROUND)
        calculation_input = FoundationCaissonInput(
            name="Coefficient reference",
            caisson_type=FoundationCaissonType.ROUND,
            horizontal_load_n=4854.7,
            combined_moment_nm=23861.7,
            width_a_mm=1000.0,
            width_b_mm=1000.0,
            depth_mm=1500.0,
        )
        soil = calculator.calculate_soil_coefficients(
            calculation_input,
            half_width_a_m=0.5,
            half_width_b_m=0.5,
            depth_m=1.5,
        )
        self.assertEqual(soil.horizontal_width_cm, 122.5)
        self.assertEqual(soil.horizontal_base_coefficient_n_cm3, 224.0)
        self.assertEqual(soil.horizontal_coefficient_n_cm3, 78.0)
        self.assertEqual(soil.vertical_width_cm, 100.0)
        self.assertEqual(soil.vertical_base_coefficient_n_cm3, 186.7)
        self.assertEqual(soil.vertical_coefficient_n_cm3, 75.7)

    def test_reference_report_beta_and_safety_factor_match(self):
        """Compare formulas with the valid historical 1500 mm input."""

        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        calculator = policy.calculator_for(FoundationCaissonType.ROUND)
        reference_input = FoundationCaissonInput(
            name="Old report reference",
            caisson_type=FoundationCaissonType.ROUND,
            horizontal_load_n=4854.7,
            combined_moment_nm=23861.7,
            width_a_mm=1000.0,
            width_b_mm=1000.0,
            depth_mm=1500.0,
        )

        result = calculator.calculate(reference_input)
        self.assertEqual(
            result.calculation_method,
            FoundationCaissonCalculationMethod.TRIANGULAR,
        )
        self.assertAlmostEqual(result.beta_solver.beta_deg, 80.04517884, places=7)
        self.assertAlmostEqual(result.safety_factor, 1.096701804, places=8)
        self.assertEqual(result.status, "NG")

    def test_square_reference_report_matches_intermediate_and_final_values(self):
        """Regression test for the supplied 500 mm Square report."""

        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        result = policy.calculate(
            FoundationCaissonInput(
                name="Square report reference",
                caisson_type=FoundationCaissonType.SQUARE,
                horizontal_load_n=2187.8,
                combined_moment_nm=6503.2,
                width_a_mm=500.0,
                width_b_mm=500.0,
                depth_mm=1500.0,
                soil_n_value=10.0,
                soil_unit_weight_kn_m3=17.0,
                foundation_unit_weight_kn_m3=23.0,
                ground_reaction_coefficient_factor=2.0,
            )
        )

        self.assertEqual(result.deformation_modulus_n_cm2, 2800.0)
        self.assertEqual(result.horizontal_reference_width_cm, 86.6)
        self.assertEqual(result.horizontal_base_coefficient_n_cm3, 224.0)
        self.assertEqual(
            result.horizontal_ground_reaction_coefficient_n_cm3, 101.1
        )
        self.assertEqual(result.vertical_reference_width_cm, 50.0)
        self.assertEqual(result.vertical_base_coefficient_n_cm3, 186.7)
        self.assertEqual(
            result.vertical_ground_reaction_coefficient_n_cm3, 127.3
        )
        self.assertAlmostEqual(result.beta_solver.beta_deg, 57.67600736, places=7)
        self.assertAlmostEqual(result.k1, 379125.0, places=5)
        self.assertAlmostEqual(result.k2, 37912500.0, places=4)
        self.assertAlmostEqual(result.k3, 4325572900.88, places=2)
        self.assertAlmostEqual(result.rotation_angle_rad, 0.001626545, places=9)
        self.assertAlmostEqual(result.stability_demand, 0.001684251, places=9)
        self.assertAlmostEqual(result.stability_capacity, 0.002139381, places=9)
        self.assertAlmostEqual(result.safety_factor, 0.787260787, places=8)
        self.assertEqual(result.status, "OK")

    def test_light_load_selects_trapezoidal_method(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        calculation = policy.calculate(
            FoundationCaissonInput(
                name="Round Trapezoidal Caisson",
                caisson_type=FoundationCaissonType.ROUND,
                horizontal_load_n=100.0,
                combined_moment_nm=100.0,
                width_a_mm=500.0,
                width_b_mm=500.0,
                depth_mm=1500.0,
            )
        )
        self.assertEqual(
            calculation.calculation_method,
            FoundationCaissonCalculationMethod.TRAPEZOIDAL,
        )

    def test_recommendation_uses_target_below_point_nine(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        recommendation = policy.recommend(
            FoundationCaissonInput(
                name="Recommendation",
                caisson_type=FoundationCaissonType.ROUND,
                horizontal_load_n=4854.7,
                combined_moment_nm=23861.7,
                width_a_mm=1000.0,
                width_b_mm=1000.0,
                depth_mm=2100.0,
            )
        )
        self.assertLess(recommendation.result.safety_factor, 0.9)
        self.assertGreaterEqual(
            recommendation.result.depth_mm,
            0.5 * recommendation.result.width_a_mm,
        )

    def test_depth_must_be_at_least_half_the_shortest_plan_size(self):
        policy = foundation_caisson_policy_for(
            3,
            rounding_policy=rounding_policy_for(3),
        )
        with self.assertRaisesRegex(ValueError, "at least one-half"):
            policy.calculate(
                FoundationCaissonInput(
                    name="Too shallow",
                    caisson_type=FoundationCaissonType.ROUND,
                    horizontal_load_n=4854.7,
                    combined_moment_nm=23861.7,
                    width_a_mm=1000.0,
                    width_b_mm=1000.0,
                    depth_mm=499.9,
                )
            )

        # Equality in depth / short side >= 1/2 is explicitly permitted.
        result = policy.calculate(
            FoundationCaissonInput(
                name="Minimum valid depth",
                caisson_type=FoundationCaissonType.ROUND,
                horizontal_load_n=4854.7,
                combined_moment_nm=23861.7,
                width_a_mm=1000.0,
                width_b_mm=1000.0,
                depth_mm=500.0,
            )
        )
        self.assertEqual(result.depth_mm, 500.0)

    def test_d_st_7_uses_significant_figure_skeleton(self):
        policy = foundation_caisson_policy_for(
            7,
            rounding_policy=rounding_policy_for(7),
        )

        self.assertIsInstance(policy, NewJILFoundationCaissonPolicy)
        self.assertIsInstance(
            policy.rounding_policy,
            SignificantFigureRoundingPolicy,
        )
        for caisson_type in FoundationCaissonType:
            with self.assertRaisesRegex(NotImplementedError, "d_st = 7"):
                policy.calculator_for(caisson_type).calculate(object())

    def test_other_standards_remain_explicitly_unconfigured(self):
        for code in (1, 2, 4, 5, 6, 9):
            policy = foundation_caisson_policy_for(
                code,
                rounding_policy=rounding_policy_for(code),
            )
            self.assertIsInstance(policy, UnconfiguredFoundationCaissonPolicy)
            self.assertEqual(
                policy.status,
                FoundationCaissonMethodStatus.NOT_CONFIGURED,
            )

    def test_design_standard_carries_matching_policy(self):
        standard_3 = DesignStandardFactory.create(3, structure_height_m=10)
        standard_7 = DesignStandardFactory.create(7, structure_height_m=10)

        self.assertIsInstance(
            standard_3.foundation_caisson_policy,
            Standard3FoundationCaissonPolicy,
        )
        self.assertIsInstance(
            standard_7.foundation_caisson_policy,
            NewJILFoundationCaissonPolicy,
        )


if __name__ == "__main__":
    unittest.main()
