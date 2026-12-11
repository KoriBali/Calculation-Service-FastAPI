"""Confirmed d_st=3 Baseplate formulas and structural integration.

Ported from python_calc ``tests/test_standard_3_baseplate.py`` (commit dc0913e).
"""

import unittest

from app.engine.calculation_service import CalculationService
from app.engine.calculation.baseplate.standard_3 import Standard3BaseplateCalculationInput
from app.engine.calculation.pole_assembly import PoleAssembly
from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.domain.baseplate import (
    Round4Rib4BoltBaseplate,
    Square4Rib4BoltBaseplate,
    Square8Rib4BoltBaseplate,
    Square8Rib8BoltBaseplate,
)
from app.engine.domain.standards import DesignStandardFactory
from tests.engine.regression_scenarios import _direct_objects, _overhead_wires, _poles


class Standard3BaseplateFormulaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.standard = DesignStandardFactory.create(3, structure_height_m=10.0)

    def calculate(self, baseplate, moment, pole_diameter=None):
        return self.standard.baseplate_policy.calculate(
            Standard3BaseplateCalculationInput(
                baseplate=baseplate,
                max_combined_moment_nm=moment,
                pole_diameter_at_base_mm=pole_diameter,
            )
        )

    def test_square_4_rib_4_bolt_uses_confirmed_rounding_chain(self):
        result = self.calculate(
            Square4Rib4BoltBaseplate("S4", 350, 250, 25, 24),
            5364.9,
        )

        self.assertEqual(result.geometry.tension_bolt_to_compression_edge_mm, 300.0)
        self.assertEqual(result.geometry.plate_lever_arm_l1_mm, 53.0)
        self.assertEqual(result.geometry.effective_width_b1_mm, 141.4)
        self.assertEqual(result.anchor_bolt.cross_section_area_per_bolt_cm2, 4.52)
        self.assertEqual(result.anchor_bolt.tension_force_per_bolt_n, 10218.9)
        self.assertEqual(result.anchor_bolt.tensile_check.stress_n_mm2, 22.6)
        self.assertEqual(result.anchor_bolt.allowable_adhesion_stress_n_mm2, 1.62)
        self.assertEqual(result.anchor_bolt.calculated_adhesion_length_mm, 83.7)
        self.assertEqual(result.anchor_bolt.required_minimum_anchor_length_mm, 480.0)
        self.assertEqual(result.plate_check.stress_n_mm2, 36.8)
        self.assertEqual(result.overall_status, "O.K")

    def test_square_8_rib_4_bolt_uses_two_tension_bolts(self):
        result = self.calculate(
            Square8Rib4BoltBaseplate("S8-4", 350, 250, 28, 24),
            35556.2,
        )

        self.assertEqual(result.geometry.rib_distribution_h_mm, 52.5)
        self.assertEqual(result.geometry.rib_distribution_g_mm, 102.5)
        self.assertEqual(result.anchor_bolt.tension_side_bolt_count, 2)
        self.assertEqual(result.anchor_bolt.tension_force_per_bolt_n, 67726.1)
        self.assertEqual(result.plate_bending_effect_value, 17344.5)
        self.assertEqual(result.plate_check.stress_n_mm2, 132.7)

    def test_square_8_rib_8_bolt_uses_three_tension_bolts(self):
        result = self.calculate(
            Square8Rib8BoltBaseplate("S8-8", 1000, 850, 28, 30),
            117865.1,
        )

        self.assertEqual(result.anchor_bolt.tension_side_bolt_count, 3)
        self.assertEqual(result.anchor_bolt.tension_force_per_bolt_n, 48541.6)
        self.assertEqual(result.anchor_bolt.minimum_20d_length_mm, 600.0)
        self.assertEqual(result.plate_bending_effect_value, 18056.0)
        self.assertEqual(result.plate_check.stress_n_mm2, 138.2)

    def test_round_4_rib_4_bolt_uses_base_pole_diameter(self):
        result = self.calculate(
            Round4Rib4BoltBaseplate("R4", 450, 350, 22, 24),
            24977.5,
            175.0,
        )

        self.assertEqual(result.geometry.pole_diameter_at_base_mm, 175.0)
        self.assertEqual(result.geometry.bolt_to_rib_edge_l1_mm, 113.1)
        self.assertEqual(result.geometry.rib_edge_width_b1_mm, 123.7)
        self.assertEqual(result.anchor_bolt.tension_force_per_bolt_n, 47858.8)
        self.assertEqual(result.plate_bending_effect_value, 13552.1)
        self.assertEqual(result.plate_check.stress_n_mm2, 168.0)

    def test_equal_to_allowable_is_ng(self):
        check = self.standard.baseplate_policy.calculator_for(
            "SQUARE_4_RIB_4_BOLT"
        )._stress_check(180.0, 180.0)
        self.assertEqual(check.utilization_ratio, 1.0)
        self.assertEqual(check.status, "N.G")


class Standard3BaseplateWorkflowTests(unittest.TestCase):
    def test_workflow_uses_maximum_combined_moment_at_zero(self):
        standard = DesignStandardFactory.create(
            3,
            structure_height_m=8.15,
            include_oblique_wind=True,
        )
        baseplate = Round4Rib4BoltBaseplate("R4", 450, 350, 22, 24)
        workflow = Standard34CalculationWorkflow(
            design_standard=standard,
            pole_assembly=PoleAssembly(_poles()),
            direct_objects=_direct_objects(),
            overhead_wires=_overhead_wires(),
            baseplates=(baseplate,),
        )

        bundle = CalculationService(workflow).calculate_with_baseplates((3.0,))
        base = next(
            item
            for item in bundle.evaluated_position_results
            if item.evaluated_position_m == 0.0
        )
        expected = max(
            base.direction_results,
            key=lambda item: item.combined_wind_moment_nm,
        )
        result = bundle.baseplate_results[0]

        self.assertEqual(bundle.calculated_evaluated_positions_m, (3.0, 0.0))
        self.assertEqual(result.evaluated_position_m, 0.0)
        self.assertEqual(
            result.calculation.max_combined_moment_nm,
            expected.combined_wind_moment_nm,
        )
        self.assertEqual(
            result.pole_diameter_at_base_mm,
            base.section_properties.diameter_mm,
        )


if __name__ == "__main__":
    unittest.main()
