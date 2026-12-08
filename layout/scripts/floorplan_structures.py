"""Expand matrix sketches into dummy-aware guarded placement envelopes."""

from copy import deepcopy
import json
from pathlib import Path


def guarded_options(config, policy):
    """Apply one comparison policy to all groups declaring a matrix profile."""
    result = deepcopy(config)
    physical = config["physical_structures"]
    technology = json.loads(Path(physical["technology_adapter"]).read_text())
    for group, profile in physical["groups"].items():
        group_policy = dict(policy, placement=policy.get("group_placement", {}).get(group, policy["placement"]))
        profile = dict(profile, side_replica_roles=policy.get("side_replica_roles", {}).get(group, []))
        result["groups"][group] = [
            expand(option, profile, group_policy, technology["dummy_mos_01v8_minimum"])
            for option in result["groups"][group]
        ]
    for group, spec in physical.get("local_substrate_contacts", {}).items():
        profile = dict(profile, side_replica_roles=policy.get("side_replica_roles", {}).get(group, []))
        result["groups"][group] = [with_substrate_contacts(option, spec) for option in result["groups"][group]]
    result["physical_policy"] = policy
    return result


def primitive_key(model, w, l):
    return f"{model}:{w:g}:{l:g}"


def edge_dimensions(sx, sy, outside_x, outside_y, turned, minimum):
    """Preserve the dimension tangent to each facing edge."""
    min_x, min_y = (minimum["w_um"], minimum["l_um"]) if turned else (
        minimum["l_um"], minimum["w_um"])
    return (min_x if outside_x else sx, min_y if outside_y else sy)


