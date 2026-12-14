"""Read-only final audit of frozen assets and completed single-human evaluation."""
from pathlib import Path
import csv,hashlib,json,subprocess,math
import openpyxl
ROOT=Path(__file__).resolve().parents[1]
PUB=ROOT/'docs/d_final_single_20261215_v2'
PRIV=ROOT/'.local-test/final_single_v2'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def js(p):return json.loads(p.read_text('utf-8-sig'))
def table(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def metric(g,p):
 tn=sum(a==0 and b==0 for a,b in zip(g,p)); fp=sum(a==0 and b==1 for a,b in zip(g,p));fn=sum(a==1 and b==0 for a,b in zip(g,p));tp=sum(a==1 and b==1 for a,b in zip(g,p))
 div=lambda a,b:a/b if b else 0
 return dict(TN=tn,FP=fp,FN=fn,TP=tp,precision=div(tp,tp+fp),recall=div(tp,tp+fn),f1=div(2*tp,2*tp+fp+fn),macro_f1=(div(2*tp,2*tp+fp+fn)+div(2*tn,2*tn+fp+fn))/2,accuracy=div(tn+tp,len(g)))
def compare(row,m):
 for k,v in m.items():assert math.isclose(float(row[k]),v,abs_tol=1e-12),(k,row[k],v)
def main():
 original=js(ROOT/'docs/d_integration_20261215/included_D_files.json')
 for x in original:assert sha(ROOT/x['path'])==x['sha256'],x['path']
 base=js(ROOT/'docs/d_integration_20261215/remote_baseline_sha256.json');shared=[]
 for p,h in base.items():
  if p.startswith(('modules/voice/','modules/competitor/','modules/marketing/','modules/needs/output/','dataset/')):
   assert sha(ROOT/p)==h,p;shared.append(p)
 prot=js(PUB/'protocol.json')
 for group in ['frozen_sha256','new_script_sha256']:
  for p,h in prot[group].items():assert sha(ROOT/p)==h,p
 for p,h in js(PUB/'COMPLETE.json')['files_sha256'].items():assert sha(PUB/p)==h,p
 supp=js(PUB/'supplemental_report_manifest.json')
 assert sha(PUB/'D模块_单人复核留出测试_四方法报告.md')==supp['report_sha256']
 assert sha(PRIV/'D模块_单人复核留出测试_四方法结果.xlsx')==supp['private_workbook_sha256']
 gold=table(PRIV/'gold250.csv'); inp=table(PRIV/'inputs250.csv')
 assert len(gold)==len(inp)==250
 assert not {'has_need_gold','need_type_gold','notes','scorable'} & inp[0].keys()
 assert sha(PRIV/'gold250.csv')==prot['source_gold_sha256']
 mask=[i for i,r in enumerate(gold) if r['scorable']=='true'];assert len(mask)==235
 assert sum(gold[i]['has_need_gold']=='1' for i in mask)==70
 summary=table(PUB/'four_methods_holdout235.csv');bybrand=table(PUB/'by_brand_holdout235.csv');counts={}
 keys=['sentence_id','doc_id','note_id','group_id','brand_primary','sentence_text','start_char','end_char']
 for row in summary:
  method=row['method'];pred=table(PRIV/'runs'/method/'predictions250.csv');assert len(pred)==250
  for a,b,c in zip(gold,inp,pred):
   for k in keys:assert a[k]==b[k]==c[k],(method,k)
  y=[int(gold[i]['has_need_gold']) for i in mask];p=[int(pred[i]['prediction']) for i in mask]
  m=metric(y,p);compare(row,m);counts[method]=m
  errors=table(PRIV/'runs'/method/'errors.csv');assert len(errors)==m['FP']+m['FN']
  assert len(list((PRIV/'runs'/method/'raw').glob('*.json')))==250
  for br in {r['brand_primary'] for r in gold}:
   ids=[i for i in mask if gold[i]['brand_primary']==br]
   bm=metric([int(gold[i]['has_need_gold']) for i in ids],[int(pred[i]['prediction']) for i in ids])
   target=next(r for r in bybrand if r['method']==method and r['brand']==br);compare(target,bm)
 q=table(PRIV/'runs/qwen/predictions250.csv')
 assert sum(r['parse_status']!='ok' for r in q)==63
 assert sum(q[i]['parse_status']!='ok' for i in mask)==62
 assert sum(int(r['input_tokens']) for r in q)==78581
 assert sum(int(r['output_tokens']) for r in q)==1637
 assert sum(int(r['fallback_count']) for r in q)==63
 assert all(r['prediction']=='0' for r in q if r['parse_status']!='ok')
 wb=openpyxl.load_workbook(PRIV/'D模块_单人复核留出测试_四方法结果.xlsx',read_only=True)
 assert wb['250句四方法预测'].max_row==251 and wb['15句不确定_未评分'].max_row==16
 for method in counts:assert wb[method+'_错例'].max_row==1+counts[method]['FP']+counts[method]['FN']
 wb.close()
 for p in ['.local-test/final_single_v2/gold250.csv','.local-test/final_single_v2/D模块_单人复核留出测试_四方法结果.xlsx']:
  assert subprocess.run(['git','check-ignore','--',p],capture_output=True).returncode==0,p
 staged=subprocess.check_output(['git','diff','--cached','--name-only','-z']).decode('utf-8').split('\0')
 assert not [p for p in staged if p.startswith(('.local-test/','.local/','.venv-'))]
 assert js(PUB/'web_runtime_validation.json')['status']=='PASS'
 report=dict(status='PASS',original_D_files_unchanged=len(original),shared_module_and_A_files_unchanged=len(shared),frozen_original_assets_verified=len(prot['frozen_sha256']),frozen_new_scripts_verified=len(prot['new_script_sha256']),original_COMPLETE_hashes_valid=True,same_ID_text_metadata_order_all_four_methods=True,n_inputs=250,n_scored=235,n_uncertain=15,coverage=.94,positive=70,negative=165,metrics_from_prediction_files_recomputed=counts,by_brand_metrics_recomputed=20,qwen_raw_files_present=250,qwen_format_failures=63,private_workbook_readback='PASS',private_files_gitignored=True,staged_private_files=0,public_HTTP_and_Chrome_verification='PASS',training_or_parameter_change=False,paid_api_calls=0,commit_or_push=False)
 (PUB/'delivery_protection_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
