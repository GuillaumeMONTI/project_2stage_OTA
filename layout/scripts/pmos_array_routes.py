"""Layered row-access, column-track and perimeter-header routing."""

from collections import Counter, defaultdict

from magic_geometry import PaintRoutes, grid


def plan_routes(sites, accesses, devices, extents, config, tech, *, internal=False):
    profile = tech["pmos_array"]
    rules = {key: grid(profile[key + "_um"], tech) for key in
             ("local_width", "track_width", "header_width", "source_width", "supply_width",
              "well_ring_clearance", "well_enclosure", "substrate_ring_gap", "tie_length",
              "header_offset", "header_gap")}
    layers = [config[key + "_layer"] for key in ("local", "track", "header", "source", "supply")]
    if layers != ["metal2", "metal3", "metal4", "metal1", "metal2"]:
        raise ValueError("This channel-routing profile requires the configured M2/M3/M4 and M1/M2 stack")
    local, track, header, source, supply = layers
    half_x, half_y = extents
    well_x = half_x + rules["well_ring_clearance"]
    well_y = half_y + rules["well_ring_clearance"]
    outer_x = well_x + rules["substrate_ring_gap"]
    outer_y = well_y + rules["substrate_ring_gap"]
    enclosure = rules["well_enclosure"]
    tap = grid(2 * profile["tap_half_um"], tech) // 2
    tie = rules["tie_length"]
    paint = PaintRoutes(tech)
    paint.commands.extend([
        f"tap_ring 0 0 {2*outer_x} {2*outer_y} psub",
        f"rectangle nwell {-well_x-enclosure} {-well_y-enclosure} {well_x+enclosure} {well_y+enclosure}",
        f"tap_ring 0 0 {2*well_x} {2*well_y} nwell",
    ])
    metrics = defaultdict(Counter)

    def wire(net, layer, width, a, b):
        paint.wire(layer, width, a, b)
        metrics[net][layer] += abs(a[0]-b[0]) + abs(a[1]-b[1])

    def via(net, name, point):
        paint.transition(name, point)
        metrics[net][name] += 1

    for sign in (-1, 1):
        x = sign * outer_x
        paint.commands.append(f"substrate_tie {x} 0 {tap} {tie}")
        wire("GND", source, rules["supply_width"], (x, -tie//2), (x, tie//2))

    segments = defaultdict(list)
    columns = {}
    for group, row, col, (x, y) in sites:
        columns[col] = x + accesses["S"][0]
        for i, role in enumerate(("G", "D")):
            net = devices[group].nets[1-i]
            offset = profile[("gate" if role == "G" else "drain") + "_tracks_um"][
                (int(group == "B") + col) % 2]
            track_x = x + (1 if offset > 0 else -1) * grid(abs(offset), tech)
            portal = accesses["GT" if group == "A" else "GB"] if role == "G" else accesses["D"]
            pin = (x + portal[0], y + portal[1])
            end = (track_x, pin[1])
            via(net, "VIA1", pin)
            wire(net, local, rules["local_width"], pin, end)
            via(net, "VIA2", end)
            segments[group, role, track_x].append(end[1])

    port_locations = {}
    for group, device in devices.items():
        sign = 1 if group == "A" else -1
        for role, net in (("G", device.nets[1]), ("D", device.nets[0])):
            y = sign * (well_y + rules["header_offset"] + (role == "G") * rules["header_gap"])
            for (g, r, x), ys in segments.items():
                if (g, r) != (group, role):
                    continue
                wire(net, track, rules["track_width"], (x, min(ys) if sign == 1 else max(ys)), (x, y))
                via(net, "VIA3", (x, y))
            # A common header span gives equal lengths for the two groups.
            wire(net, header, rules["header_width"], (-outer_x, y), (outer_x, y))
            port_locations[net] = (header, rules["header_width"], (-sign*outer_x, y))
    for x in columns.values():
        wire("VCM", source, rules["source_width"], (x, -well_y), (x, well_y))
        for sign in (-1, 1):
            point = (x, sign * well_y)
            paint.commands.append(f"well_tie {x} {point[1]} {tap} {tie}")
            via("VCM", "VIA1", point)
    for sign in (-1, 1):
        wire("VCM", supply, rules["supply_width"], (-well_x, sign*well_y), (well_x, sign*well_y))
    port_locations["VCM"] = (supply, rules["supply_width"], (0, well_y))
    port_locations["GND"] = (source, rules["supply_width"], (-outer_x, 0))
    ports = (devices["A"].nets[1], devices["B"].nets[1], "VCM",
             devices["A"].nets[0], devices["B"].nets[0], "GND")
    if internal:
        # The parent selects the access it needs. Keep the matched local
        # headers but do not paint coupon pin labels.
        for device in devices.values():
            for net in device.nets[:2]:
                layer, width, (_, y) = port_locations[net]
                port_locations[net] = (layer, width, ((-outer_x if net.startswith("Vin_") else outer_x), y))
        layer, width, (_, y) = port_locations["VCM"]
        port_locations["VCM"] = (layer, width, (well_x, y))
        port_locations["GND"] = (source, rules["supply_width"], (outer_x, 0))
        return paint.commands, port_locations, metrics
    for index, net in enumerate(ports, 1):
        layer, width, point = port_locations[net]
        paint.port(layer, net, index, width, point)
    return paint.commands, ports, metrics
