"""Grid placement and Manhattan paint primitives for the Magic backend."""

from dataclasses import dataclass, field
from decimal import Decimal


def grid(value, tech):
    units = Decimal(str(value)) / Decimal(str(tech["grid_um"]))
    if units <= 0 or units % 2:
        raise ValueError(f"Expected a positive even-grid distance, got {value} µm")
    return int(units)


def aligned_pair(bounds, orientation, alignment, gap):
    xlo, ylo, xhi, yhi = bounds
    if orientation == "R180":
        xlo, ylo, xhi, yhi = -xhi, -yhi, -xlo, -ylo
    elif orientation != "R0":
        raise ValueError("Supported pair orientations are R0 and R180")
    x = {"center": -(xlo + xhi) // 2, "left": -xlo, "right": -xhi}[alignment]
    return (x, -gap // 2 - yhi), (x, gap // 2 - ylo)


def placed_access(access, center, orientation):
    sign = -1 if orientation == "R180" else 1
    return {name: (center[0] + sign * x, center[1] + sign * y)
            for name, (x, y) in access.items()}


def emit_primitives(primitive, centers, origin=(0, 0), orientation="R0", *, direct=True):
    """Place into the current Magic edit cell without loading or saving it."""
    if direct and orientation != "R0":
        raise ValueError("Direct paint emission currently supports R0 primitives")
    for x, y in centers:
        position = f"{x + origin[0]} {y + origin[1]}"
        yield (f"paint_primitive {primitive} {position}" if direct
               else f"place_device {primitive} {position} {orientation}")


@dataclass
class PaintRoutes:
    tech: dict
    commands: list[str] = field(default_factory=list)

    def wire(self, layer, width, *points):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if x1 == x2 and y1 == y2:
                continue
            self.commands.append(f"route_segment {layer} {width} {x1} {y1} {x2} {y2}")

    def access(self, layer, points):
        lower = self.tech["landing_layer"]
        if layer == lower:
            return
        if layer != "metal2":
            raise ValueError(f"Unsupported route layer: {layer}")
        pad = grid(self.tech["landing_width_um"], self.tech)
        via = grid(self.tech["via_paint_width_um"], self.tech)
        for x, y in dict.fromkeys(points):
            self.commands.append(f"landing {lower} {layer} {self.tech['route_via']} {pad} {via} {x} {y}")

    def transition(self, name, point):
        rule = self.tech["metal_transitions"][name]
        lower, upper = rule["layers"]
        pad = grid(rule["pad_um"], self.tech)
        paint = grid(rule["paint_um"], self.tech)
        self.commands.append(f"landing {lower} {upper} {rule['contact']} {pad} {paint} {point[0]} {point[1]}")

    def port(self, layer, name, index, width, point):
        x, y = point
        self.commands.append(f"terminal {layer} {name} {index} {width} {x} {y}")
