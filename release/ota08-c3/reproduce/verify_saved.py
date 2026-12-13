"""Offline Candidate 3 checks and optional explicit derived MC endpoint export."""
from collections import Counter, defaultdict
from contextlib import nullcontext
import argparse
from ast import literal_eval
import csv
import gzip
from hashlib import file_digest
from io import TextIOWrapper
from itertools import product
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import mean, stdev

root=Path(__file__).resolve().parents[1]
q=root/"results/qualification"
axes=((-40,27,125),(1.62,1.8,1.98))
cells=list(product(*axes))
expected={810001+i*1000+j:(t,v,j) for i,(t,v) in enumerate(cells) for j in range(300)}
loads={2,4}
def digest(p):
    with p.open("rb") as f:return file_digest(f,"sha256").hexdigest()
def need(condition,message):
    if not condition:raise ValueError(message)
def read_json(path):return json.loads(path.read_text())
def csv_rows(file):
    return csv.DictReader(gzip.open(file,"rt",newline="") if file.suffix==".gz" else file.open(newline=""))
def headroom(r):
    vd,vs,dsat,ids,gm=(float(r[k]) for k in ("vd","vs","vdsat","id","gm"))
    need(all(map(isfinite,(vd,vs,dsat,ids,gm))) and dsat!=0 and ids>0 and gm>0,"invalid OP")
    drop=vs-vd if "pfet" in r["model"] else vd-vs
    sat=drop-abs(dsat)
    need(drop>=.1 and sat>0 and r["gate"]=="pass","OP failure")
    need(isclose(drop-.1,float(r["floor_margin_V"]),abs_tol=1e-12)
         and isclose(sat,float(r["saturation_margin_V"]),abs_tol=1e-12),"OP margin mismatch")

def check_ops():
    deterministic=defaultdict(set)
    for r in csv_rows(q/"deterministic-device-op.csv"):
        key=r["case"]; unit=r["instance"]
        need(unit not in deterministic[key],"duplicate deterministic OP unit")
        deterministic[key].add(unit); headroom(r)
    need(len(deterministic)==45 and all(len(v)==112 for v in deterministic.values()),"missing deterministic OP")
    mc_ops=defaultdict(set)
    for r in csv_rows(q/"mc-device-op.csv.gz"):
        seed=int(r["seed"])
        need(expected.get(seed)==(int(r["temp_C"]),float(r["vdd_V"]),int(r["index"])),"MC OP identity mismatch")
        unit=r["device"]
        need(unit not in mc_ops[seed],"duplicate MC OP unit")
        mc_ops[seed].add(unit); headroom(r)
    need(set(mc_ops)==set(expected) and all(len(v)==112 for v in mc_ops.values()),"missing MC OP")
    return len(deterministic),sum(map(len,mc_ops.values()))

