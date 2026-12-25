from dataclasses import dataclass

from app.engine.calculation.standard_34_workflow import Standard34CalculationWorkflow
from app.engine.calculation.standard_arm_workflows import Standard7CalculationWorkflow
from app.engine.calculation_service import CalculationService
from app.engine.domain.arm import ArmAssembly, ArmPart
from app.engine.domain.direct_object import DirectObject
from app.engine.domain.overhead_wire import OverheadWire
from app.engine.domain.pole import PoleObject
from app.engine.domain.standards import DesignStandard
from app.pole.mappers import map_standard_3, map_standard_7
from app.shared.schemas.pole_request import (
    PoleCalculationRequest,
    PoleStandard3Request,
    PoleStandard7Request,
)
from app.shared.errors import CalculationInputError
from app.shared.moment_equations import arm_moment_equations, pole_moment_equations
from app.shared.pole_inputs import pole_engine_inputs


@dataclass(frozen=True)
class _Calculated:
    """Engine results ready for the mapper of a design standard."""

    standard: DesignStandard
    positions: tuple
    pole_sections: tuple
    wires: tuple[OverheadWire, ...]
    wire_results: tuple
    arm_parts: tuple[ArmPart, ...]
    arm_results: tuple
    # Design standard 7 only: each step pole and direct object on its own,
    # calculated at its own lower end or elevation.
    poles: tuple[PoleObject, ...]
    pole_results: tuple
    direct_objects: tuple[DirectObject, ...]
    direct_object_results: tuple

    def shared(self) -> dict:
        """The results every design standard reports."""
        return {
            "standard": self.standard,
            "positions": self.positions,
            "pole_sections": self.pole_sections,
            "wires": self.wires,
            "wire_results": self.wire_results,
            "arm_parts": self.arm_parts,
            "arm_results": self.arm_results,
        }


def calculate_pole(request: PoleCalculationRequest, *, opening_heights_m: tuple[float, ...] = ()) -> dict:
    """``opening_heights_m`` only adds H symbols to the d_st 3 moment equations, so
    they match the equations of the opening parts on the same pole."""
    if isinstance(request, PoleStandard7Request):
        calculated = _calculate(
            request,
            standard_options={
                # Left out -> the engine's New JIL default.
                key: value
                for key, value in (
                    ("eqa_m_s2", request.horizontal_acceleration_m_s2),
                    ("eqr", request.response_ratio),
                )
                if value is not None
            },
            build_workflow=lambda common, arm_parts: Standard7CalculationWorkflow(
                **common,
                # d_st 7 always takes an arm assembly, even an empty one.
                arm_assembly=ArmAssembly(arm_parts),
            ),
        )
        return map_standard_7(request=request, **vars(calculated))

    if isinstance(request, PoleStandard3Request):
        calculated = _calculate(
            request,
            standard_options={"include_oblique": request.include_oblique_wind},
            build_workflow=lambda common, arm_parts: Standard34CalculationWorkflow(
                **common,
                arm_assembly=ArmAssembly(arm_parts) if arm_parts else None,
            ),
        )
        return map_standard_3(
            request=request,
            pole_equations=pole_moment_equations(
                standard=calculated.standard,
                poles=calculated.poles,
                direct_objects=calculated.direct_objects,
                wires=calculated.wires,
                arm_parts=calculated.arm_parts,
                base_elevation_m=request.base_elevation_m,
                positions=calculated.positions,
                opening_heights_m=opening_heights_m,
            ),
            arm_equations=arm_moment_equations(
                calculated.standard, calculated.arm_parts, calculated.arm_results
            ),
            **calculated.shared(),
        )

    raise TypeError(f"Unsupported request {type(request).__name__}")


def _calculate(request, *, standard_options: dict, build_workflow) -> _Calculated:
    try:
        inputs = pole_engine_inputs(request, **standard_options)
        standard, poles, assembly = inputs.standard, inputs.poles, inputs.assembly
        wires, arm_parts, direct_objects = inputs.wires, inputs.arm_parts, inputs.direct_objects
        workflow = build_workflow(inputs.workflow_kwargs(), arm_parts)
        positions = CalculationService(workflow).calculate(request.evaluated_positions_m)

        # Section properties belong to the step pole, not to an evaluated
        # position: every step pole is reported once, at its lower end.
        pole_sections = tuple(
            workflow.pole_calculator.section_properties(pole, pole.diameter_lower_mm)
            for pole in poles
        )

        # Wire tension and the arm check belong to the wire or arm, not to an
        # evaluated position. Each is calculated at its own elevation, so every
        # wire and arm in the request is reported once, even one that lies
        # below every evaluated position.
        wire_results = tuple(
            workflow.overhead_wire_calculator.calculate_one(wire, wire.elevation_m)
            for wire in wires
        )
        arm_results = tuple(
            workflow.arm_assembly_calculator.part_calculator.calculate(
                part, part.arm.installation_height_m
            )
            for part in arm_parts
        )
        # The whole step pole, from its lower end, and each direct object at its
        # own elevation: the values of the item itself, not of a position.
        pole_results = tuple(
            workflow.pole_calculator.calculate_one(pole, assembly.segment_bounds(pole)[0])
            for pole in poles
        )
        direct_object_results = tuple(
            workflow.direct_object_calculator.calculate_one(item, item.elevation_m)
            for item in direct_objects
        )
    except ValueError as error:
        # Engine rules beyond the schema, e.g. a position above every pole top.
        raise CalculationInputError(str(error)) from error

    return _Calculated(
        standard=standard,
        positions=positions,
        pole_sections=pole_sections,
        wires=wires,
        wire_results=wire_results,
        arm_parts=arm_parts,
        arm_results=arm_results,
        poles=poles,
        pole_results=pole_results,
        direct_objects=direct_objects,
        direct_object_results=direct_object_results,
    )
