"""Offline experimental hierarchical prediction. Never writes official business data."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1')
import argparse,json,pathlib,sys,joblib,numpy as np
from common import *
class Predictor:
 def __init__(self,with_bert=False,type_method=None):
  sys.path.insert(0,str(BASE));from needs_rule_baseline import predict
  self.rules=predict;self.load_errors={};self.binary=None
  try:self.binary=joblib.load(OLD/'20261212_five_brand_baselines_v2/tfidf_lr/model.joblib')
  except Exception as e:self.load_errors['binary']=f'{type(e).__name__}: {e}'
  selection=json.loads((RUN/'models/type_selection.json').read_text(encoding='utf-8'));self.type_method=type_method or selection['best_experimental_method'];self.type_model=None
  try:self.type_model=joblib.load(RUN/f'models/type_{self.type_method}.joblib')
  except Exception as e:self.load_errors['type']=f'{type(e).__name__}: {e}'
  self.refs=[];self.ref_emb=None;self.index=None;self.legal=set();self.bert=None;self.tokenizer=None
  try:
   self.refs=read(RUN/'models/topic_references.csv');self.ref_emb=np.load(RUN/'models/topic_reference_embeddings.npy');self.index=joblib.load(RUN/'models/topic_tfidf_index.joblib');self.legal=set(json.loads((RUN/'models/formal26_labels.json').read_text(encoding='utf-8')))
  except Exception as e:self.load_errors['topic']=f'{type(e).__name__}: {e}'
  if with_bert:
   import torch
   from transformers import AutoTokenizer,BertForSequenceClassification
   try:
    torch.set_num_threads(4);folder=OLD/'20261212_five_brand_bert_v4/seed_42/best_checkpoint';self.tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True);self.bert=BertForSequenceClassification.from_pretrained(folder,local_files_only=True,attn_implementation='eager').to('cpu').eval()
   except Exception as e:self.load_errors['bert_comparator']=f'{type(e).__name__}: {e}'
 def one(self,item,vector=None):
  base={'doc_id':item.get('doc_id'),'text':item.get('text'),'brand':item.get('brand'),'source':item.get('source'),'binary_prediction':None,'binary_model':'frozen_tfidf_lr_v2','binary_score':None,'binary_comparators':{},'binary_disagreement':None,'type_prediction':None,'type_candidate':None,'type_model':'extension_v1:'+self.type_method,'type_score':None,'type_score_kind':None,'formal_topic_prediction':None,'topic_candidate':None,'topic_method':'frozen_MiniLM_nearest_confirmed_example_extension_v1','topic_score':None,'topic_unknown':None,'status':'pending_review','requires_human_review':True,'human_confirmed':False,'review_reasons':[],'errors':[]}
  try:
   text=item.get('text')
   if not isinstance(text,str) or not text.strip():raise ValueError('text must be a non-empty string')
   base['errors']=[f'{stage}_unavailable: {message}' for stage,message in self.load_errors.items()]
   if self.binary is None:raise RuntimeError('binary model unavailable; downstream predictions withheld')
   p=float(self.binary.predict_proba([text])[0,list(self.binary.classes_).index('1')]);bp=int(p>=.5);rule=self.rules(text);base.update(binary_prediction=bp,binary_score=p,binary_comparators={'rules':rule,'tfidf':{'prediction':bp,'probability_need':p}})
   if self.bert is not None:
    import torch
    inputs=self.tokenizer([text],truncation=True,max_length=512,padding=True,pad_to_multiple_of=8,return_tensors='pt')
    with torch.inference_mode():logits=self.bert(**inputs).logits.float();prob=torch.softmax(logits,dim=-1)[0,1].item()
    base['binary_comparators']['bert_seed42']={'prediction':int(prob>=.5),'probability_need':prob,'logits':logits.tolist(),'device':'cpu','threshold':.5}
   preds=[int(v['prediction']) for v in base['binary_comparators'].values()];base['binary_disagreement']=len(set(preds))>1
   base['review_reasons']=['all_extension_predictions_are_unconfirmed']
   if base['binary_disagreement']:base['review_reasons'].append('binary_model_disagreement_no_voting_override')
   if not item.get('doc_id'):base['review_reasons'].append('missing_source_doc_id')
   if bp==0:
    base['status']='no_need_prediction_unconfirmed';return base
   if vector is None:vector=embed([text])[0]
   if self.type_model is not None:
    feat=vector.reshape(1,-1) if self.type_method=='embedding_lr' else [text]
    if hasattr(self.type_model,'predict_proba'):
     probs=self.type_model.predict_proba(feat)[0];ix=np.argsort(probs)[::-1];candidate=str(self.type_model.classes_[ix[0]]);score=float(probs[ix[0]]);margin=score-float(probs[ix[1]]);accept=score>=.60 and margin>=.15;kind='uncalibrated_model_probability'
    else:
     scores=self.type_model.decision_function(feat)[0];ix=np.argsort(scores)[::-1];candidate=str(self.type_model.classes_[ix[0]]);score=float(scores[ix[0]]);margin=score-float(scores[ix[1]]);accept=margin>=.50;kind='uncalibrated_svm_decision_score'
    base.update(type_candidate=candidate,type_prediction=candidate if accept else None,type_score=score,type_margin=margin,type_score_kind=kind)
    if not accept:base['review_reasons'].append('type_low_confidence_uncalibrated_policy')
   else:base['review_reasons'].append('type_model_unavailable')
   if self.ref_emb is None:
    base['review_reasons'].append('topic_model_unavailable');base['status']='partial_pending_review';return base
   candidates=topic_candidates(vector@self.ref_emb.T,self.refs);best=candidates[0];gap=best['score']-candidates[1]['score'];accept_topic=best['score']>=.50 and gap>=.05;assert best['label'] in self.legal
   lexical=(self.index['vectorizer'].transform([text])@self.index['matrix'].T).toarray()[0];lexical_candidates=topic_candidates(lexical,self.refs)
   base.update(formal_topic_prediction=best['label'] if accept_topic else None,topic_candidate=best['label'],topic_score=best['score'],topic_margin=gap,topic_unknown=not accept_topic,topic_top3=candidates,topic_tfidf_top3=lexical_candidates)
   if not accept_topic:base['review_reasons'].append('topic_unresolved_not_proof_of_novelty')
   base['review_reasons'].append('topic_retrieval_requires_manual_semantic_check')
   if base['errors']:base['status']='partial_pending_review'
   return base
  except Exception as e:
   base['status']='error';base['errors'].append(f'{type(e).__name__}: {e}');return base

def load_items(path):
 if path.suffix.lower()=='.csv':return read(path)
 if path.suffix.lower()=='.json':
  obj=json.loads(path.read_text(encoding='utf-8-sig'));return obj if isinstance(obj,list) else [obj]
 rows=[]
 for line_no,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
  if not line.strip():continue
  try:rows.append(json.loads(line))
  except Exception as e:rows.append({'text':None,'source':f'input_line:{line_no}','parse_error':str(e)})
 return rows

def main():
 ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--text');g.add_argument('--input',type=pathlib.Path);g.add_argument('--retry-errors',type=pathlib.Path);ap.add_argument('--doc-id');ap.add_argument('--brand');ap.add_argument('--source');ap.add_argument('--with-bert',action='store_true');ap.add_argument('--type-method',choices=['tfidf_lr','tfidf_svm','embedding_lr']);ap.add_argument('--out',type=pathlib.Path,required=True);a=ap.parse_args()
 out=a.out.resolve();assert out.is_relative_to(RUN.resolve()),'Output must stay in this new experiment directory';assert not out.exists(),'Refuse overwrite; choose a new output filename'
 if a.text is not None:items=[{'text':a.text,'doc_id':a.doc_id,'brand':a.brand,'source':a.source}]
 else:
  inp=(a.input or a.retry_errors).resolve();assert not any(p in inp.parts for p in ['.local-test']),'Frozen private test inputs are not allowed';items=load_items(inp)
 predictor=Predictor(a.with_bert,a.type_method);result=[]
 for obj in items:
  if not isinstance(obj,dict):obj={'text':None,'source':'invalid_input_record'}
  if a.retry_errors and obj.get('status') not in ['error','partial_pending_review']:result.append(obj);continue
  r=predictor.one(obj)
  if obj.get('parse_error'):r['errors'].append('input_parse_error: '+obj['parse_error'])
  result.append(r)
 out.parent.mkdir(parents=True,exist_ok=True)
 with out.open('w',encoding='utf-8') as f:
  for r in result:f.write(json.dumps(r,ensure_ascii=False)+'\n')
 print(json.dumps({'output':str(out),'rows':len(result),'errors':sum(r['status']=='error' for r in result),'official_tables_updated':False},ensure_ascii=False))
if __name__=='__main__':main()
