"""Public Foundation Caisson calculation contracts.

Ported from python_calc ``calculation/foundation_caisson/__init__.py`` (commit 1023882).
"""

from app.engine.domain.foundation_caisson import (
    BetaSolverResult,
    FoundationCaissonCalculationMethod,
    FoundationCaisson,
    FoundationCaissonInput,
    FoundationCaissonRecommendation,
    FoundationCaissonResult,
    FoundationCaissonType,
)

from .base import FoundationCaissonMethodStatus, FoundationCaissonPolicy
from .policies import (
    NewJILFoundationCaissonPolicy,
    Standard3FoundationCaissonPolicy,
    UnconfiguredFoundationCaissonPolicy,
    foundation_caisson_policy_for,
)

__all__ = [
    "FoundationCaissonMethodStatus",
    "FoundationCaissonPolicy",
    "NewJILFoundationCaissonPolicy",
    "Standard3FoundationCaissonPolicy",
    "UnconfiguredFoundationCaissonPolicy",
    "foundation_caisson_policy_for",
    "BetaSolverResult",
    "FoundationCaissonCalculationMethod",
    "FoundationCaisson",
    "FoundationCaissonInput",
    "FoundationCaissonRecommendation",
    "FoundationCaissonResult",
    "FoundationCaissonType",
]
