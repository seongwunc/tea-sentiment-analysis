"""User-confirmed single-human AI-assisted holdout release; no inference or label edits."""
import csv,datetime,hashlib,json,pathlib,re,shutil,sys,collections
import openpyxl
ROOT=pathlib.Path(__file__).resolve().parents[1]
PRIVATE=ROOT/'.local-test/final_single_v2'
PUBLIC=ROOT/'docs/d_final_single_20261215_v2'
FIELDS=['sentence_id','doc_id','note_id','group_id','brand_primary','sentence_text','start_char','end_char']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rows,fields):
 with p.open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def workbook(p):
 w=openpyxl.load_workbook(p,read_only=True,data_only=True);it=w['标注'].iter_rows(values_only=True);headers=next(it)
 rows=[]
 for vals in it:
  r={}
  for k,v in zip(headers,vals):
   if isinstance(v,(datetime.datetime,datetime.date)):v=v.strftime('%Y-%m-%d')
   r[k]='' if v is None else str(v)
  rows.append(r)
 w.close();return rows
def norm(s):return re.sub(r'[^\w\u4e00-\u9fff]','',s.lower())
def grams(s):return {s[i:i+3] for i in range(len(s)-2)}
def main():
 assert not (PRIVATE/'release.json').exists(),'Released version is append-only'
 PRIVATE.mkdir(parents=True,exist_ok=True);PUBLIC.mkdir(parents=True,exist_ok=True)
 src=ROOT/'.local-test/intake_ai_reference_20261215'
 a=src/'独立测试_标注员A_AI辅助参考版.xlsx';b=src/'独立测试_标注员B_AI辅助参考版.xlsx'
 prior=json.loads((src/'intake_status.json').read_text(encoding='utf-8'))
 assert sha(a)==prior['files'][0]['sha256'] and sha(b)==prior['files'][1]['sha256']
 # User's confirmation supersedes old two-annotator plan before first test score.
 confirmation={'date':'2026-12-15','user_statement':'是','confirmed_question':'这235条0／1标签是否都已经由你逐句看过原句、独立作出最终判断，而不是直接照抄AI建议？','scope':'235 binary labels personally reviewed; remaining15uncertain preserved','annotator_count':1,'annotator':'黄俊乐','ai_assistance':True,'A_B_are_not_independent_annotators':True,'blind_AI_free_gold_claimed':False}
 dump(PRIVATE/'human_confirmation.json',confirmation)
 aa=workbook(a);bb=workbook(b);assert len(aa)==len(bb)==250
 am={r['sentence_id']:r for r in aa};bm={r['sentence_id']:r for r in bb};assert len(am)==len(bm)==250 and set(am)==set(bm)
 masterpath=pathlib.Path(r'C:\Users\wongc\Downloads\tea-sentiment-analysis-main\annotation\needs_experiment_20261209\management\test_master.csv')
 master=read(masterpath);assert len(master)==250 and set(am)=={r['sentence_id'] for r in master}
 for m in master:
  for field in FIELDS:assert m[field]==am[m['sentence_id']][field]==bm[m['sentence_id']][field],('source mismatch',m['sentence_id'],field)
  for field in ['has_need_gold','need_type_gold','annotator','review_date']:
   assert am[m['sentence_id']][field]==bm[m['sentence_id']][field],('A/B conflict',m['sentence_id'],field)
  r=am[m['sentence_id']];assert r['has_need_gold'] in ['0','1','uncertain'];assert r['annotator']=='黄俊乐' and r['review_date']=='2026-12-15'
  if r['has_need_gold']=='uncertain':assert r['uncertainty_reason'].strip()
 labels=collections.Counter(r['has_need_gold'] for r in aa);assert labels=={'0':165,'1':70,'uncertain':15}
 data=ROOT/'modules/needs/experiments/runs/20261212_five_brand_data_v2/data'
 exposed=read(data/'all866_with_provenance.csv')
 overlaps={}
 for key in ['sentence_id','doc_id','note_id','group_id']:
  overlaps[key]=len({r[key] for r in master if r[key]}&{r[key] for r in exposed if r.get(key)})
 overlaps['experiment_group_id']=len({r['group_id'] for r in master}&{r['experiment_group_id'] for r in exposed if r.get('experiment_group_id')})
 historical=read(ROOT/'modules/needs/experiments/runs/20261213_topics_v3/data/legacy400_snapshot.csv')
 print('legacy400 schema',list(historical[0]),flush=True)
 texts=[(norm(r['sentence_text']),r['sentence_id'],'development866') for r in exposed]
 field=next(k for k in ['need_sentence','sentence','raw_excerpt','sentence_text'] if k in historical[0])
 texts.extend((norm(r[field]),r.get('sentence_id',r.get('need_id','legacy')),'historical400') for r in historical)
 exact=[];near=[]
 prepared=[(s,grams(s),sid,scope) for s,sid,scope in texts]
 for m in master:
  s=norm(m['sentence_text']);sg=grams(s)
  for t,tg,tid,scope in prepared:
   if s==t:exact.append({'test_id':m['sentence_id'],'other_id':tid,'scope':scope})
   elif len(s)>=12 and len(t)>=12:
    jac=len(sg&tg)/max(1,len(sg|tg))
    if jac>=.8:near.append({'test_id':m['sentence_id'],'other_id':tid,'scope':scope,'jaccard':jac})
  prepared.append((s,sg,m['sentence_id'],'within_test'))
 audit={'source_rows':250,'source_ID_and_text_matches_master':True,'same_labels_by_ID_across_A_B':True,'metadata_difference_audit':'initial_intake_difference_audit.json; A reasoning canonical and B retained separately','source_master_sha256':sha(masterpath),'source_A_sha256':sha(a),'source_B_sha256':sha(b),'scope':'all866 development candidates, historical400 need excerpts and within-test; exact/source-thread/group/normalized trigram Jaccard>=.8','overlap_counts':overlaps,'exact_duplicate_count':len(exact),'near_duplicate_count':len(near),'details_exact':exact,'details_near':near,'public_pretraining_overlap':'unknown; cannot establish absence','test_text_used_for_tuning':False}
 dump(PRIVATE/'data_audit.json',audit)
 assert not any(overlaps.values()) and not exact and not near,'Leakage/source conflict detected; do not run inference'
 gold=[];inputs=[]
 for m in master:
  r=am[m['sentence_id']];inputs.append({k:m[k] for k in FIELDS});gold.append({**{k:m[k] for k in FIELDS},**{k:r[k] for k in ['has_need_gold','need_type_gold','uncertainty_reason','annotator','review_date','notes']},'scorable':str(r['has_need_gold'] in ['0','1']).lower(),'B_uncertainty_reason_preserved':bm[m['sentence_id']]['uncertainty_reason'],'B_notes_preserved':bm[m['sentence_id']]['notes'],'label_provenance':'single_human_reviewed_AI_assisted_user_confirmed'})
 write(PRIVATE/'inputs250.csv',inputs,FIELDS);write(PRIVATE/'gold250.csv',gold,list(gold[0]));write(PRIVATE/'uncertain15.csv',[r for r in gold if r['has_need_gold']=='uncertain'],list(gold[0]))
 counts=[]
 for brand in sorted({r['brand_primary'] for r in gold}):
  rs=[r for r in gold if r['brand_primary']==brand];c=collections.Counter(r['has_need_gold'] for r in rs);counts.append({'brand':brand,'n_inputs':len(rs),'positive':c['1'],'negative':c['0'],'uncertain':c['uncertain'],'n_scored':c['0']+c['1'],'coverage':(c['0']+c['1'])/len(rs)})
 write(PUBLIC/'label_counts_by_brand.csv',counts,list(counts[0]))
 old=ROOT/'docs/d_delivery_20261215/final_test_protocol.json';frozen=json.loads(old.read_text(encoding='utf-8'))
 for rel,h in frozen['frozen_sha256'].items():assert sha(ROOT/rel)==h,rel
 scriptpaths=['scripts/d_release_single_v2.py','scripts/d_predict_single_v2.py','scripts/d_score_single_v2.py']
 protocol={'version':'single_human_AI_assisted_holdout_v2','frozen_at':datetime.datetime.now().isoformat(),'replaces_for_this_run':'two-annotator protocol; old protocol immutable','change_authorization':'user confirms personally reviewed235 binary labels; accepts one annotator','revision_before_any_test_prediction_or_score':True,'input_n':250,'scorable_n':235,'uncertain_n':15,'coverage':.94,'positive':70,'negative':165,'scoring_mask':'fixed by human labels before prediction; has_need_gold in {0,1}; predict all250; score same235 in all methods','uncertain_policy':'preserve labels, do not infer gold from model, no FP/FN designation for15; report coverage and class/brand distribution','annotator_count':1,'ai_assistance':True,'independent_double_annotation':False,'kappa':'not_applicable','limitations':['single reviewer with AI reference exposure; potential anchoring and error','reviewer participated in D development; not blind independent human panel','235 evaluable subset may have selection bias; not full250 binary performance','public pretraining overlap unknown'],'primary_model':'frozen BERT seed42 epoch1; no test-based selection','model_protocol_parent_sha256':sha(old),'source_input_sha256':sha(PRIVATE/'inputs250.csv'),'source_gold_sha256':sha(PRIVATE/'gold250.csv'),'audit_sha256':sha(PRIVATE/'data_audit.json'),'inference_inputs_exclude_gold':True,'qwen':'original zero-shot prompt; greedy BF16 CUDA,32maxnewtokens,strict JSON,invalid/generation_limit/runtime_error to0; one attempt; no prompt repair','budget':'local, no APIs; predict250 each method; resume infrastructure only; no retraining','primary_metrics':['Precision','Recall','F1','Macro-F1','Accuracy','TN','FP','FN','TP','per_brand','coverage','Qwen parsing/fallback'],'frozen_sha256':frozen['frozen_sha256'], 'new_script_sha256':{p:sha(ROOT/p) for p in scriptpaths}}
 dump(PUBLIC/'protocol.json',protocol)
 dump(PRIVATE/'release.json',{'status':'single_human_reviewed_AI_assisted_ready','n_inputs':250,'n_scored':235,'uncertain':15,'protocol_sha256':sha(PUBLIC/'protocol.json'),'input_sha256':sha(PRIVATE/'inputs250.csv'),'gold_sha256':sha(PRIVATE/'gold250.csv'),'confirmation_sha256':sha(PRIVATE/'human_confirmation.json'),'audit_passed':True,'predictions_started':False})
 dump(PUBLIC/'release_summary.json',{'status':'PASS','n_inputs':250,'n_scored':235,'uncertain':15,'coverage':.94,'annotation':'single human reviewed, AI-assisted, user confirmed; no second independent annotation','source_integrity_and_leakage_audit_passed':True,'all_overlap_counts':overlaps,'near_duplicates':0,'exact_duplicates':0,'test_scores_not_yet_generated':True,'confirmation':confirmation})
 print('PASS RELEASE250, SCORE235, UNCERTAIN15, coverage94%; no inference',flush=True)
if __name__=='__main__':main()
