"""Final read-only protection and delivery verification. No blind target text."""
from pathlib import Path
import ast,csv,hashlib,json,subprocess,sys,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/d_delivery_20261215'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def table(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
 original=load(OUT/'baseline_included_D_files.json')
 for x in original:assert sha(ROOT/x['path'])==x['sha256'],x['path']
 local=load(OUT/'local_model_manifest.json')
 for x in local['files']:assert sha(ROOT/x['path'])==x['sha256'],x['path']
 protocol=load(OUT/'final_test_protocol.json')
 for rel,h in protocol['frozen_sha256'].items():assert sha(ROOT/rel)==h,rel
 baseline=load(ROOT/'docs/d_integration_20261215/remote_baseline_sha256.json')
 shared_changed=[];preserved=[]
 for rel,h in baseline.items():
  if rel.startswith(('modules/voice/','modules/competitor/','modules/marketing/','modules/needs/output/','dataset/')):
   assert sha(ROOT/rel)==h,rel;preserved.append(rel)
 paired=table(ROOT/'modules/needs/experiments/runs/20261213_five_brand_qwen_v1/paired_four_methods.csv');assert len(paired)==204
 expected=table(ROOT/'modules/needs/experiments/runs/20261213_five_brand_qwen_v1/four_methods_comparison.csv')
 recomputed=[]
 for record,col in zip(expected,['rules_v1_prediction','tfidf_lr_prediction','bert_seed42_primary_prediction','qwen_prediction']):
  tn=sum(r['has_need_gold']=='0' and r[col]=='0' for r in paired);fp=sum(r['has_need_gold']=='0' and r[col]=='1' for r in paired);fn=sum(r['has_need_gold']=='1' and r[col]=='0' for r in paired);tp=sum(r['has_need_gold']=='1' and r[col]=='1' for r in paired)
  div=lambda n,d:n/d if d else 0
  m={'precision':div(tp,tp+fp),'recall':div(tp,tp+fn),'f1':div(2*tp,2*tp+fp+fn),'macro_f1':(div(2*tp,2*tp+fp+fn)+div(2*tn,2*tn+fp+fn))/2,'accuracy':(tn+tp)/204,'TN':tn,'FP':fp,'FN':fn,'TP':tp}
  for k,v in m.items():assert abs(float(record[k])-v)<1e-12
  recomputed.append({'model':record['model'],**m})
 for method in ['rules','tfidf','bert']:
  e=load(OUT/('replay_'+method)/'execution.json');assert e['n']==204 and e['all_frozen_predictions_reproduced'] and not e['model_fitted']
 assert load(OUT/'replay_qwen_smoke/execution.json')['n']==1
 topic=load(OUT/'topics_model_reload_validation.json');assert topic['status']=='PASS' and len(topic['models_verified'])==18
 assert load(OUT/'web_runtime_validation.json')['status']=='PASS'
 assert load(OUT/'runtime_data_validation.json')['status']=='PASS'
 gate=load(OUT/'test_gate_status.json');assert gate['result']=='BLOCKED_MISSING_HUMAN_GOLD'
 assert not (ROOT/'.local-test/gold.csv').exists()
 for p in (ROOT/'scripts').glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'))
 blobs=[]
 for item in local['files']:
  p=ROOT/item['path'];result=subprocess.run(['git','check-ignore','--',str(p.relative_to(ROOT))],capture_output=True,text=True)
  if p.suffix in ['.safetensors','.pt','.bin','.joblib','.pkl','.npy','.npz']:assert result.returncode==0,str(p)
 for name in ['.venv-tfidf','.venv-bert','.venv-topics']:
  result=subprocess.run([str(ROOT/name/'Scripts/python.exe'),'-c','import sys; print(sys.prefix)'],capture_output=True,text=True,check=True);assert str(ROOT/name).lower() in result.stdout.lower()
 staged=subprocess.run(['git','diff','--cached','--name-only','-z'],capture_output=True,check=True).stdout.decode().split('\0')
 prohibited=[p for p in staged if p and (p.startswith(('.local/','.local-test/','.venv-')) or p.endswith(('.safetensors','.pt','.joblib','.pkl','.npy','.npz')))]
 assert not prohibited,prohibited
 for pth in (ROOT/'.venv-topics/Lib/site-packages').glob('*.pth'):assert 'Downloads' not in pth.read_text(encoding='utf-8'),str(pth)
 result={'status':'PASS','original_D_files_unchanged':len(original),'shared_module_and_A_files_unchanged':len(preserved),'restored_model_cache_files_sha256_verified':len(local['files']),'restored_model_cache_bytes':sum(x['bytes'] for x in local['files']),'frozen_test_protocol_assets':len(protocol['frozen_sha256']),'environment_count':3,'full_dev_replays':['rules','tfidf','bert'],'qwen_smoke_rows':1,'topic_models_reloaded':18,'four_methods_original_dev_metrics_recomputed':recomputed,'test_status':'BLOCKED_MISSING_HUMAN_GOLD','test_text_used':False,'final_test_predictions_generated':False,'paid_api_calls':0,'commit_or_push':False,'limits':['new-machine environment install not executed','real final250 pipeline pending human labels','B official sentiment version unresolved','18 prior evidence signoffs and need-target brands pending','Plotly bundle approx4.97MB uncompressed; build warning retained']}
 (OUT/'final_delivery_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
