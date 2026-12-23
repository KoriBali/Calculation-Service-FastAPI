"""Application service coordinating a complete structural calculation.

Ported from python_calc ``application/calculation_service.py`` (commit 1023882).
"""

from collections.abc import Iterable

from app.engine.calculation.result import (
    Standard3BaseplateCalculationBundle,
    Standard3CalculationBundle,
    Standard3FoundationCaissonCalculationBundle,
    Standard126CalculationResult,
    Standard34CalculationResult,
    Standard5CalculationResult,
    Standard7CalculationResult,
    Standard9CalculationResult,
)
from app.engine.calculation.standard_126_workflow import Standard126CalculationWorkflow
from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.calculation.standard_arm_workflows import (
    Standard5CalculationWorkflow,
    Standard7CalculationWorkflow,
    Standard9CalculationWorkflow,
)


class CalculationService:
    """Provide one framework-independent entry point to the engine."""

    def __init__(
        self,
        workflow: (
            Standard126CalculationWorkflow
            | Standard34CalculationWorkflow
            | Standard5CalculationWorkflow
            | Standard7CalculationWorkflow
            | Standard9CalculationWorkflow
        ),
    ) -> None:
        if not isinstance(
            workflow,
            (
                Standard126CalculationWorkflow,
                Standard34CalculationWorkflow,
                Standard5CalculationWorkflow,
                Standard7CalculationWorkflow,
                Standard9CalculationWorkflow,
            ),
        ):
            raise TypeError(
                "workflow must be a supported standard calculation workflow"
            )
        self.workflow = workflow

    def calculate(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> tuple[
        Standard126CalculationResult
        | Standard34CalculationResult
        | Standard5CalculationResult
        | Standard7CalculationResult
        | Standard9CalculationResult,
        ...,
    ]:
        """Calculate each requested EvaluatedPosition in supplied order."""
        positions = tuple(float(position) for position in evaluated_positions_m)
        if not positions:
            raise ValueError("At least one EvaluatedPosition is required")
        return tuple(
            self.workflow.calculate_at(position) for position in positions
        )

    def calculate_with_opening_parts(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> Standard3CalculationBundle:
        """Run the integrated d_st=3 Opening Part workflow."""

        if not isinstance(self.workflow, Standard34CalculationWorkflow):
            raise TypeError(
                "Opening Part calculation requires Standard34CalculationWorkflow"
            )
        return self.workflow.calculate_with_opening_parts(
            evaluated_positions_m
        )

    def calculate_with_baseplates(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> Standard3BaseplateCalculationBundle:
        """Run the integrated d_st=3 Baseplate workflow."""

        if not isinstance(self.workflow, Standard34CalculationWorkflow):
            raise TypeError(
                "Baseplate calculation requires Standard34CalculationWorkflow"
            )
        return self.workflow.calculate_with_baseplates(evaluated_positions_m)

    def calculate_with_foundation_caissons(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> Standard3FoundationCaissonCalculationBundle:
        """Run the integrated d_st=3 Foundation Caisson workflow."""

        if not isinstance(self.workflow, Standard34CalculationWorkflow):
            raise TypeError(
                "Foundation Caisson calculation requires "
                "Standard34CalculationWorkflow"
            )
        return self.workflow.calculate_with_foundation_caissons(
            evaluated_positions_m
        )

