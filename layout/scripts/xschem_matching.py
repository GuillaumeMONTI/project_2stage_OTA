"""Reconcile Xschem graphical matching intent with a persistent design register."""

import argparse
from collections import defaultdict
from decimal import Decimal
from functools import reduce
from hashlib import sha256
import json
from itertools import combinations
from math import gcd
from pathlib import Path
import re
import shlex
from shutil import copyfile
import tempfile
from textwrap import fill

from schematic_input import ROOT, SCHEMATIC, export_ota, inventory


RECORD = re.compile(r"(?m)^[ \t]*([A-Zv\[\]])(?:[ \t]|$)")
ANNOTATION = re.compile(r"^MATCH\s+([A-Za-z][\w-]*)\s*\|\s*"
                        r"(HIGH MATCHING|TO BE MATCHED|RATIO MATCHING|FUNCTIONAL)"
                        r"(?:\s*\|\s*ratio=([1-9]\d*(?::[1-9]\d*)*))?"
                        r"(?:\s*\|\s*(.+))?$", re.DOTALL)


def fields(text, start):
    """Read one record, allowing balanced braced fields to span lines."""
    result = []
    pos = start
    while pos < len(text) and text[pos] not in "\r\n":
        if text[pos] in " \t":
            pos += 1
            continue
        if text[pos] != "{":
            match = re.match(r"[^\s]+", text[pos:])
            result.append(match[0])
            pos += len(match[0])
            continue
        depth = 1
        begin = pos = pos + 1
        while pos < len(text) and depth:
            char = text[pos]
            if char == "\\":
                pos += 2
                continue
            depth += int(char == "{") - int(char == "}")
            pos += 1
        if depth:
            raise ValueError("Unclosed Xschem braced field")
        result.append(text[begin:pos-1])
    return result, pos


def records(text):
    pos = 0
    while match := RECORD.search(text, pos):
        tag = match[1]
        if tag in {"[", "]"}:
            raise ValueError("Embedded symbol records require a qualified parser extension")
        data, pos = fields(text, match.end())
        yield tag, data
        pos += 1


def properties(data):
    return dict(token.split("=", 1) for token in shlex.split(data) if "=" in token)


def inside(box, point, strict=True):
    return all(a < v < b if strict else a <= v <= b for a,b,v in zip(box[:2],box[2:],point))


def parse(schematic):
    if not re.search(r"(?m)^v \{[^\n]*\bfile_version=1\.3(?:\s|\})", schematic):
        raise ValueError("This parser is qualified for Xschem file format 1.3")
    instances, boxes, comments = {}, {}, {}
    for kind, data in records(schematic):
        if kind == "C":
            attrs = properties(data[5])
            name = attrs.get("name")
            if name:
                if name in instances:
                    raise ValueError(f"Duplicate schematic instance {name}")
                instances[name] = (data[0], tuple(map(Decimal,data[1:3])), attrs)
        if kind == "B":
            annotation = properties(data[5]).get("match_id")
            if annotation:
                if annotation in boxes or data[0] != "4":
                    raise ValueError(f"{annotation}: duplicate rectangle or invalid annotation layer")
                x,y,u,v = map(Decimal,data[1:5])
                if x==u or y==v:
                    raise ValueError(f"{annotation}: zero-area rectangle")
                boxes[annotation] = (min(x,u),min(y,v),max(x,u),max(y,v))
        if kind == "T" and (data[0].startswith("MATCH ") or data[0]=="MATCH"):
            line = ANNOTATION.fullmatch(data[0].strip())
            if not line:
                raise ValueError(f"Malformed matching comment: {data[0]}")
            name, priority, ratio, notes = line.groups()
            if name in comments:
                raise ValueError(f"{name}: duplicate comment")
            comments[name] = {"priority":priority,"ratio":list(map(int,ratio.split(":"))) if ratio else None,
                              "notes":" ".join(notes.split()) if notes else None,
                              "anchor":tuple(map(Decimal,data[1:3]))}
    return instances,boxes,comments


