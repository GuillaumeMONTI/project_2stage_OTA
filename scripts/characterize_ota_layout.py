"""Nominal OTA characterization and controlled diagnostic bench generation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess

from spice_consistency import assert_consistent, subcircuit

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "work/layout/ota_approved_implementation/route-16s5hakz"
PEX = ROUTE / "pex-diagnostic"
REF = ROOT / "work/ota-passive-evaluation/run-rf2hom6x"
PLAN = ROUTE.parent / "placement-3do6t1iz"
PINS = "VDD ibias_500nA Vout Vin_P Vin_N GND"
CELL = "ota_2stage_transistor"
LIBRARY = "/foss/pdks/sky130A/libs.tech/ngspice/sky130.lib.spice"
RUN = ROOT / os.environ.get("OTA_NOMINAL_RUN", "work/post-layout/nominal-current")
MONITOR = ROOT / "layout/scripts/workflow_progress.py"
NETS = ("out_s1", "vdiode_n", "Vin_P", "Vin_N", "VCM", "ibias_500nA", "Vout", "net1", "VDD", "GND")


def read(path):
    return path.read_text()


def block(path):
    source = read(path)
    match = re.search(rf"(?ims)^\.subckt {CELL} ([^\n]*)\n(.*?)^\.ends[^\n]*", source)
    if not match or match[1].lower().split() != PINS.lower().split():
        raise ValueError(f"Pin order mismatch in {path}")
    return match[2].strip().splitlines()


def normalized_schematic(path):
    text = read(path)
    pins, rows = subcircuit(text, CELL)
    if [pin.lower() for pin in pins] != PINS.lower().split():
        raise ValueError(f"Pin order mismatch in {path}")
    if len(rows) != 10 or any(not row.lower().startswith("x") for row in rows):
        raise ValueError(f"Unexpected schematic content in {path}")
    normalized = f".subckt {CELL} {PINS}\n" + "\n".join(rows) + f"\n.ends {CELL}\n"
    assert_consistent(text, normalized, CELL)
    return rows


def family(node):
    return node.lower().split(".")[0]


def diagnostic(rows, scale=1, extra=0):
    """Reconnect physical endpoints on a copy of the RC core."""
    mesh = json.loads(read(ROUTE / "diagnostic_metal_rc_10nm.json"))
    points = mesh["Vout"]["terminal_positions_um"]
    placement = json.loads(read(PLAN / "placement.json"))["devices"]
    records = {}
    for line in read(PEX / f"{CELL}.res.ext").splitlines():
        if line.startswith("device msubckt") and '"Vout"' in line:
            tokens = shlex.split(line)
            b, g, s, d = (tokens[index] for index in (7, 8, 11, 14))
            xy = tuple(int(value) * .005 for value in tokens[3:5])
            candidates = [p for p in placement if p["instance"] in {"PTAIL_2", "NLOAD_2"}
                          and abs(p["center_grid"][0] * .005 - xy[0]) < p["l_um"]
                          and abs(p["center_grid"][1] * .005 - xy[1]) <= p["w_um"]/2 + .01]
            if len(candidates) != 1:
                raise ValueError(f"Cannot locate extracted output channel: {line}")
            p = candidates[0]
            x = p["center_grid"][0]*.005
            matching = [name for name, (_, px, py) in points.items()
                        if name.startswith(p["instance"]) and abs(px-x) < 3
                        and abs(py-p["center_grid"][1]*.005) < .75]
            if len(matching) != 1:
                raise ValueError(f"Cannot identify Vout mesh terminal: {matching}")
            records[(d, g, s, b)] = matching[0]
    edited, mapping = [], {}
    for line in rows:
        words = line.split()
        if line.startswith("X") and tuple(words[1:5]) in records:
            name = records.pop(tuple(words[1:5]))
            words[words.index("Vout")] = "d_" + name
            mapping[words[0]] = name
        elif line.startswith("X") and "res_xhigh_po_0p35" in line:
            assert words[1:3] == ["Vout", "net1"]
            words[1] = "d_RMILLER_M1"
        elif line.startswith("X") and "cap_mim_m3_1" in line:
            assert words[2] == "net1"
            words[2] = "d_CMILLER_plate"
        edited.append(" ".join(words))
    if records or len(mapping) != 8:
        raise ValueError(f"Incomplete terminal mapping: {records}, {mapping}")
    labels = [name for name in points if name != "Vout_pin"]
    edited += ["Xmesh_out " + " ".join(
        ("mesh_" if extra else "d_") + n for n in labels) + " Vout diagnostic_Vout",
               "Xmesh_miller net1 " + ("mesh_CMILLER_plate" if extra else "d_CMILLER_plate") + " diagnostic_net1"]
    if extra:
        for i, n in enumerate([*labels, "CMILLER_plate"]):
            edited.append(f"Raccess{i} mesh_{n} d_{n} {extra}")
    network = []
    for line in read(ROUTE / "diagnostic_metal_r_10nm.spice").splitlines():
        if line.startswith("R"):
            name, a, b, resistance = line.split()
            line = f"{name} {a} {b} {float(resistance)*scale:.12g}"
        network.append(line)
    return edited, "\n".join(network), mapping


def without_caps(rows, node=None, mutual=False):
    result = []
    for line in rows:
        words = line.split()
        if line.startswith("C"):
            ends = {family(x) for x in words[1:3]}
            if (mutual and ends == {"vin_p", "vin_n"}) or (node and node.lower() in ends):
                continue
        result.append(line)
    return result


def mutual_scaled(rows, fraction):
    edited=[]
    for line in rows:
        words=line.split()
        if line.startswith("C") and {family(x) for x in words[1:3]} == {"vin_p", "vin_n"}:
            match = re.fullmatch(r"([0-9.eE+-]+)([a-z]*)",words[3],re.I)
            words[3] = f"{float(match[1])*fraction:.12g}{match[2]}"
            line = " ".join(words)
        edited.append(line)
    return edited



def short_resistors(rows, nodes):
    """Collapse only within-family resistors by aliasing endpoints on a diagnostic copy."""
    aliases = {}
    def root(node):
        while node in aliases:
            node = aliases[node]
        return node
    kept = []
    for line in rows:
        words = line.split()
        if line.startswith("R") and family(words[1]) == family(words[2]) and family(words[1]) in nodes:
            a, b = map(root, words[1:3])
            if a != b:
                if "." not in b:
                    a, b = b, a
                aliases[b] = a
            continue
        kept.append(line)
    rewritten = []
    for line in kept:
        words = line.split()
        count = (next((i-1 for i,w in enumerate(words) if "sky130_fd_pr__" in w), 0)
                 if line.startswith("X") else 2 if line.startswith(("R", "C")) else 0)
        words[1:1+count] = [root(n) for n in words[1:1+count]]
        if line.startswith(("R", "C")) and words[1] == words[2]:
            continue
        rewritten.append(" ".join(words))
    return rewritten


def setup(destination):
    a = REF / "testbenches/tb_ota_2stage_ac.spice"
    b = REF / "revised/ota_2stage_transistor.spice"
    sources = {"A":a, "B":b, "C":PEX/"devices_only.spice", "D":PEX/"coupling_only.spice",
               "E":PEX/"distributed_rc.spice", "B_dummy":ROUTE/"reference_with_dummies.spice"}
    rows = {name:(normalized_schematic(path) if name in {"A","B"} else block(path)) for name,path in sources.items()}
    for name in ("C","D","E","B_dummy"):
        assert sum(line.startswith("X") for line in rows[name]) == 90
    for name in ("A","B"):
        assert sum(line.startswith(("X","x")) for line in rows[name]) == 10
    from collections import Counter
    def signature(lines):
        result = Counter()
        for line in lines:
            words = line.lower().split()
            if not words or not words[0].startswith("x"):
                continue
            idx = next(i for i, word in enumerate(words) if word.startswith("sky130_fd_pr__"))
            model = words[idx]
            pins = [family(n) for n in words[1:idx]]
            if "fet_01v8" in model:
                d, g, source, body = pins
                pins = [*sorted((d, source)), g, body]
            properties = dict(word.split("=", 1) for word in words[idx+1:] if "=" in word)
            result[(model, tuple(pins), float(properties.get("w",0)), float(properties["l"]))] += int(
                properties.get("mult",properties.get("m",1)))
        return result
    expected = signature(rows["B_dummy"])
    for name in ("C","D","E"):
        if signature(rows[name]) != expected:
            raise ValueError(f"{name} disagrees with audited Reference B unit connectivity/properties")
    for name in ("A","B"):
        functional = [row for row in rows[name] if "fet_01v8" in row]
        expected_functional = [row for row in rows["B_dummy"] if "fet_01v8" in row and not row.upper().startswith("XDU_")]
        if signature(functional) != signature(expected_functional):
            raise ValueError(f"{name} schematic functional geometry or multiplicity discrepancy")
    if [r.lower().split() for r in rows["A"] if "fet_01v8" in r] != [
            r.lower().split() for r in rows["B"] if "fet_01v8" in r]:
        raise ValueError("Non-passive schematic parameters differ")
    rows["B_dummy"] = rows["B"] + [line for line in rows["B_dummy"] if line.upper().startswith("XDU_")]
    assert len(rows["B_dummy"]) == 62
    network, mapping = {}, {}
    for name, scale, extra in (("F",1,0),("F_half",.5,0),("F_double",2,0),("F_access",1,50)):
        rows[name], network[name], mapping = diagnostic(rows["E"],scale,extra)
    rows["E_no_mutual"] = without_caps(rows["E"], mutual=True)
    rows["E_prior_mutual"] = mutual_scaled(rows["E"],6.79356/13.1214)
    for supply in ("VDD","GND"):
        rows["noR_"+supply] = short_resistors(rows["E"],{supply.lower()})
    for node in NETS:
        rows["noC_"+node] = without_caps(rows["E"],node)
    for node in ("out_s1","vdiode_n","VCM","inputs","supplies","bias"):
        scope = {"inputs":{"vin_p","vin_n"},"supplies":{"vdd","gnd"},"bias":{"ibias_500na"}}.get(node,{node.lower()})
        rows["noR_"+node] = short_resistors(rows["E"],scope)
    for name, lines in rows.items():
        (destination/f"{name}.spice").write_text(f"* {name} comparison copy\n" +
            network.get(name,"") + f"\n.subckt {CELL} {PINS}\n" + "\n".join(lines)+f"\n.ends {CELL}\n")
    hashes = {name:{"source":str(path.relative_to(ROOT)), "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
              for name,path in sources.items()}
    for name in ("A", "B"):
        assert_consistent(read(sources[name]), read(destination / f"{name}.spice"), CELL)
    deck_hashes = {name: hashlib.sha256((destination / f"{name}.spice").read_bytes()).hexdigest()
                   for name in rows}
    (destination/"source_manifest.json").write_text(json.dumps({"sources":hashes,"deck_sha256":deck_hashes,"pins":PINS,
        "operating_conditions":{"model":LIBRARY,"corner":"tt","temperature_C":27,"VDD_V":1.8,"bias_A":5e-7},
        "diagnostic_Vout_instance_map":mapping,
        "diagnostic_capacitance_handling":"Original E parasitic caps stay on existing node names; no spatial redistribution."},indent=2)+"\n")
    return rows


def bench(directory, variant, load, kind, source_r=0, mode="diff"):
    core = RUN/f"{variant}.spice"
    qualified = RUN.parent / "model-qualification-16s5hakz" / "selected_tt.spice"
    model_line = f'.include "{qualified}"' if qualified.with_suffix(".qualified").exists() else f".lib {LIBRARY} tt"
    basis = f"""OTA {variant} {kind}
{model_line}
.temp 27
.include {core}
Vdd VDD 0 dc 1.8 ac {int(kind=="psrr")}
Ibias ibias_500nA 0 500n
CL Vout 0 {load}p
"""
    controls = ["set wr_singlescale", "set wr_vecnames", "set numdgt=12"]
    if kind == "tf_at_op":
        dc_log = directory/"dc_tf.log"
        match = re.search(r"(?m)^v\(vout\)\s*=\s*(\S+)",read(dc_log))
        if not match:
            raise ValueError(f"No follower operating point in {dc_log}")
        bias = float(match[1])
        basis += f"""X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}
