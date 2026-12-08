"""Check normalized painted rectangles or floorplan reservations against IP intent."""

import argparse
import json
from pathlib import Path


def limits(floorplan):
    mode = floorplan["mode"]
    if mode == "free":
        axes = [None, None]
    elif mode == "maximum":
        axes = floorplan["maximum_um"]
        if len(axes) != 2 or all(axis is None for axis in axes):
            raise ValueError("Specify maximum width and/or height")
    elif mode == "fixed":
        axes = floorplan["dimensions_um"]
        if len(axes) != 2 or any(axis is None for axis in axes):
            raise ValueError("Fixed mode requires width and height")
    else:
        raise ValueError(f"Unknown floorplan mode {mode}")
    if any(v is not None and v <= 0 for v in axes):
        raise ValueError("Envelope dimensions must be positive")
    return tuple(float("inf") if v is None else v for v in axes)


def envelope(floorplan, occupied):
    upper = limits(floorplan)
    if any(value > cap + 1e-8 for value, cap in zip(occupied, upper)):
        raise ValueError("Placement exceeds the floorplan envelope")
    return upper if floorplan["mode"] == "fixed" else tuple(occupied)


def inflate(box, clearance):
    x, y, w, h = box
    return [x-clearance, y-clearance, w+2*clearance, h+2*clearance]


def intersects(a, b):
    return all(a[i] < b[i]+b[i+2]-1e-8 and b[i] < a[i]+a[i+2]-1e-8 for i in (0, 1))


def contains(outer, inner):
    return all(outer[i]-1e-8 <= inner[i] and
               inner[i]+inner[i+2] <= outer[i]+outer[i+2]+1e-8 for i in (0, 1))


def capacitor_keepout(name, kind, shapes, origin, clearance, protected_layers):
    """Project actual routing/primitive shapes above and below the capacitor."""
    if kind not in {"MIM", "MOM"} or not shapes or clearance < 0:
        raise ValueError(f"Invalid capacitor source geometry for {name}")
    x, y = origin
    by_layer = {layer: [(x+a, y+b, w, h) for a,b,w,h in boxes]
                for layer, boxes in sorted(shapes.items()) if boxes}
    boxes = [b for rects in by_layer.values() for b in rects]
    lo_x, lo_y = (min(b[i] for b in boxes) for i in (0, 1))
    hi_x, hi_y = (max(b[i]+b[i+2] for b in boxes) for i in (0, 1))
    footprint = [lo_x, lo_y, hi_x-lo_x, hi_y-lo_y]
    return {"id":name, "kind":kind, "occupied_geometry":by_layer, "footprint":footprint,
            "box":inflate(footprint, clearance), "protected_layers":protected_layers}


def check(policy, geometry):
    errors = []
    supplies = set(geometry["supply_nets"])
    exception_list = geometry.get("exceptions", [])
    exceptions = {record["id"]: record for record in exception_list}
    if len(exceptions) != len(exception_list):
        errors.append("Duplicate exception ID")
    capacitors = geometry.get("capacitors", [])
    caps = {cap["id"]: cap for cap in capacitors}
    for item in exception_list:
        purpose = item["purpose"]
        if (not item.get("reason", "").strip() or not item.get("evidence", "").strip()
                or purpose not in policy["exception_purposes"]):
            errors.append(f"{item['id']}: incomplete exception")
        if purpose in {"capacitor_terminal", "shield"} and item.get("capacitor") not in caps:
            errors.append(f"{item['id']}: capacitor exception must name an observed capacitor")
        if purpose == "capacitor_terminal":
            cap = caps.get(item.get("capacitor"), {})
            if cap.get("terminal_nets", {}).get(item.get("terminal")) != item["net"]:
                errors.append(f"{item['id']}: net does not match the observed capacitor terminal")
        if purpose == "shield" and not item.get("approved", False):
            errors.append(f"{item['id']}: shielding requires explicit approval")
        if purpose == "supply_transition" and item["net"] not in supplies:
            errors.append(f"{item['id']}: supply transition on non-supply net")
    # A rectangle's long axis defines orientation. Square landings on
    # supply-only metals require a bounded supply_transition exception.
    for shape in geometry["shapes"]:
        name, net, layer, box = (shape[key] for key in ("id", "net", "layer", "box"))
        if len(box) != 4 or min(box[2:]) <= 0:
            errors.append(f"{name}: invalid rectangle")
            continue
        if "envelope" in geometry and not contains(geometry["envelope"], box):
            errors.append(f"{name}: outside IP envelope")
        exc = exceptions.get(shape.get("exception"))
        allowed = exc and (layer in exc["layers"] and net == exc["net"] and
                           contains(exc["window"], box))
        if shape.get("exception") and not allowed:
            errors.append(f"{name}: exception outside scope or unknown")
        if layer == policy["device_local_layer"]:
            if shape["kind"] != "device_local" and not allowed:
                errors.append(f"{name}: LI reserved for device-local access")
        elif layer in policy["supply_layers"]:
            dimension = box[2]-box[3]
            direction = "horizontal" if dimension > 1e-8 else "vertical" if dimension < -1e-8 else "landing"
            if not (allowed or (net in supplies and direction == policy["supply_layers"][layer])):
                errors.append(f"{name}: {layer} requires a {policy['supply_layers'][layer]} supply conductor or scoped exception")
        elif layer in policy["integration_layers"]:
            if not (allowed and exc["purpose"] == "integration"):
                errors.append(f"{name}: {layer} requires a top-level integration exception")
        elif layer not in policy["general_layers"] and not allowed:
            errors.append(f"{name}: unsupported routing layer {layer}")
        for cap in capacitors:
            if layer in cap["protected_layers"] and intersects(box, cap["box"]):
                if not (allowed and exc.get("capacitor") == cap["id"]
                        and exc["purpose"] in {"capacitor_terminal", "shield", "device_metallization"}):
                    errors.append(f"{name}: intersects {cap['id']} keep-out on {layer}")
    for region in geometry.get("restricted_regions", []):
        for shape in geometry["shapes"]:
            if (shape["layer"] in region["layers"] and shape["net"] not in region["allowed_nets"]
                    and intersects(shape["box"], region["box"])):
                errors.append(f"{shape['id']}: intrudes into {region['id']}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("geometry", type=Path)
    args = parser.parse_args()
    errors = check(json.loads(args.policy.read_text()), json.loads(args.geometry.read_text()))
    print("\n".join(errors) if errors else "Designer geometry checks passed")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
