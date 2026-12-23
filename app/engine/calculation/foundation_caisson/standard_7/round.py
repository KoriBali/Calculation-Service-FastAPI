"""d_st=7 Round Foundation Caisson formula location.

Ported from python_calc ``calculation/foundation_caisson/standard_7/round.py`` (commit 1023882).
"""

from app.engine.domain.foundation_caisson import FoundationCaissonType

from .base import NewJILFoundationCaissonTypeCalculator


class NewJILRoundFoundationCaissonCalculator(
    NewJILFoundationCaissonTypeCalculator
):
    """Placeholder for the future significant-figure Round method."""

    @property
    def caisson_type(self) -> FoundationCaissonType:
        return FoundationCaissonType.ROUND
