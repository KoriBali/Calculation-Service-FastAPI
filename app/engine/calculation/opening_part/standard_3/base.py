"""Shared contract for one d_st=3 Opening Part type.

Ported from python_calc ``calculation/opening_part/standard_3/base.py`` (commit f247ef0).
"""

from abc import ABC, abstractmethod
from typing import Any

from app.engine.domain.opening_part import OpeningPartType


class Standard3OpeningTypeCalculator(ABC):
    """Implement one confirmed d_st=3 Opening Part engineering method."""

    @property
    @abstractmethod
    def opening_type(self) -> OpeningPartType:
        """Return the Opening Part type handled by this calculator."""

    @abstractmethod
    def calculate(self, calculation_input: Any) -> Any:
        """Return a result after the type-specific formula is supplied."""

    def _formula_not_supplied(self) -> None:
        raise NotImplementedError(
            f"{self.opening_type.value} Opening Part formula for d_st = 3 "
            "has not been supplied yet"
        )

    @staticmethod
    def _governing_section_modulus(
        **section_moduli_cm3: float,
    ) -> tuple[str, float]:
        """Return the name and value of the weakest supplied section modulus."""

        if not section_moduli_cm3:
            raise ValueError("At least one section modulus is required")
        governing_name = min(
            section_moduli_cm3,
            key=section_moduli_cm3.get,
        )
        return governing_name, section_moduli_cm3[governing_name]

    @staticmethod
    def _status_from_safety_factor(safety_factor: float) -> str:
        """Apply the confirmed Opening Part acceptance boundary."""

        return "O.K" if safety_factor <= 1.0 else "N.G"