def reconcile(schematic, ports, devices, stored):
    if stored["version"] != 1:
        raise ValueError("Unsupported matching constraint version")
    instances, boxes, comments = parse(schematic)
    expected = stored["groups"]
    if boxes.keys() != comments.keys() or boxes.keys() != expected.keys():
        raise ValueError(f"Matching IDs differ: rectangles {sorted(boxes)}, comments "
                         f"{sorted(comments)}, stored {sorted(expected)}")
    if set(devices)-instances.keys():
        raise ValueError(f"Exported instances missing from schematic: {sorted(set(devices)-instances.keys())}")
    for (a,x),(b,y) in combinations(boxes.items(),2):
        if all(x[i]<y[i+2] and y[i]<x[i+2] for i in (0,1)):
            raise ValueError(f"Overlapping matching rectangles {a} and {b}")
    seen = set()
    groups = {}
    for name,spec in expected.items():
        mem = spec["members"]
        box, comment = boxes[name], comments[name]
        if len(set(mem)) != len(mem) or set(mem)&seen:
            raise ValueError(f"{name}: duplicate or shared stored membership")
        if set(mem)-devices.keys():
            raise ValueError(f"{name}: stored instances missing from netlist: {sorted(set(mem)-devices.keys())}")
        seen.update(mem)
        if not inside(box,comment["anchor"]):
            raise ValueError(f"{name}: comment anchor must be inside its rectangle")
        for dev in devices:
            center = instances[dev][1]
            if inside(box,center,strict=False) and not inside(box,center):
                raise ValueError(f"{name}: ambiguous boundary membership for {dev}")
        actual = {dev for dev in devices if inside(box,instances[dev][1])}
        if set(mem) != actual:
            raise ValueError(f"{name}: graphical membership differs from stored membership "
                             f"(missing {sorted(set(mem)-actual)}, extra {sorted(actual-set(mem))})")
        priority, ratio = spec["priority"], spec.get("ratio")
        if (priority,ratio) != (comment["priority"],comment["ratio"]):
            raise ValueError(f"{name}: graphical priority or ratio differs from stored intent")
        if comment["notes"] != ("; ".join(spec.get("requirements", [])) or None):
            raise ValueError(f"{name}: graphical requirements differ from stored intent")
        if len(mem) < (1 if priority == "FUNCTIONAL" else 2):
            raise ValueError(f"{name}: insufficient members")
        if ratio and (len(ratio)!=len(mem) or any(type(n) is not int or n<1 for n in ratio)):
            raise ValueError(f"{name}: invalid ratio")
        models = {devices[dev]["model"] for dev in mem}
        if priority != "FUNCTIONAL" and len(models) != 1:
            raise ValueError(f"{name}: inconsistent device types {sorted(models)}")
        detail = {}
        for dev in mem:
            sym, pt, attrs = instances[dev]
            model_name = devices[dev]["model"].split("__")[-1]
            if Path(sym).stem != model_name:
                raise ValueError(f"{dev}: schematic symbol disagrees with exported model")
            declared = {k:attrs[k] for k in ("W","L","nf","mult","MF") if k in attrs}
            exported = devices[dev]["parameters"]
            for key, value in declared.items():
                if key.lower() in exported and Decimal(value) != Decimal(exported[key.lower()]):
                    raise ValueError(f"{dev}: schematic {key} disagrees with exported value")
            detail[dev] = dict(devices[dev], symbol=sym, anchor=list(map(float,pt)),
                               schematic_parameters=declared)
        groups[name] = dict(spec, rectangle=list(map(float,box)), instances=detail)
    return {"version":1,"ports":ports,"groups":groups,"unassigned":sorted(set(devices)-seen)}


def mos_key(item):
    p = item["parameters"]
    return (item["model"], *(Decimal(p[k]) for k in ("w","l","nf")))