Vin_P Vin_P 0 dc .6
Vin_N Vin_N 0 dc {bias:.13g}
"""
        controls += ["op","print v(Vout)", "tf v(Vout) Vin_P", "print transfer_function"]
    elif kind == "node_dc":
        basis += f"""X1 VDD ibias_500nA Vout Vin_P Vout 0 {CELL}
Vin_P Vin_P 0 dc .6
"""
        controls.append("op")
        pins = set(PINS.lower().split())
        observed = set()
        for row in block(core):
            words = row.lower().split()
            if words and words[0].startswith(("x","r","c")):
                count = (next((i-1 for i,w in enumerate(words) if "sky130_fd_pr__" in w),0)
                         if words[0].startswith("x") else 2)
                observed.update(n for n in words[1:1+count] if family(n) in {x.lower() for x in NETS} and n not in pins)
        controls.extend(f"print v(x1.{n})" for n in sorted(observed))
    elif kind == "dc_tf":
        basis += f"""X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}
Vin_P Vin_P 0 dc .6
Rservo Vout Vin_N 1m
Rhold Hold Vin_N 1e15
Vhold Hold 0 0
"""
        controls += ["op","print v(Vout)","print -i(Vdd)",
                     "let follower = v(Vout)", "alter Vhold $&follower",
                     "alter Rhold .001", "alter Rservo 1e15",
                     "tf v(Vout) Vin_P", "print transfer_function"]
    elif kind == "feedback":
        basis += f"""X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}
