"""Compare four frozen methods only after all 250 human-gold predictions exist."""
import argparse,csv,hashlib,json,pathlib,sys,math
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'modules/needs/experiments'))
from evaluate_rules import metrics
from sklearn.metrics import precision_recall_fscore_support,accuracy_score,confusion_matrix

def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--runs',required=True,help='directory with rules/tfidf/bert/qwen subfolders');ap.add_argument('--out',required=True);a=ap.parse_args()
 release=json.loads((ROOT/'.local-test/gold_release.json').read_text(encoding='utf-8'));assert release['status']=='human_gold_ready'
 gp=ROOT/'.local-test/gold.csv';assert sha(gp)==release['gold_sha256'];gold=read(gp);assert len(gold)==250
 base=pathlib.Path(a.runs);dest=pathlib.Path(a.out);assert not dest.exists();summary=[];brandrows=[];details={};paired=[{k:r[k] for k in ['sentence_id','sentence_text','has_need_gold','brand_primary']} for r in gold]
 for method in ['rules','tfidf','bert','qwen']:
  execution=json.loads((base/method/'execution.json').read_text(encoding='utf-8'));assert execution['input_scope']=='final250' and execution['n']==250 and execution['input_sha256']==release['gold_sha256']
  rows=read(base/method/'predictions.csv');assert [(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in rows]==[(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in gold]
  y=[r['has_need_gold'] for r in rows];p=[r['prediction'] for r in rows];assert set(p)<={'0','1'};m=metrics(y,p)
  pre,rec,f1,_=precision_recall_fscore_support(y,p,average='binary',pos_label='1',zero_division=0);macro=precision_recall_fscore_support(y,p,average='macro',zero_division=0)[2]
  for k,v in [('precision',pre),('recall',rec),('f1',f1),('macro_f1',macro),('accuracy',accuracy_score(y,p))]:assert math.isclose(m[k],v,abs_tol=1e-12)
  assert m['confusion_matrix']['matrix']==confusion_matrix(y,p,labels=['0','1']).tolist()
  summary.append({'method':method,'n':250,**{k:m[k] for k in ['precision','recall','f1','macro_f1','accuracy']},**{k:m['confusion_matrix'][k] for k in ['TN','FP','FN','TP']}})
  for b in sorted({r['brand_primary'] for r in rows}):
   rs=[r for r in rows if r['brand_primary']==b];z=metrics([r['has_need_gold'] for r in rs],[r['prediction'] for r in rs]);brandrows.append({'method':method,'brand':b,**{k:z[k] for k in ['n','precision','recall','f1','macro_f1','accuracy']}})
  for pr,pred in zip(paired,rows):pr[method+'_prediction']=pred['prediction']
  details[method]={'metrics':m,'prediction_sha256':sha(base/method/'predictions.csv'),'format_failure_count':sum(r.get('parse_status','ok')!='ok' for r in rows),'fallback_count':sum(int(r.get('fallback_count',0)) for r in rows),'seconds':execution['seconds']}
 dest.mkdir(parents=True)
 for name,rs in [('four_methods_final250.csv',summary),('by_brand_final250.csv',brandrows),('paired_final250.csv',paired)]:
  with (dest/name).open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
 (dest/'independent_verification.json').write_text(json.dumps({'status':'PASS','scope':'final250 against adjudicated independent human gold; models frozen before release','details':details},ensure_ascii=False,indent=2),encoding='utf-8');print('PASS all four methods, 250 identical IDs/text/gold, independently recomputed metrics')
if __name__=='__main__':main()