def unit_ratio(items):
    counts = []
    for item in items:
        props = item["parameters"]
        units = Decimal(props.get("mult", props.get("m", 1)))
        if units < 1 or units != int(units) or Decimal(props.get("m", units)) != units:
            raise ValueError(f"Ambiguous MOS multiplicity: {props}")
        counts.append(int(units))
    divisor = reduce(gcd,counts)
    return [value//divisor for value in counts]


def proposals(devices, manifest):
    """Deliberately narrow pre-LLM recognizer. Results never update the manifest."""
    mos = {n:i for n,i in devices.items() if re.search(r"__(n|p)fet_", i["model"]) and len(i["nets"])==4}
    mirror_keys = defaultdict(list)
    candidates = []
    for name,item in mos.items():
        _,g,s,b = item["nets"]
        mirror_keys[(mos_key(item),g,s,b)].append(name)
    for members in mirror_keys.values():
        diode = [n for n in members if mos[n]["nets"][0]==mos[n]["nets"][1]]
        if len(members)<2 or len(diode)!=1:
            continue
        names = diode+sorted(set(members)-set(diode))
        candidates.append((names,"current mirror","one diode reference, common gate/source/bulk and unit geometry",
                           "high","Mirror systematic gradients and branch access",
                           ["equal orientations","ratio-aware placement","balanced source/body access"],
                           "Drain voltages, loading and cascoding can affect realized current ratios."))
    ports = set(manifest["ports"])
    for (a,x),(b,y) in combinations(mos.items(),2):
        xd,xg,xs,xb = x["nets"]
        yd,yg,ys,yb = y["nets"]
        if (mos_key(x)==mos_key(y) and unit_ratio([x,y])==[1,1]
            and xs==ys and xb==yb and xs not in ports and
            xg in ports and yg in ports and xg!=yg and len({xd,yd,xg,yg})==4):
            candidates.append(([a,b],"differential pair","shared non-port source/bulk, separate input gates and drains, equal units",
                               "high","Reduce differential input offset and systematic gradients",
                               ["common centroid","matched gate access","shared source/body access"],
                               "The heuristic assumes separate top-level input gates and cannot establish signal roles."))
    reports = []
    for names,topology,evidence,confidence,reason,physical,ambiguity in candidates:
        ratio = unit_ratio([mos[n] for n in names])
        matches, conflicts = [], []
        for label,spec in manifest["groups"].items():
            if set(names)==set(spec["members"]) and spec["priority"]!="FUNCTIONAL":
                expected = spec.get("ratio")
                if expected and unit_ratio_from_values(expected) != unit_ratio_from_values(
                        [dict(zip(names,ratio))[n] for n in spec["members"]]):
                    conflicts.append(label)
                else:
                    matches.append(label)
            elif set(names)&set(spec["members"]):
                conflicts.append(label)
        reports.append({"members":names,"topology":topology,"ratio":ratio,
                        "evidence":evidence,"confidence":confidence,"reason":reason,
                        "proposed_physical_constraints":physical,"ambiguities":ambiguity,
                        "agrees_with":matches,"conflicts_with":conflicts,
                        "status":"conflict" if conflicts else "corroborated" if matches else "designer review required"})
    confirmed = {label for report in reports for label in report["agrees_with"]}
    return {"status":"proposals only","proposals":reports,
            "designer_groups_without_corroboration":[name for name,spec in manifest["groups"].items()
                if spec["priority"]!="FUNCTIONAL" and name not in confirmed]}


def unit_ratio_from_values(values):
    factor = reduce(gcd,values)
    return [v//factor for v in values]


def write_proposed_schematic(source, stored):
    annotations = []
    for name,spec in stored["groups"].items():
        x,y,u,v = spec["proposed_box"]
        label = f'MATCH {name}\n| {spec["priority"]}'
        if "ratio" in spec:
            label += " | ratio="+":".join(map(str,spec["ratio"]))
        if spec.get("requirements"):
            width = max(24,min(72,int((u-x)/5)))
            label += "\n| "+fill("; ".join(spec["requirements"]),width=width)
        annotations.extend([f"B 4 {x} {y} {u} {v} {{match_id={name}}}",
                            f"T {{{label}}} {x+5} {y+5} 0 0 0.18 0.18 {{}}"])
    return source.rstrip()+"\n"+"\n".join(annotations)+"\n"


def canonical_export(path):
    # Xschem embeds only the absolute source path in this known banner.
    return "\n".join(line for line in path.read_text().splitlines() if not line.startswith("** sch_path: "))


def check_and_write(schematic, spice, stored, output):
    ports, devices = inventory(spice)
    result = reconcile(schematic.read_text(),ports,devices,stored)
    result["topology_comparison"] = proposals(devices,result)
    result["schematic_sha256"] = sha256(schematic.read_bytes()).hexdigest()
    result["functional_export_sha256"] = sha256(canonical_export(spice).encode()).hexdigest()
    output.write_text(json.dumps(result,indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("constraints",type=Path)
    parser.add_argument("--schematic",type=Path)
    parser.add_argument("--spice",type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--propose-ota",action="store_true")
    args = parser.parse_args()
    stored = json.loads(args.constraints.read_text())
    if not args.propose_ota:
        if not all((args.schematic,args.spice,args.output)):
            parser.error("Provide --schematic, --spice and --output, or use --propose-ota")
        check_and_write(args.schematic,args.spice,stored,args.output)
        return
    root = ROOT/"work/layout/matching"
    root.mkdir(exist_ok=True,parents=True)
    run = Path(tempfile.mkdtemp(prefix="ota-",dir=root))
    before = run/"baseline"
    after = run/"annotated"
    before.mkdir()
    after.mkdir()
    source = after/SCHEMATIC.name
    source.write_text(write_proposed_schematic(SCHEMATIC.read_text(),stored))
    # Xschem derives standalone pin order from the sibling symbol.
    copyfile(SCHEMATIC.with_suffix(".sym"),source.with_suffix(".sym"))
    ref = export_ota(before)
    annotated = export_ota(after,source)
    if canonical_export(ref)!=canonical_export(annotated):
        raise ValueError(f"Annotation altered functional SPICE. Inspect {run}")
    check_and_write(source,annotated,stored,run/"matching_manifest.json")
    print(run)


if __name__=="__main__":
    main()
