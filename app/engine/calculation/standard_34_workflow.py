"""DesignStandard-object workflow for d_st 3 and 4.

Ported from python_calc ``calculation/standard_34_workflow.py`` (commit f247ef0).
"""

from collections.abc import Iterable
from math import fsum, hypot, radians

from app.engine.domain.conditions import SeismicCondition
from app.engine.domain.arm import ArmAssembly
from app.engine.domain.baseplate import ImplementedStandard3Baseplate
from app.engine.domain.foundation_caisson import FoundationCaisson, FoundationCaissonInput
from app.engine.domain.direct_object import DirectObject
from app.engine.domain.loads import OverdesignFactor
from app.engine.domain.opening_part import (
    BoxTypeOpeningPart,
    OpeningPartMomentSource,
    RTypeOpeningPart,
    SmartOpeningPart,
)
from app.engine.domain.overhead_wire import OverheadWire
from app.engine.domain.standards import DesignStandard, DesignStandardCode

from .direct_object_calculator import DirectObjectCalculator
from .arm_calculator import ArmAssemblyCalculator
from .overhead_wire_calculator import OverheadWireCalculator
from .opening_part.standard_3 import (
    BoxTypeOpeningPartInput,
    RTypeOpeningPartInput,
    SmartOpeningPartInput,
)
from .baseplate.standard_3 import Standard3BaseplateCalculationInput
from .pole_assembly import PoleAssembly
from .pole_calculator import PoleCalculator
from .result import (
    Standard3CalculationBundle,
    Standard3BaseplateCalculationBundle,
    Standard3BaseplateEvaluationResult,
    Standard3FoundationCaissonCalculationBundle,
    Standard3FoundationCaissonEvaluationResult,
    Standard3OpeningPartEvaluationResult,
    Standard34CalculationResult,
    Standard34DirectionResult,
)
from .rounding import CalculationValueType, rounding_profile_for
from .seismic import NoSeismicPolicy
from .standard_126_workflow import _StandardWindCondition
from .stress import SimpleBendingStressInput, SimpleBendingStressPolicy


