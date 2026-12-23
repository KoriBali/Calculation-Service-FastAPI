"""d_st=3 Round Foundation Caisson calculation.

Ported from python_calc ``calculation/foundation_caisson/standard_3/round.py`` (commit 1023882).
"""

from math import cos, pi, sin

from app.engine.domain.foundation_caisson import FoundationCaissonType

from .base import Standard3FoundationCaissonTypeCalculator


class Standard3RoundFoundationCaissonCalculator(
    Standard3FoundationCaissonTypeCalculator
):
    """Calculate a circular Caisson using Round equations only."""

    @property
    def caisson_type(self) -> FoundationCaissonType:
        return FoundationCaissonType.ROUND

    @property
    def trapezoidal_shape_factor(self) -> float:
        return 0.589

    def foundation_weight_left_value(
        self, half_width_a_m, half_width_b_m, depth_m,
        foundation_unit_weight_kn_m3,
    ) -> float:
        return half_width_a_m**2 * pi * depth_m * foundation_unit_weight_kn_m3

    def beta_interval(self, half_width_a_m, half_width_b_m):
        margin = 1e-8
        return margin, pi - margin

    def v1_v2(self, beta_rad, half_width_a_m, half_width_b_m):
        v1 = (
            2.0 / 3.0 * sin(beta_rad) ** 3
            + sin(beta_rad) * cos(beta_rad) ** 2
            + (pi - beta_rad) * cos(beta_rad)
        )
        v2 = (
            2.0 / 3.0 * sin(beta_rad) ** 3 * cos(beta_rad)
            + 1.0 / 4.0 * (pi - beta_rad)
            + 1.0 / 16.0 * sin(4.0 * beta_rad)
        )
        return v1, v2
