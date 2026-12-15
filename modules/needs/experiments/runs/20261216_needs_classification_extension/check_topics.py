"""No-fit new-text LDA/BERTopic loading, batch/single/reload assignment checks."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',TOKENIZERS_PARALLELISM='false',NUMBA_NUM_THREADS='4')
import time,json,joblib,numpy as np
from common import *
def main():
 assert not (RUN/'topic_newtext_checks.json').exists()
 examples=json.loads((RUN/'examples/inputs.json').read_text(encoding='utf-8'));texts=[r['text'] for r in examples if isinstance(r.get('text'),str) and r['text'].strip()]
 tok=[topic_tokens(t) for t in texts];vocab=json.loads((OLD/'20261213_topics_v3/data/vocabulary.json').read_text(encoding='utf-8'))
 from sklearn.feature_extraction.text import CountVectorizer
 vector=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,vocabulary={w:i for i,w in enumerate(vocab)});x=vector.transform(tok);result={'scope':'authored demonstration inputs only; not gold evaluation; no fit/update/reduce_outliers','texts':texts,'tokens':tok,'lda':{},'bertopic':{}}
 try:
  p=OLD/'20261213_topics_v3/trials/lda_k10_s42/model.joblib';model=joblib.load(p);ps=model.transform(x);again=joblib.load(p).transform(x);singles=np.vstack([model.transform(x[i])[0] for i in range(len(texts))])
  result['lda']={'status':'PASS','batch_vs_single_equal':bool(np.allclose(ps,singles,atol=1e-10)),'reload_equal':bool(np.allclose(ps,again,atol=1e-10)),'outputs':[{'model_topic_id':int(probs.argmax()) if x[i].nnz else None,'probabilities':probs.tolist(),'in_vocabulary_terms':int(x[i].nnz),'status':'assigned_exploratory' if x[i].nnz else 'no_vocabulary_evidence_do_not_interpret_prior'} for i,probs in enumerate(ps)],'not_formal26':True}
 except Exception as e:result['lda']={'status':'ERROR','error':f'{type(e).__name__}: {e}'}
 dump(RUN/'topic_newtext_checks.partial.json',result)
 try:
  emb=embed([clean_topic(t) for t in texts]);from bertopic import BERTopic
  for trial in ['bertopic_m25_s42_zh','bertopic_m8_s42_zh']:
   print('LOADING',trial,flush=True)
   try:
    p=OLD/'20261213_topics_v3/trials'/trial/'model.pkl';model=BERTopic.load(str(p));labels,probs=model.transform(tok,embeddings=emb);single=[int(model.transform([t],embeddings=emb[i:i+1])[0][0]) for i,t in enumerate(tok)];reload=BERTopic.load(str(p));again,_=reload.transform(tok,embeddings=emb)
    result['bertopic'][trial]={'status':'PASS','labels':[int(l) for l in labels],'single_labels':single,'reloaded_labels':[int(l) for l in again],'batch_single_equal':bool(np.array_equal(labels,single)),'reload_equal':bool(np.array_equal(labels,again)),'scores':np.asarray(probs).tolist() if probs is not None else None,'embedding_model_in_pickle':str(type(model.embedding_model)),'externally_encoded_embeddings_required':True,'hdbscan_prediction_data':hasattr(model.hdbscan_model,'prediction_data_'),'umap_transform_available':hasattr(model.umap_model,'transform'),'outlier_id':-1,'not_formal26':True,'stability_scope':'same saved model, same embeddings, batch/single/reload only; not semantic quality, paraphrase stability or future novelty detection accuracy'}
   except Exception as e:result['bertopic'][trial]={'status':'ERROR','error':f'{type(e).__name__}: {e}','not_formal26':True}
   dump(RUN/'topic_newtext_checks.partial.json',result)
 except Exception as e:result['bertopic']['embedding_or_import_error']=f'{type(e).__name__}: {e}'
 dump(RUN/'topic_newtext_checks.json',result);print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