Vsrc src 0 pulse(.595 .605 5u 1n 1n 10u 20u) ac 1
Rp src Vin_P 100
Rf Vout Vin_N 100
"""
        for r in (100,10_000,100_000):
            controls += [f"alter Rp {r}",f"alter Rf {r}","ac dec 100 1 100Meg",
                         f"wrdata feedback_{r}.dat db(v(Vout)) (180/pi)*cph(v(Vout))",
                         "tran 10n 13u", f"wrdata feedback_tran_{r}.dat v(src) v(Vout)"]
    elif kind in {"open","dc_limit","dc_asymptote"}:
        basis += f"""X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}
Vin_P Vin_P 0 dc .6 ac 1
LDC Vin_N Vout 1G
CAC Vin_N 0 1
"""
        if kind == "dc_asymptote":
            basis = basis.replace("LDC Vin_N Vout 1G","LDC Vin_N Vout 1e15")
        sweep = {"dc_limit":"ac lin 3 0.0001 0.001","dc_asymptote":"ac lin 3 .05 .15"}
        controls += [sweep.get(kind,"ac dec 200 1 100Meg"),
                     "let aol=v(Vout)/(v(Vin_P)-v(Vin_N))",
                     f"wrdata {kind}.dat db(aol) (180/pi)*cph(aol)"]
    elif kind == "modes":
        ph = 180 if mode == "diff" else 0
        basis += f"""X1 VDD ibias_500nA Vout Vin_P Vin_N 0 {CELL}
