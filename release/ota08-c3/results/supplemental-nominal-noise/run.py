"""Run nominal corrected-RC noise against the pinned external SKY130A installation."""
from pathlib import Path
import argparse, hashlib, subprocess, json

def sha(path):
 return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--pdk',required=True,type=Path)
 parser.add_argument('--rc',required=True,type=Path)
 parser.add_argument('--output',required=True,type=Path,help='New output directory')
 args=parser.parse_args()
 source=Path(__file__).parent
 rc=args.rc.resolve()
 if sha(rc)!='3687e2e01a4fe92a410d16cc71b098436e4bfdfeadd240cd0f193e0d02a79fcc':
  raise SystemExit('Selected C3-RC identity mismatch')
 pins=(source/'model-paths.txt').read_text().splitlines()
 models=[(args.pdk / x).resolve() for x in pins]
 identities={p:sha(f) for p,f in zip(pins,models)}
 pinned=source/'model-identities.json'
 if pinned.exists() and json.loads(pinned.read_text())!=identities:
  raise SystemExit('Model identity mismatch')
 out=args.output.resolve()
 out.mkdir(parents=True,exist_ok=False)
 (out/'model-identities.json').write_text(json.dumps(identities,indent=2)+'\n')
 (out/'tool.txt').write_text(subprocess.check_output(['ngspice','--version'],text=True))
 template=(source/'fixture.spice.in').read_text().replace('@RC@',str(rc))
 for i,model in enumerate(models,1):
  template=template.replace(f'@MODEL{i}@',str(model))
 for load in (2,4):
  case=out/f'{load}pF'; case.mkdir()
  (case/'bench.spice').write_text(template.replace('@LOAD@',str(load)))
  with (case/'ngspice.log').open('w') as log:
   subprocess.run(['ngspice','-b','bench.spice'],cwd=case,stdout=log,stderr=subprocess.STDOUT,check=True)
if __name__=='__main__': main()
