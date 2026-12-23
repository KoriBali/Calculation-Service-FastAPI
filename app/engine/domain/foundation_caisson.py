"""Domain objects for Foundation Caisson input and calculation results.

Ported from python_calc ``domain/foundation_caisson.py`` (commit 1023882).
"""

from dataclasses import dataclass
from enum import Enum


class FoundationCaissonType(str, Enum):
    """Supported plan shapes."""

    ROUND = "ROUND"
    SQUARE = "SQUARE"


class FoundationCaissonCalculationMethod(str, Enum):
    """Soil reaction distribution used by the calculation."""

    TRIANGULAR = "TRIANGULAR"
    TRAPEZOIDAL = "TRAPEZOIDAL"


@dataclass(frozen=True)
class FoundationCaissonInput:
    """Input for one d_st=3 Caisson verification.

    Loads follow engine/report units: N and N.m. Dimensions follow report
    units: mm. Soil unit weights are kN/m3, matching the engineering formula.
    """

    name: str
    caisson_type: FoundationCaissonType
    horizontal_load_n: float
    combined_moment_nm: float
    width_a_mm: float
    width_b_mm: float
    depth_mm: float
    soil_n_value: float = 10.0
    soil_unit_weight_kn_m3: float = 17.0
    foundation_unit_weight_kn_m3: float = 23.0
    ground_reaction_coefficient_factor: float = 2.0

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "caisson_type", FoundationCaissonType(self.caisson_type)
        )


@dataclass(frozen=True)
class FoundationCaisson:
    """User-entered foundation geometry and soil conditions.

    Structural loads are intentionally absent: the d_st=3 workflow obtains
    them from the lowest EvaluatedPosition calculation.
    """

    name: str
    caisson_type: FoundationCaissonType
    width_a_mm: float
    width_b_mm: float
    depth_mm: float
    soil_n_value: float = 10.0
    soil_unit_weight_kn_m3: float = 17.0
    foundation_unit_weight_kn_m3: float = 23.0
    ground_reaction_coefficient_factor: float = 2.0

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "caisson_type", FoundationCaissonType(self.caisson_type)
        )


@dataclass(frozen=True)
class BetaSolverResult:
    """Trace information from the Brent beta root solver."""

    beta_rad: float | None
    beta_deg: float | None
    residual: float | None
    relative_error: float | None
    iteration_count: int
    converged: bool


@dataclass(frozen=True)
class FoundationCaissonResult:
    """Detailed result shared by Round and Square d_st=3 calculations."""

    name: str
    caisson_type: FoundationCaissonType
    calculation_method: FoundationCaissonCalculationMethod
    width_a_mm: float
    width_b_mm: float
    depth_mm: float
    horizontal_load_n: float
    combined_moment_nm: float
    internal_friction_angle_deg: float
    internal_friction_angle_rad: float
    wall_friction_angle_rad: float
    passive_pressure_angle_rad: float
    passive_earth_pressure_coefficient: float
    soil_n_value: float
    soil_unit_weight_kn_m3: float
    foundation_unit_weight_kn_m3: float
    ground_reaction_coefficient_factor: float
    deformation_modulus_n_cm2: float
    horizontal_reference_width_cm: float
    vertical_reference_width_cm: float
    horizontal_base_coefficient_n_cm3: float
    vertical_base_coefficient_n_cm3: float
    horizontal_ground_reaction_coefficient_n_cm3: float
    vertical_ground_reaction_coefficient_n_cm3: float
    k1: float
    k2: float
    k3: float
    rotation_angle_rad: float
    half_width_ratio_n: float
    foundation_weight_left_value_kn: float | None
    beta_v1: float | None
    beta_v2: float | None
    beta_equation_right_value_kn: float | None
    trapezoidal_shape_factor: float | None
    stability_demand: float
    stability_capacity: float
    safety_factor: float
    status: str
    beta_solver: BetaSolverResult


@dataclass(frozen=True)
class FoundationCaissonRecommendation:
    """Recommended dimensions with target safety factor below 0.9."""

    result: FoundationCaissonResult
    target_safety_factor: float
    plan_size_increment_mm: float
    depth_increment_mm: float
    calculation_count: int
