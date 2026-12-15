from pathlib import Path
import json,csv,hashlib,collections,ast,re,subprocess
from fractions import Fraction
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent

def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def div(a,b):return Fraction(a,b) if b else Fraction(0)
meta=json.loads((BASE/'preparation_summary.json').read_text(encoding='utf-8'));included=json.loads((BASE/'included_D_files.json').read_text(encoding='utf-8'))
assert all(sha(ROOT/e['path'])==e['sha256'] for e in included)
run=ROOT/'modules/needs/experiments/runs/20261213_five_brand_qwen_v1';paired=read(run/'paired_four_methods.csv');assert len(paired)==204 and len({r['sentence_id'] for r in paired})==204
cols={'rules_v1':'rules_v1_prediction','tfidf_lr':'tfidf_lr_prediction','bert_seed42_primary':'bert_seed42_primary_prediction','qwen_zero_shot_local':'qwen_prediction'}
reported=read(run/'four_methods_comparison.csv');print('reported model names',[r['model'] for r in reported])
recomputed=[]
for row,col in zip(reported,cols.values()):
 tn=fp=fn=tp=0
 for r in paired:
  y,p=int(r['has_need_gold']),int(r[col]);tn+=int(y==0 and p==0);fp+=int(y==0 and p==1);fn+=int(y==1 and p==0);tp+=int(y==1 and p==1)
 values={'precision':float(div(tp,tp+fp)),'recall':float(div(tp,tp+fn)),'f1':float(div(2*tp,2*tp+fp+fn)),'macro_f1':float((div(2*tp,2*tp+fp+fn)+div(2*tn,2*tn+fp+fn))/2),'accuracy':float(div(tp+tn,len(paired))),'TN':tn,'FP':fp,'FN':fn,'TP':tp}
 assert all(abs(float(row[k])-v)<1e-10 for k,v in values.items()),row['model']
 recomputed.append({'model':row['model'],**values})
needs=read(ROOT/'modules/needs/integration/20261213_cross_module_v1/data/need_excerpts.csv');docs=read(ROOT/'modules/needs/integration/20261213_cross_module_v1/data/a_documents_302.csv')
assert len(needs)==310 and len(docs)==302
review=read(ROOT/'modules/needs/integration/20261214_review_confirmed_v3/data/topic_review_confirmed_v3.csv');members=read(ROOT/'modules/needs/integration/20261214_review_confirmed_v3/data/T14_member_review_confirmed_v3.csv')
assert len(review)==30 and all(r['review_is_finally_confirmed']=='true' for r in review)
assert len(members)==8 and next(r for r in members if r['sentence_id']=='D0234-01')['human_member_decision']=='不确定'
checks={'all1610copied_hashes_match':True,'four_methods204dev_metrics_independently_recomputed':True,'review30confirmed_T14eight_unchanged':True,'topic_corpus310_source_docs302':True,'new_python_syntax':True,'new_files_credentials_pattern_scan':True}
suspects=[]
for rel in [e['path'] for e in included]+['docs/d_integration_20261215/D_PROJECT_CONTEXT_HISTORY.md']:
 p=ROOT/rel
 if p.suffix in ['.py','.json','.csv','.txt','.log','.md','.html']:
  text=p.read_text(encoding='utf-8-sig',errors='replace')
  if re.search(r'(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)',text):suspects.append(rel)
 if p.suffix=='.py':ast.parse(p.read_text(encoding='utf-8-sig'))
assert not suspects,suspects
result={'status':'PASS','checks':checks,'four_methods_dev_metrics':recomputed,'full_app_started':False,'historical_scripts_portability':'not certified: absolute Windows paths and local artifacts retained in frozen logs/config; do not run import/training scripts blindly','training_reproduced':False,'independent250_read':False,'push_performed':False}
(BASE/'integration_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
