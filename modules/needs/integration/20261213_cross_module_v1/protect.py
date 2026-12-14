from pathlib import Path
import hashlib,json,sys,datetime
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
V3=ROOT/'modules/needs/experiments/runs/20261213_topics_v3'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def expected_files():
 m={}
 for rel,h in json.loads((V3/'final_artifact_sha256.json').read_text(encoding='utf-8')).items():m[V3/rel]=h
 for rel,h in json.loads((V3/'parent_topics_v2_manifest.json').read_text(encoding='utf-8')).items():m[V3.parent/'20261213_topics_v2'/rel]=h
 for run,files in json.loads((V3/'classification_frozen_before.json').read_text(encoding='utf-8')).items():
  for rel,h in files.items():m[V3.parent/run/rel]=h
 for rel,h in json.loads((V3/'protected_before.json').read_text(encoding='utf-8')).items():m[ROOT/rel]=h
 return m
def check():
 expected=expected_files();actual={};bad=[]
 for p,h in expected.items():
  v=sha(p) if p.exists() else 'MISSING';actual[str(p.relative_to(ROOT))]=v
  if v!=h:bad.append(str(p.relative_to(ROOT)))
 result={'status':'PASS' if not bad else 'FAIL','checked_files':len(actual),'mismatches':bad,'actual_sha256':actual,'independent_test_content_opened':False}
 return result
if __name__=='__main__':
 result=check();target='protection_before.json' if sys.argv[1]=='before' else 'protection_after.json'
 (OUT/target).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in result.items() if k!='actual_sha256'},ensure_ascii=False))
 if result['status']!='PASS':raise SystemExit(1)
