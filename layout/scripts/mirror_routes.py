"""Electrical routing template for the diode-connected NMOS mirror."""

from magic_geometry import PaintRoutes, grid, placed_access


def route_mirror(constraints, tech, centers, access, ports, orientation, ring_x, drain_edge, gate_width):
    pins = [placed_access(access, center, orientation) for center in centers]
    lower, upper = pins
    gates = (max((lower["G_bottom"], lower["G_top"]), key=lambda p: p[1]),
             min((upper["G_bottom"], upper["G_top"]), key=lambda p: p[1]))
    x_gate, y_mid = gates[0][0], (gates[0][1] + gates[1][1]) // 2
    x_diode = lower["D"][0]
    drain_side = -1 if x_diode < x_gate else 1
    layers = constraints["layers"]
    priorities = constraints["priority"]
    if sorted(priorities) != ["gate", "ground", "output"]:
        raise ValueError("Each of gate, output and ground must have one routing priority")
    rules = {name: tech["routing_layers"][layer] for name, layer in layers.items()}
    widths = {name: grid(rule["rail_width_um" if name == "ground" else "signal_width_um"], tech)
              for name, rule in rules.items()}
    if constraints["output_access"] == "outside_ring":
        out_x = drain_edge + drain_side * (widths["output"] // 2)
    elif constraints["output_access"] == "at_contact":
        out_x = upper["D"][0]
    else:
        raise ValueError("Expected outside_ring or at_contact output access")
    gate_port = (drain_edge + drain_side * (widths["gate"] // 2), y_mid)
    output_port = (out_x, upper["D"][1])
    bulk = [(ring_x, pair["S"][1]) if ring_x is not None else pair["B"] for pair in pins]
    ground_port = (bulk[0][0], (bulk[0][1] + bulk[1][1]) // 2)

    branches = {
        "gate": (gates + (lower["D"],),
                 [(lower["D"], (x_diode, y_mid), (x_gate, y_mid)),
                  ((x_diode, y_mid), gate_port)]),
        "output": ((upper["D"],), [(upper["D"], output_port)]),
        "ground": ((lower["S"], upper["S"], *bulk),
                   [(lower["S"], bulk[0]), (upper["S"], bulk[1]), tuple(bulk)]),
    }
    paint = PaintRoutes(tech)
    for name in priorities:
        access_points, wires = branches[name]
        paint.access(layers[name], access_points)
        if name == "gate":
            # Cover the full width between the two facing M1 access bars.
            # A narrow bridge leaves short notches beside the diode branch.
            bridge = max(widths[name], gate_width) if layers[name] == "metal1" else widths[name]
            paint.wire(layers[name], bridge, *gates)
        for path in wires:
            paint.wire(layers[name], widths[name], *path)
    for index, (role, net, point) in enumerate(zip(
        ("gate", "output", "ground"), ports, (gate_port, output_port, ground_port), strict=True,
    ), 1):
        paint.port(layers[role], net, index, widths[role], point)
    return paint.commands
