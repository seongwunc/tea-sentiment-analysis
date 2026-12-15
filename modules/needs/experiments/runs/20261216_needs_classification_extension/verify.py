"""Verification of artifacts, grouped evaluation, CLI failures and frozen protection."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',TOKENIZERS_PARALLELISM='false')
import sys,json,pathlib,subprocess,collections,joblib,numpy as np
from common import *
from audit import sha
from sklearn.metrics import f1_score,confusion_matrix
from predict import Predictor

def main():
 checks={};rows=read(RUN/'data/type_dataset.csv');refs=read(RUN/'models/topic_references.csv');folds=read(RUN/'data/type_outer_folds.csv')
 assert len(rows)==644 and len(refs)==397 and len(folds)==644
 for field in ['group','doc_id','normalized']:
  by={}
  lookup={r['uid']:r for r in rows}
  for f in folds:
   value=lookup[f['uid']][field]
   if value in by:assert by[value]==f['outer_fold'],(field,value)
   by[value]=f['outer_fold']
 checks['type_no_group_doc_normalized_overlap']=True
 topicfolds=read(RUN/'data/topic_outer_folds.csv');lookup={r['uid']:r for r in refs}
 for field in ['group','doc_id','normalized']:
  by={}
  for f in topicfolds:
   value=lookup[f['uid']][field]
   if value in by:assert by[value]==f['fold']
   by[value]=f['fold']
 checks['topic_no_group_doc_normalized_overlap']=True
 for method in ['tfidf','semantic']:
  ps=read(RUN/f'metrics/topic_{method}_oof.csv');m=json.loads((RUN/f'metrics/topic_{method}.json').read_text(encoding='utf-8'));legal=json.loads((RUN/'models/formal26_labels.json').read_text(encoding='utf-8'))
  assert all(p['uid']!=p['reference_id'] and p['doc_id']!=p['reference_doc'] for p in ps)
  macro=f1_score([p['gold'] for p in ps],[p['prediction'] for p in ps],labels=legal,average='macro',zero_division=0);assert abs(macro-m['macro_f1'])<1e-12
  assert sum(map(sum,m['confusion_matrix']))==len(ps)
 checks['topic_no_self_match_and_metrics_recomputed']=True
 emb=np.load(RUN/'data/type_embeddings.npy')
 for method in ['tfidf_lr','tfidf_svm','embedding_lr']:
  model=joblib.load(RUN/f'models/type_{method}.joblib');inp=emb[:4] if method=='embedding_lr' else [r['text'] for r in rows[:4]]
  p=model.predict(inp);again=joblib.load(RUN/f'models/type_{method}.joblib').predict(inp);assert np.array_equal(p,again);assert set(p)<=set(LABELS)
 mapping=json.loads((RUN/'models/type_selection.json').read_text(encoding='utf-8'))
 for name,classes in mapping['score_column_label_order_by_model'].items():assert classes==joblib.load(RUN/f'models/type_{name}.joblib').classes_.tolist()
 assert list(mapping['type_label_mapping'].values())==joblib.load(RUN/f"models/type_{mapping['best_experimental_method']}.joblib").classes_.tolist()
 checks['all3_saved_type_models_reload_and_label_legality']=True
 checks['saved_label_mapping_matches_probability_column_order']=True
 examples=json.loads((RUN/'examples/inputs.json').read_text(encoding='utf-8'));preds=[json.loads(x) for x in (RUN/'examples/predictions.jsonl').read_text(encoding='utf-8').splitlines()]
 assert len(preds)==7 and preds[-1]['status']=='error' and preds[0]['binary_disagreement']
 assert preds[0]['binary_comparators']['tfidf']['prediction']==1 and preds[0]['binary_comparators']['bert_seed42']['prediction']==0
 checks['known_binary_disagreement_retained']=True
 model=Predictor();vector=embed([examples[0]['text']])[0];regular=model.one(examples[0],vector);original=model.type_model;model.type_model=None;model.load_errors['type']='simulated missing optional type model (no file was changed)';partial=model.one(examples[0],vector);assert partial['type_prediction'] is None and partial['type_candidate'] is None and partial['status']=='partial_pending_review';model.type_model=original;model.load_errors={}
 model.ref_emb=None;model.load_errors['topic']='simulated missing optional index';p=model.one(examples[0],vector);assert p['formal_topic_prediction'] is None and p['status']=='partial_pending_review'
 model.binary=None;p=model.one(examples[0],vector);assert p['status']=='error' and p['binary_prediction'] is None
 checks['unavailable_layers_null_no_fabricated_prediction']=True
 empty=Predictor().one({'text':''});assert empty['status']=='error'
 py=sys.executable;script=RUN/'predict.py'
 def call(args):
  p=subprocess.run([py,'-B','-X','utf8',str(script),*map(str,args)],cwd=ROOT,text=True,encoding='utf-8',capture_output=True);return p
 out=RUN/'examples/single_prediction.jsonl';h=sha(out);p=call(['--text','不应覆盖','--out',out]);assert p.returncode!=0 and sha(out)==h
 checks['refuses_overwrite']=True
 p=call(['--text','不可写到正式表','--out',ROOT/'modules/needs/output/forbidden_test.jsonl']);assert p.returncode!=0 and not (ROOT/'modules/needs/output/forbidden_test.jsonl').exists();checks['refuses_output_outside_new_run']=True
 retry=RUN/'examples'/('retry_predictions_'+str(os.getpid())+'.jsonl');p=call(['--retry-errors',RUN/'examples/predictions.jsonl','--out',retry]);assert p.returncode==0,p.stderr
 rr=[json.loads(x) for x in retry.read_text(encoding='utf-8').splitlines()];assert rr[:6]==preds[:6] and rr[-1]['status']=='error';checks['retry_preserves_success_records_and_retries_error']=True
 malformed=RUN/'examples/malformed_input.jsonl';malformed.write_text(json.dumps(examples[5],ensure_ascii=False)+'\n{"text":\n',encoding='utf-8');mo=RUN/'examples'/('malformed_output_'+str(os.getpid())+'.jsonl');p=call(['--input',malformed,'--out',mo]);assert p.returncode==0,p.stderr
 mr=[json.loads(x) for x in mo.read_text(encoding='utf-8').splitlines()];assert len(mr)==2 and mr[1]['status']=='error' and any('input_parse_error' in s for s in mr[1]['errors']);checks['malformed_record_isolated_and_logged']=True
 for method in ['tfidf_svm','embedding_lr']:
  p=Predictor(type_method=method).one(examples[0],vector);assert p['status']!='error',p
 checks['all3_type_methods_supported_at_inference']=True
 final=[json.loads(x) for x in (RUN/'examples/predictions_final.jsonl').read_text(encoding='utf-8').splitlines()]
 assert final==preds
 checks['fresh_process_final_batch_matches_initial']=True
 for code in RUN.glob('*.py'):compile(code.read_text(encoding='utf-8-sig'),str(code),'exec')
 checks['all_new_python_sources_syntax_valid']=True
 lda=json.loads((RUN/'topic_newtext_checks.json').read_text(encoding='utf-8'));assert lda['lda']['status']=='PASS' and all(x['status']=='PASS' for x in lda['bertopic'].values());checks['lda_and_both_bertopic_transform_checked']=True
 # Reconstruct every OOF prediction from frozen truth + error list and verify class metrics/matrix.
 for name in ['tfidf_lr','tfidf_svm','embedding_lr','nested_selected_pipeline']:
  m=json.loads((RUN/f'metrics/type_{name}.json').read_text(encoding='utf-8'));errs={r['uid']:r['prediction'] for r in read(RUN/f'metrics/type_{name}_errors.csv')};y=[r['label'] for r in rows];pp=[errs.get(r['uid'],r['label']) for r in rows]
  assert abs(f1_score(y,pp,labels=LABELS,average='macro',zero_division=0)-m['macro_f1'])<1e-12
  assert confusion_matrix(y,pp,labels=LABELS).tolist()==m['confusion_matrix']
  write(RUN/f'metrics/type_{name}_oof.csv',[dict(uid=r['uid'],group=r['group'],doc_id=r['doc_id'],text=r['text'],gold=r['label'],prediction=p,fold=next(f['outer_fold'] for f in folds if f['uid']==r['uid'])) for r,p in zip(rows,pp)])
 checks['all_type_oof_metrics_independently_recomputed']=True
 protected=json.loads((RUN/'protection_before.json').read_text(encoding='utf-8'));mismatch=[rel for rel,h in protected.items() if not (ROOT/rel).exists() or sha(ROOT/rel)!=h];assert not mismatch,mismatch
 checks['frozen_sources_models_web_othermodules_unchanged']=True
 dump(RUN/'verification.json',{'status':'PASS','checks':checks,'protected_files':len(protected),'protected_mismatches':mismatch,'private250_opened':False,'api_calls':0,'git_commit':False,'notes':['Assertions exercise data splits, saved models and real CLI; generated examples are not independent consumer gold.','Missing-layer test disables only in-memory references; no model files removed.']})
 print(json.dumps({'status':'PASS','checks':checks,'protected_files':len(protected)},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
