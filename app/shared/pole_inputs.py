"""Engine inputs from a pole request.

Shared by the pole feature and the opening part feature, which calculates the
same pole again (from the same request body) to take its moment and section.
"""

from dataclasses import dataclass

from app.engine.calculation.pole_assembly import PoleAssembly
from app.engine.domain.arm import ArmPart
from app.engine.domain.direct_object import DirectObject
from app.engine.domain.loads import OverdesignFactor
from app.engine.domain.overhead_wire import OverheadWire
from app.engine.domain.pole import PoleObject
from app.engine.domain.standards import DesignStandard, DesignStandardFactory
from app.shared.adapters import (
    to_arm_part,
    to_direct_object,
    to_overhead_wire,
    to_pole_object,
)


@dataclass(frozen=True)
class PoleEngineInputs:
    standard: DesignStandard
    poles: tuple[PoleObject, ...]
    direct_objects: tuple[DirectObject, ...]
    wires: tuple[OverheadWire, ...]
    arm_parts: tuple[ArmPart, ...]
    assembly: PoleAssembly
    overdesign_factor: OverdesignFactor

    def workflow_kwargs(self) -> dict:
        """The arguments every design standard workflow takes."""
        return {
            "design_standard": self.standard,
            "pole_assembly": self.assembly,
            "direct_objects": list(self.direct_objects),
            "overhead_wires": self.wires,
            "overdesign_factor": self.overdesign_factor,
        }


def pole_engine_inputs(request, **standard_options) -> PoleEngineInputs:
    """Engine objects for a pole request. Engine rules raise ValueError."""
    standard = DesignStandardFactory.create(
        request.design_standard,
        # Confirmed rule: the structure height is the top of the highest pole.
        structure_height_m=max(pole.top_elevation_m for pole in request.poles),
        basic_wind_speed_m_s=request.wind_speed_m_s,
        air_density_kg_m3=request.air_density_kg_m3,
        **standard_options,
    )
    poles = tuple(to_pole_object(pole) for pole in request.poles)
    return PoleEngineInputs(
        standard=standard,
        poles=poles,
        direct_objects=tuple(to_direct_object(item) for item in request.direct_objects),
        wires=tuple(to_overhead_wire(wire) for wire in request.overhead_wires),
        arm_parts=tuple(to_arm_part(arm) for arm in request.arms),
        assembly=PoleAssembly(list(poles), base_elevation_m=request.base_elevation_m),
        overdesign_factor=OverdesignFactor(request.overdesign_factor),
    )
