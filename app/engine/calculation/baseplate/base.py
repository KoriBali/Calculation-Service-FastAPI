"""Contracts for design-standard-specific Baseplate calculations.

Ported from python_calc ``calculation/baseplate/base.py`` (commit dc0913e).
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.standards.codes import DesignStandardCode


class BaseplateMethodStatus(str, Enum):
    """Readiness of a Baseplate method without running a formula."""

    AWAITING_FORMULA = "AWAITING_FORMULA"
    PARTIALLY_IMPLEMENTED = "PARTIALLY_IMPLEMENTED"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class BaseplatePolicy(ABC):
    """Interface implemented independently for every design standard."""

    @property
    @abstractmethod
    def design_standard_code(self) -> DesignStandardCode:
        """Return the standard that owns this Baseplate method."""

    @property
    @abstractmethod
    def status(self) -> BaseplateMethodStatus:
        """Return whether an engineering method has been supplied."""

    @property
    @abstractmethod
    def rounding_policy(self) -> RoundingPolicy:
        """Use the rounding policy selected by the same design standard."""

    @abstractmethod
    def calculate(self, calculation_input: Any) -> Any:
        """Calculate a Baseplate after its engineering method is confirmed."""
