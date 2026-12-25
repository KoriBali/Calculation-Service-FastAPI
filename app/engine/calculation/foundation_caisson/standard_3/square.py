"""d_st=3 Square Foundation Caisson calculation.

Ported from python_calc ``calculation/foundation_caisson/standard_3/square.py`` (commit f247ef0).
"""

from math import tan

from app.engine.domain.foundation_caisson import FoundationCaissonType

from .base import Standard3FoundationCaissonTypeCalculator, square_beta_interval


class Standard3SquareFoundationCaissonCalculator(
    Standard3FoundationCaissonTypeCalculator
):
    """Calculate a Square Caisson without borrowing Round equations."""

    @property
    def caisson_type(self) -> FoundationCaissonType:
        return FoundationCaissonType.SQUARE

    @property
    def trapezoidal_shape_factor(self) -> float:
        return 1.0

    def foundation_weight_left_value(
        self, half_width_a_m, half_width_b_m, depth_m,
        foundation_unit_weight_kn_m3,
    ) -> float:
        return (
            4.0 * half_width_a_m * half_width_b_m
            * depth_m * foundation_unit_weight_kn_m3
        )

    def beta_interval(self, half_width_a_m, half_width_b_m):
        return square_beta_interval(half_width_a_m, half_width_b_m)

    def v1_v2(self, beta_rad, half_width_a_m, half_width_b_m):
        width_ratio = half_width_b_m / half_width_a_m
        ratio_over_tangent = width_ratio / tan(beta_rad)
        v1 = width_ratio * (1.0 + ratio_over_tangent) ** 2
        v2 = (
            width_ratio / 3.0
            * (2.0 - ratio_over_tangent)
            * (1.0 + ratio_over_tangent) ** 2
        )
        return v1, v2
