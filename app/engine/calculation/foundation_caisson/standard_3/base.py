"""Shared, readable calculation steps for d_st=3 Foundation Caisson.

Ported from python_calc ``calculation/foundation_caisson/standard_3/base.py`` (commit 1023882).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from math import atan, ceil, cos, degrees, isfinite, pi, sin, sqrt
from typing import Callable

from app.engine.calculation.rounding import RoundingPolicy
from app.engine.domain.foundation_caisson import (
    BetaSolverResult,
    FoundationCaissonCalculationMethod,
    FoundationCaissonInput,
    FoundationCaissonRecommendation,
    FoundationCaissonResult,
    FoundationCaissonType,
)


@dataclass(frozen=True)
class SoilCoefficients:
    """Soil values used by triangular and trapezoidal calculations."""

    friction_angle_deg: float
    friction_angle_rad: float
    wall_friction_angle_rad: float
    passive_pressure_coefficient: float
    deformation_modulus_n_cm2: float
    horizontal_width_cm: float
    vertical_width_cm: float
    horizontal_base_coefficient_n_cm3: float
    vertical_base_coefficient_n_cm3: float
    horizontal_coefficient_n_cm3: float
    vertical_coefficient_n_cm3: float

    @property
    def horizontal_coefficient_kn_m3(self) -> float:
        """Convert the rounded report value for use in SI-based equations."""

        return self.horizontal_coefficient_n_cm3 * 1000.0

    @property
    def vertical_coefficient_kn_m3(self) -> float:
        """Convert the rounded report value for use in SI-based equations."""

        return self.vertical_coefficient_n_cm3 * 1000.0


@dataclass(frozen=True)
class BetaCalculationPoint:
    """Values recalculated for each beta candidate."""

    beta_rad: float
    v1: float
    v2: float
    k3: float
    rotation_rad: float
    right_value_kn: float


class Standard3FoundationCaissonTypeCalculator(ABC):
    """Common d_st=3 workflow with shape equations supplied by subclasses."""

    INPUT_SIZE_LIMIT = 1.0
    RECOMMENDATION_LIMIT = 0.9
    DEPTH_INCREMENT_MM = 100.0
    PLAN_SIZE_INCREMENT_MM = 100.0
    MAX_DEPTH_TO_PLAN_RATIO = 5.8
    ROOT_TOLERANCE = 1e-10
    MAX_ROOT_ITERATIONS = 200
    BETA_SEARCH_CENTER_RAD = 80.0 * pi / 180.0

    def __init__(self, rounding_policy: RoundingPolicy) -> None:
        # Kept because this calculator is owned by a DesignStandard. Caisson
        # rounding boundaries confirmed by engineering are explicit below.
        self.rounding_policy = rounding_policy

    @property
    @abstractmethod
    def caisson_type(self) -> FoundationCaissonType:
        """Plan shape handled by the calculator."""

    @property
    @abstractmethod
    def trapezoidal_shape_factor(self) -> float:
        """Shape factor alpha for trapezoidal distribution."""

    @abstractmethod
    def foundation_weight_left_value(
        self,
        half_width_a_m: float,
        half_width_b_m: float,
        depth_m: float,
        foundation_unit_weight_kn_m3: float,
    ) -> float:
        """Left side of the triangular beta equation."""

    @abstractmethod
    def beta_interval(
        self, half_width_a_m: float, half_width_b_m: float
    ) -> tuple[float, float]:
        """Valid open beta interval, in radians."""

    @abstractmethod
    def v1_v2(
        self,
        beta_rad: float,
        half_width_a_m: float,
        half_width_b_m: float,
    ) -> tuple[float, float]:
        """Shape-specific v1 and v2 values."""

    def calculate(
        self, calculation_input: FoundationCaissonInput
    ) -> FoundationCaissonResult:
        """Verify dimensions supplied by the user."""

        self.validate_input(calculation_input)
        return self._calculate_validated(calculation_input)

    def recommend(
        self,
        calculation_input: FoundationCaissonInput,
        *,
        maximum_calculations: int = 10_000,
    ) -> FoundationCaissonRecommendation:
        """Find dimensions whose safety factor is below 0.9.

        Depth increases by 100 mm. If depth reaches the 5.8 plan-size limit,
        diameter or Square side increases by 100 mm and depth restarts at the
        minimum permitted depth-to-short-side ratio of 1/2.
        """

        self.validate_positive_values(calculation_input)
        self.validate_shape(calculation_input)
        plan_size_mm = max(
            calculation_input.width_a_mm, calculation_input.width_b_mm
        )
        calculation_count = 0

        while calculation_count < maximum_calculations:
            depth_mm = self.first_valid_depth(plan_size_mm)
            maximum_depth_mm = self.MAX_DEPTH_TO_PLAN_RATIO * plan_size_mm

            while depth_mm <= maximum_depth_mm + 1e-9:
                candidate = FoundationCaissonInput(
                    name=calculation_input.name,
                    caisson_type=self.caisson_type,
                    horizontal_load_n=calculation_input.horizontal_load_n,
                    combined_moment_nm=calculation_input.combined_moment_nm,
                    width_a_mm=plan_size_mm,
                    width_b_mm=plan_size_mm,
                    depth_mm=depth_mm,
                    soil_n_value=calculation_input.soil_n_value,
                    soil_unit_weight_kn_m3=calculation_input.soil_unit_weight_kn_m3,
                    foundation_unit_weight_kn_m3=(
                        calculation_input.foundation_unit_weight_kn_m3
                    ),
                    ground_reaction_coefficient_factor=(
                        calculation_input.ground_reaction_coefficient_factor
                    ),
                )
                result = self._calculate_validated(candidate)
                calculation_count += 1
                if result.safety_factor < self.RECOMMENDATION_LIMIT:
                    return FoundationCaissonRecommendation(
                        result=result,
                        target_safety_factor=self.RECOMMENDATION_LIMIT,
                        plan_size_increment_mm=self.PLAN_SIZE_INCREMENT_MM,
                        depth_increment_mm=self.DEPTH_INCREMENT_MM,
                        calculation_count=calculation_count,
                    )
                depth_mm += self.DEPTH_INCREMENT_MM

            plan_size_mm += self.PLAN_SIZE_INCREMENT_MM

        raise RuntimeError(
            "No Foundation Caisson recommendation was found within "
            f"{maximum_calculations} calculations"
        )

    def _calculate_validated(
        self, calculation_input: FoundationCaissonInput
    ) -> FoundationCaissonResult:
        half_width_a_m = calculation_input.width_a_mm / 2000.0
        half_width_b_m = calculation_input.width_b_mm / 2000.0
        depth_m = calculation_input.depth_mm / 1000.0
        half_width_a_cm = calculation_input.width_a_mm / 20.0
        half_width_b_cm = calculation_input.width_b_mm / 20.0
        depth_cm = calculation_input.depth_mm / 10.0

        # Public input is N and N.m. The report's K-equations use centimetres,
        # therefore moment is converted locally from N.m to N.cm. It is not
        # converted to kN.m as in the old VBA implementation.
        horizontal_load_n = abs(calculation_input.horizontal_load_n)
        combined_moment_ncm = abs(calculation_input.combined_moment_nm) * 100.0

        soil = self.calculate_soil_coefficients(
            calculation_input, half_width_a_m, half_width_b_m, depth_m
        )
        k1 = (
            half_width_b_cm
            * soil.horizontal_coefficient_n_cm3
            * depth_cm
        )
        k2 = (
            2.0
            / 3.0
            * half_width_b_cm
            * soil.horizontal_coefficient_n_cm3
            * depth_cm**2
        )

        triangular_result = self.try_triangular_method(
            calculation_input,
            half_width_a_m,
            half_width_b_m,
            depth_m,
            half_width_a_cm,
            half_width_b_cm,
            depth_cm,
            horizontal_load_n,
            combined_moment_ncm,
            soil,
            k1,
            k2,
        )
        if triangular_result is not None:
            return triangular_result

        return self.calculate_trapezoidal_method(
            calculation_input,
            half_width_a_m,
            half_width_b_m,
            depth_m,
            half_width_a_cm,
            half_width_b_cm,
            depth_cm,
            horizontal_load_n,
            combined_moment_ncm,
            soil,
            k1,
            k2,
        )

    def calculate_soil_coefficients(
        self,
        calculation_input: FoundationCaissonInput,
        half_width_a_m: float,
        half_width_b_m: float,
        depth_m: float,
    ) -> SoilCoefficients:
        n_value = calculation_input.soil_n_value
        friction_angle_deg = 15.0 + sqrt(15.0 * n_value)
        friction_angle_rad = friction_angle_deg * pi / 180.0
        wall_friction_rad = -friction_angle_rad / 3.0

        passive_pressure_coefficient = (
            cos(friction_angle_rad) ** 2
            / (
                cos(wall_friction_rad)
                * (
                    1.0
                    - sqrt(
                        sin(friction_angle_rad - wall_friction_rad)
                        * sin(friction_angle_rad)
                        / cos(wall_friction_rad)
                    )
                )
                ** 2
            )
        )
        # Report unit is N/cm2. It is numerically 1/10 of kN/m2.
        deformation_modulus_n_cm2 = 280.0 * n_value
        horizontal_area_m2 = 2.0 * half_width_b_m * depth_m
        vertical_area_m2 = 4.0 * half_width_a_m * half_width_b_m

        # Confirmed rule: round these six values to one decimal, then use the
        # rounded values as input to every following calculation.
        horizontal_width_cm = self.rounding_policy.apply(
            sqrt(horizontal_area_m2) * 100.0, 1
        )
        vertical_width_cm = self.rounding_policy.apply(
            sqrt(vertical_area_m2) * 100.0, 1
        )
        horizontal_base = self.rounding_policy.apply(
            calculation_input.ground_reaction_coefficient_factor
            * deformation_modulus_n_cm2
            * (1.2 / 30.0),
            1,
        )
        vertical_base = self.rounding_policy.apply(
            calculation_input.ground_reaction_coefficient_factor
            * deformation_modulus_n_cm2
            * (1.0 / 30.0),
            1,
        )
        horizontal_coefficient = self.rounding_policy.apply(
            horizontal_base * (horizontal_width_cm / 30.0) ** (-3.0 / 4.0),
            1,
        )
        vertical_coefficient = self.rounding_policy.apply(
            vertical_base * (vertical_width_cm / 30.0) ** (-3.0 / 4.0),
            1,
        )

        return SoilCoefficients(
            friction_angle_deg=friction_angle_deg,
            friction_angle_rad=friction_angle_rad,
            wall_friction_angle_rad=wall_friction_rad,
            passive_pressure_coefficient=passive_pressure_coefficient,
            deformation_modulus_n_cm2=deformation_modulus_n_cm2,
            horizontal_width_cm=horizontal_width_cm,
            vertical_width_cm=vertical_width_cm,
            horizontal_base_coefficient_n_cm3=horizontal_base,
            vertical_base_coefficient_n_cm3=vertical_base,
            horizontal_coefficient_n_cm3=horizontal_coefficient,
            vertical_coefficient_n_cm3=vertical_coefficient,
        )

    def try_triangular_method(
        self,
        calculation_input: FoundationCaissonInput,
        half_width_a_m: float,
        half_width_b_m: float,
        depth_m: float,
        half_width_a_cm: float,
        half_width_b_cm: float,
        depth_cm: float,
        horizontal_load_n: float,
        combined_moment_ncm: float,
        soil: SoilCoefficients,
        k1: float,
        k2: float,
    ) -> FoundationCaissonResult | None:
        left_value = self.foundation_weight_left_value(
            half_width_a_m,
            half_width_b_m,
            depth_m,
            calculation_input.foundation_unit_weight_kn_m3,
        )

        def point_at(beta_rad: float) -> BetaCalculationPoint:
            v1, v2 = self.v1_v2(beta_rad, half_width_a_m, half_width_b_m)
            k3 = (
                0.5
                * half_width_b_cm
                * soil.horizontal_coefficient_n_cm3
                * depth_cm**3
                + soil.vertical_coefficient_n_cm3
                * half_width_a_cm**4
                * v2
            )
            denominator = k1 * k3 - k2**2
            if abs(denominator) < 1e-15:
                raise ArithmeticError("Triangular rotation denominator is zero")
            rotation = (
                combined_moment_ncm * k1 + horizontal_load_n * k2
            ) / denominator
            # KV [N/cm3] x a3 [cm3] is N. The foundation self-weight on
            # the left side is kN, so convert this beta-equation term to kN.
            right_value_kn = (
                soil.vertical_coefficient_n_cm3
                * half_width_a_cm**3
                * rotation
                * v1
            ) / 1000.0
            return BetaCalculationPoint(
                beta_rad, v1, v2, k3, rotation, right_value_kn
            )

        lower, upper = self.beta_interval(half_width_a_m, half_width_b_m)
        beta_solver = self.solve_beta(left_value, point_at, lower, upper)
        if not beta_solver.converged or beta_solver.beta_rad is None:
            return None

        selected = point_at(beta_solver.beta_rad)
        load_denominator = combined_moment_ncm * k1 + horizontal_load_n * k2
        if abs(load_denominator) < 1e-15:
            raise ValueError("Horizontal load and combined moment cannot both be zero")

        stability_demand = (
            (combined_moment_ncm * k2 + horizontal_load_n * selected.k3)
            / load_denominator
            / 100.0  # displacement height: cm -> m
            * selected.rotation_rad
        )
        stability_capacity = self.stability_capacity(
            depth_m, calculation_input, soil
        )
        return self.build_result(
            calculation_input,
            FoundationCaissonCalculationMethod.TRIANGULAR,
            soil,
            k1,
            k2,
            selected.k3,
            selected.rotation_rad,
            stability_demand,
            stability_capacity,
            beta_solver,
            half_width_ratio_n=(half_width_b_m / half_width_a_m),
            foundation_weight_left_value_kn=left_value,
            beta_v1=selected.v1,
            beta_v2=selected.v2,
            beta_equation_right_value_kn=selected.right_value_kn,
            trapezoidal_shape_factor=None,
        )

    def calculate_trapezoidal_method(
        self,
        calculation_input: FoundationCaissonInput,
        half_width_a_m: float,
        half_width_b_m: float,
        depth_m: float,
        half_width_a_cm: float,
        half_width_b_cm: float,
        depth_cm: float,
        horizontal_load_n: float,
        combined_moment_ncm: float,
        soil: SoilCoefficients,
        k1: float,
        k2: float,
    ) -> FoundationCaissonResult:
        k3 = (
            0.5
            * half_width_b_cm
            * soil.horizontal_coefficient_n_cm3
            * depth_cm**3
            + 4.0
            / 3.0
            * soil.vertical_coefficient_n_cm3
            * half_width_b_cm
            * half_width_a_cm**3
            * self.trapezoidal_shape_factor
        )
        rotation_denominator = k1 * k3 - k2**2
        load_denominator = combined_moment_ncm * k1 + horizontal_load_n * k2
        if abs(rotation_denominator) < 1e-15 or abs(load_denominator) < 1e-15:
            raise ValueError("Foundation load produces an undefined rotation")

        rotation = (
            combined_moment_ncm * k1 + horizontal_load_n * k2
        ) / rotation_denominator
        displacement_height = (
            combined_moment_ncm * k2 + horizontal_load_n * k3
        ) / load_denominator / 100.0  # cm -> m
        stability_demand = displacement_height * rotation
        stability_capacity = self.stability_capacity(
            depth_m, calculation_input, soil
        )
        no_beta = BetaSolverResult(None, None, None, None, 0, False)
        return self.build_result(
            calculation_input,
            FoundationCaissonCalculationMethod.TRAPEZOIDAL,
            soil,
            k1,
            k2,
            k3,
            rotation,
            stability_demand,
            stability_capacity,
            no_beta,
            half_width_ratio_n=(half_width_b_m / half_width_a_m),
            foundation_weight_left_value_kn=None,
            beta_v1=None,
            beta_v2=None,
            beta_equation_right_value_kn=None,
            trapezoidal_shape_factor=self.trapezoidal_shape_factor,
        )

    @staticmethod
    def stability_capacity(
        depth_m: float,
        calculation_input: FoundationCaissonInput,
        soil: SoilCoefficients,
    ) -> float:
        return (
            2.4
            * depth_m
            * calculation_input.soil_unit_weight_kn_m3
            * soil.passive_pressure_coefficient
            / (soil.horizontal_coefficient_n_cm3 * 1000.0)
        )

    def build_result(
        self,
        calculation_input: FoundationCaissonInput,
        method: FoundationCaissonCalculationMethod,
        soil: SoilCoefficients,
        k1: float,
        k2: float,
        k3: float,
        rotation: float,
        stability_demand: float,
        stability_capacity: float,
        beta_solver: BetaSolverResult,
        half_width_ratio_n: float,
        foundation_weight_left_value_kn: float | None,
        beta_v1: float | None,
        beta_v2: float | None,
        beta_equation_right_value_kn: float | None,
        trapezoidal_shape_factor: float | None,
    ) -> FoundationCaissonResult:
        safety_factor = stability_demand / stability_capacity
        return FoundationCaissonResult(
            name=calculation_input.name,
            caisson_type=self.caisson_type,
            calculation_method=method,
            width_a_mm=calculation_input.width_a_mm,
            width_b_mm=calculation_input.width_b_mm,
            depth_mm=calculation_input.depth_mm,
            horizontal_load_n=calculation_input.horizontal_load_n,
            combined_moment_nm=calculation_input.combined_moment_nm,
            internal_friction_angle_deg=soil.friction_angle_deg,
            internal_friction_angle_rad=soil.friction_angle_rad,
            wall_friction_angle_rad=soil.wall_friction_angle_rad,
            passive_pressure_angle_rad=0.0,
            passive_earth_pressure_coefficient=soil.passive_pressure_coefficient,
            soil_n_value=calculation_input.soil_n_value,
            soil_unit_weight_kn_m3=calculation_input.soil_unit_weight_kn_m3,
            foundation_unit_weight_kn_m3=(
                calculation_input.foundation_unit_weight_kn_m3
            ),
            ground_reaction_coefficient_factor=(
                calculation_input.ground_reaction_coefficient_factor
            ),
            deformation_modulus_n_cm2=soil.deformation_modulus_n_cm2,
            horizontal_reference_width_cm=soil.horizontal_width_cm,
            vertical_reference_width_cm=soil.vertical_width_cm,
            horizontal_base_coefficient_n_cm3=(
                soil.horizontal_base_coefficient_n_cm3
            ),
            vertical_base_coefficient_n_cm3=soil.vertical_base_coefficient_n_cm3,
            horizontal_ground_reaction_coefficient_n_cm3=(
                soil.horizontal_coefficient_n_cm3
            ),
            vertical_ground_reaction_coefficient_n_cm3=(
                soil.vertical_coefficient_n_cm3
            ),
            k1=k1,
            k2=k2,
            k3=k3,
            rotation_angle_rad=rotation,
            half_width_ratio_n=half_width_ratio_n,
            foundation_weight_left_value_kn=foundation_weight_left_value_kn,
            beta_v1=beta_v1,
            beta_v2=beta_v2,
            beta_equation_right_value_kn=beta_equation_right_value_kn,
            trapezoidal_shape_factor=trapezoidal_shape_factor,
            stability_demand=stability_demand,
            stability_capacity=stability_capacity,
            safety_factor=safety_factor,
            status="OK" if safety_factor < self.INPUT_SIZE_LIMIT else "NG",
            beta_solver=beta_solver,
        )

    def solve_beta(
        self,
        left_value: float,
        point_at: Callable[[float], BetaCalculationPoint],
        lower: float,
        upper: float,
    ) -> BetaSolverResult:
        """Solve left-right(beta)=0 with a bracketed Brent-Dekker solver.

        Brent-Dekker menggabungkan tiga cara pencarian root:

        1. Bisection: paling stabil karena root selalu dikurung bracket.
        2. Secant: lebih cepat dan memakai dua titik residual berbeda.
        3. Inverse Quadratic Interpolation (IQI): memakai tiga titik berbeda
           untuk memperoleh estimasi root yang umumnya lebih cepat.

        Secant atau IQI hanya dipakai jika langkah interpolasinya aman. Jika
        tidak, solver kembali ke bisection agar root tidak keluar bracket.
        """

        def residual(beta_rad: float) -> float:
            try:
                value = left_value - point_at(beta_rad).right_value_kn
            except (ArithmeticError, ValueError, ZeroDivisionError):
                return float("nan")
            return value if isfinite(value) else float("nan")

        bracket = self.find_root_bracket(
            residual,
            lower,
            upper,
            preferred_beta_rad=self.BETA_SEARCH_CENTER_RAD,
        )
        if bracket is None:
            return BetaSolverResult(None, None, None, None, 0, False)

        # Arti variabel Brent-Dekker:
        # a  = titik sebelumnya;
        # b  = estimasi root terbaik saat ini (|f(b)| paling kecil);
        # c  = sisi lain bracket yang mengurung root bersama b;
        # d  = langkah yang akan diterapkan pada b;
        # e  = langkah sebelum d, dipakai untuk menilai apakah interpolasi
        #      masih cukup aman dibandingkan bisection.
        a, b = bracket
        fa, fb = residual(a), residual(b)
        if a == b:
            relative_error = abs(fa) / abs(left_value) if left_value else 0.0
            return BetaSolverResult(a, degrees(a), fa, relative_error, 0, True)

        c, fc = a, fa
        d = e = b - a
        for iteration in range(1, self.MAX_ROOT_ITERATIONS + 1):
            # Jika b dan c mempunyai tanda residual sama, bracket lama sudah
            # tidak valid. Jadikan a sebagai sisi bracket yang baru karena a
            # dan b berasal dari sisi residual yang berlawanan.
            if fb * fc > 0.0:
                c, fc = a, fa
                d = e = b - a

            # Brent menyimpan b sebagai titik dengan residual absolut paling
            # kecil. Dengan demikian b selalu menjadi estimasi root terbaik.
            if abs(fc) < abs(fb):
                a, b, c = b, c, b
                fa, fb, fc = fb, fc, fb

            # Tolerance terdiri dari batas presisi floating-point dan batas
            # engineering ROOT_TOLERANCE. Midpoint adalah setengah bracket.
            tolerance = 2.0e-15 * abs(b) + self.ROOT_TOLERANCE / 2.0
            midpoint = (c - b) / 2.0

            # Konvergen jika bracket sudah lebih kecil dari tolerance atau
            # residual tepat nol pada b.
            if abs(midpoint) <= tolerance or fb == 0.0:
                relative_error = abs(fb) / abs(left_value) if left_value else 0.0
                return BetaSolverResult(
                    b, degrees(b), fb, relative_error, iteration, True
                )

            # Interpolasi hanya dicoba jika langkah sebelumnya masih cukup
            # besar dan b memang lebih baik daripada a. Jika kondisi ini
            # gagal, bisection langsung digunakan.
            if abs(e) >= tolerance and abs(fa) > abs(fb):
                s = fb / fa
                if a == c:
                    # SECANT
                    # Hanya tersedia dua titik residual unik karena a dan c
                    # berada pada titik yang sama. Estimasi berikutnya dibuat
                    # dari garis lurus yang melalui (a, fa) dan (b, fb).
                    p = 2.0 * midpoint * s
                    q = 1.0 - s
                else:
                    # INVERSE QUADRATIC INTERPOLATION (IQI)
                    # a, b, dan c adalah tiga titik residual yang berbeda.
                    # IQI membentuk fungsi invers kuadratik x=f(y), kemudian
                    # mengevaluasinya pada y=0 untuk mengestimasi root.
                    q = fa / fc
                    r = fb / fc
                    p = s * (
                        2.0 * midpoint * q * (q - r)
                        - (b - a) * (r - 1.0)
                    )
                    q = (q - 1.0) * (r - 1.0) * (s - 1.0)
                # Normalisasi tanda membuat p selalu positif. Tanda q lalu
                # menentukan arah perpindahan dari b menuju estimasi root.
                if p > 0.0:
                    q = -q
                else:
                    p = -p

                # Terima Secant/IQI hanya jika langkah interpolasi:
                # - tetap cukup dekat di dalam bracket; dan
                # - lebih kecil daripada langkah sebelumnya.
                # Jika tidak memenuhi kedua batas keamanan tersebut, gunakan
                # midpoint (bisection).
                if 2.0 * p < min(
                    3.0 * midpoint * q - abs(tolerance * q), abs(e * q)
                ):
                    e, d = d, p / q
                else:
                    d = e = midpoint
            else:
                # BISECTION FALLBACK
                # Langkah aman yang selalu mempertahankan root di dalam
                # bracket, meskipun Secant/IQI tidak dapat digunakan.
                d = e = midpoint

            # b lama menjadi a. b kemudian digeser sebesar d. Jika d terlalu
            # kecil, paksa satu langkah tolerance menuju tengah bracket agar
            # iterasi tidak berhenti akibat keterbatasan floating-point.
            a, fa = b, fb
            b += (
                d
                if abs(d) > tolerance
                else (tolerance if midpoint > 0 else -tolerance)
            )
            fb = residual(b)

            # NaN/Infinity menunjukkan formula tidak valid pada kandidat beta
            # tersebut. Hentikan solver dan biarkan workflow memilih metode
            # trapezoidal secara eksplisit.
            if not isfinite(fb):
                return BetaSolverResult(None, None, None, None, iteration, False)

        # Batas iterasi tercapai tanpa konvergensi. Nilai terakhir disimpan
        # untuk diagnostic trace, tetapi converged tetap False.
        relative_error = abs(fb) / abs(left_value) if left_value else None
        return BetaSolverResult(
            b,
            degrees(b),
            fb,
            relative_error,
            self.MAX_ROOT_ITERATIONS,
            False,
        )

    @staticmethod
    def find_root_bracket(
        residual: Callable[[float], float],
        lower: float,
        upper: float,
        *,
        preferred_beta_rad: float,
    ) -> tuple[float, float] | None:
        """Find the sign change closest to Excel's 80-degree beta guess.

        Brent membutuhkan bracket [lower, upper] dengan residual berlainan
        tanda. Karena persamaan beta dapat mempunyai lebih dari satu root,
        interval valid dipindai terlebih dahulu. Dari seluruh bracket yang
        ditemukan, dipilih bracket yang titik tengahnya paling dekat dengan
        asumsi awal Excel, yaitu beta 80 derajat.
        """

        # 720 interval setara resolusi pemindaian 0.25 derajat untuk rentang
        # penuh 180 derajat. Pemindaian ini hanya mencari bracket; nilai beta
        # final tetap dihitung dengan Brent, bukan dibulatkan ke grid ini.
        sample_count = 720
        brackets: list[tuple[float, float]] = []
        previous_x = lower
        previous_y = residual(previous_x)
        for index in range(1, sample_count + 1):
            current_x = lower + (upper - lower) * index / sample_count
            current_y = residual(current_x)
            if isfinite(previous_y) and isfinite(current_y):
                if previous_y == 0.0:
                    brackets.append((previous_x, previous_x))
                if previous_y * current_y < 0.0:
                    brackets.append((previous_x, current_x))
            previous_x, previous_y = current_x, current_y
        # Tidak ada perubahan tanda berarti triangular method tidak memiliki
        # root valid pada interval ini. Caller akan memakai trapezoidal method.
        if not brackets:
            return None

        # Meniru pemilihan root Excel Goal Seek yang dimulai dari beta 80°.
        return min(
            brackets,
            key=lambda pair: abs((pair[0] + pair[1]) / 2.0 - preferred_beta_rad),
        )

    def validate_input(self, calculation_input: FoundationCaissonInput) -> None:
        self.validate_positive_values(calculation_input)
        self.validate_shape(calculation_input)
        shortest_side = min(
            calculation_input.width_a_mm, calculation_input.width_b_mm
        )
        # Caisson eligibility rule from the foundation specification:
        #
        #     foundation depth / shortest plan side >= 1 / 2
        #
        # Equality is valid. For example, a 1000 mm plan size permits a
        # minimum depth of 500 mm.
        if calculation_input.depth_mm < 0.5 * shortest_side:
            raise ValueError(
                "Caisson depth_mm must be at least one-half of the "
                "shortest plan size"
            )
        if calculation_input.depth_mm > self.MAX_DEPTH_TO_PLAN_RATIO * shortest_side:
            raise ValueError(
                "Caisson depth_mm must not exceed 5.8 times the shortest "
                "plan size"
            )

    def validate_shape(self, calculation_input: FoundationCaissonInput) -> None:
        """Reject a wrong calculator or the deferred rectangular geometry."""

        if calculation_input.caisson_type is not self.caisson_type:
            raise ValueError(
                f"{self.__class__.__name__} cannot calculate "
                f"{calculation_input.caisson_type.value} input"
            )
        if calculation_input.width_a_mm != calculation_input.width_b_mm:
            raise ValueError(
                f"{self.caisson_type.value} d_st=3 Caisson requires "
                "width_a_mm == width_b_mm"
            )

    @staticmethod
    def validate_positive_values(
        calculation_input: FoundationCaissonInput,
    ) -> None:
        positive_fields = {
            "width_a_mm": calculation_input.width_a_mm,
            "width_b_mm": calculation_input.width_b_mm,
            "depth_mm": calculation_input.depth_mm,
            "soil_n_value": calculation_input.soil_n_value,
            "soil_unit_weight_kn_m3": calculation_input.soil_unit_weight_kn_m3,
            "foundation_unit_weight_kn_m3": (
                calculation_input.foundation_unit_weight_kn_m3
            ),
            "ground_reaction_coefficient_factor": (
                calculation_input.ground_reaction_coefficient_factor
            ),
        }
        for field_name, value in positive_fields.items():
            if value <= 0:
                raise ValueError(f"{field_name} must be greater than zero")
        if calculation_input.horizontal_load_n < 0:
            raise ValueError("horizontal_load_n must not be negative")
        if calculation_input.combined_moment_nm < 0:
            raise ValueError("combined_moment_nm must not be negative")
        if (
            calculation_input.horizontal_load_n == 0
            and calculation_input.combined_moment_nm == 0
        ):
            raise ValueError("At least one foundation load must be non-zero")

    def first_valid_depth(self, plan_size_mm: float) -> float:
        """Return the first 100 mm step satisfying depth / side >= 1/2."""

        minimum_inclusive = 0.5 * plan_size_mm
        step = self.DEPTH_INCREMENT_MM
        return ceil(minimum_inclusive / step) * step


def square_beta_interval(
    half_width_a_m: float, half_width_b_m: float
) -> tuple[float, float]:
    """Valid beta interval used by the Square engineering method."""

    angle = atan(half_width_b_m / half_width_a_m)
    margin = 1e-8
    return angle + margin, pi - angle - margin
