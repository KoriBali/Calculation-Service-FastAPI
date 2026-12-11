"""Regression tests for the confirmed d_st=3 Smart Opening formula.

Ported from python_calc ``tests/test_opening_part_smart.py`` (commit dc0913e).
"""

import unittest

from app.engine.calculation.opening_part.standard_3 import (
    SmartOpeningPartCalculator,
    SmartOpeningPartInput,
)


class SmartOpeningPartCalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calculator = SmartOpeningPartCalculator()

    def test_matches_updated_vba_reference_and_ey_order(self):
        result = self.calculator.calculate(SmartOpeningPartInput(
            pole_diameter_mm=175,
            pole_thickness_mm=4.5,
            opening_width_mm=130,
            flat_bar_thickness_mm=6,
            flat_bar_length_mm=60,
            flat_bar_distance_mm=155,
            max_bending_moment_nm=10000,
            allowable_bending_n_mm2=235,
        ))
        section = result.section_properties

        self.assertEqual(section.outer_distance_x_mm, 87.5)
        # Updated VBA: ey1 is the far flat-bar edge; ey2 is the Pole edge.
        self.assertEqual(section.outer_distance_y1_mm, 107.7)
        self.assertEqual(section.outer_distance_y2_mm, 90.24)
        self.assertEqual(section.moment_of_inertia_x_cm4, 1160.99)
        self.assertEqual(section.moment_of_inertia_y_cm4, 975.24)
        self.assertEqual(section.section_modulus_zx_cm3, 132.68)
        self.assertEqual(section.section_modulus_zy1_cm3, 90.55)
        self.assertEqual(section.section_modulus_zy2_cm3, 108.08)
        self.assertEqual(section.governing_section_modulus_name, "Zy1")
        self.assertEqual(section.governing_section_modulus_cm3, 90.55)
        self.assertEqual(result.bending_stress_n_mm2, 110.4)
        self.assertEqual(result.safety_factor, 0.47)
        self.assertEqual(result.status, "O.K")

    def test_rejects_flat_bars_that_do_not_clear_each_other(self):
        with self.assertRaisesRegex(ValueError, "must exceed twice"):
            self.calculator.calculate(SmartOpeningPartInput(
                pole_diameter_mm=175,
                pole_thickness_mm=4.5,
                opening_width_mm=130,
                flat_bar_thickness_mm=6,
                flat_bar_length_mm=60,
                flat_bar_distance_mm=12,
                max_bending_moment_nm=10000,
                allowable_bending_n_mm2=235,
            ))


if __name__ == "__main__":
    unittest.main()
