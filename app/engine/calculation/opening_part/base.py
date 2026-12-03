"""Contracts for design-standard-specific Opening Part methods.

Ported from python_calc ``calculation/opening_part/base.py`` (commit b6ca120).
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from app.engine.domain.standards.codes import DesignStandardCode


class OpeningPartMethodStatus(str, Enum):
    """Readiness state exposed without running an engineering formula."""

    AWAITING_FORMULA = "AWAITING_FORMULA"
    PARTIALLY_IMPLEMENTED = "PARTIALLY_IMPLEMENTED"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class OpeningPartPolicy(ABC):
    """Interface implemented independently for each design standard."""

    @property
    @abstractmethod
    def design_standard_code(self) -> DesignStandardCode:
        """Return the standard owned by this policy."""

    @property
    @abstractmethod
    def status(self) -> OpeningPartMethodStatus:
        """Return whether an engineering method has been supplied."""

    @abstractmethod
    def calculate(self, calculation_input: Any) -> Any:
        """Calculate an Opening Part after its method is confirmed."""

