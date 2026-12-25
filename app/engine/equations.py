"""d_st 3 report notation. Loads and moments come from the calculation engine.

Ported from python_calc ``application/output/equations.py`` (commit f247ef0).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReportLoadRow:
    name: str
    quantity: int
    unit_load_n: float
    lever: str
    lever_m: float
    moment_nm: float

    def term(self, symbol):
        factor = f"{self.quantity}·" if self.quantity > 1 else ""
        return f"{factor}{symbol}·{self.lever}"


def moment_equation(label, prefix, rows, total_nm):
    """Use the same row order for the formula and the report table."""
    terms = []
    for index, row in enumerate(rows, 1):
        symbol = f"{prefix}{index}"
        terms.append({
            "symbol": symbol,
            "name": row.name,
            "quantity": row.quantity,
            "unit_load_n": row.unit_load_n,
            "lever": row.lever,
            "lever_m": row.lever_m,
            "moment_nm": row.moment_nm,
            "text": row.term(symbol),
        })
    expression = " + ".join(term["text"] for term in terms) or "0"
    return {"text": f"{label} = {expression}", "terms": terms, "moment_nm": total_nm}


class ArmEquations:
    """L numbers follow the drawing; W and P restart on each Arm page."""

    def __init__(self):
        self.next_number = 1

    def build(self, arm, index):
        length = arm["total_length_m"]
        exposed = arm["exposed_length_m"]
        body = f"L{self.next_number}"
        self.next_number += 1
        symbols = {length: body}
        dimensions = {body: length}
        wind_body = body
        if exposed != length:
            wind_body = f"{body}′"
            dimensions[wind_body] = exposed
        fixed, wind = [], []
        for obj in arm["objects"]:
            distance = obj["horizontal_load_distance_m"]
            if obj["index"] == 0:
                fix_lever, wind_lever = f"{body}/2", f"{wind_body}/2"
            else:
                if distance not in symbols:
                    symbols[distance] = f"L{self.next_number}"
                    dimensions[symbols[distance]] = distance
                    self.next_number += 1
                fix_lever = wind_lever = symbols[distance]
            name, qty = obj["name"], obj["quantity"]
            fixed.append(ReportLoadRow(
                name, qty, obj["unit_fix_load_n"], fix_lever, distance,
                obj["moment_due_to_fix_load_nm"],
            ))
            # Local arm bending uses the front load, not the pole projection.
            wind.append(ReportLoadRow(
                name, qty, obj["unit_front_wind_load_n"], wind_lever,
                obj["wind_load_distance_m"], obj["moment_due_to_wind_load_nm"],
            ))
        totals = arm["totals"]
        return {
            "dimensions_m": dimensions,
            "fix_load": moment_equation(
                f"Mw{index}", "W", fixed, totals["moment_due_to_fix_load_nm"]
            ),
            "wind": moment_equation(
                f"Mp{index}", "P", wind, totals["moment_due_to_wind_load_nm"]
            ),
        }


class PoleEquations:
    """One height catalogue per structure, independent of the load-table order."""

    def __init__(self, source):
        self.poles = sorted(source.poles, key=lambda p: p.top_elevation_m, reverse=True)
        self.base = source.base_elevation_m
        self.dimensions = {}
        self.heights = {}
        self.segments = {}
        top = self.poles[0].top_elevation_m
        self.dimensions["H1"] = self.relative(top)
        self.heights[top] = "H1"
        for index, pole in enumerate(self.poles):
            bottom = self.base
            if index + 1 < len(self.poles):
                bottom = self.poles[index + 1].top_elevation_m
            symbol = "H1" if len(self.poles) == 1 else f"H{index + 2}"
            self.segments[pole.name] = (symbol, bottom, pole.is_tapered)
            self.dimensions[symbol] = round(pole.top_elevation_m - bottom, 12)
        elevations = {obj.elevation_m for obj in source.direct_objects}
        elevations.update(wire.elevation_m for wire in source.overhead_wires)
        if source.arm_assembly:
            elevations.update(p.arm.installation_height_m for p in source.arm_assembly.arm_parts)
        for elevation in sorted(elevations, reverse=True):
            self.height_symbol(elevation)
        for opening in source.opening_part_results:
            self.height_symbol(opening.evaluation_height_m)
        for result in source.calculation_results:
            if self.is_cut(result.evaluated_position_m):
                self.height_symbol(result.evaluated_position_m)

    def relative(self, height):
        return round(height - self.base, 12)

    def height_symbol(self, elevation):
        if elevation not in self.heights:
            symbol = f"H{len(self.dimensions) + 1}"
            self.heights[elevation] = symbol
            self.dimensions[symbol] = self.relative(elevation)
        return self.heights[elevation]

    def is_cut(self, elevation):
        return elevation != self.base and all(p.top_elevation_m != elevation for p in self.poles)

    def build(self, result, rows):
        level = result.evaluated_position_m
        active = list(reversed(result.pole_aggregation.pole_results))
        count = len(active)
        cut = self.heights[level] if self.is_cut(level) else None
        below = [self.segments[p.name][0] for p in self.poles[count:]]
        offset = [cut] if cut else below
        dimensions = self.dimensions.copy()
        levers = {}
        for index, pole in enumerate(active):
            geometry = pole.geometry
            symbol, bottom, tapered = self.segments[geometry.pole_name]
            lower = [self.segments[p.name][0] for p in self.poles[index + 1:]]
            if tapered:
                center = f"{symbol}′"
                if not (cut and index == count - 1):
                    dimensions[center] = geometry.local_load_center_m
            else:
                center = f"{symbol}/2"
            if cut and index == count - 1:
                if tapered and len(self.poles) == 1:
                    # H2′ is measured directly from the opening, not from GL.
                    center = f"{cut}′"
                    dimensions[center] = geometry.load_center_height_m
                    levers[geometry.pole_name] = center
                    continue
                if tapered:
                    # In a multi-pole drawing H′ starts at the segment bottom.
                    dimensions[center] = round(geometry.load_center_height_m + level - bottom, 3)
                else:
                    length = " + ".join([symbol, *lower])
                    levers[geometry.pole_name] = f"({length} − {cut})/2"
                    continue
            active_lower = lower if cut else lower[:count - index - 1]
            parts = [center, *active_lower]
            expression = " + ".join(parts)
            if cut:
                expression += f" − {cut}"
            levers[geometry.pole_name] = f"({expression})" if len(parts) > 1 or cut else expression

        terms = []
        for row in rows:
            if row["source_type"] == "POLE":
                lever = levers[row["name"]]
            else:
                symbol = self.heights[row["elevation_m"]]
                if row["elevation_m"] == level:
                    lever = "0"
                elif symbol == "H1" and not cut and count == 1:
                    lever = self.segments[self.poles[0].name][0]
                else:
                    lever = "(" + " − ".join([symbol, *offset]) + ")" if offset else symbol
            terms.append(ReportLoadRow(
                row["name"], row["quantity"], row["unit_wind_load_n"], lever,
                row["load_center_height_m"], row["wind_moment_nm"],
            ))
        label = f"Mp{count}" + ("′" if cut else "")
        direction = result.direction_results[0]
        return {
            "dimensions_m": dimensions,
            "wind": moment_equation(label, "P", terms, direction.ordinary_wind_moment_x_nm),
        }
