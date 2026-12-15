"""Copy local-only frozen models and isolated environments; never copy sealed test."""
import argparse,concurrent.futures,hashlib,json,pathlib,shutil,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/d_delivery_20261215'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def main():
 a=argparse.ArgumentParser();a.add_argument('--source',required=True);a.add_argument('--phase',choices=['models','tfidf','bert','topics'],default='models');args=a.parse_args();src=pathlib.Path(args.source).resolve()
 assert src!=ROOT
 started=time.time();records=[]
 def cp(item):
  s,d,expected=item;d.parent.mkdir(parents=True,exist_ok=True)
  if not d.exists():shutil.copy2(s,d)
  digest=sha(d)
  assert digest==(expected or sha(s)),str(d)
  return {'path':str(d.relative_to(ROOT)).replace('\\','/'),'bytes':d.stat().st_size,'sha256':digest}
 jobs=[]
 for x in json.loads((ROOT/'docs/d_integration_20261215/local_only_model_artifacts.json').read_text(encoding='utf-8')):
  jobs.append((src/x['path'],ROOT/x['path'],x['sha256']))
 for s in (src/'modules/needs/experiments/pretrained').rglob('*'):
  if s.is_file() and 'download_parts' not in s.parts and '__pycache__' not in s.parts:
   jobs.append((s,ROOT/s.relative_to(src),None))
 if args.phase=='models':
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   for v in pool.map(cp,jobs):records.append(v)
 if args.phase=='models':
  (OUT/'local_model_manifest.json').write_text(json.dumps({'files':records,'seconds':time.time()-started,'test_copied':False,'download_parts_copied':False},ensure_ascii=False,indent=2),encoding='utf-8')
  print('models copied and SHA256 verified',len(records),flush=True)
  return
 envs=[]
 for name in ['.venv-'+args.phase]:
  target=ROOT/name
  # Rebuild launcher/config for the new location, then copy installed libraries.
  cfg=(src/name/'pyvenv.cfg').read_text(encoding='utf-8');home=next(x.split('=',1)[1].strip() for x in cfg.splitlines() if x.startswith('home ='))
  base=pathlib.Path(home)/'python.exe'
  subprocess.run([str(base),'-m','venv','--without-pip',str(target)],check=True)
  srcpkg=src/name/'Lib/site-packages';dstpkg=target/'Lib/site-packages'
  def cpkg(s):
   d=dstpkg/s.relative_to(srcpkg);d.parent.mkdir(parents=True,exist_ok=True)
   if not d.exists() or d.stat().st_size!=s.stat().st_size:shutil.copy2(s,d)
  files=[s for s in srcpkg.rglob('*') if s.is_file() and '__pycache__' not in s.parts and s.suffix!='.pyc']
  with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:list(pool.map(cpkg,files))
  for pth in (target/'Lib/site-packages').glob('*.pth'):
   text=pth.read_text(encoding='utf-8')
   text=text.replace(str(src/'.venv-bert/Lib/site-packages'),'../../../.venv-bert/Lib/site-packages')
   pth.write_text(text,encoding='utf-8')
  result=subprocess.run([str(target/'Scripts/python.exe'),'-m','pip','freeze'],capture_output=True,text=True,check=True)
  (OUT/(name.removeprefix('.')+'.requirements.lock.txt')).write_text(result.stdout,encoding='utf-8')
  envs.append({'name':name,'base_python':str(base),'package_lines':len(result.stdout.splitlines()),'environment_recreated_at_destination':True})
  print('environment prepared',name,flush=True)
 (OUT/('environment_'+args.phase+'.json')).write_text(json.dumps({'environments':envs,'seconds':time.time()-started,'base_python_required_on_other_computers':True},ensure_ascii=False,indent=2),encoding='utf-8')
 print('DELIVERY_COPY_COMPLETE',flush=True)
if __name__=='__main__':main()
