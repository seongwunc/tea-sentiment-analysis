"""Score all four once on the pre-frozen235 mask, preserving15 uncertain targets."""
import csv,hashlib,json,pathlib,sys,math,collections
ROOT=pathlib.Path(__file__).resolve().parents[1];P=ROOT/'.local-test/final_single_v2';O=ROOT/'docs/d_final_single_20261215_v2';sys.path.insert(0,str(ROOT/'modules/needs/experiments'))
from evaluate_rules import metrics
from sklearn.metrics import precision_recall_fscore_support,accuracy_score,confusion_matrix
from d_predict_single_v2 import locks,sha

def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def write(p,rows,fields=None):
 fields=fields or list(dict.fromkeys(k for r in rows for k in r))
 with p.open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
def check(rows):
 y=[r['has_need_gold'] for r in rows];p=[r['prediction'] for r in rows];m=metrics(y,p);pre,rec,f1,_=precision_recall_fscore_support(y,p,average='binary',pos_label='1',zero_division=0);macro=precision_recall_fscore_support(y,p,average='macro',labels=['0','1'],zero_division=0)[2]
 for k,v in [('precision',pre),('recall',rec),('f1',f1),('macro_f1',macro),('accuracy',accuracy_score(y,p))]:assert math.isclose(m[k],v,abs_tol=1e-12),(k,m[k],v)
 assert m['confusion_matrix']['matrix']==confusion_matrix(y,p,labels=['0','1']).tolist()
 # Third implementation: integer counts, no library F1.
 tn=sum(a=='0' and b=='0' for a,b in zip(y,p));fp=sum(a=='0' and b=='1' for a,b in zip(y,p));fn=sum(a=='1' and b=='0' for a,b in zip(y,p));tp=sum(a=='1' and b=='1' for a,b in zip(y,p));div=lambda a,b:a/b if b else 0
 expected={'precision':div(tp,tp+fp),'recall':div(tp,tp+fn),'f1':div(2*tp,2*tp+fp+fn),'macro_f1':(div(2*tp,2*tp+fp+fn)+div(2*tn,2*tn+fp+fn))/2,'accuracy':div(tn+tp,len(y))}
 for k,v in expected.items():assert abs(m[k]-v)<1e-12
 return m
