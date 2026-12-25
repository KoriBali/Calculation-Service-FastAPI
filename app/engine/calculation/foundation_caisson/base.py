"""Contracts for design-standard-specific Foundation Caisson calculations.

Ported from python_calc ``calculation/foundation_caisson/base.py`` (commit f247ef0).
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.standards.codes import DesignStandardCode


class FoundationCaissonMethodStatus(str, Enum):
    """Readiness of a Foundation Caisson engineering method."""

    AWAITING_FORMULA = "AWAITING_FORMULA"
    IMPLEMENTED = "IMPLEMENTED"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class FoundationCaissonPolicy(ABC):
    """Interface owned independently by each design-standard method."""

    @property
    @abstractmethod
    def design_standard_code(self) -> DesignStandardCode:
        """Return the design standard that owns this policy."""

    @property
    @abstractmethod
    def status(self) -> FoundationCaissonMethodStatus:
        """Return whether an engineering formula is available."""

    @property
    @abstractmethod
    def rounding_policy(self) -> RoundingPolicy:
        """Return the rounding policy selected by the same standard."""

    @abstractmethod
    def calculate(self, calculation_input: Any) -> Any:
        """Calculate one Foundation Caisson after formulas are confirmed."""
