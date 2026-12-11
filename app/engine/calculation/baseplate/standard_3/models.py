"""Inputs and semantic results shared by d_st=3 Baseplate calculators.

Ported from python_calc ``calculation/baseplate/standard_3/models.py`` (commit dc0913e).
"""

from dataclasses import dataclass
from typing import Any

from app.engine.domain.baseplate import BaseplateType, ImplementedStandard3Baseplate


@dataclass(frozen=True)
class Standard3BaseplateCalculationInput:
    """Workflow-derived input; moment and pole geometry are not user fields."""

    baseplate: ImplementedStandard3Baseplate
    max_combined_moment_nm: float
    pole_diameter_at_base_mm: float | None = None


@dataclass(frozen=True)
class BaseplateStressCheck:
    stress_n_mm2: float
    allowable_stress_n_mm2: float
    utilization_ratio: float
    status: str


@dataclass(frozen=True)
class AnchorBoltCalculationResult:
    total_bolt_count: int
    tension_side_bolt_count: int
    cross_section_area_per_bolt_cm2: float
    tension_force_per_bolt_n: float
    tensile_check: BaseplateStressCheck
    allowable_adhesion_stress_n_mm2: float
    calculated_adhesion_length_mm: float
    minimum_20d_length_mm: float
    required_minimum_anchor_length_mm: float


@dataclass(frozen=True)
class Standard3BaseplateCalculationResult:
    baseplate_name: str
    baseplate_type: BaseplateType
    baseplate_input: ImplementedStandard3Baseplate
    max_combined_moment_nm: float
    geometry: Any
    anchor_bolt: AnchorBoltCalculationResult
    plate_bending_effect_value: float
    plate_bending_effect_unit: str
    plate_check: BaseplateStressCheck
    overall_status: str
