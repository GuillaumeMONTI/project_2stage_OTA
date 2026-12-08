"""Approved OTA schematic PVT: two isolated bench replicas, two loads."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from tempfile import mkdtemp
import csv
import json
import re
from compare_ota_passive_revision import ROOT, between, replace_once, run
from workflow_progress import observed_futures
from pvt_config import PROCESS_CORNERS, TEMPERATURES_C, SUPPLIES_V

REF = ROOT/"work/ota-passive-evaluation/run-rf2hom6x"
bench = (REF/"testbenches/tb_ota_2stage_ac.spice").read_text()
dut = re.search(r"(?ms)^\.subckt ota_2stage_transistor\b.*?^\.ends[ \t]*$",bench)[0]
probe = "\n".join(line for line in bench.splitlines() if re.match(r"^(x1 |V1 |IBIAS |Vin_P |CL |LDC |CAC )",line))
controls = """.control
set numdgt=15
set wr_vecnames
set wr_singlescale
"""
for load in (2,4):
    controls += f"""alter c.xa.cl {load}p
alter c.xb.cl {load}p
ac dec 200 1 100Meg
let a = v(xa.vout)/(v(xa.vin_p)-v(xa.vin_n))
let b = v(xb.vout)/(v(xb.vin_p)-v(xb.vin_n))
let ga = db(a)
let pa = 180/PI*cph(a)
let gb = db(b)
let pb = 180/PI*cph(b)
wrdata ac_{load}.dat ga pa gb pb
"""
controls += "quit\n.endc\n.end\n"

def measures(rows):
    # Enumerate crossings in either direction, including exactly sampled hits
    # once. Test all odd multiples of 180 on the continuous phase trace.
    def crosses(col, levels):
        result = []
        for target in levels:
            for a,b in zip(rows,rows[1:]):
                if (a[col] < target <= b[col]) or (a[col] > target >= b[col]):
                    f, values = between(a,b,col,target)
                    result.append((f,values,"falling" if a[col]>b[col] else "rising",target))
        return sorted(result)
    phase = [row[2] for row in rows]
    limits = range(int((min(phase)+180)//360)-1,int((max(phase)+180)//360)+2)
    phase_crossings = [{"frequency_Hz":f,"margin_dB":-vals[0],"direction":d,"phase_deg":t}
                       for f,vals,d,t in crosses(2,[-180+360*k for k in limits])]
    unity_crossings = [{"frequency_Hz":f,"margin_deg":180+vals[1],"direction":d}
                       for f,vals,d,_ in crosses(1,[0])]
    falling = [p for p in unity_crossings if p["direction"]=="falling"]
    if not falling:
        raise ValueError("No falling unity crossing")
    return {"gain_dB":rows[0][1],"ungated_first_PM_deg":falling[0]["margin_deg"],
            "UGF_Hz":falling[0]["frequency_Hz"],
            "PM_min_deg":min(p["margin_deg"] for p in unity_crossings),
            "GM_min_dB":min((p["margin_dB"] for p in phase_crossings),default=None),
            "unity_crossings":unity_crossings,"phase_crossings":phase_crossings}

def one(case):
    (corner,model),temp,vdd = case
    folder = OUT/f"{corner}_{temp}_{vdd:g}"
    folder.mkdir()
    lib = replace_once(next(l for l in bench.splitlines() if l.startswith(".lib")),
                       r"\btt$",model)
    text = f"OTA isolated paired PVT\n{lib}\n.temp {temp}\nxa bench_a\nxb bench_b\n"
    for variant in "ab":
        core = dut.replace("ota_2stage_transistor",f"ota_{variant}",1)
        if variant=="b":
            core = replace_once(core,r"^(XCMILLER .*?\bW=)19 (L=)19\b",r"\g<1>21.00 \g<2>17.19")
            core = replace_once(core,r"^(XRMILLER .*?\bL=)31\.5\b",r"\g<1>31.49")
        local = replace_once(probe,r"^V1 VDD 0 .*$",f"V1 VDD 0 {vdd:g}").replace(
            "ota_2stage_transistor", f"ota_{variant}")
        text += f"{core}\n.subckt bench_{variant}\n{local}\n.ends bench_{variant}\n"
    (folder/"paired.spice").write_text(text+controls)
    run(["ngspice","-b","paired.spice"],folder,"ngspice.log")
    results = []
    for load in (2,4):
        rows = [list(map(float,l.split())) for l in (folder/f"ac_{load}.dat").read_text().splitlines()[1:] if l.strip()]
        for idx, ref in [(1,"A"),(3,"B")]:
            result=measures([(r[0],r[idx],r[idx+1]) for r in rows])
            results.append(dict(result,reference=ref,corner=corner,temperature_C=temp,vdd_V=vdd,load_pF=load))
    (folder/"crossings.json").write_text(json.dumps(results,indent=2)+"\n")
    print(folder.name,flush=True)
    return results

if __name__=="__main__":
    OUT = Path(mkdtemp(prefix="ac-pvt-",dir=REF.parent))
    print(OUT,flush=True)
    cases = list(product(PROCESS_CORNERS, TEMPERATURES_C, SUPPLIES_V))
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(one, case): index for index, case in enumerate(cases)}
        results = dict(observed_futures(futures, OUT, "PVT"))
    rows = [row for index in range(len(cases)) for row in results[index]]
    (OUT/"results.json").write_text(json.dumps(rows,indent=2)+"\n")
    fields=[key for key in rows[0] if not key.endswith("crossings")]
    with (OUT/"results.csv").open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
