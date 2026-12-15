"""Human gold intake gate. Status inspects label/reviewer cells only, never target text."""
import argparse,collections,csv,hashlib,json,pathlib,re,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];OUT=ROOT/'.local-test';DOC=ROOT/'docs/d_delivery_20261215'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,o):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf-8')
def table(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def column(sheet,headers,name):
 col=headers.index(name)+1
 return [str(v[0]).strip() if v[0] is not None else '' for v in sheet.iter_rows(min_row=2,min_col=col,max_col=col,values_only=True)]
def inspect(path):
 import openpyxl
 w=openpyxl.load_workbook(path,read_only=True,data_only=True);s=w['标注'];headers=[v.value for v in next(s.iter_rows(min_row=1,max_row=1))]
 cols={k:column(s,headers,k) for k in ['has_need_gold','annotator','review_date']};w.close()
 n=len(cols['has_need_gold']);return {'file':str(path),'rows':n,'label_counts':dict(collections.Counter(cols['has_need_gold'])),'blank_reviewers':cols['annotator'].count(''),'blank_dates':cols['review_date'].count(''),'reviewers':sorted(set(cols['annotator'])-{''}),'ready':n==250 and all(v in ['0','1'] for v in cols['has_need_gold']) and all(cols['annotator']) and all(cols['review_date'])}
def load_full(path):
 import openpyxl
 w=openpyxl.load_workbook(path,read_only=True,data_only=True);s=w['标注'];it=s.iter_rows(values_only=True);headers=next(it);rows=[{str(k):('' if v is None else str(v) if k=='sentence_text' else str(v).strip()) for k,v in zip(headers,row)} for row in it];w.close();return rows
def normalize(s):return re.sub(r'[^\w\u4e00-\u9fff]','',s.lower())
def main():
 ap=argparse.ArgumentParser();ap.add_argument('action',choices=['status','collect']);ap.add_argument('--a',required=True);ap.add_argument('--b',required=True);ap.add_argument('--master');ap.add_argument('--adjudication');a=ap.parse_args()
 pa=pathlib.Path(a.a);pb=pathlib.Path(a.b);status={'scope':'gold/reviewer/date columns only; no target text','A':inspect(pa),'B':inspect(pb)}
 dump(DOC/'test_gate_status.json',status)
 if a.action=='status' or not(status['A']['ready'] and status['B']['ready']):
  status['result']='ready_for_collect' if status['A']['ready'] and status['B']['ready'] else 'BLOCKED_MISSING_HUMAN_GOLD';dump(DOC/'test_gate_status.json',status);print(json.dumps(status,ensure_ascii=False,indent=2));return 0 if status['result']=='ready_for_collect' else 2
 assert pa.resolve()!=pb.resolve();assert set(status['A']['reviewers']).isdisjoint(status['B']['reviewers']),'Require two independent human annotator identities'
 protocol_path=DOC/'final_test_protocol.json';protocol=json.loads(protocol_path.read_text(encoding='utf-8'))
 for rel,h in protocol['frozen_sha256'].items():assert sha(ROOT/rel)==h,rel
 assert not (OUT/'gold_release.json').exists(),'Released test is immutable'
 assert a.master,'Require original management/test_master.csv for exact source verification'
 aa=load_full(pa);bb=load_full(pb);master=table(pathlib.Path(a.master))
 assert len(aa)==len(bb)==len(master)==250
 canonical={r['sentence_id']:r for r in master};assert len(canonical)==250
 left={r['sentence_id']:r for r in aa};right={r['sentence_id']:r for r in bb};assert set(left)==set(right)==set(canonical)
 exposed=table(ROOT/'modules/needs/experiments/runs/20261212_five_brand_data_v2/data/train.csv')+table(ROOT/'modules/needs/experiments/runs/20261212_five_brand_data_v2/data/dev.csv')
 for r in aa+bb:
  for k in ['doc_id','note_id','group_id','brand_primary','sentence_text','start_char','end_char']:assert r[k]==canonical[r['sentence_id']][k],(r['sentence_id'],k,'modified source')
 for k in ['sentence_id','doc_id','note_id','group_id']:
  assert not {r[k] for r in master if r[k]} & {r[k] for r in exposed if r[k]},('leakage',k)
 assert not {r['group_id'] for r in master} & {r['experiment_group_id'] for r in exposed}
 def grams(s):return {s[i:i+3] for i in range(len(s)-2)}
 seen=[(normalize(r['sentence_text']),r['sentence_id']) for r in exposed]
 for r in master:
  s=normalize(r['sentence_text']);sg=grams(s)
  for t,tid in seen:
   assert s!=t,('duplicate',r['sentence_id'],tid)
   if len(s)>=12 and len(t)>=12:
    tg=grams(t);assert len(sg&tg)/max(1,len(sg|tg))<.8,('near_duplicate',r['sentence_id'],tid)
  seen.append((s,r['sentence_id']))
 agreement=sum(left[k]['has_need_gold']==right[k]['has_need_gold'] for k in canonical)/250
 ca=collections.Counter(r['has_need_gold'] for r in aa);cb=collections.Counter(r['has_need_gold'] for r in bb);pe=sum(ca[k]*cb[k] for k in ['0','1'])/250**2;kappa=(agreement-pe)/(1-pe) if pe<1 else None
 disagreements=[k for k in canonical if left[k]['has_need_gold']!=right[k]['has_need_gold']]
 adjudicated={}
 if disagreements and not a.adjudication:
  import openpyxl
  w=openpyxl.Workbook();s=w.active;s.title='裁决';s.append(['sentence_id','sentence_text','A_label','B_label','has_need_gold','adjudicator','review_date','reason'])
  for k in disagreements:s.append([k,canonical[k]['sentence_text'],left[k]['has_need_gold'],right[k]['has_need_gold'],'','','',''])
  OUT.mkdir(exist_ok=True);target=OUT/'adjudication_required.xlsx';assert not target.exists();w.save(target)
  dump(OUT/'annotation_agreement.json',{'agreement':agreement,'cohen_kappa':kappa,'disagreements':len(disagreements),'status':'awaiting_human_adjudication'});print('Human adjudication required:',len(disagreements));return 2
 if disagreements:
  import openpyxl
  w=openpyxl.load_workbook(a.adjudication,read_only=True,data_only=True);it=w['裁决'].iter_rows(values_only=True);heads=next(it)
  adjudicated={str(d['sentence_id']):d for vals in it if (d:=dict(zip(heads,vals))).get('sentence_id')};w.close();assert set(adjudicated)==set(disagreements)
  for k,d in adjudicated.items():assert str(d['has_need_gold']) in ['0','1'] and all(d.get(c) for c in ['adjudicator','review_date','reason'])
 gold=[]
 for k,r in canonical.items():
  item=dict(r);item.update(has_need_gold=str(adjudicated[k]['has_need_gold']) if k in adjudicated else left[k]['has_need_gold'],gold_provenance='two_independent_humans_with_adjudication' if k in adjudicated else 'two_independent_humans_agree');gold.append(item)
 OUT.mkdir(exist_ok=True);target=OUT/'gold.csv';assert not target.exists()
 with target.open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(gold[0]));w.writeheader();w.writerows(gold)
 dump(OUT/'gold_release.json',{'status':'human_gold_ready','n':250,'protocol_sha256':sha(protocol_path),'gold_sha256':sha(target),'A_sha256':sha(pa),'B_sha256':sha(pb),'master_sha256':sha(pathlib.Path(a.master)),'adjudication_sha256':sha(pathlib.Path(a.adjudication)) if a.adjudication else None,'agreement':agreement,'cohen_kappa':kappa,'disagreements':len(disagreements),'leakage_checks_passed':True,'models_run':False})
 print('250 human gold rows released; run each frozen model once.');return 0
if __name__=='__main__':sys.exit(main())
