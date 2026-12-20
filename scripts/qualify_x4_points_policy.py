#!/usr/bin/env python3
"""Reproduce deployed and reviewed X4 Points, then qualify direct and modal builds."""
import argparse,hashlib,json,os,shutil,subprocess,sys,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/'docs/recovery/x4-points-0617'
PINS={'policy_app':'c671a34c5617ee4e33c92603e518fbc3dcad376f','system':'c4579cdb14f4ce185aed32d5de86f44a25733007','baseline_system':'5b28172e979b5f008da19e9a00a3b98e35937974','runtime':'a91edf3fada6a559ec107186dd163d0c8da10d29','baseline_runtime':'b25b1d467a557e8d693211cff2eff959eb9c79de','utilities':'35c2141c68668971dc524d98702109b00c740815','baseline_app':'d6a9657378fedcdb61d1cea83f2108799e57ccae'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser()
 for n in [*PINS,'compiler','output']:p.add_argument('--'+n.replace('_','-'),type=Path,required=True)
 p.add_argument('--sanitizer',default='address,undefined',choices=['undefined','address,undefined'])
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 for n,pin in PINS.items():
  path=getattr(a,n).resolve();assert subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()==pin,n
  assert not subprocess.check_output(['git','-C',str(path),'status','--porcelain','--untracked-files=no'],text=True),n
 proof=json.loads((FIXTURE/'reconciliation.json').read_text())
 for n,h in proof['baseline_fixture_hashes'].items():assert sha(FIXTURE/n)==h,n
 sdk=out/'baseline-sdk';sdk.mkdir()
 with tarfile.open(FIXTURE/'baseline-sdk-source.tar.gz') as archive:
  for m in archive.getmembers():
   assert not m.issym() and not m.islnk() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
  archive.extractall(sdk,filter='data')
 baseline_target=out/'baseline-target';baseline_target.mkdir();shutil.copyfile(FIXTURE/'baseline-profile.json',baseline_target/'x4-native-app.json')
 env={**os.environ,'NATIVE_APP_CC':str(a.compiler.resolve())}
 # The historical scripts own their original reservations. This tree keeps
 # the direct profile separate from the opt-in modal build.
 builds={
  'direct':(ROOT,a.system,a.runtime,'0.6.16',False,False),
  'baseline':(a.baseline_app,a.baseline_system,a.baseline_runtime,'0.6.17',True,False),
  'reviewed':(a.policy_app,a.system,a.runtime,'0.6.18',True,True),
  'candidate':(ROOT,a.system,a.runtime,'0.6.19',True,True),
 }
 for label,(app,system,runtime,version,snapshot,policy) in builds.items():
  reservation='x4-points-modal-reservation.json' if label=='candidate' else 'x4-057-version-reservation.json'
  command=[sys.executable,str(app/'scripts/build_x4_home_points.py'),'--common-system','--baseline-target',str(baseline_target),'--baseline-sdk',str(sdk/'sdk'),'--system',str(system),'--runtime',str(runtime),'--utilities',str(a.utilities),'--output',str(out/label),'--reservation',str(app/'docs/recovery'/reservation)]
  if snapshot:command.append('--raster-snapshot')
  if policy:command.append('--modal-policy')
  subprocess.run(command,env=env,check=True)
  receipt=json.loads((out/label/'points_in_time/x4-native-app.json').read_text())
  assert receipt['version']==version,label
  assert ('-DPORTABLE_RASTER_SNAPSHOT' in receipt['build_defines'])==snapshot,label
  assert ('-DPORTABLE_TEXT_INPUT_POLICY' in receipt['build_defines'])==policy,label
  selected=[Path(f).resolve() for f in receipt['compile_command'] if Path(f).name=='points_catalog_app.c']
  assert selected==[(app/'Apps/points_catalog_app.c').resolve()],label
 sys.path.insert(0,str(FIXTURE));from compact_current_elf import compact
 hashes={}
 for label in builds:
  original=out/label/'points_in_time/points_in_time.elf';compact_elf=original.with_name('points_in_time.compact.elf');shutil.copyfile(original,compact_elf);compact(compact_elf,str(a.compiler.resolve()));hashes[label]=sha(compact_elf)
 assert hashes['baseline']==proof['qualified_elf_sha256']
 assert hashes['reviewed']=='cbc08f8c5846967b7c9cdc5cae4f832e2a0ec7c8a3534d565eebef804ae92a2d'
 results={}
 for label,build,suite,sanitizer in [('direct-normal','direct','regression','normal'),('baseline-normal','baseline','regression','normal'),('reviewed-normal','reviewed','all','normal'),('candidate-normal','candidate','all','normal'),('candidate-sanitized','candidate','all',a.sanitizer)]:
  subprocess.run([sys.executable,str(ROOT/'scripts/test_x4_points_policy.py'),'--build',str(out/build),'--utilities',str(a.utilities),'--output',str(out/label),'--suite',suite,'--sanitize',sanitizer],check=True)
  results[label]=json.loads((out/label/'qualification.json').read_text())
  assert len(results[label]['runs'])==(49 if suite=='regression' else 65),label
 frames=results['baseline-normal']['frames']
 assert len(frames)==19
 for label,report in results.items():
  assert report['frames']==frames,label
 result=dict(pins=PINS,target_hashes=hashes,baseline_exact=True,frame_comparisons=len(frames)*(len(results)-1),runs={k:len(v['runs']) for k,v in results.items()},hardware_tested=False)
 (out/'qualification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
