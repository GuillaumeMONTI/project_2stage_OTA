"""Generate compact targeted-review figures and tables from checkpointed results."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def write_table(destination, caption, label, columns, header, rows):
    content = [r'\begin{table}[htbp]\centering\small',
               f'\\caption{{{caption}}}\\label{{{label}}}',
               f'\\begin{{tabular}}{{{columns}}}\\toprule',
               ' & '.join(header)+r'\\\midrule']
    content += [' & '.join(row)+r'\\' for row in rows]
    content += [r'\bottomrule\end{tabular}',r'\end{table}','']
    destination.write_text('\n'.join(content))


def sizing(root, generated):
    saved = json.loads((root/'sizing/summary.json').read_text())
    sizes = dict(candidate_042='0.42/1',candidate_045='0.45/1',
                 saved_060='0.60/2',ratio_control='0.90/2 (control)')
    rows = []
    for case in saved:
        if case['case'] not in sizes:
            continue
        d = case['devices']['nload_1']
        e = case['devices']['nload_2']
        rows.append([sizes[case['case']],f'{abs(d["id"])*1e9:.2f}',
                     f'{d["gm"]*1e6:.3f}',f'{d["gds"]*1e9:.2f}',
                     f'{e["gm"]*1e6:.2f}',f'{e["gds"]*1e9:.1f}',
                     f'{case["stage1_dB"]:.2f}/{case["stage2_dB"]:.2f}',
                     f'{case["total_dB"]:.2f}'])
    write_table(generated/'targeted_sizing.tex',
                r'NMOS reconstruction. TT, 1.8\,V, 27\,$^\circ$C and 4\,pF. '
                r'$g_{m1}$ and $g_{ds1}$ here denote NLOAD\_1, and $g_{m2}$ and $g_{ds2}$ denote '
                r'the aggregated 12-unit NLOAD\_2. Gain is simulated at 1\,Hz.',
                'tab:targeted-sizing','lrrrrrrr',
                [r'$W/L$ ($\mu$m/$\mu$m)',r'$|I_{D1}|$ (nA)',r'$g_{m1}$ ($\mu$S)',
                 r'$g_{ds1}$ (nS)',r'$g_{m2}$ ($\mu$S)',r'$g_{ds2}$ (nS)',
                 'Stages (dB)','Total (dB)'], rows)
    limits = []
    for case in (case for case in saved if case['case']=='final_A'):
        for name in ('pdiff_p','ptail_1','ptail_2','nload_2'):
            d=case['devices'][name]
            condition=f'{case["supply_V"]:.2f}/{case["temperature_C"]:+d}/{case["input_V"]:.2f}'
            limits.append([condition,name.upper().replace('_',r'\_'),
                           f'{abs(d["id"])*1e6:.4f}',f'{abs(d["vds"])*1e3:.2f}',
                           f'{abs(d["vdsat"])*1e3:.2f}',f'{d["gm_id"]:.2f}'])
    write_table(generated/'targeted_headroom.tex',
                r'Selected final Revision A follower operating points with TT model parameters. '
                r'Drain voltages and BSIM $V_{DSAT}$ are magnitudes. The latter is a '
                r'compact-model indicator, rather than a qualified swing criterion.',
                'tab:targeted-headroom','llrrrr',
                [r'$V_{DD}/T/V_{in}$ (V/$^\circ$C/V)','Device',r'$|I_D|$ ($\mu$A)',
                 r'$|V_{DS}|$ (mV)',r'$|V_{DSAT}|$ (mV)',r'$g_m/|I_D|$ (V$^{-1}$)'],limits)


def trace(root, revision, fixture, treatment, load, phase='direct'):
    f=root/f'{revision}_tt_{phase}/distributed_rc/{fixture}/{treatment}/psrr_{load}.dat'
    return np.loadtxt(f,skiprows=1,usecols=(0,1)).T


def psrr(root, archive, generated, figures):
    rows=[]
    for f in sorted(root.glob('*/summary.csv')):
        with f.open() as stream:
            rows.extend(csv.DictReader(stream))
    def select(revision,view,fixture,treatment,load,freq,corner='tt'):
        data = [r for r in rows if (r['revision'], r['view'], r['fixture'], r['case'],
                                    r['load_pF'],r['frequency_Hz'],r['corner'])==
                (revision,view,fixture,treatment,str(load),str(freq),corner)]
        assert data
        assert max(float(r['psrr_dB']) for r in data)-min(float(r['psrr_dB']) for r in data)<1e-8
        return float(data[0]['psrr_dB']),float(data[0]['delta_dB'])
    labels={'schematic':'Schematic','devices_only':'Device only',
            'coupling_only':'Capacitance only','distributed_rc':'Distributed RC'}
    tab=[]
    for rev in 'BC':
        for view,label in labels.items():
            for load in (2,4):
                tab.append([rev,label,str(load),
                            *[f'{select(rev,view,"ideal","baseline",load,f)[0]:.2f}'
                              for f in (1000,100000,1000000,10000000)]])
    write_table(generated/'targeted_psrr_baseline.tex',
                r'Nominal ideal-bias PSRR in dB. TT, 1.8\,V and 27\,$^\circ$C.',
                'tab:targeted-psrr-baseline','llrrrrr',
                ['Revision','View','Load (pF)','1 kHz','100 kHz','1 MHz','10 MHz'],tab)
    tab=[]
    for key,label in (('baseline','Unmodified baseline'),('s1_0.5',r'VDD--out\_s1, half'),
                      ('s1_0',r'VDD--out\_s1, remove'),('output_0.5','VDD--Vout, half'),
                      ('output_0','VDD--Vout, remove'),('direct_0.5','Both direct, half'),
                      ('direct_0','Both direct, remove'),('bias_substrate_0.5','Bias substrate, half'),
                      ('bias_well_0.5','Bias--VCM, half'),('bias_output_0.5','Bias--Vout, half'),
                      ('bias_0.5','Three bias paths, half')):
        caps = [r['total_original_fF'] for rev in 'BC' for r in rows
                if (r['revision'], r['view'], r['fixture'], r['case'], r['load_pF'],
                    r['frequency_Hz'], r['corner']) ==
                   (rev, 'distributed_rc', 'ideal', key, '4', '1000000', 'tt')]
        totals = ' / '.join(f'{float(value):.5f}' for value in caps) if key != 'baseline' else '--'
        tab.append([label,totals,*[f'{v:.4f}' if j%2==0 else f'{v:+.4f}'
                     for j,v in enumerate([*select('B','distributed_rc','ideal',key,4,1000000),
                                           *select('C','distributed_rc','ideal',key,4,1000000)])]])
    write_table(generated/'targeted_psrr_diagnostics.tex',
                r'Nominal ideal-bias diagnostic at 1\,MHz and 4\,pF. Values in dB. '
                r'Each change is relative to that revision’s own original RC deck.',
                'tab:targeted-psrr-diag','lrrrrr',
                ['Intervention','B / C (fF)','B absolute',r'B $\Delta$','C absolute',r'C $\Delta$'],tab)

    plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42})
    fig,ax=plt.subplots(2,2,figsize=(8,5.6),sharex=True,layout='constrained')
    styles = {'s1_0':('VDD–out_s1 removed','#276495','-'),
              'output_0':('VDD–Vout removed','#ac491f','--'),
              'bias_0.5':('Three bias paths halved','#397443','-')}
    for rev,color in [('B','#276495'),('C','#ac491f')]:
        f,g=trace(root,rev,'ideal','baseline',4)
        src = ('nominal-16s5hakz/cases/E_4p' if rev=='B' else
               'compensation-C/route-spacing-repair/nominal/cases/E_4p')
        af,ag=np.loadtxt(archive/'post-layout'/src/'psrr.dat',skiprows=1,usecols=(0,1)).T
        assert np.allclose(f,af)
        assert np.max(np.abs(g-ag))<0.005
        ax[0,0].semilogx(af,ag,color=color,lw=2,alpha=.55,label=f'{rev} archived RC')
        ax[0,0].semilogx(f,g,color=color,ls=':',label=f'{rev} reproduced RC')
    ax[0,0].set(title='Ideal-bias baseline overlays',ylabel='PSRR (dB)')
    ax[0,0].legend(fontsize=7)
    for axis,fixture in zip((ax[0,1],ax[1,0],ax[1,1]),('ideal','tracking','fixed')):
        f,base=trace(root,'C',fixture,'baseline',4)
        for key,(label,color,ls) in styles.items():
            fx,value=trace(root,'C',fixture,key,4,'bias' if key.startswith('bias') else 'direct')
            assert np.allclose(f,fx)
            axis.semilogx(f,value-base,color=color,ls=ls,label=label)
        axis.axhline(0,color='.55',lw=.6)
        axis.set(title='C-RC, '+fixture+' bias',ylabel='PSRR change (dB)')
    for axis in ax.flat:
        axis.grid(alpha=.22)
        axis.set_xlim(1e3,1e7)
    ax[0,1].legend(fontsize=7,loc='best')
    for axis in ax[-1]:
        axis.set_xlabel('Supply frequency (Hz)')
    fig.savefig(figures/'targeted-psrr.pdf')
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results',type=Path)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--sizing-only',action='store_true')
    args=parser.parse_args()
    here=Path(__file__).parent
    sizing(args.results,here/'generated')
    if not args.sizing_only:
        psrr(args.results,args.archive,here/'generated',here/'figures/final')
