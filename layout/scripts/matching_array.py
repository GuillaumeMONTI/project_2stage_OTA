"""Grid-based placement and common-centroid checks for two matched groups."""

from collections import Counter

from magic_geometry import grid


def build_pattern(config):
    rows, cols = config["rows"], config["columns"]
    if min(rows, cols) < 2:
        raise ValueError("A matching matrix requires at least two rows and columns")
    pattern = config.get("pattern")
    if pattern is None:
        pattern = ["".join("AB"[(r + c) % 2] for c in range(cols)) for r in range(rows)]
    if len(pattern) != rows or any(len(row) != cols or set(row) - {"A", "B"} for row in pattern):
        raise ValueError("Placement pattern does not match the requested rows and columns")
    if config.get("transpose"):
        pattern = ["".join(column) for column in zip(*pattern, strict=True)]
    dummy = config["dummy"]
    if (dummy["style"], dummy["rings"]) not in {("none", 0), ("reserve", 1), ("poly", 1)}:
        raise ValueError("Use none, one reserved ring, or one poly-only ring; active dummies require approval")
    if pattern != [row[::-1] for row in pattern[::-1]]:
        raise ValueError("Each device group must be invariant under a 180° rotation")
    return pattern


def place(pattern, px, py, devices):
    rows, cols = len(pattern), len(pattern[0])
    sites = [(group, r, c, ((2*c - cols + 1)*px//2, (rows - 1 - 2*r)*py//2))
             for r, row in enumerate(pattern) for c, group in enumerate(row)]
    if Counter(group for group, *_ in sites) != {key: dev.units for key, dev in devices.items()}:
        raise ValueError("Pattern multiplicity differs from the schematic")
    for key in devices:
        if any(sum(site[3][axis] for site in sites if site[0] == key) for axis in (0, 1)):
            raise ValueError("The group centroids must coincide at the grid origin")
    return sites


def peripheral_poly(pattern, px, py, width, height):
    rows, cols = len(pattern), len(pattern[0])
    for r in range(-1, rows + 1):
        for c in range(-1, cols + 1):
            if not (0 <= r < rows and 0 <= c < cols):
                x = (2*c - cols + 1)*px//2
                y = (rows - 1 - 2*r)*py//2
                yield f"rectangle poly {x-width//2} {y-height//2} {x+width//2} {y+height//2}"


def plan_array(config, devices, unit_extent, minimum_column, row_clearance, tech):
    """Return a local array plan independent of parent cell and routing."""
    pattern = build_pattern(config)
    if config["orientation"] != "R0":
        raise ValueError("This primitive access profile supports common R0 orientation")
    px = grid(config.get("column_pitch_um", minimum_column), tech)
    minimum_y = 2 * unit_extent[1] + grid(row_clearance, tech)
    py = grid(config["row_pitch_um"], tech) if "row_pitch_um" in config else minimum_y
    if px < grid(minimum_column, tech) or py < minimum_y:
        raise ValueError("Requested pitch is below the primitive access limits")
    sites = place(pattern, px, py, devices)
    reserve = config["dummy"]["rings"]
    extents = tuple(max(abs(xy[i]) for *_, xy in sites) + unit_extent[i] + reserve * pitch
                    for i, pitch in enumerate((px, py)))
    return pattern, sites, (px, py), extents