def expand(option, profile, policy, minimum):
    sites = option["sites"]
    matrix = {(site[0], site[1]): site for site in sites}
    x_coords, y_coords = (sorted({site[axis] for site in sites}) for axis in (0, 1))
    cols, rows = len(x_coords), len(y_coords)
    if len(matrix) != rows * cols:
        raise ValueError(f"{option['name']} must have a rectangular matrix")
    turned = "R90" in option["name"]
    # Row ends follow the primitive's column axis under rotation.
    end_x = policy["placement"] == "perimeter" or (policy["placement"] == "row-end" and not turned)
    end_y = policy["placement"] == "perimeter" or (policy["placement"] == "row-end" and turned)

    def axis_slots(coords, enabled, fallback, override=False):
        if not enabled:
            return coords
        pitch = fallback if override or len(coords) == 1 else coords[1] - coords[0]
        return [coords[0] - pitch, *coords, coords[-1] + pitch]

    default_x, default_y = profile["single_site_pitch_um"]
    if turned:
        default_x, default_y = default_y, default_x
    if "perimeter_pitch_um" in option:
        default_x, default_y = option["perimeter_pitch_um"]
        x_slots = axis_slots(x_coords, end_x, default_x, override=True)
        y_slots = axis_slots(y_coords, end_y, default_y, override=True)
    else:
        x_slots = axis_slots(x_coords, end_x, default_x)
        y_slots = axis_slots(y_coords, end_y, default_y)
    shapes = []
    for slot_x in x_slots:
        for slot_y in y_slots:
            x, y = slot_x, slot_y
            owner_x = min(max(x, x_coords[0]), x_coords[-1])
            owner_y = min(max(y, y_coords[0]), y_coords[-1])
            _, _, sx, sy, owner = matrix[owner_x, owner_y]
            is_dummy = (x, y) not in matrix
            outside_x, outside_y = x != owner_x, y != owner_y
            if is_dummy and policy["geometry"] == "edge-mos" and not policy.get("replica"):
                # A long-channel side replica can be required to preserve
                # diffusion spacing at fixed gate pitch. Corners remain reduced.
                if not (outside_x != outside_y and (outside_y if turned else outside_x)
                        and owner in profile.get("side_replica_roles", [])):
                    sx, sy = edge_dimensions(sx, sy, outside_x, outside_y, turned, minimum)
            if is_dummy and policy["geometry"] == "minimum":
                sx, sy = minimum["l_um"], minimum["w_um"]
                if turned:
                    sx, sy = sy, sx
            l_um, w_um = (sy, sx) if turned else (sx, sy)
            extra_x, extra_y = profile["primitive_overhang_um"]
            if turned:
                extra_x, extra_y = extra_y, extra_x
            if policy["geometry"] == "edge-mos":
                measured = policy["primitive_extents_um"]
                ax, ay = matrix[owner_x, owner_y][2:4]
                active_l, active_w = (ay, ax) if turned else (ax, ay)
                active_half = measured[primitive_key(profile["model"], active_w, active_l)]
                half = measured[primitive_key(profile["model"], w_um, l_um)]
                if turned:
                    half, active_half = half[::-1], active_half[::-1]
                extra_x, extra_y = half[0] - sx/2, half[1] - sy/2
                # Preserve gate pitch along L. Across native rows, preserve
                # the active-template contacted-envelope gap as W shrinks.
                if (outside_x if turned else outside_y):
                    axis = 0 if turned else 1
                    step = active_half[axis] - half[axis]
                    if turned:
                        x += step if x < owner_x else -step
                    else:
                        y += step if y < owner_y else -step
            shapes.append((x, y, sx, sy, owner, is_dummy, extra_x, extra_y, w_um, l_um))

    limits = [
        (min(s[axis] - s[axis + 2]/2 - s[axis + 6] for s in shapes),
         max(s[axis] + s[axis + 2]/2 + s[axis + 6] for s in shapes))
        for axis in (0, 1)
    ]
    guard = sum(ring["radial_budget_um"] for ring in profile["rings"])
    access = profile["access_margin_um"]
    if turned:
        access = access[::-1]
    core_w, core_h = (hi - lo for lo, hi in limits)
    dx, dy = (guard + pad - lo for (lo, _), pad in zip(limits, access))
    size = [round(hi - lo + 2 * (guard + pad), 3) for (lo, hi), pad in zip(limits, access)]
    ring_boxes = []
    accumulated = 0
    for ring in profile["rings"]:
        reach = accumulated + ring["centerline_offset_um"]
        ring_boxes.append(dict(ring, box=[
            round(access[0] + guard - reach, 3), round(access[1] + guard - reach, 3),
            round(core_w + 2 * reach, 3), round(core_h + 2 * reach, 3)
        ]))
        accumulated += ring["radial_budget_um"]
    details = []
    for x, y, sx, sy, owner, is_dummy, extra_x, extra_y, w_um, l_um in shapes:
        if is_dummy:
            details.append({
                "id": f"D{len(details)+1:02d}", "adjacent_role": owner,
                "center_um": [round(x + dx, 3), round(y + dy, 3)],
                "w_um": w_um, "l_um": l_um, "orientation": "R90" if turned else "R0",
                "electrical": policy["geometry"] != "poly",
                **({"contacted_size_xy_um": [round(2*(sx/2+extra_x), 3),
                                              round(2*(sy/2+extra_y), 3)]}
                   if policy["geometry"] == "edge-mos" else {}),
            })
    # Re-anchor the estimated M3/M4 portals to the enlarged block boundary.
    new_access = {}
    for net, xy in option.get("access", {}).items():
        coords = []
        for v, old, new, shift in zip(xy, option["size"], size, (dx, dy)):
            if v <= 1.8:
                coords.append(v)
            elif old - v <= 1.8:
                coords.append(new - (old - v))
            else:
                coords.append(v + shift)
        new_access[net] = [round(value, 3) for value in coords]
    # Ring reach is a geometric proxy. Check the nearest continuous ring for
    # every active and proposed extracted device in each required body domain.
    reaches = {}
    for ring in ring_boxes:
        x0, y0, rw, rh = ring["box"]
        reaches[ring["net"]] = round(max(
            min(x + dx - x0, x0 + rw - x - dx, y + dy - y0, y0 + rh - y - dy)
            for x, y, _, _, _, is_dummy, *_ in shapes if not is_dummy or policy["geometry"] != "poly"
        ), 3)
    return dict(
        option, size=size, access=new_access,
        sites=[[round(x + dx, 3), round(y + dy, 3), sx, sy, "D" if is_dummy else owner]
               for x, y, sx, sy, owner, is_dummy, *_ in shapes],
        structure={
            "dummy_placement": policy["placement"], "active_matrix": [rows, cols], "outer_matrix": [len(y_slots), len(x_slots)],
            "dummy_count": len(details), "dummies": details,
            "model": profile["model"], "dummy_dgsb": [profile["body_net"]] * 4,
            "guard_area_um2": round((core_w + 2*guard)*(core_h + 2*guard) - core_w*core_h, 3),
            "access_area_um2": round(size[0]*size[1] - (core_w + 2*guard)*(core_h + 2*guard), 3),
            "rings": ring_boxes, "max_center_to_ring_um": reaches,
            **({"shared_nwell": next(
                (dict(net=ring["net"], box=[round(rx-e, 3), round(ry-e, 3),
                                            round(rw+2*e, 3), round(rh+2*e, 3)])
                 for ring in ring_boxes if ring["kind"] == "N+ well"
                 for rx, ry, rw, rh in [ring["box"]]
                 for e in [ring["radial_budget_um"]-ring["centerline_offset_um"]]), None)}
               if policy["geometry"] == "edge-mos" else {}),
            "internal_tap_count": 0,
            "tap_screen": "review" if max(reaches.values()) > profile["ring_reach_screen_um"] else "within planning screen",
        },
    )


def with_substrate_contacts(option, spec):
    """Reserve side access for two grounded contact arrays outside a passive block."""
    w, h = option["size"]
    half = spec["width_add_um"] / 2
    cw, ch = spec["contact_box_um"]
    contacts = [[half/2, h*.25, cw, ch],
                [w + 1.5*half, h*.75, cw, ch]]
    return dict(option, size=[round(w + 2*half, 3), h],
                access=dict({net: [x + half, y] for net, (x, y) in option["access"].items()},
                            **{spec["net"]: [w/2 + half, h/2]}),
                sites=[[x + half, y, sx, sy, name] for x, y, sx, sy, name in option["sites"]],
                local_substrate_contacts={"net": spec["net"], "boxes": contacts,
                                          "access_area_um2": round(2*half*h, 3)})