Vsrcp srcp 0 dc .6 ac .5
Vsrcn srcn 0 dc 0 ac .5 {ph}
Rsrcp srcp Vin_P {source_r}
Rsrcn srcn Vin_N {source_r}
LDC servo Vout 1G
CAC servo 0 1
Bdrive refn 0 v=v(srcn)+v(servo)
Vprobe refn srcn_drive 0
"""
        basis = basis.replace("Rsrcn srcn Vin_N","Rsrcn srcn_drive Vin_N")
        for resistance in (100,10_000,100_000):
            for excitation, phase in (("diff",180),("common",0)):
                controls += [f"alter Rsrcp {resistance}", f"alter Rsrcn {resistance}",
                             f"alter @Vsrcn[acphase] = {phase}", "ac dec 100 1 100Meg",
                             f"wrdata modes_{resistance}_{excitation}.dat v(Vout) v(Vin_P) v(Vin_N) i(Vsrcp) i(Vprobe)"]
    else:
        basis += f"X1 VDD ibias_500nA Vout Vin_P Vout 0 {CELL}\n"
        if kind in {"closed","transient"}:
            basis += """Vsignal src 0 dc .6 ac 1
Vstep large 0 pulse(0 .3 5u 1n 1n 10u 20u)
Vsmall small 0 pulse(0 .01 5u 1n 1n 10u 20u)
Vbigsel bigsel 0 0
Vsmallsel smallsel 0 0
Bdrive Vin_P 0 v=v(src)+v(bigsel)*v(large)+v(smallsel)*v(small)
"""
            if kind == "closed":
                controls += ["op", "print v(Vout)", "print -i(Vdd)", "print v(ibias_500nA) v(x1.out_s1) v(x1.vdiode_n) v(x1.vcm) v(x1.net1)"]
                for line in block(core):
                    words = line.lower().split()
                    if not words or not words[0].startswith("x"):
                        continue
                    model = next((w for w in words if "fet_01v8" in w), None)
                    if model:
                        inst = f"@m.x1.{words[0]}.m{model}"
                        controls.append("print " + " ".join(f"{inst}[{p}]" for p in ("id","gm","gds","vgs","vds","vdsat","vth")))
                controls += ["ac dec 200 1 100Meg", "wrdata closed.dat db(v(Vout)) (180/pi)*cph(v(Vout))",
                             "noise v(Vout) Vsignal dec 200 1 1Meg", "setplot noise2", "print onoise_total inoise_total",
                             "setplot noise1", "wrdata noise.dat onoise_spectrum inoise_spectrum",
                             "alter @Vdd[acmag] = 1", "alter @Vsignal[acmag] = 0",
                             "ac dec 200 1 100Meg", "wrdata psrr.dat -db(v(Vout)/v(VDD))"]
            controls += ["alter Vsignal .45", "alter Vbigsel 1", "tran 10n 26u",
                         "wrdata tran.dat v(Vin_P) v(Vout)", "alter Vsignal .595", "alter Vbigsel 0",
                         "alter Vsmallsel 1", "tran 10n 26u", "wrdata settle.dat v(Vin_P) v(Vout)"]
    return basis + "\n.control\n" + "\n".join(controls) + "\nquit\n.endc\n.end\n"


def describe_batch():
    RUN.mkdir(parents=True, exist_ok=True)
    if any(RUN.iterdir()):
        raise ValueError(f"Prepare requires an empty run directory: {RUN}")
    setup(RUN)
    tasks = []
    for load in (2,4):
        for variant in ("A","B","B_dummy","C","D","E","F","F_half","F_double","F_access",
                        "E_no_mutual",*[f"noC_{n}" for n in NETS],
                        *[f"noR_{n}" for n in ("out_s1","vdiode_n","VCM","inputs","supplies","bias")]):
            case = f"{variant}_{load}p"
            tasks.append(dict(stage="ngspice nominal",activity=case,
                command=["/home/guillaume/eda/bin/iic-run","env",f"OTA_NOMINAL_RUN={RUN.relative_to(ROOT)}",
                         "python3","scripts/characterize_ota_layout.py","case",variant,str(load)],
                artifacts=[str((RUN/"cases"/case).relative_to(ROOT))]))
    (RUN/"tasks.json").write_text(json.dumps(tasks,indent=2)+"\n")


def verify_prepared_deck(variant):
    manifest = json.loads(read(RUN / "source_manifest.json"))
    expected = manifest.get("deck_sha256", {}).get(variant)
    actual = hashlib.sha256((RUN / f"{variant}.spice").read_bytes()).hexdigest()
    if expected != actual:
        raise ValueError(f"Unverified {variant} deck. Prepare a new run directory before simulation.")
    for name in ("A", "B"):
        source = manifest["sources"][name]
        original = ROOT / source["source"]
        if hashlib.sha256(original.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(f"Approved input changed: {original}")
        assert_consistent(read(original), read(RUN / f"{name}.spice"), CELL)


def simulate(variant, load, scratch=False, recover=False):
    verify_prepared_deck(variant)
    case = RUN/("smoke-cases" if scratch else "cases")/f"{variant}_{load}p"
    case.mkdir(parents=True, exist_ok=recover)
    main = variant in ("A","B","B_dummy","C","D","E","F")
    probes = [(kind,0,"diff") for kind in (("open","closed") if main else ("open",))]
    if variant in ("B","E","E_no_mutual","E_prior_mutual","F"):
        probes.append(("modes",100,"diff"))
    for kind, r, mode in probes:
        if recover and kind == "closed" and all((case/f"{n}.dat").exists() for n in ("closed","noise","psrr")):
            kind = "transient"
        name = f"{kind}_{r}_{mode}" if r else kind
        circuit = case/f"{name}.spice"
        expected = {"closed":("closed","noise","psrr","tran","settle"),"transient":("tran","settle"),
                    "modes":tuple(f"modes_{r}_{m}" for r in (100,10_000,100_000) for m in ("diff","common"))}
        outputs = [case/f"{n}.dat" for n in expected.get(kind,(kind,))]
        if recover and all(path.is_file() for path in outputs):
            continue
        if recover:
            name += "_retry"
            circuit = case/f"{name}.spice"
        circuit.write_text(bench(case,variant,load,kind,r,mode))
        log = case/f"{name}.log"
        print(f"EDA tool ngspice | {log}",flush=True)
        with log.open("w") as stream:
            result = subprocess.run(["ngspice","-b",circuit.name],cwd=case,stdout=stream,
                                    stderr=subprocess.STDOUT,timeout=240,check=False)
        text = read(log)
        if result.returncode or re.search(r"(?im)^\s*(?:fatal|error):",text) or any(not path.is_file() for path in outputs):
            raise RuntimeError(f"Simulation failed: {log}")



def supplemental(variant, load, kind):
    verify_prepared_deck(variant)
    case = RUN/"supplemental"/f"{variant}_{load}p"
    case.mkdir(parents=True,exist_ok=True)
    deck = case/f"{kind}.spice"
    deck.write_text(bench(case,variant,load,kind))
    log = case/f"{kind}.log"
    print(f"EDA tool ngspice | {log}",flush=True)
    with log.open("w") as stream:
        result = subprocess.run(["ngspice","-b",deck.name],cwd=case,stdout=stream,
                                stderr=subprocess.STDOUT,timeout=240)
    if result.returncode or re.search(r"(?im)^\s*(?:fatal|error):",read(log)):
        raise RuntimeError(f"Simulation failed: {log}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("prepare","case","dc_tf","feedback","node_dc","dc_limit","tf_at_op","dc_asymptote"))
    parser.add_argument("variant",nargs="?")
    parser.add_argument("load",type=int,nargs="?")
    parser.add_argument("--scratch", action="store_true")
    parser.add_argument("--recover", action="store_true")
    args = parser.parse_args()
    if args.action == "prepare":
        describe_batch()
    elif args.action == "case":
        simulate(args.variant,args.load,args.scratch,args.recover)
    else:
        supplemental(args.variant,args.load,args.action)
