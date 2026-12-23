"""d_st=7 Square Foundation Caisson formula location.

Ported from python_calc ``calculation/foundation_caisson/standard_7/square.py`` (commit 1023882).
"""

from app.engine.domain.foundation_caisson import FoundationCaissonType

from .base import NewJILFoundationCaissonTypeCalculator


class NewJILSquareFoundationCaissonCalculator(
    NewJILFoundationCaissonTypeCalculator
):
    """Placeholder for the future significant-figure Square method."""

    @property
    def caisson_type(self) -> FoundationCaissonType:
        return FoundationCaissonType.SQUARE