def endpoint_rows(derived):
    records=csv_rows(q/"mc-evaluations.csv.gz")
    flags=("phase_margin_gate_deg","phase_margin_below_legacy_60_deg","mandatory_endpoint_pass")
    pairs=defaultdict(dict)
    legacy=0
    cm=nullcontext(None) if derived is None else derived.open("xb")
    with cm as stream:
        output=nullcontext(None) if stream is None else TextIOWrapper(
            gzip.GzipFile(filename="",fileobj=stream,mode="wb",mtime=0),encoding="utf-8",newline="")
        with output as target:
            writer=csv.DictWriter(target,fieldnames=[k for k in records.fieldnames if k!="violations"]+
                                  ["legacy_violations",*flags]) if target else None
            if writer:writer.writeheader()
            for row in records:
                seed=int(row["seed"]); load=float(row["load_pF"])
                t,v,_=expected[seed]
                need(row["view"]=="selected_schematic" and row["mode"]=="combined","unexpected legacy namespace")
                need((int(row["temp_C"]),float(row["vdd_V"]))==(t,v) and load in loads,"MC identity mismatch")
                need(load not in pairs[seed],"duplicate MC endpoint")
                gain,pm,gm,offset=(float(row[k]) for k in ("gain_dB","PM_min_deg","GM_min_dB","vos_uV"))
                need(all(map(isfinite,(gain,pm,gm,offset))) and gain>=80 and pm>=54 and gm>=10,"mandatory MC failure")
                old=pm<60
                need(literal_eval(row["violations"])==(["PM_min_deg"] if old else []),"legacy flag semantics mismatch")
                pairs[seed][load]=offset
                legacy+=old
                if writer:
                    legacy_text=row.pop("violations")
                    writer.writerow(dict(row,view="OTA08-C3-selected-RC",legacy_violations=legacy_text,
                        phase_margin_gate_deg=54,phase_margin_below_legacy_60_deg=str(old).lower(),
                        mandatory_endpoint_pass="true"))
    need(set(pairs)==set(expected) and all(set(e)==loads for e in pairs.values()),"missing paired evaluations")
    need(legacy==14,"legacy MC miss count mismatch")
    official=read_json(q/"mc-pooled-offset.json")
    pooled={}
    for l in sorted(loads):
        data=[v[l]/1000 for v in pairs.values()]
        val=abs(mean(data))+3*stdev(data)
        reported=next(u for u in official["endpoints"] if u["load_pF"]==l)
        need(isclose(val,reported["offset_bound_mV"],abs_tol=1e-12) and val<5,"pooled offset mismatch")
        pooled[l]=val
    return pairs,legacy,pooled

def deterministic():
    cases=defaultdict(set)
    legacy=0
    for row in csv_rows(q/"qualified-deterministic.csv"):
        case=row["case"]; load=float(row["load_pF"])
        need(load not in cases[case],"duplicate deterministic corner/load")
        cases[case].add(load)
        gain,pm,gm=(float(row[k]) for k in ("gain_dB","PM_min_deg","GM_min_dB"))
        threshold=60 if (case,load)==("TT_27_1.80",2) else 54
        need(all(map(isfinite,(gain,pm,gm))) and gain>=80 and pm>=threshold and gm>=10
             and row["result"]=="pass" and float(row["PM_floor_deg"])==threshold,"deterministic gate mismatch")
        legacy+=pm<60
    need(len(cases)==45 and all(v=={2+n/4 for n in range(9)} for v in cases.values()) and legacy==33,
         "deterministic coverage or legacy comparison mismatch")
    return sum(map(len,cases.values())),legacy

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--derived",type=Path,help="write new derived export without changing raw bytes")
    args=parser.parse_args()
    ident=read_json(q/"frozen-identities.json")
    for path in ("design/layout/ota_2stage_transistor.gds","design/extraction/distributed_rc.spice","report/report_project_2stage_OTA.pdf"):
        need(digest(root/path)==ident[path],f"frozen hash mismatch: {path}")
    nominal,mc_op=check_ops()
    det,det_legacy=deterministic()
    pairs,mc_legacy,pooled=endpoint_rows(args.derived)
    follower=list(csv_rows(q.parent/"diagnostics/critical-follower.csv"))
    counts=Counter(r["replay"] for r in follower)
    need(len(counts)==4 and set(counts.values())=={4} and
         all(0<=float(r["plateau_relative_10uV_us"])<10 and float(r["tail_500ns_peak_to_peak_uV"])<1
             for r in follower),"follower evidence mismatch")
    print(json.dumps(dict(deterministic_DC=nominal,deterministic_AC=det,MC_OP_rows=mc_op,
          MC_distinct_draws=len(pairs),MC_paired_endpoint_evaluations=sum(map(len,pairs.values())),
          mandatory_failures=0,original_60_degree_misses={"deterministic":det_legacy,"MC":mc_legacy},
          pooled_bound_mV_by_load_pF=pooled,follower_configurations=len(counts),follower_edges=len(follower)),indent=2))
if __name__=="__main__":
    main()
