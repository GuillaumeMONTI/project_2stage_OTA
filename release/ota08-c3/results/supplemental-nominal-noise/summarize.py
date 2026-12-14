"""Validate saved nominal noise results and write portable spectra and RMS summaries."""
from pathlib import Path
import argparse, csv, json, math, re, shutil

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('run', type=Path)
 parser.add_argument('output', type=Path)
 args=parser.parse_args()
 args.output.mkdir(parents=True,exist_ok=True)
 summary=[]
 for load in (2,4):
  case=args.run/f'{load}pF'
  log=(case/'ngspice.log').read_text()
  assert not re.search(r'(^|\n)\s*(error|fatal)\b',log,re.I),load
  warning_set={line for line in log.splitlines() if line.startswith('Warning:')}
  expected={'Warning: Drain conductance reset to 1.0e3 mho.','Warning: Source conductance reset to 1.0e3 mho.','Warning: m=xx on .subckt line will override multiplier m hierarchy!'}
  assert warning_set <= expected, (load,warning_set-expected)
  def value(name):
   return float(re.search(re.escape(name)+r'\s*=\s*([+\-\d.eE]+)',log,re.I)[1])
  out,in_=value('onoise_total'),value('inoise_total')
  v,i=value('v(vout)'),value('-i(vdd)')
  assert abs(v-.6001241258893321)<2e-6 and abs(i-4.004077640590298e-6)<2e-9,(v,i)
  with (case/'noise.dat').open() as f:
   assert f.readline().split()==['frequency','onoise_spectrum','inoise_spectrum']
   rows=[tuple(map(float,l.split())) for l in f if l.strip()]
  assert len(rows)==1201 and abs(rows[0][0]-1)<1e-10 and abs(rows[-1][0]-1e6)<1e-3
  assert all(len(r)==3 and all(math.isfinite(x) and x>0 for x in r) for r in rows)
  assert all(a[0]<b[0] for a,b in zip(rows,rows[1:]))
  # Compare simulator band integrals with a trapezoid on the emitted PSD.
  # Input referral inside ngspice and integration of the emitted grid differ
  # slightly; both quantities are retained. The archived table used noise2.
  integrals=[]
  for column,total,tolerance in ((1,out,.001),(2,in_,.007)):
   rms=math.sqrt(sum((b[0]-a[0])*(a[column]**2+b[column]**2)/2 for a,b in zip(rows,rows[1:])))
   assert total>0 and abs(rms/total-1)<tolerance,(load,column,rms,total)
   integrals.append(rms*1e6)
  with (args.output/f'spectrum-{load}pF.csv').open('w',newline='') as f:
   w=csv.writer(f); w.writerow(['frequency_Hz','output_V_per_sqrt_Hz','input_V_per_sqrt_Hz']); w.writerows(rows)
  summary.append(dict(load_pF=load, input_uV_RMS=in_*1e6, output_uV_RMS=out*1e6,
                      earlier_input_uV_RMS={2:150.554,4:150.714}[load],earlier_output_uV_RMS={2:112.267,4:116.968}[load],
                      grid_psd_input_uV_RMS=integrals[1],grid_psd_output_uV_RMS=integrals[0],dc_output_V=v,dc_supply_A=i,spectral_points=len(rows)))
 for name in ('model-identities.json','tool.txt'): shutil.copyfile(args.run/name,args.output/name)
 (args.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
 print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
