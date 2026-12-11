"""Regression tests for the VBA d_st=3 R-Type Opening Part method.

Ported from python_calc ``tests/test_opening_part_r_type.py`` (commit dc0913e).
"""

import unittest

from app.engine.calculation.opening_part import opening_part_policy_for
from app.engine.calculation.opening_part.standard_3 import (
    RTypeOpeningPartCalculator,
    RTypeOpeningPartInput,
    RTypeOpeningPartResult,
)


def reference_input(**overrides) -> RTypeOpeningPartInput:
    values = {
        "pole_diameter_mm": 171.5,
        "pole_thickness_mm": 4.0,
        "opening_width_mm": 130.0,
        "max_bending_moment_nm": 13992.1,
        "allowable_bending_n_mm2": 235.0,
    }
    values.update(overrides)
    return RTypeOpeningPartInput(**values)


class RTypeOpeningPartCalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calculator = RTypeOpeningPartCalculator()

    def test_vba_reference_geometry_section_and_strength(self):
        result = self.calculator.calculate(reference_input())
        geometry = result.geometry
        section = result.section_properties

        self.assertEqual(geometry.outer_radius_mm, 85.75)
        self.assertEqual(geometry.inner_radius_mm, 81.75)
        self.assertEqual(geometry.opening_half_angle_rad, 0.919)
        self.assertAlmostEqual(geometry.centroid_offset_h_mm, 29.96209020498156)
        self.assertAlmostEqual(geometry.g_mm, 55.787909795018436)
        self.assertEqual(section.moment_of_inertia_x_cm4, 635.92)
        self.assertAlmostEqual(
            section.moment_of_inertia_y_cm4,
            275.47806133047527,
        )
        self.assertEqual(section.section_modulus_x_cm3, 74.16)
        self.assertEqual(section.section_modulus_y1_cm3, 49.38)
        self.assertEqual(section.section_modulus_y2_cm3, 33.6)
        self.assertEqual(section.governing_section_modulus_cm3, 33.6)
        self.assertEqual(section.governing_section_modulus_name, "Zy2")
        self.assertEqual(result.bending_stress_n_mm2, 416.4)
        self.assertEqual(result.safety_factor, 1.772)
        self.assertEqual(result.status, "N.G")

    def test_standard_three_policy_routes_r_type_input(self):
        result = opening_part_policy_for(3).calculate(reference_input())

        self.assertIsInstance(result, RTypeOpeningPartResult)
        self.assertEqual(result.section_properties.governing_section_modulus_name, "Zy2")

    def test_rejects_invalid_geometry_and_input_type(self):
        with self.assertRaises(TypeError):
            self.calculator.calculate(object())
        with self.assertRaisesRegex(ValueError, "opening_width_mm"):
            self.calculator.calculate(reference_input(opening_width_mm=0))
        with self.assertRaisesRegex(ValueError, "inner pole diameter"):
            self.calculator.calculate(reference_input(opening_width_mm=164))
        with self.assertRaisesRegex(ValueError, "pole radius"):
            self.calculator.calculate(reference_input(pole_thickness_mm=85.75))
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            self.calculator.calculate(reference_input(max_bending_moment_nm=-1))


if __name__ == "__main__":
    unittest.main()
