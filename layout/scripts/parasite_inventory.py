"""Audit flat Magic SPICE parasitics against device-only and extraction metadata."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import math
import re
import shlex

import numpy as np


def statements(path):
    rows=[]
    for line in path.read_text().splitlines():
        if line.startswith("+"):
            rows[-1] += " "+line[1:].strip()
        elif line.strip() and not line.startswith("*"):
            rows.append(line.strip())
    return [line.split() for line in rows]


def numeric(value):
    m=re.fullmatch(r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)([a-z]*)",value.lower())
    if not m:
        raise ValueError(f"Unsupported SPICE scalar {value}")
    scale={"":1,"f":1e-15,"p":1e-12,"n":1e-9,"u":1e-6,"m":1e-3,"k":1e3,"meg":1e6,"g":1e9,"t":1e12}
    return float(m[1])*scale[m[2]]


def devices(rows):
    result={}
    for row in rows:
        if row[0][0].lower()=="x":
            index=next(i for i,v in enumerate(row) if v.startswith("sky130_fd_pr__"))
            result[row[0]]=(row[1:index],row[index],dict(p.split("=",1) for p in row[index+1:] if "=" in p))
    return result


def metadata(path, grid):
    anchors, edges, caps={},set(),set()
    for line in path.read_text().splitlines():
        cols=shlex.split(line)
        if not cols:
            continue
        if cols[0] in ("node","rnode"):
            anchors[cols[1]]={"x_um":int(cols[4])*grid,"y_um":int(cols[5])*grid,"type":cols[6],"source":path.name}
        if cols[0]=="resist":
            edges.add(frozenset(cols[1:3]))
        if cols[0]=="cap":
            caps.add(frozenset(cols[1:3]))
    return anchors,edges,caps


def inventory(path, functions, grid, view="distributed_rc"):
    ref=statements(path/"devices_only.spice")
    target=statements(path/f"{view}.spice")
    ports=next(r[2:] for r in ref if r[0].lower()==".subckt")
    assert ports==next(r[2:] for r in target if r[0].lower()==".subckt")
    expected,actual=devices(ref),devices(target)
    if expected.keys()!=actual.keys():
        raise ValueError("Unmerged instance correspondence differs")
    seeds=defaultdict(set,{p:{p} for p in [*ports,"0"]})
    terminals=defaultdict(list)
    for name,(logical,model,props) in expected.items():
        physical,observed,q=actual[name]
        if model!=observed or len(logical)!=len(physical) or any(
            props.get(k)!=q.get(k) for k in ("w","l","nf","mult","mf","m")):
            raise ValueError(f"Device mapping mismatch {name}")
        for i,(net,point) in enumerate(zip(logical,physical,strict=True)):
            seeds[point].add(net)
            if len(set(logical))>1:
                terminals[net].append((f"{name}:{i+1}",point))
    ext=next(path.glob("*.ext"))
    if ext.name.endswith(".res.ext"):
        ext=next(p for p in path.glob("*.ext") if not p.name.endswith(".res.ext"))
    roots,_,original_caps=metadata(ext,grid)
    res=ext.with_suffix(".res.ext")
    anchors,edges,caps=metadata(res,grid) if view=="distributed_rc" else ({},set(),set())
    anchors={**roots,**anchors}
    parents={}
    def root(n):
        while parents.get(n,n)!=n:
            n=parents[n]
        return n
    raw=[r for r in target if r[0][0].lower() in "rc"]
    for name,a,b,value,*_ in raw:
        if name[0].lower()=="r":
            if frozenset((a,b)) not in edges:
                raise ValueError(f"Uncorroborated extraction edge: {name} {a} {b}")
            parents[root(a)]=root(b)
    labels=defaultdict(set)
    for point,names in seeds.items():
        labels[root(point)].update(names)
    output=[]
    for name,a,b,value,*_ in raw:
        owners=[labels[root(v)] for v in (a,b)]
        if any(len(s)!=1 for s in owners):
            raise ValueError(f"Unmapped or conflicting extraction endpoints: {name} {a} {b} {owners}")
        na,nb=(next(iter(x)) for x in owners)
        if name[0].lower()=="r" and na!=nb:
            raise ValueError(f"Cross-net resistor: {name}")
        kind="resistance" if name[0].lower()=="r" else "coupling"
        if kind=="coupling" and frozenset((a,b)) not in caps|original_caps and {"0","GND"}&{a,b}:
            kind="substrate_shunt"
        scalar=numeric(value)
        output.append(dict(element=name,kind=kind,net_a=na,net_b=nb,node_a=a,node_b=b,
                           value_SI=scalar,value_fF=None if kind=="resistance" else scalar*1e15,
                           value_ohm=scalar if kind=="resistance" else None,
                           anchor_a=anchors.get(a),anchor_b=anchors.get(b),
                           function_a=functions.get(na,""),function_b=functions.get(nb,""),count=1))
    return dict(view=view,ports=ports,elements=output,terminals=dict(terminals),anchors=anchors)


def csv_write(path,rows):
    if not rows:
        return
    with path.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def rank(rows, key, limit=10):
    return [dict(rank=i,**r) for i,r in enumerate(sorted(rows,key=lambda a:a[key],reverse=True)[:limit],1)]


def effective(data):
    grouped=defaultdict(list)
    for row in data["elements"]:
        if row["kind"]=="resistance":
            grouped[row["net_a"]].append(row)
    for net,edges in grouped.items():
        nodes=sorted({r[k] for r in edges for k in ("node_a","node_b")})
        ix={n:i for i,n in enumerate(nodes)}
        matrix=np.zeros((len(nodes),len(nodes)))
        # Conductance Laplacian: inject one ampere at one terminal and remove it at the other.
        for r in edges:
            i,j=ix[r["node_a"]],ix[r["node_b"]]
            g=1/r["value_SI"]
            matrix[i,i]+=g
            matrix[j,j]+=g
            matrix[i,j]-=g
            matrix[j,i]-=g
        pseudoinverse=np.linalg.pinv(matrix,hermitian=True)
        ts=list(data["terminals"].get(net,()))
        if net in data["ports"]:
            ts.insert(0,("IP port",net))
        # A logical net can contain disconnected islands in a partial extraction.
        parent={n:n for n in nodes}
        def component(n):
            while parent[n]!=n:
                n=parent[n]
            return n
        for r in edges:
            parent[component(r["node_a"])]=component(r["node_b"])
        for j,(label_a,a) in enumerate(ts):
            for label_b,b in ts[j+1:]:
                if a not in ix or b not in ix or a==b or component(a)!=component(b):
                    continue
                i,k=ix[a],ix[b]
                yield dict(net=net,terminal_a=label_a,terminal_b=label_b,node_a=a,node_b=b,
                           resistance_ohm=float(pseudoinverse[i,i]+pseudoinverse[k,k]-2*pseudoinverse[i,k]),
                           anchor_a=data["anchors"].get(a),anchor_b=data["anchors"].get(b),
                           network_edge_count=len(edges),function=edges[0]["function_a"])


def reports(out,data,functions):
    out.mkdir(exist_ok=True,parents=True)
    (out/"inventory.json").write_text(json.dumps(data,indent=2))
    csv_write(out/"elements.csv",data["elements"])
    couples=defaultdict(list)
    incidence=defaultdict(list)
    shunts=defaultdict(list)
    for e in data["elements"]:
        if e["kind"]=="coupling":
            couples[tuple(sorted((e["net_a"],e["net_b"])))].append(e)
        if e["kind"]=="substrate_shunt":
            shunts[e["net_a"] if e["node_b"] in ("0","GND") else e["net_b"]].append(e)
        if e["kind"]!="resistance":
            for n in {e["net_a"],e["net_b"]}:
                incidence[n].append(e)
    def aggregate(items):
        return dict(total_fF=math.fsum(r["value_SI"] for r in items)*1e15,count=len(items),
                    elements=" ".join(r["element"] for r in items),
                    subnodes="; ".join(r["node_a"]+"|"+r["node_b"] for r in items),
                    anchors="; ".join(sorted({
                        f'{r["node_"+side]} @ ({a["x_um"]:g},{a["y_um"]:g}) µm'
                        for r in items for side in ("a","b") if (a:=r["anchor_"+side])})))
    pairs=[dict(net_a=a,net_b=b,function_a=functions.get(a,""),function_b=functions.get(b,""),**aggregate(items))
           for (a,b),items in couples.items()]
    csv_write(out/"top_couplings.csv",rank(pairs,"total_fF"))
    csv_write(out/"all_couplings.csv",rank(pairs,"total_fF",len(pairs)))
    csv_write(out/"substrate.csv",rank([dict(net=n,function=functions.get(n,""),**aggregate(r))
                                       for n,r in shunts.items()],"total_fF",len(shunts)))
    csv_write(out/"top_incident.csv",rank([dict(net=n,function=functions.get(n,""),
        substrate_fF=aggregate(shunts[n])["total_fF"],**aggregate(r)) for n,r in incidence.items()],"total_fF"))
    csv_write(out/"top_capacitors.csv",rank([r for r in data["elements"] if r["kind"]!="resistance"],"value_SI"))
    csv_write(out/"top_resistors.csv",rank([r for r in data["elements"] if r["kind"]=="resistance"],"value_SI"))
    csv_write(out/"sensitive_top_couplings.csv",[dict(sensitive_node=n,**r) for n in functions for r in rank(
        [p for p in pairs if n in (p["net_a"],p["net_b"])],"total_fF")])
    csv_write(out/"sensitive_top_elements.csv",[dict(sensitive_node=n,**r) for n in functions for r in rank(
        [e for e in incidence[n] if e["kind"]=="coupling"],"value_SI")])
    solved=list(effective(data))
    csv_write(out/"effective_resistance.csv",rank(solved,"resistance_ohm",len(solved)))
    csv_write(out/"resistance_coverage.csv",[
        dict(net=n,count=sum(r["net"]==n for r in solved),
             status="covered terminal pairs" if any(r["net"]==n for r in solved) else "no supported terminal pair")
        for n in sorted(set(functions) | set(data["terminals"]))])
    labels=sorted(incidence)
    array=np.array([[aggregate(couples[tuple(sorted((a,b)))])["total_fF"] for b in labels] for a in labels])
    csv_write(out/"coupling_matrix_fF.csv",[dict(net=n,**dict(zip(labels,row))) for n,row in zip(labels,array)])
    (out/"totals.json").write_text(json.dumps({
        "capacitor_total_fF": aggregate([r for r in data["elements"] if r["kind"]!="resistance"])["total_fF"],
        "explicit_coupling_total_fF":sum(p["total_fF"] for p in pairs),
        "substrate_total_fF":sum(aggregate(r)["total_fF"] for r in shunts.values()),
    },indent=2))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import PowerNorm
    fig,ax=plt.subplots(figsize=(8,7),layout="constrained")
    m=ax.imshow(array,cmap="viridis",norm=PowerNorm(.55,vmin=0,vmax=max(array.max(),1)))
    ax.set_xticks(range(len(labels)),labels,rotation=45,ha="right")
    ax.set_yticks(range(len(labels)),labels)
    fig.colorbar(m,ax=ax,label="Explicit coupling (fF)")
    for i,j in zip(*np.nonzero(array)):
        ax.text(j,i,f"{array[i,j]:.1f}",ha="center",va="center",fontsize=7,
                color="black" if array[i,j]>.36*array.max() else "white")
    for suffix in ("pdf","png"):
        fig.savefig(out/f"coupling_heatmap.{suffix}",dpi=170)
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("extraction",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--grid-um",type=float,required=True)
    p.add_argument("--functions",type=Path,required=True)
    a=p.parse_args()
    functions=json.loads(a.functions.read_text())
    for view in ("devices_only","coupling_only","distributed_rc"):
        data=inventory(a.extraction,functions,a.grid_um,view)
        if data["elements"]:
            reports(a.output/view,data,functions)
        else:
            a.output.mkdir(exist_ok=True,parents=True)
            (a.output/"devices_only.json").write_text(json.dumps(data,indent=2))
