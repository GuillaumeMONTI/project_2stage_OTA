"""Reproduce the bounded PSRR and sizing review, using archived inputs only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import sys

from characterize_ota_layout import CELL, PINS, block, normalized_schematic
from run_ota_post_layout_pvt import model_include, op_probes, read_trace, simulate

DIRECT = (('s1', 'VDD', 'out_s1'), ('output', 'VDD', 'Vout'))
BIAS = (('bias_substrate', 'ibias_500nA', None),
        ('bias_well', 'ibias_500nA', 'VCM'),
        ('bias_output', 'ibias_500nA', 'Vout'))
FREQUENCIES = (1000, 100000, 1000000, 10000000)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def atomic_json(path, data):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)


def input_map(archive, release, revision):
    if revision == 'C':
        return (release/'schematic/ota_2stage_transistor.spice',
                release/'extraction', archive/'post-layout/miller-robustness/inventory/route-spacing-repair/distributed_rc')
    base = archive/'layout/ota_approved_implementation/route-16s5hakz'
    return (
        archive/'ota-passive-evaluation/run-rf2hom6x/revised/ota_2stage_transistor.spice',
        base/'pex-diagnostic',
        archive/'post-layout/miller-robustness/inventory/route-16s5hakz/distributed_rc',
    )


def inventory(folder, lines):
    literal = {ln.split()[0]: ln for ln in lines if re.match(r'^C\d+\s', ln)}
    with (folder/'all_couplings.csv').open() as stream:
        pairs = {frozenset((r['net_a'], r['net_b'])):r for r in csv.DictReader(stream)}
    with (folder/'substrate.csv').open() as stream:
        shunts = {r['net']:r for r in csv.DictReader(stream)}
    result = {}
    for key, a, b in (*DIRECT, *BIAS):
        row = pairs[frozenset((a,b))] if b else shunts[a]
        entries = [literal[name] for name in row['elements'].split()]
        total = sum(float(line.split()[-1].removesuffix('f')) for line in entries)
        assert len(entries) == int(row['count']) and math.isclose(total, float(row['total_fF']))
        result[key] = dict(net_a=a, net_b=b or 'substrate', total_fF=total,
                           anchors=row['anchors'], original_lines=entries)
    return result


def edit_caps(lines, entries, factor):
    changed, edited = [], []
    for line in lines:
        if line not in entries:
            edited.append(line)
            continue
        before, value = line.rsplit(maxsplit=1)
        after = None if factor == 0 else f'{before} {Decimal(value.removesuffix("f"))*Decimal(str(factor))}f'
        changed.append(dict(original=line, edited=after))
        if after:
            edited.append(after)
    assert len(changed) == len(entries)
    edited_check = {row['edited'] for row in changed if row['edited']}
    assert [ln for ln in lines if ln not in entries] == [ln for ln in edited if ln not in edited_check]
    return edited, changed


def port_node(node):
    if node.lower() in PINS.lower().split():
        return node if node.lower() != 'gnd' else '0'
    return f'x1.{node}'


def run_psrr_case(directory, core, *, model, temp, supply, fixture, bias_dc, endpoints):
    checkpoint = directory/'complete.json'
    if checkpoint.exists():
        return json.loads(checkpoint.read_text())
    directory.mkdir(parents=True, exist_ok=True)
    lines = ['OTA targeted PSRR', *model_include(model), f'.temp {temp}',
             f'.subckt {CELL} {PINS}', *core, f'.ends {CELL}',
             f'X1 VDD ibias_500nA Vout Vin_P Vout 0 {CELL}',
             f'Vdd VDD 0 dc {supply} ac 1', 'Vin Vin_P 0 dc .6 ac 0',
             'Ibias ibias_500nA 0 500n', 'Cload Vout 0 2p']
    if fixture != 'ideal':
        lines += ['Rsource ibias_500nA ref 1Meg',
                  f'Vref ref 0 dc {bias_dc:.16g} ac {int(fixture=="tracking")}']
    commands = ['set wr_singlescale','set wr_vecnames','set numdgt=16',
                'op','print v(ibias_500na) v(vout)']
    for load in (2,4):
        commands += [f'alter Cload {load}p','ac dec 200 1 100Meg',
                     'let response = v(Vout)/v(VDD)',
                     'let psrr = -db(response)']
        s1 = next((node for node in endpoints if node.startswith('out_s1.')), 'out_s1')
        names = ['psrr','response',f'v(x1.{s1})','v(ibias_500na)','v(vdd)']
        names.extend(f'v({port_node(node)})' for node in endpoints)
        commands.append(f'wrdata psrr_{load}.dat '+ ' '.join(names))
    (directory/'bench.spice').write_text('\n'.join([*lines,'.control',*commands,'quit','.endc','.end','']))
    simulate(directory)
    found = re.search(r'(?m)^v\(ibias_500na\)\s*=\s*(\S+)', (directory/'ngspice.log').read_text())
    bias = float(found[1])
    if fixture != 'ideal':
        assert abs(bias-bias_dc) < 1e-8
    for load in (2,4):
        data = read_trace(directory/f'psrr_{load}.dat')
        assert len(data)==1601 and math.isclose(data[-1][0],1e8)
        assert all(math.isfinite(x) for row in data for x in row)
    state = {'bias_dc_V':bias}
    atomic_json(checkpoint,state)
    return state


def run_bias_fixture_batch(parent, raw, cases, values, *, model, temp, supply, fixture,
                           bias_dc, endpoints):
    pending = [spec for spec in cases if not (parent/spec[0]/'complete.json').exists()]
    if not pending:
        return
    parent.mkdir(parents=True, exist_ok=True)
    lines = ['OTA targeted PSRR batch', *model_include(model), f'.temp {temp}',
             f'.subckt {CELL} {PINS}', *raw, f'.ends {CELL}',
             f'X1 VDD ibias_500nA Vout Vin_P Vout 0 {CELL}',
             f'Vdd VDD 0 dc {supply} ac 1', 'Vin Vin_P 0 dc .6 ac 0',
             'Ibias ibias_500nA 0 500n', 'Cload Vout 0 2p']
    if fixture != 'ideal':
        lines += ['Rsource ibias_500nA ref 1Meg',
                  f'Vref ref 0 dc {bias_dc:.16g} ac {int(fixture=="tracking")}']
    controls = ['set wr_singlescale','set wr_vecnames','set numdgt=16',
                'op','wrdata op.dat v(ibias_500na)']
    s1 = next(n for n in endpoints if n.startswith('out_s1.'))
    names = ['psrr','response',f'v(x1.{s1})','v(ibias_500na)','v(vdd)']
    names += [f'v({port_node(node)})' for node in endpoints]
    all_elems = sorted({line for key in values for line in values[key]['original_lines']})
    for case, keys, factor in pending:
        path = parent/case
        path.mkdir(exist_ok=True)
        elems = {line for key in keys for line in values[key]['original_lines']}
        modified, changes = edit_caps(raw, elems, factor)
        atomic_json(path/'changed.json', changes)
        (path/'core.spice').write_text(f'.subckt {CELL} {PINS}\n'+'\n'.join(modified)+f'\n.ends {CELL}\n')
        for line in all_elems:
            name, _, _, value = line.split()
            multiplier = factor if line in elems else 1
            capacitance = Decimal(value.removesuffix('f')) * Decimal(str(multiplier))
            controls.append(f'alter @c.x1.{name.lower()}[capacitance] = {capacitance}f')
        for load in (2,4):
            controls += [f'alter Cload {load}p','ac dec 200 1 100Meg',
                         'let response = v(Vout)/v(VDD)','let psrr = -db(response)',
                         f'wrdata {case}/psrr_{load}.dat '+' '.join(names)]
    (parent/'bench.spice').write_text('\n'.join([*lines,'.control',*controls,'quit','.endc','.end','']))
    simulate(parent, timeout=600)
    bias = read_trace(parent/'op.dat')[0][1]
    assert abs(bias-bias_dc) < 1e-8
    for case, _, _ in pending:
        path = parent/case
        for load in (2,4):
            data = read_trace(path/f'psrr_{load}.dat')
            assert len(data)==1601 and math.isclose(data[-1][0],1e8)
            assert all(math.isfinite(x) for row in data for x in row)
        atomic_json(path/'complete.json', {'bias_dc_V':bias,'zero_mode':'zero capacitance stamp'})



def psrr(args):
    schematic, pex, mapping = input_map(args.archive,args.release,args.revision)
    inputs = {'schematic':schematic}
    inputs.update({v:pex/f'{v}.spice' for v in ('devices_only','coupling_only','distributed_rc')})
    nominal = args.corner == 'tt'
    tag = f'{args.revision}_{args.corner}_{args.phase}'
    root = args.output/tag
    root.mkdir(parents=True, exist_ok=True)
    checkpoint = root/'summary.csv'
    if checkpoint.exists():
        return
    rc = block(inputs['distributed_rc'])
    inventory_rows = inventory(mapping, rc)
    atomic_json(root/'inventory.json',dict(inputs={k:dict(path=str(v),sha256=digest(v)) for k,v in inputs.items()},
                                          pairs=inventory_rows))
    all_rows = []
    cases = [('baseline', (), 1)]
    if args.phase == 'direct':
        cases += [(f'{group}_{factor:g}',keys,factor)
                  for group,keys in (('s1',('s1',)),('output',('output',)),('direct',('s1','output')))
                  for factor in (.5,0)]
        if nominal:
            cases += [('s1_2',('s1',),2)]
    else:
        cases += [(f'{group}_{factor:g}',keys,factor) for group,keys in (
            ('bias_substrate',('bias_substrate',)),('bias_well',('bias_well',)),
            ('bias_output',('bias_output',)),('bias',tuple(k for k,_,_ in BIAS)))
            for factor in (.5,0)]
    model,temp,supply = ('tt',27,1.8) if nominal else ('sf',-40,1.98)
    endpoints = sorted({n for k,_,_ in DIRECT for ln in inventory_rows[k]['original_lines']
                        for n in ln.split()[1:3]})
    for view, path in inputs.items():
        if view!='distributed_rc' and (not nominal or args.phase!='direct'):
            continue
        raw = rc if view=='distributed_rc' else normalized_schematic(path) if view=='schematic' else block(path)
        view_endpoints = endpoints if view=='distributed_rc' else []
        def simulate_case(fixture, spec, bias_dc):
            case, keys, factor = spec
            path = root/view/fixture/case
            path.mkdir(parents=True, exist_ok=True)
            elems = {line for key in keys for line in inventory_rows[key]['original_lines']}
            core, changes = edit_caps(raw, elems, factor)
            atomic_json(path/'changed.json', changes)
            return run_psrr_case(path, core, model=model, temp=temp, supply=supply, fixture=fixture,
                                 bias_dc=bias_dc, endpoints=view_endpoints)

        bias_dc = simulate_case('ideal', cases[0], None)['bias_dc_V']
        case_set = cases if view == 'distributed_rc' else cases[:1]
        if view == 'distributed_rc':
            with ThreadPoolExecutor(max_workers=3) as pool:
                tasks = [pool.submit(run_bias_fixture_batch,root/view/fixture,raw,case_set,
                                     inventory_rows,model=model,temp=temp,supply=supply,fixture=fixture,
                                     bias_dc=bias_dc,endpoints=view_endpoints)
                         for fixture in ('ideal','fixed','tracking')]
                for task in tasks:
                    task.result()
        else:
            for fixture in ('fixed','tracking'):
                simulate_case(fixture, cases[0], bias_dc)
        for fixture in ('ideal','fixed','tracking'):
            for case,keys,factor in case_set:
                path = root/view/fixture/case
                op = json.loads((path/'complete.json').read_text())
                for load in (2,4):
                    trace = read_trace(path/f'psrr_{load}.dat')
                    baseline = read_trace(path.parent/'baseline'/f'psrr_{load}.dat')
                    for freq in FREQUENCIES:
                        i = min(range(len(trace)),key=lambda i:abs(trace[i][0]-freq))
                        f, rejection, real, imag, *phasors = trace[i]
                        assert math.isclose(f,freq)
                        volts = dict(zip(['out_s1','bias','supply',*view_endpoints],
                                         map(complex,phasors[::2],phasors[1::2])))
                        current = {}
                        for key,_,_ in DIRECT if view=='distributed_rc' else ():
                            current[key]=0j
                            for ln in inventory_rows[key]['original_lines']:
                                _,a,b,c=ln.split()
                                value=float(c.removesuffix('f'))*1e-15*(factor if key in keys else 1)
                                current[key]+=1j*2*math.pi*f*value*(volts[a]-volts[b])
                        all_rows.append(dict(revision=args.revision,view=view,corner=model,temperature_C=temp,
                                             supply_V=supply,fixture=fixture,case=case,load_pF=load,frequency_Hz=freq,
                                             total_original_fF=sum(inventory_rows[k]['total_fF'] for k in keys),
                                             scale=factor,psrr_dB=rejection,delta_dB=rejection-baseline[i][1],
                                             response_real=real,response_imag=imag,bias_dc_V=op['bias_dc_V'],
                                             out_s1_real=volts['out_s1'].real,out_s1_imag=volts['out_s1'].imag,
                                             bias_real=volts['bias'].real,bias_imag=volts['bias'].imag,
                                             direct_currents_A=str(current)))
    write_csv(checkpoint,all_rows)


def sizing(args):
    root=args.output/'sizing'
    historical=args.archive/'tb_ota_2stage_dc.spice'
    original=block(historical)
    final=normalized_schematic(args.revision_a)
    cases=[('candidate_042',.42,1),('candidate_045',.45,1),
           ('saved_060',None,None),('ratio_control',.90,2),('final_A',None,None)]
    rows=[]
    for label,w,l in cases:
        for supply,gate,temp in [(1.8,.6,27),*((1.62,v,-40) for v in (.15,.9))] if label=='final_A' else [(1.8,.6,27)]:
            directory=root/f'{label}_{supply}_{gate}_{temp}'
            directory.mkdir(parents=True,exist_ok=True)
            body=final if label=='final_A' else original
            if w:
                body=[re.sub(r'\b(L|W|ad|as|pd|ps|nrd|nrs)=[\d.]+',
                             lambda m:f'{m[1]}={dict(L=l,W=w,ad=.29*w,as_=.29*w,pd=2*(w+.29),ps=2*(w+.29),nrd=.29/w,nrs=.29/w)[m[1] if m[1]!="as" else "as_"]:.15g}',
                             ln) if ln.startswith('XNLOAD') or (ln.startswith('+ nrs=0.483333')) else ln
                      for ln in body]
            key='a'
            op=op_probes(key,body)
            probes = [entry for line in op for entry in line.removeprefix('print ').split()]
            probes = [p.replace('v(oa)','v(out)').replace('i(vda)','i(vdd)').replace('v(ba)','v(bias)')
                      for p in probes]
            probes = ['supply_current' if token == '-i(vdd)' else token for token in probes]
            circuit=['OTA sizing reconstruction',*model_include('tt'),
                     f'.temp {temp}',f'.subckt {CELL} {PINS}',*body,f'.ends {CELL}',
                     f'Xa vdd bias out inp inm 0 {CELL}',f'Vdd vdd 0 {supply}',
                     'Ib bias 0 500n',f'Vsig inp 0 dc {gate} ac 1',
                     'Ldc inm out 1G','Cac inm 0 1','Cload out 0 4p',
                     '.control','set numdgt=16','set wr_vecnames','set wr_singlescale','op',
                     'let supply_current = -i(vdd)','wrdata operating.dat '+' '.join(probes),'ac dec 200 1 100Meg','let vid=v(inp)-v(inm)',
                     'let stage1 = db(v(xa.out_s1)/vid)','let stage2 = db(v(out)/v(xa.out_s1))',
                     'let overall = db(v(out)/vid)','wrdata gain.dat stage1 stage2 overall','quit','.endc','.end','']
            if not (directory/'operating.dat').exists():
                (directory/'bench.spice').write_text('\n'.join(circuit))
                simulate(directory)
                assert len(read_trace(directory/'gain.dat'))==1601
                atomic_json(directory/'complete.json',{'reference_sha256':digest(args.revision_a if label=='final_A' else historical)})
            operating = read_trace(directory/'operating.dat')
            header = (directory/'operating.dat').read_text().splitlines()[0]
            if '-i(vdd)' in header and len(operating[0]) == len(probes):
                # The initial full-library cross-check used an expression that
                # wrdata did not emit. Preserve every other archived column.
                probes.remove('supply_current')
            assert len(operating) == 1 and len(operating[0]) == len(probes)+1
            analog = dict(zip(probes,operating[0][1:]))
            _,a1,a2,at=read_trace(directory/'gain.dat')[0]
            devices={}
            for name in ('nload_0','nload_1','nload_2','pdiff_n','pdiff_p','ptail_0','ptail_1','ptail_2'):
                devices[name]={k.split('[')[1][:-1]:v for k,v in analog.items() if f'.x{name}.' in k}
                dev=devices[name]
                dev['gm_id']=abs(dev['gm']/dev['id'])
                dev['ro']=1/dev['gds']
            rows.append(dict(case=label,supply_V=supply,input_V=gate,temperature_C=temp,stage1_dB=a1,
                             stage2_dB=a2,total_dB=at,devices=devices,operating_points=analog))
    atomic_json(root/'summary.json',rows)


def inversion_profile(args):
    """Sweep the saved Revision A PDIFF unit at its solved nominal drain bias."""
    data = json.loads((args.output/'sizing/summary.json').read_text())
    nominal = next(row for row in data if row['case']=='final_A' and row['supply_V']==1.8)
    dev = nominal['devices']['pdiff_p']
    root = args.output/'inversion-profile'
    root.mkdir(exist_ok=True)
    if (root/'complete.json').exists():
        return
    body = normalized_schematic(args.revision_a)
    unit = next(row for row in body if row.startswith('XPDIFF_P '))
    tokens = unit.split()
    tokens[0:5] = ['Xp','d','g','0','0']
    tokens = ['mult=1' if x.startswith('mult=') else x for x in tokens if not x.startswith('m=')]
    model = tokens[5]
    meter = f'@m.xp.m{model}'
    lines = ['Revision A input-unit inversion profile', *model_include('tt'), '.temp 27',
             ' '.join(tokens),f'Vd d 0 {-abs(dev["vds"]):.16g}','Vg g 0 0',
             f'.save v(g) {meter}[id] {meter}[gm] {meter}[vth] {meter}[vdsat]',
             '.control','set wr_singlescale','set wr_vecnames','set numdgt=16',
             'dc Vg -0.35 -1.20 -0.0025',f'let eff=abs({meter}[gm]/{meter}[id])',
             f'wrdata curve.dat v(g) {meter}[id] eff {meter}[vth] {meter}[vdsat]',
             'quit','.endc','.end','']
    (root/'bench.spice').write_text('\n'.join(lines))
    simulate(root)
    trace=read_trace(root/'curve.dat')
    assert len(trace)==341
    atomic_json(root/'complete.json', {'pinned_vsd_V':abs(dev['vds']),
                                      'nominal_device':dev,'samples':len(trace)})



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('psrr','sizing','profile'))
    parser.add_argument('archive',type=Path)
    parser.add_argument('release',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--revision',choices=('B','C'))
    parser.add_argument('--phase',choices=('direct','bias'))
    parser.add_argument('--corner',choices=('tt','cold'),default='tt')
    parser.add_argument('--revision-a',type=Path)
    args=parser.parse_args()
    {'psrr':psrr,'sizing':sizing,'profile':inversion_profile}[args.stage](args)


if __name__=='__main__':
    main()
