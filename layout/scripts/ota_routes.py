"""OTA group access and channel routing inside one Magic edit cell."""

from collections import Counter, defaultdict
from math import ceil

from magic_geometry import PaintRoutes, emit_primitives
from matching_array import peripheral_poly
from ota_devices import center, mos_access
from pmos_array_routes import plan_routes


def translate(command, origin):
    fields = command.split()
    indices = {"rectangle": (2, 4), "tap_ring": (1,), "substrate_tie": (1,),
               "well_tie": (1,), "route_segment": (3, 5), "landing": (6,)}
    for i in indices[fields[0]]:
        fields[i] = str(int(fields[i]) + origin[0])
        fields[i+1] = str(int(fields[i+1]) + origin[1])
    return " ".join(fields)


def plan_full(cfg, tech, inventory, ports, array, pm, primitives):
    scale = tech["grid_um"]
    q = lambda value: round(value / scale)
    points = defaultdict(list)
    mos = []
    paint = PaintRoutes(tech)
    route_spec = cfg["implementation"]
    (pattern, sites, pitch, extents), access, origin, _, _, _ = array
    pm_commands, pm_ports, pm_metrics = plan_routes(
        sites, access, pm, extents, route_spec["array_routes"], tech, internal=True)
    # Paint substrate before the corresponding N-well, then add active
    # PCells. This avoids Magic's P-well paint converting PMOS diffusion.
    paint.commands.extend(translate(c, origin) for c in pm_commands[:3])
    paint.commands.extend(emit_primitives("pmos_unit", (xy for *_, xy in sites), origin))
    paint.commands.extend(translate(c, origin) for c in pm_commands[3:])
    if cfg["groups"]["PDIFF"]["matrix"]["dummy"]["style"] == "poly":
        paint.commands.extend(translate(c, origin) for c in peripheral_poly(
            pattern, *pitch, q(float(pm["A"].length)), q(float(pm["A"].width))))
    for net, (layer, _, (x, y)) in pm_ports.items():
        if net == "VCM":
            new_y = y - q(1.05)
            paint.wire("metal2", q(.60), (x+origin[0],y+origin[1]), (x+origin[0],new_y+origin[1]))
            y = new_y
        points[net].append((int(layer[-1]), x+origin[0], y+origin[1]))
    for group, row, col, (x, y) in sites:
        mos.append((pm[group].name, (x+origin[0], y+origin[1])))

    def ring(x, y, w, h, kind):
        x,y,w,h = map(q, (x,y,w,h))
        paint.commands.append(f"tap_ring {x} {y} {w} {h} {kind}")
        return x, y, w, h

    def attach_mos(name, primitive, xx, yy, drain_shift, source_shift, gate_shift=0):
        x, y = q(xx), q(yy)
        paint.commands.extend(emit_primitives(f"unit_{primitive}", [(x,y)]))
        mos.append((name, (x,y)))
        for i, ((dx,dy), shift) in enumerate(zip(mos_access(primitives[primitive]),
                                                 (drain_shift, gate_shift, source_shift), strict=True)):
            end_y = y+dy+q(shift)
            if shift:
                paint.wire("metal1", q(.24), (x+dx,y+dy), (x+dx,end_y))
            points[inventory[name]["nets"][i]].append((1,x+dx,end_y))

    x,y,w,h = ring(*route_spec["nload_ring_um"], "psub")
    tap = q(.085)
    tie = q(.90)
    n_tap = (x+w//2, y+q(.38))
    paint.commands.append(f"substrate_tie {n_tap[0]} {n_tap[1]} {tap} {tie}")
    points["GND"].append((1,*n_tap))
    for name, xx, yy in route_spec["nload_sites_um"]:
        proto = "NLOAD_2" if name == "NLOAD_2" else "NLOAD_0"
        attach_mos(name, proto, xx, yy, -.75, .75)

    x,y,w,h = ring(*route_spec["ptail_ring_um"], "nwell")
    p_tap = (x+w//2, y)
    paint.commands.append(f"substrate_tie {p_tap[0]} {p_tap[1]} {tap} {tie}")
    points["VDD"].append((1,*p_tap))
    tails = route_spec["ptail_matrix"]
    tx,ty = route_spec["ptail_center_um"]
    px,py = route_spec["ptail_pitch_um"]
    for r, row in enumerate(tails):
        for c, number in enumerate(row):
            attach_mos(f"PTAIL_{number}", "PTAIL_0",
                       tx+(c-(len(row)-1)/2)*px, ty+((len(tails)-1)/2-r)*py,
                       {0: -.94, 1: 0, 2: .94}[number], 3.48, 1.36)

    cap = primitives["CMILLER"]
    cx,cy = map(q, route_spec["capacitor_center_um"])
    rx,ry = map(q, route_spec["resistor_center_um"])
    paint.commands.extend(emit_primitives("unit_CMILLER", [(cx,cy)]))
    paint.commands.extend(emit_primitives("unit_RMILLER", [(rx,ry)]))
    resistor = primitives["RMILLER"]["viali"]
    low, high = sorted(center(rect)[1] for rect in resistor)
    resistor_nets = inventory["RMILLER"]["nets"]
    cap_nets = inventory["CMILLER"]["nets"]
    points[resistor_nets[0]].append((1,rx,ry+low))
    # Escape the top plate on M4 before descending outside the M3 bottom plate.
    cap_left = min(rect[0] for rect in cap["metal3"])
    plate = max(cap["mimcapcontact"], key=lambda rect: (rect[2]-rect[0])*(rect[3]-rect[1]))
    yy = cy+q(route_spec["capacitor_top_escape_offset_um"])
    top_escape = cx+cap_left-q(1.80)
    paint.wire("metal4", q(.44), (top_escape,yy), (cx+center(plate)[0],yy))
    points[cap_nets[0]].append((4,top_escape,yy))
    bottom = max(cap["via3"], key=lambda rect: rect[3]-rect[1])
    bottom_y = ry+high
    if not cy+bottom[1] < bottom_y < cy+bottom[3]:
        raise ValueError("The resistor's upper terminal must align with the MIM bottom access")
    if cap_nets[1] != resistor_nets[1]:
        raise ValueError("Unexpected compensation series node")
    for via in ("VIA1", "VIA2"):
        paint.transition(via, (rx,bottom_y))
    cap_bottom_x = cx+center(bottom)[0]-q(1.2)
    paint.wire("metal3", q(.44), (cap_bottom_x,bottom_y), (rx,bottom_y))
    paint.commands.append(f"net_label metal3 {cap_nets[1]} {rx} {bottom_y}")
    resistor_extent = max(abs(v) for rect in primitives["RMILLER"]["xpolycontact"] for v in (rect[1],rect[3]))
    marker = (rx-q(.65), ry-resistor_extent-q(.20), rx+q(.65), ry+resistor_extent+q(.20))
    paint.commands.append("property MASKHINTS_URPM {" + " ".join(str(v//2) for v in marker) + "}")
    expected = {name: int(entry["parameters"]["mult"]) for name,entry in inventory.items()
                if "fet_01v8" in entry["model"]}
    if Counter(name for name, _ in mos) != expected:
        raise ValueError("Physical site counts disagree with schematic MOS multiplicities")

    metrics = {}
    widths = {}
    routes = []
    width_limits = route_spec["wire_sizing"]
    for net, endpoints in points.items():
        trunk = q(route_spec["trunks_um"][net])
        widths[net] = width_limits["minimum_um"]
        if net in width_limits["current_ua"]:
            xs = [x for _,x,y in endpoints]
            ys = [y for _,x,y in endpoints]
            if net in ports:
                pin_x,pin_y = map(q,cfg["top_pin_access_um"][net])
                xs.append(pin_x)
                ys.append(pin_y)
            span = (max(ys)-min(ys)+max(abs(x-trunk) for x in xs))*scale
            required = width_limits["sheet_ohms_per_square"] * span * width_limits["current_ua"][net] / (
                1000 * width_limits["drop_limit_mv"])
            widths[net] = max(widths[net], width_limits["rail_minimum_um"],
                              ceil(required / (2*scale))*2*scale)
        width = q(widths[net])
        if net in ports:
            p = cfg["top_pin_access_um"][net]
            x,y = [max(width//2, min(q(limit)-width//2,q(v)))
                   for v,limit in zip(p,cfg["envelope_um"],strict=True)]
            paint.port("metal3", net, ports.index(net)+1, width, (x,y))
            endpoints.append((3,x,y))
        ys = []
        length = 0
        cuts = 0
        for layer,x,y in dict.fromkeys(endpoints):
            ys.append(y)
            if layer < 3:
                for n in range(layer,3):
                    paint.transition(f"VIA{n}", (x,y))
                    cuts += 1
            elif layer == 4:
                paint.transition("VIA3", (x,y))
                cuts += 1
            paint.wire("metal3", width, (x,y), (trunk,y))
            length += abs(x-trunk)
            routes.append((net, min(x,trunk),max(x,trunk),y,width))
            paint.transition("VIA3", (trunk,y))
            cuts += 1
        paint.wire("metal4", width, (trunk,min(ys)), (trunk,max(ys)))
        if net not in ports:
            paint.commands.append(f"net_label metal4 {net} {trunk} {max(ys)}")
        metrics[net] = {"m3_um": length*scale, "m4_um": (max(ys)-min(ys))*scale,
                        "via_count": cuts, "width_um": widths[net]}
    conflicts = []
    for i,(net,a,b,y,w) in enumerate(routes):
        for other,c,d,z,v in routes[:i]:
            clearance = q(.30)+(w+v)//2
            if net != other and max(a-d,c-b,abs(y-z)) < clearance:
                conflicts.append((net,other,y*scale,z*scale))
    cap_boxes = cap["metal3"] + cap["via3"]
    cap_gap = q(1.34)
    obstacles = [
        ("PDIFF local tracks", (origin[0]-extents[0],origin[1]-extents[1],
                                origin[0]+extents[0],origin[1]+extents[1])),
        ("MIM bottom-plate clearance",
         (cx+min(r[0] for r in cap_boxes)-cap_gap,cy+min(r[1] for r in cap_boxes)-cap_gap,
          cx+max(r[2] for r in cap_boxes)+cap_gap,cy+max(r[3] for r in cap_boxes)+cap_gap)),
        *((f"designer blockage {i}",tuple(map(q,b))) for i,b in enumerate(route_spec["m3_blockages_um"],1)),
    ]
    for net,a,b,y,w in routes:
        for obstacle,(xl,yl,xh,yh) in obstacles:
            if not (b+w//2 <= xl or a-w//2 >= xh or y+w//2 <= yl or y-w//2 >= yh):
                conflicts.append((net,obstacle,y*scale))
    return paint.commands, mos, metrics, dict(pm_metrics), conflicts