class Standard34CalculationWorkflow:
    """Run bending-only straight/oblique calculations for d_st 3 and 4."""

    _SUPPORTED_CODES = {
        DesignStandardCode.OLD_LIGHTING_POLE,
        DesignStandardCode.SMALL_SIGN_BOARD,
    }

    def __init__(
        self,
        *,
        design_standard: DesignStandard,
        pole_assembly: PoleAssembly,
        direct_objects: Iterable[DirectObject] = (),
        overhead_wires: Iterable[OverheadWire] = (),
        arm_assembly: ArmAssembly | None = None,
        opening_parts: Iterable[
            BoxTypeOpeningPart | RTypeOpeningPart | SmartOpeningPart
        ] = (),
        baseplates: Iterable[ImplementedStandard3Baseplate] = (),
        foundation_caissons: Iterable[FoundationCaisson] = (),
        overdesign_factor: OverdesignFactor | None = None,
    ) -> None:
        if not isinstance(design_standard, DesignStandard):
            raise TypeError("design_standard must be a DesignStandard")
        if design_standard.code not in self._SUPPORTED_CODES:
            raise ValueError("This workflow supports only d_st 3 and 4")
        if design_standard.seismic_policy.enabled:
            raise NotImplementedError(
                "Optional special seismic calculation has not been prepared "
                "for d_st 3 or 4"
            )
        if not isinstance(design_standard.stress_policy, SimpleBendingStressPolicy):
            raise TypeError("d_st 3 and 4 require SimpleBendingStressPolicy")
        opening_parts = tuple(opening_parts)
        baseplates = tuple(baseplates)
        foundation_caissons = tuple(foundation_caissons)
        if any(
            not isinstance(
                item,
                (BoxTypeOpeningPart, RTypeOpeningPart, SmartOpeningPart),
            )
            for item in opening_parts
        ):
            raise TypeError(
                "opening_parts accepts only BoxTypeOpeningPart, "
                "RTypeOpeningPart, or SmartOpeningPart items"
            )
        if any(
            not isinstance(item, ImplementedStandard3Baseplate)
            for item in baseplates
        ):
            raise TypeError(
                "baseplates accepts only implemented d_st=3 Baseplate inputs"
            )
        if any(
            not isinstance(item, FoundationCaisson)
            for item in foundation_caissons
        ):
            raise TypeError(
                "foundation_caissons accepts only FoundationCaisson items"
            )
        if (
            design_standard.code is DesignStandardCode.SMALL_SIGN_BOARD
            and (
                (arm_assembly is not None and arm_assembly.arm_parts)
                or opening_parts
                or baseplates
                or foundation_caissons
            )
        ):
            raise ValueError(
                "d_st = 4 does not use Arm or Opening Part or Baseplate calculation"
            )

        self.design_standard = design_standard
        self.opening_parts = opening_parts
        self.baseplates = baseplates
        self.foundation_caissons = foundation_caissons
        self.wind_condition = _StandardWindCondition(design_standard)
        self.rounding = rounding_profile_for(design_standard.code)
        no_seismic = NoSeismicPolicy()
        # SeismicCondition remains a compatibility dependency of the existing
        # object calculators. Its value is not used because NoSeismicPolicy is
        # supplied explicitly.
        compatibility_seismic_condition = SeismicCondition.ground(1.0)
        self.pole_calculator = PoleCalculator(
            assembly=pole_assembly,
            wind_condition=self.wind_condition,
            seismic_condition=compatibility_seismic_condition,
            overdesign_factor=overdesign_factor,
            seismic_policy=no_seismic,
        )
        self.direct_object_calculator = DirectObjectCalculator(
            direct_objects=direct_objects,
            wind_condition=self.wind_condition,
            seismic_condition=compatibility_seismic_condition,
            seismic_policy=no_seismic,
        )
        self.overhead_wire_calculator = OverheadWireCalculator(
            wires=overhead_wires,
            wind_condition=self.wind_condition,
            seismic_condition=compatibility_seismic_condition,
            seismic_policy=no_seismic,
            calculate_seismic_tension=False,
        )
        self.arm_assembly_calculator = (
            ArmAssemblyCalculator(arm_assembly, design_standard)
            if arm_assembly is not None
            else None
        )

    def calculate_with_foundation_caissons(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> Standard3FoundationCaissonCalculationBundle:
        """Calculate d_st=3 structure and Caissons from the lowest section.

        Pf_max is the resultant horizontal load. Mf_max is the largest
        combined moment among the available wind cases at that same height.
        """

        if self.design_standard.code is not DesignStandardCode.OLD_LIGHTING_POLE:
            raise ValueError(
                "Foundation Caisson calculation is currently limited to d_st = 3"
            )
        requested_positions = tuple(float(item) for item in evaluated_positions_m)
        if not requested_positions:
            raise ValueError("At least one EvaluatedPosition is required")

        lowest_height = min(requested_positions)
        calculated_positions = list(dict.fromkeys(requested_positions))
        evaluated_by_height = {
            position: self.calculate_at(position)
            for position in calculated_positions
        }
        lowest_result = evaluated_by_height[lowest_height]
        source_direction = max(
            lowest_result.direction_results,
            key=lambda item: item.combined_wind_moment_nm,
        )

        caisson_results = tuple(
            Standard3FoundationCaissonEvaluationResult(
                evaluated_position_m=lowest_height,
                source_wind_case_name=source_direction.wind_case_name,
                source_wind_direction_deg=source_direction.wind_direction_deg,
                calculation=self.design_standard.foundation_caisson_policy.calculate(
                    FoundationCaissonInput(
                        name=foundation.name,
                        caisson_type=foundation.caisson_type,
                        horizontal_load_n=source_direction.resultant_wind_load_n,
                        combined_moment_nm=(
                            source_direction.combined_wind_moment_nm
                        ),
                        width_a_mm=foundation.width_a_mm,
                        width_b_mm=foundation.width_b_mm,
                        depth_mm=foundation.depth_mm,
                        soil_n_value=foundation.soil_n_value,
                        soil_unit_weight_kn_m3=(
                            foundation.soil_unit_weight_kn_m3
                        ),
                        foundation_unit_weight_kn_m3=(
                            foundation.foundation_unit_weight_kn_m3
                        ),
                        ground_reaction_coefficient_factor=(
                            foundation.ground_reaction_coefficient_factor
                        ),
                    )
                ),
            )
            for foundation in self.foundation_caissons
        )
        return Standard3FoundationCaissonCalculationBundle(
            requested_evaluated_positions_m=requested_positions,
            calculated_evaluated_positions_m=tuple(calculated_positions),
            evaluated_position_results=tuple(
                evaluated_by_height[position]
                for position in calculated_positions
            ),
            foundation_caisson_results=caisson_results,
        )

    def calculate_with_baseplates(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> Standard3BaseplateCalculationBundle:
        """Calculate d_st=3 structure and Baseplates from the 0 m result."""

        if self.design_standard.code is not DesignStandardCode.OLD_LIGHTING_POLE:
            raise ValueError("Baseplate calculation is currently limited to d_st = 3")
        requested_positions = tuple(float(item) for item in evaluated_positions_m)
        if not requested_positions:
            raise ValueError("At least one EvaluatedPosition is required")
        calculated_positions = list(dict.fromkeys(requested_positions))
        if 0.0 not in calculated_positions:
            calculated_positions.append(0.0)
        evaluated_by_height = {
            position: self.calculate_at(position)
            for position in calculated_positions
        }
        base_result = evaluated_by_height[0.0]
        source_direction = max(
            base_result.direction_results,
            key=lambda item: item.combined_wind_moment_nm,
        )
        baseplate_results = tuple(
            Standard3BaseplateEvaluationResult(
                evaluated_position_m=0.0,
                source_wind_case_name=source_direction.wind_case_name,
                source_wind_direction_deg=source_direction.wind_direction_deg,
                evaluated_pole_name=base_result.evaluated_pole_name,
                pole_diameter_at_base_mm=(
                    base_result.section_properties.diameter_mm
                ),
                calculation=self.design_standard.baseplate_policy.calculate(
                    Standard3BaseplateCalculationInput(
                        baseplate=baseplate,
                        max_combined_moment_nm=(
                            source_direction.combined_wind_moment_nm
                        ),
                        pole_diameter_at_base_mm=(
                            base_result.section_properties.diameter_mm
                        ),
                    )
                ),
            )
            for baseplate in self.baseplates
        )
        return Standard3BaseplateCalculationBundle(
            requested_evaluated_positions_m=requested_positions,
            calculated_evaluated_positions_m=tuple(calculated_positions),
            evaluated_position_results=tuple(
                evaluated_by_height[position]
                for position in calculated_positions
            ),
            baseplate_results=baseplate_results,
        )

    def calculate_with_opening_parts(
        self,
        evaluated_positions_m: Iterable[float],
    ) -> Standard3CalculationBundle:
        """Calculate d_st=3 structure and Box Opening Parts in one workflow."""

        if self.design_standard.code is not DesignStandardCode.OLD_LIGHTING_POLE:
            raise ValueError("Opening Part calculation is currently limited to d_st = 3")
        requested_positions = tuple(
            float(position) for position in evaluated_positions_m
        )
        if not requested_positions:
            raise ValueError("At least one EvaluatedPosition is required")

        base = self.pole_calculator.assembly.base_elevation_m
        structure_top = max(
            pole.top_elevation_m for pole in self.pole_calculator.assembly.poles
        )
        for opening in self.opening_parts:
            if not base <= opening.evaluation_height_m < structure_top:
                raise ValueError(
                    f"Opening Part {opening.name!r} height must be within "
                    "the Pole assembly"
                )

        calculated_positions = list(dict.fromkeys(requested_positions))
        for opening in self.opening_parts:
            if (
                opening.moment_source
                is OpeningPartMomentSource.ACTUAL_OPENING_HEIGHT
                and opening.evaluation_height_m not in calculated_positions
            ):
                calculated_positions.append(opening.evaluation_height_m)

        evaluated_by_height = {
            position: self.calculate_at(position)
            for position in calculated_positions
        }
        lowest_height = min(requested_positions)
        opening_results = tuple(
            self._calculate_opening_part(
                opening=opening,
                lowest_height_m=lowest_height,
                evaluated_by_height=evaluated_by_height,
            )
            for opening in self.opening_parts
        )
        return Standard3CalculationBundle(
            requested_evaluated_positions_m=requested_positions,
            calculated_evaluated_positions_m=tuple(calculated_positions),
            evaluated_position_results=tuple(
                evaluated_by_height[position]
                for position in calculated_positions
            ),
            opening_part_results=opening_results,
        )

    def _calculate_opening_part(
        self,
        *,
        opening: BoxTypeOpeningPart | RTypeOpeningPart | SmartOpeningPart,
        lowest_height_m: float,
        evaluated_by_height: dict[float, Standard34CalculationResult],
    ) -> Standard3OpeningPartEvaluationResult:
        geometry_result = evaluated_by_height.get(opening.evaluation_height_m)
        if geometry_result is None:
            geometry_result = self.calculate_at(opening.evaluation_height_m)

        if (
            opening.moment_source
            is OpeningPartMomentSource.LOWEST_EVALUATED_HEIGHT
        ):
            moment_height = lowest_height_m
            moment_result = evaluated_by_height[lowest_height_m]
        else:
            moment_height = opening.evaluation_height_m
            moment_result = geometry_result

        straight = next(
            item
            for item in moment_result.direction_results
            if item.wind_direction_deg == 90.0
        )
        evaluated_pole = next(
            pole
            for pole in self.pole_calculator.assembly.poles
            if pole.name == geometry_result.evaluated_pole_name
        )
        shared_input = {
            "pole_diameter_mm": geometry_result.section_properties.diameter_mm,
            "pole_thickness_mm": geometry_result.section_properties.thickness_mm,
            "opening_width_mm": opening.opening_width_mm,
            "max_bending_moment_nm": straight.combined_wind_moment_nm,
            "allowable_bending_n_mm2": (
                evaluated_pole.material.short_term_allowable_bending
            ),
        }
        if isinstance(opening, BoxTypeOpeningPart):
            calculation_input = BoxTypeOpeningPartInput(
                **shared_input,
                box_width_mm=opening.box_width_mm,
                box_dehaba_mm=opening.box_dehaba_mm,
                box_thickness_mm=opening.box_thickness_mm,
            )
        elif isinstance(opening, RTypeOpeningPart):
            calculation_input = RTypeOpeningPartInput(**shared_input)
        else:
            calculation_input = SmartOpeningPartInput(
                **shared_input,
                flat_bar_thickness_mm=opening.flat_bar_thickness_mm,
                flat_bar_length_mm=opening.flat_bar_length_mm,
                flat_bar_distance_mm=opening.flat_bar_distance_mm,
            )
        opening_calculation = self.design_standard.opening_part_policy.calculate(
            calculation_input
        )
        governing_name = (
            opening_calculation.section_properties.governing_section_modulus_name
        )
        return Standard3OpeningPartEvaluationResult(
            opening_part_name=opening.name,
            evaluation_height_m=opening.evaluation_height_m,
            moment_source=opening.moment_source.value,
            moment_evaluation_height_m=moment_height,
            max_bending_moment_nm=straight.combined_wind_moment_nm,
            evaluated_pole_name=geometry_result.evaluated_pole_name,
            material_name=geometry_result.material_name,
            pole_diameter_mm=geometry_result.section_properties.diameter_mm,
            pole_thickness_mm=geometry_result.section_properties.thickness_mm,
            critical_section_axis=governing_name,
            calculation=opening_calculation,
        )

    def calculate_at(self, evaluated_position_m: float) -> Standard34CalculationResult:
        evaluated_position = float(evaluated_position_m)
        pole_aggregation = self.pole_calculator.aggregate_at(evaluated_position)
        if not pole_aggregation.pole_results:
            raise ValueError(
                "EvaluatedPosition must be below the top of at least one Pole"
            )
        direct_object_aggregation = self.direct_object_calculator.aggregate_at(
            evaluated_position
        )
        overhead_wire_aggregation = self.overhead_wire_calculator.aggregate_at(
            evaluated_position
        )
        arm_aggregation = (
            self.arm_assembly_calculator.aggregate_at(evaluated_position)
            if self.arm_assembly_calculator is not None
            else None
        )
        evaluated_pole_result = pole_aggregation.pole_results[0]
        evaluated_pole = self._pole_by_name(
            evaluated_pole_result.geometry.pole_name
        )
        section_properties = evaluated_pole_result.section_properties
        total_fix_load = self._rounded_sum(
            (
                pole_aggregation.total_fix_load_n,
                direct_object_aggregation.total_fix_load_n,
                overhead_wire_aggregation.total_fix_load_n,
                self._arm_value(arm_aggregation, "total_fix_load_n"),
            ),
            CalculationValueType.LOAD,
        )

        pole_by_direction = self._totals_by_direction(pole_aggregation)
        direct_by_direction = self._totals_by_direction(
            direct_object_aggregation
        )
        wire_by_direction = self._totals_by_direction(
            overhead_wire_aggregation
        )
        arm_by_direction = self._totals_by_direction(
            arm_aggregation
        )
        direction_results = tuple(
            self._direction_result(
                name=case.name,
                angle_deg=case.angle_deg,
                pole=pole_by_direction[case.name],
                direct=direct_by_direction[case.name],
                wire=wire_by_direction[case.name],
                arm=arm_by_direction.get(case.name),
                section_modulus_cm3=section_properties.section_modulus_cm3,
                allowable_bending_n_mm2=(
                    evaluated_pole.material.short_term_allowable_bending
                ),
            )
            for case in self.design_standard.wind_case_policy.cases()
        )

        return Standard34CalculationResult(
            design_standard=self.design_standard,
            evaluated_position_m=evaluated_position,
            evaluated_pole_name=evaluated_pole.name,
            material_name=evaluated_pole.material.name,
            section_properties=section_properties,
            total_fix_load_n=total_fix_load,
            pole_aggregation=pole_aggregation,
            direct_object_aggregation=direct_object_aggregation,
            overhead_wire_aggregation=overhead_wire_aggregation,
            direction_results=direction_results,
            arm_aggregation=arm_aggregation,
        )

    def _pole_by_name(self, pole_name: str):
        """Return one Pole domain object without duplicating lookup code."""

        return next(
            pole
            for pole in self.pole_calculator.assembly.poles
            if pole.name == pole_name
        )

    @staticmethod
    def _totals_by_direction(aggregation) -> dict:
        """Index an optional aggregation's directional totals by case name."""

        if aggregation is None:
            return {}
        return {
            item.direction: item
            for item in aggregation.directional_totals
        }

    @staticmethod
    def _arm_value(arm_direction, attribute_name: str) -> float:
        """Return an Arm contribution, or zero when no Arm is present."""

        if arm_direction is None:
            return 0.0
        return getattr(arm_direction, attribute_name)

    def _rounded_sum(
        self,
        values,
        value_type: CalculationValueType,
    ) -> float:
        """Sum contributions before applying the standard rounding boundary."""

        return self.rounding.apply(fsum(values), value_type)

    def _direction_result(
        self,
        *,
        name,
        angle_deg,
        pole,
        direct,
        wire,
        arm,
        section_modulus_cm3,
        allowable_bending_n_mm2,
    ) -> Standard34DirectionResult:
        wind_load = self._rounded_sum(
            (
                pole.total_wind_load_n,
                direct.total_wind_load_n,
                wire.total_wind_load_n,
                self._arm_value(arm, "total_wind_load_n"),
            ),
            CalculationValueType.LOAD,
        )
        wind_x = self._rounded_sum(
            (
                pole.total_wind_load_x_n,
                direct.total_wind_load_x_n,
                wire.total_wind_load_x_n,
                self._arm_value(arm, "total_wind_load_x_n"),
            ),
            CalculationValueType.LOAD,
        )
        wind_y = self._rounded_sum(
            (
                pole.total_wind_load_y_n,
                direct.total_wind_load_y_n,
                wire.total_wind_load_y_n,
                self._arm_value(arm, "total_wind_load_y_n"),
            ),
            CalculationValueType.LOAD,
        )
        resultant_x = self.rounding.apply(
            wind_x + wire.total_wind_tension_x_n,
            CalculationValueType.LOAD,
        )
        resultant_y = self.rounding.apply(
            wind_y + wire.total_wind_tension_y_n,
            CalculationValueType.LOAD,
        )
        wind_moment_x = self._rounded_sum(
            (
                pole.total_wind_moment_x_nm,
                direct.total_wind_moment_x_nm,
                wire.total_wind_moment_x_nm,
                self._arm_value(arm, "total_wind_moment_x_nm"),
            ),
            CalculationValueType.MOMENT,
        )
        wind_moment_y = self._rounded_sum(
            (
                pole.total_wind_moment_y_nm,
                direct.total_wind_moment_y_nm,
                wire.total_wind_moment_y_nm,
                self._arm_value(arm, "total_wind_moment_y_nm"),
            ),
            CalculationValueType.MOMENT,
        )
        combined_x = self.rounding.apply(
            wind_moment_x
            + wire.total_wind_tension_moment_x_nm
            + self._arm_value(arm, "total_fix_load_moment_x_nm"),
            CalculationValueType.MOMENT,
        )
        combined_y = self.rounding.apply(
            wind_moment_y
            + wire.total_wind_tension_moment_y_nm
            + self._arm_value(arm, "total_fix_load_moment_y_nm"),
            CalculationValueType.MOMENT,
        )
        combined_moment = self.rounding.apply(
            hypot(combined_x, combined_y),
            CalculationValueType.MOMENT,
        )
        stress = self.design_standard.stress_policy.calculate(
            SimpleBendingStressInput(
                total_moment_nm=combined_moment,
                section_modulus_cm3=section_modulus_cm3,
                short_term_allowable_bending_n_mm2=allowable_bending_n_mm2,
            )
        )

        return Standard34DirectionResult(
            wind_case_name=name,
            wind_direction_deg=float(angle_deg),
            total_wind_load_n=wind_load,
            total_wind_load_x_n=wind_x,
            total_wind_load_y_n=wind_y,
            total_wind_tension_n=wire.total_wind_tension_n,
            resultant_wind_load_x_n=resultant_x,
            resultant_wind_load_y_n=resultant_y,
            resultant_wind_load_n=self.rounding.apply(
                hypot(resultant_x, resultant_y),
                CalculationValueType.LOAD,
            ),
            combined_wind_moment_x_nm=combined_x,
            ordinary_wind_moment_x_nm=wind_moment_x,
            wire_tension_moment_y_nm=wire.total_wind_tension_moment_y_nm,
            combined_wind_moment_y_nm=combined_y,
            combined_wind_moment_nm=combined_moment,
            bending_stress=stress,
        )