def flat(m):return {**{k:m[k] for k in ['n','precision','recall','f1','macro_f1','accuracy']},**{k:m['confusion_matrix'][k] for k in ['TN','FP','FN','TP']}}
def main():
 assert not (O/'COMPLETE.json').exists(),'Final results are immutable'
 release,protocol=locks();assert sha(P/'gold250.csv')==release['gold_sha256'];gold=read(P/'gold250.csv');assert len(gold)==250
 expected=[(r['sentence_id'],r['sentence_text']) for r in gold];mask=[r['sentence_id'] for r in gold if r['has_need_gold'] in ['0','1']];assert len(mask)==235;maskset=set(mask);paired=[dict(r) for r in gold]
 allrows={};summary=[];brandrows=[];resources=[];failures=[];scored_by_method={}
 for method in ['rules','tfidf','bert','qwen']:
  folder=P/'runs'/method;complete=json.loads((folder/'COMPLETE.json').read_text(encoding='utf-8'));assert complete['protocol_sha256']==release['protocol_sha256'] and complete['n']==250 and complete['input_sha256']==release['input_sha256'];assert sha(folder/'predictions250.csv')==complete['prediction_sha256']
  pred=read(folder/'predictions250.csv');assert [(r['sentence_id'],r['sentence_text']) for r in pred]==expected
  assert all(r['prediction'] in ['0','1'] for r in pred);joined=[{**g,**p} for g,p in zip(gold,pred)];scored=[r for r in joined if r['sentence_id'] in maskset];assert [r['sentence_id'] for r in scored]==mask
  m=check(scored);scored_by_method[method]=m;summary.append({'method':method,'n_inputs':250,'n_uncertain':15,'label_coverage':.94,**flat(m)})
  errors=[dict(r,error_type='FP' if r['prediction']=='1' else 'FN') for r in scored if r['has_need_gold']!=r['prediction']]
  write(folder/'scored235.csv',scored);write(folder/'errors.csv',errors,list(scored[0])+['error_type']);write(folder/'false_positives.csv',[r for r in errors if r['error_type']=='FP'],list(scored[0])+['error_type']);write(folder/'false_negatives.csv',[r for r in errors if r['error_type']=='FN'],list(scored[0])+['error_type']);dump(folder/'metrics235.json',m)
  write(folder/'uncertain15_predictions_not_scored.csv',[r for r in joined if r['sentence_id'] not in maskset],list(joined[0]))
  for brand in sorted({r['brand_primary'] for r in gold}):
   br=[r for r in scored if r['brand_primary']==brand];n_total=sum(r['brand_primary']==brand for r in gold);z=check(br);brandrows.append({'method':method,'brand':brand,'n_inputs':n_total,'n_uncertain':n_total-len(br),'label_coverage':len(br)/n_total,**flat(z)})
  for row,pr in zip(paired,pred):row[method+'_prediction']=pr['prediction']
  inv=[json.loads(p.read_text(encoding='utf-8')) for p in folder.glob('invocation_*.json')];resources.append({'method':method,'n_inputs':250,'invocations':len(inv),'load_seconds':sum(r['load_seconds'] for r in inv),'total_seconds_including_reloads':sum(r['total_seconds'] for r in inv),'max_sampled_process_rss_bytes':max(r['process_peak_sampled_rss_bytes'] for r in inv),'peak_gpu_allocated_bytes':max(r['gpu_peak_allocated_bytes'] for r in inv),'peak_gpu_reserved_bytes':max(r['gpu_peak_reserved_bytes'] for r in inv),'api_charge_cny':0,'electricity':'not metered','device':inv[0]['device']})
  if method=='qwen':
   from run_five_brand_qwen import guarded_json
   for pr in pred:
    raw=json.loads((folder/'raw'/f"{int(pr['input_index']):04d}.json").read_text(encoding='utf-8'));p,status,reason=guarded_json(raw['raw_return'])
    if raw['parse_status']=='ok':assert p==pr['prediction'] and status=='ok'
    else:assert pr['prediction']=='0' and int(pr['fallback_count'])==1
   for scope,rs in [('all250',pred),('scorable235',[r for r in pred if r['sentence_id'] in maskset])]:
    bad=[r for r in rs if r['parse_status']!='ok'];failures.append({'scope':scope,'n':len(rs),'format_or_generation_failures':len(bad),'failure_rate':len(bad)/len(rs),'fallback_count':sum(int(r['fallback_count']) for r in rs),'parse_status_counts':dict(collections.Counter(r['parse_status'] for r in rs)),'input_tokens':sum(int(r['input_tokens']) for r in rs if r.get('input_tokens')),'output_tokens':sum(int(r['output_tokens']) for r in rs if r.get('output_tokens'))})
   for brand in sorted({r['brand_primary'] for r in pred}):
    rs=[r for r in pred if r['brand_primary']==brand];bad=[r for r in rs if r['parse_status']!='ok'];failures.append({'scope':'brand:'+brand,'n':len(rs),'format_or_generation_failures':len(bad),'failure_rate':len(bad)/len(rs),'fallback_count':sum(int(r['fallback_count']) for r in rs),'parse_status_counts':dict(collections.Counter(r['parse_status'] for r in rs))})
   write(folder/'failures.csv',[r for r in joined if r.get('parse_status')!='ok'],list(joined[0]))
 write(P/'paired250.csv',paired);write(O/'four_methods_holdout235.csv',summary);write(O/'by_brand_holdout235.csv',brandrows);write(O/'resource_accounting.csv',resources);dump(O/'qwen_format_audit.json',failures)
 verification={'status':'PASS','n_inputs_identical':250,'n_scored_identical':235,'n_uncertain':15,'coverage':.94,'mask_fixed_before_predictions':True,'gold_unchanged':sha(P/'gold250.csv')==release['gold_sha256'],'protocol_sha256':release['protocol_sha256'],'same_ID_text_order_for_all_methods':True,'metric_implementations':['frozen evaluate_rules.metrics','sklearn','independent integer counts'],'qwen_raw_reparsed_with_frozen_parser':True,'model_retrained':False,'prompt_changed':False,'independent_annotators':1,'AI_assisted_gold':True,'kappa':'not applicable','api_calls':0,'primary_BERT_chosen_before_test':True}
 dump(O/'independent_verification.json',verification);dump(O/'metrics_by_method.json',scored_by_method)
 dump(O/'COMPLETE.json',{'status':'COMPLETE','scope':'250 holdout inputs,235 single-human AI-assisted reviewed labels; not250 full binary gold','files_sha256':{str(p.relative_to(O)):sha(p) for p in O.rglob('*') if p.is_file() and p.name!='COMPLETE.json'}})
 print(json.dumps({'verification':verification,'comparison':summary,'resources':resources,'qwen':failures[:2]},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
