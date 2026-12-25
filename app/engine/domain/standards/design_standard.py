"""Immutable aggregate of policies for one design standard.

Ported from python_calc ``domain/standards/design_standard.py`` (commit f247ef0).
"""

from dataclasses import dataclass

from app.engine.calculation.baseplate import BaseplatePolicy
from app.engine.calculation.foundation_caisson import FoundationCaissonPolicy
from app.engine.calculation.opening_part import OpeningPartPolicy
from app.engine.calculation.rounding import RoundingPolicy
from app.engine.calculation.seismic import SeismicPolicy
from app.engine.calculation.stress import StressPolicy
from app.engine.calculation.wind import WindCasePolicy, WindPressurePolicy

from .codes import DesignStandardCode
from .features import CalculationFeatures


@dataclass(frozen=True)
class DesignStandard:
    """Complete policy configuration consumed by calculation services."""

    code: DesignStandardCode
    name: str
    features: CalculationFeatures
    wind_pressure_policy: WindPressurePolicy
    wind_case_policy: WindCasePolicy
    seismic_policy: SeismicPolicy
    stress_policy: StressPolicy
    rounding_policy: RoundingPolicy
    opening_part_policy: OpeningPartPolicy
    baseplate_policy: BaseplatePolicy
    foundation_caisson_policy: FoundationCaissonPolicy
