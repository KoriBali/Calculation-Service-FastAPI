"""d_st=3 Square Baseplate, 8 ribs and 8 bolts.

Ported from python_calc ``calculation/baseplate/standard_3/square_8_rib_8_bolt.py`` (commit dc0913e).
"""

from app.engine.domain.baseplate import BaseplateType, Square8Rib8BoltBaseplate

from .base import Standard3BaseplateTypeCalculator
from .models import (
    Standard3BaseplateCalculationInput,
    Standard3BaseplateCalculationResult,
)
from .square_8_rib_4_bolt import calculate_square_8_rib


class Square8Rib8BoltBaseplateCalculator(Standard3BaseplateTypeCalculator):
    @property
    def baseplate_type(self) -> BaseplateType:
        return BaseplateType.SQUARE_8_RIB_8_BOLT

    def calculate(
        self,
        calculation_input: Standard3BaseplateCalculationInput,
    ) -> Standard3BaseplateCalculationResult:
        return calculate_square_8_rib(
            self,
            calculation_input,
            expected_input_type=Square8Rib8BoltBaseplate,
            total_bolt_count=8,
            tension_side_bolt_count=3,
        )
