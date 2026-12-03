"""Regression tests for the VBA d_st=3 Box Type Opening Part method.

Ported from python_calc ``tests/test_opening_part_box.py`` (commit b6ca120).
"""

import unittest

from app.engine.calculation.opening_part import opening_part_policy_for
from app.engine.calculation.opening_part.standard_3 import (
    BoxTypeOpeningPartCalculator,
    BoxTypeOpeningPartInput,
    BoxTypeOpeningPartResult,
)


def reference_input(**overrides) -> BoxTypeOpeningPartInput:
    values = {
        "pole_diameter_mm": 182.0,
        "pole_thickness_mm": 4.5,
        "box_width_mm": 150.0,
        "opening_width_mm": 130.0,
        "box_dehaba_mm": 20.0,
        "box_thickness_mm": 4.5,
        "max_bending_moment_nm": 16000.0,
        "allowable_bending_n_mm2": 235.0,
    }
    values.update(overrides)
    return BoxTypeOpeningPartInput(**values)


class BoxTypeOpeningPartCalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calculator = BoxTypeOpeningPartCalculator()

    def test_vba_sequence_for_reference_geometry(self):
        result = self.calculator.calculate(reference_input())
        geometry = result.geometry

        self.assertEqual(geometry.outer_radius_mm, 91.0)
        self.assertEqual(geometry.inner_radius_mm, 86.5)
        self.assertEqual(geometry.opening_half_angle_rad, 0.85)
        self.assertEqual(geometry.box_edge_half_angle_rad, 0.886)
        self.assertEqual(geometry.opening_angle_sin, 0.751)
        self.assertEqual(geometry.opening_angle_cos, 0.66)
        self.assertEqual(geometry.box_edge_angle_sin, 0.775)
        self.assertEqual(geometry.box_edge_angle_cos, 0.633)
        self.assertAlmostEqual(geometry.c_mm, 53.46088287086775)
        self.assertAlmostEqual(geometry.d_mm, 40.65314899630176)
        self.assertAlmostEqual(geometry.e_mm, 29.01403050905362)
        self.assertAlmostEqual(geometry.f_mm, 86.66110402591123)
        self.assertAlmostEqual(geometry.g_mm, 61.89778554277352)
        self.assertAlmostEqual(geometry.h_mm, 25.997998986437164)

    def test_vba_sequence_for_reference_section_and_strength(self):
        result = self.calculator.calculate(reference_input())
        section = result.section_properties

        self.assertEqual(section.box_groove_ix_cm4, 359.85)
        self.assertEqual(section.box_after_opening_ix_cm4, 277.46)
        self.assertEqual(section.pole_after_opening_ix_cm4, 877.4)
        self.assertEqual(section.combined_ix_cm4, 1154.86)
        self.assertEqual(section.box_groove_iy_cm4, 27.97)
        self.assertEqual(section.box_after_opening_iy_cm4, 14.16)
        self.assertEqual(section.pole_after_opening_iy_cm4, 410.23)
        self.assertEqual(section.combined_iy_cm4, 974.85)
        self.assertEqual(section.section_modulus_zx_cm3, 126.91)
        self.assertEqual(section.section_modulus_zy1_cm3, 85.42)
        self.assertEqual(section.section_modulus_zy2_cm3, 111.0)
        self.assertEqual(section.governing_section_modulus_cm3, 85.42)
        self.assertEqual(section.governing_section_modulus_name, "Zy1")
        self.assertEqual(result.bending_stress_n_mm2, 187.3)
        self.assertEqual(result.allowable_bending_n_mm2, 235.0)
        self.assertEqual(result.safety_factor, 0.797)
        self.assertEqual(result.status, "O.K")

    def test_standard_three_policy_routes_box_input(self):
        result = opening_part_policy_for(3).calculate(reference_input())

        self.assertIsInstance(result, BoxTypeOpeningPartResult)
        self.assertEqual(result.safety_factor, 0.797)

    def test_reported_values_form_a_manually_reproducible_chain(self):
        result = self.calculator.calculate(
            reference_input(
                pole_diameter_mm=171.5,
                pole_thickness_mm=4.0,
                box_dehaba_mm=15.0,
                max_bending_moment_nm=13992.1,
            )
        )
        section = result.section_properties

        self.assertEqual(section.combined_ix_cm4, 906.12)
        self.assertEqual(section.combined_iy_cm4, 728.07)
        self.assertEqual(section.section_modulus_zx_cm3, 105.67)
        self.assertEqual(section.section_modulus_zy1_cm3, 70.59)
        self.assertEqual(section.section_modulus_zy2_cm3, 87.3)
        self.assertEqual(result.bending_stress_n_mm2, 198.2)
        self.assertEqual(result.safety_factor, 0.843)
        self.assertEqual(
            result.bending_stress_n_mm2,
            self.calculator._round(
                13992.1 / section.governing_section_modulus_cm3,
                1,
            ),
        )
        self.assertEqual(
            result.safety_factor,
            self.calculator._round(
                result.bending_stress_n_mm2 / 235.0,
                3,
            ),
        )

    def test_rejects_invalid_geometry_and_input_type(self):
        with self.assertRaises(TypeError):
            self.calculator.calculate(object())
        with self.assertRaisesRegex(ValueError, "opening_width_mm"):
            self.calculator.calculate(reference_input(opening_width_mm=0))
        with self.assertRaisesRegex(ValueError, "inner pole diameter"):
            self.calculator.calculate(reference_input(opening_width_mm=173))
        with self.assertRaisesRegex(ValueError, "pole radius"):
            self.calculator.calculate(reference_input(pole_thickness_mm=91))
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            self.calculator.calculate(reference_input(max_bending_moment_nm=-1))


if __name__ == "__main__":
    unittest.main()
