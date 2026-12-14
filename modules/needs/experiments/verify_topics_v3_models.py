"""Independent saved-artifact verification. Never opens sealed test packets."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['NUMBA_NUM_THREADS']='4';os.environ['OMP_NUM_THREADS']='4'
import json,math,itertools,csv,hashlib,sys,subprocess
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.sparse import load_npz
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from sklearn.feature_extraction.text import CountVectorizer
import joblib
from prepare_annotation import ROOT,read_csv,sha
RUN=ROOT/'modules/needs/experiments/runs/20261213_topics_v3'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
 rows=read_csv(RUN/'data/corpus.csv');assert len(rows)==310
 ids=[r['sentence_id'] for r in rows];assert len(ids)==len(set(ids))
 allrows=read_csv(RUN/'data/corpus_audit_all400.csv');excluded=read_csv(RUN/'data/excluded.csv')
 assert len(allrows)==400 and len(excluded)==90
 assert set(ids).isdisjoint(r['sentence_id'] for r in excluded)
 assert set(ids)|{r['sentence_id'] for r in excluded}=={r['sentence_id'] for r in allrows}
 assert all(int(r['token_count'])>=2 for r in rows)
 assert sum(int(r['token_count'])<2 for r in excluded)==89
 assert next(r for r in excluded if r['sentence_id']=='D0216-01')['excluded_reasons']=='outside_current_consumer_product_purchase_service_scope'
 sources={r['doc_id']:r for r in read_csv(RUN/'data/source_documents.csv')}
 assert len(sources)==391 and all(r['doc_id'] in sources for r in allrows)
 reservations=read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv')
 reserved={r['corpus_group_id'] for r in reservations if r.get('reservation')=='blind_test'} if 'corpus_group_id' in reservations[0] else {r['group_id'] for r in reservations if r.get('reservation')=='blind_test'}
 # Reservation metadata only, never blind text/answers.
 assert not reserved.intersection(r['corpus_group_id'] for r in allrows)
 vocab=load(RUN/'data/vocabulary.json');X=load_npz(RUN/'data/counts.npz')
 vector=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,vocabulary={w:i for i,w in enumerate(vocab)})
 assert (X!=vector.transform([r['token_text'] for r in rows])).nnz==0
 assert X.shape==(310,783) and np.all(X.sum(axis=1)>0)
 windows=[]
 for r in rows:
  tokens=json.loads(r['tokens_json']);assert tokens==r['token_text'].split()
  windows.extend([set(tokens)] if len(tokens)<=20 else [set(tokens[i:i+20]) for i in range(len(tokens)-19)])
 assert len(windows)==323
 def pair_npmi(a,b,reference):
  n=len(reference);ca=sum(a in w for w in reference);cb=sum(b in w for w in reference);cab=sum(a in w and b in w for w in reference)
  if cab==0:return -1.
  if cab==n:return 1.
  return math.log(cab*n/(ca*cb))/(-math.log(cab/n))
 assert pair_npmi('a','b',[{'a'},{'b'}])==-1
 assert abs(pair_npmi('a','b',[{'a','b'},set()])-1)<1e-12
 protocol=load(RUN/'protocol.json');checks=[];alllabels={};allwords={}
 # Loading BERTopic with embedding_model=None prevents any download.
 from bertopic import BERTopic
 for cfg in protocol['configs']:
  folder=RUN/'trials'/cfg['id'];m=load(folder/'metrics.json');completion=load(folder/'COMPLETE.json')
  assert sha(folder/m['model_artifact'])==completion['model_sha256']
  assert sha(folder/'assignments.csv')==completion['assignments_sha256']
  a=read_csv(folder/'assignments.csv');assert [r['sentence_id'] for r in a]==ids
  assert all(r['doc_id']==s['doc_id'] and r['raw_excerpt']==s['raw_excerpt'] for r,s in zip(a,rows))
  labels=np.array([int(r['topic_id']) for r in a]);weights=load(folder/'keyword_weights.json')
  keys=sorted(weights,key=int);words=[[w for w,_ in weights[k]] for k in keys]
  assert len(words)==m['topic_count'] and all(len(x)==10 for x in words)
  scores=[sum(pair_npmi(a,b,windows) for a,b in itertools.combinations(w,2))/45 for w in words]
  coherence=sum(scores)/len(scores);flat=sum(words,[]);diversity=len(set(flat))/len(flat)
  assert abs(coherence-m['coherence_c_npmi'])<1e-12
  assert np.allclose(scores,m['topic_npmi'],atol=1e-12)
  assert abs(diversity-m['topic_diversity'])<1e-12
  assert int(sum(labels==-1))==m['outlier_count']
  if cfg['method']=='lda':
   model=joblib.load(folder/'model.joblib');probs=model.transform(X)
   assert np.allclose(probs,np.load(folder/'topic_probabilities.npy'),atol=1e-10)
   assert np.array_equal(probs.argmax(axis=1),labels)
   for k in keys:
    ix=np.argsort(model.components_[int(k)])[::-1][:10]
    assert [vocab[i] for i in ix]==[w for w,_ in weights[k]]
   model_check='reloaded LDA transform reproduces all 310 probabilities and labels'
  else:
   model=BERTopic.load(str(folder/'model.pkl'))
   assert np.array_equal(model.topics_,labels)
   assert model.language=='multilingual'
   assert model.umap_model.metric=='cosine' and model.hdbscan_model.metric=='euclidean'
   assert np.all(np.isfinite(model.c_tf_idf_.data))
   assert np.allclose(model.umap_model.embedding_,np.load(folder/'reduced_embeddings.npy'))
   assert (model.vectorizer_model.transform([r['token_text'] for r in rows])!=X).nnz==0
   for k in keys:
    actual=[(w,float(s)) for w,s in model.get_topic(int(k)) if w]
    assert [w for w,_ in actual]==[w for w,_ in weights[k]]
    assert np.allclose([s for _,s in actual],[s for _,s in weights[k]])
   model_check='reloaded fitted BERTopic: labels, topic weights, cTFIDF, UMAP, vocab checked; no fresh transform claim'
  alllabels[cfg['id']]=labels;allwords[cfg['id']]=[set(w) for w in words]
  checks.append({'id':cfg['id'],'n':len(a),'coherence_independent':coherence,'diversity_independent':diversity,'outliers':int(sum(labels==-1)),'model_check':model_check})
 def ari_independent(a,b):
  n=len(a);cells=Counter(zip(a,b));ra=Counter(a);rb=Counter(b);choose=lambda v:v*(v-1)/2
  pairs=choose(n);index=sum(choose(v) for v in cells.values());aa=sum(choose(v) for v in ra.values());bb=sum(choose(v) for v in rb.values());expected=aa*bb/pairs;den=(aa+bb)/2-expected
  return (index-expected)/den if den else 1.
 stability=load(RUN/'stability.json')
 for group in stability:
  for pair in group['pair_details']:
   # IDs derived from group parameter and seeds, never selected by performance.
   ca=next(c for c in protocol['configs'] if c['method']==group['method'] and c[group['parameter_name']]==group['parameter_value'] and c['seed']==pair['seed_a'])
   cb=next(c for c in protocol['configs'] if c['method']==group['method'] and c[group['parameter_name']]==group['parameter_value'] and c['seed']==pair['seed_b'])
   a=alllabels[ca['id']];b=alllabels[cb['id']];mask=(a!=-1)&(b!=-1)
   assert abs(ari_independent(a,b)-pair['ari_all_including_outlier'])<1e-12
   assert abs(ari_independent(a[mask],b[mask])-pair['ari_common_inliers'])<1e-12
   wa=allwords[ca['id']];wb=allwords[cb['id']];mat=np.array([[len(x&y)/len(x|y) for y in wb] for x in wa]);i,j=linear_sum_assignment(-mat)
   assert abs(mat[i,j].sum()/max(len(wa),len(wb))-pair['matched_keyword_jaccard'])<1e-12
 protected=load(RUN/'protected_before.json')
 for rel,h in protected.items():assert sha(ROOT/rel)==h,rel
 frozen=load(RUN/'classification_frozen_before.json');nf=0
 for run,manifest in frozen.items():
  for rel,h in manifest.items():assert sha(RUN.parent/run/rel)==h,(run,rel);nf+=1
 source=ROOT/'modules/needs/experiments/pretrained/paraphrase-multilingual-MiniLM-L12-v2'
 for rel,h in protocol['embedding']['source_sha256'].items():assert sha(source/rel)==h,rel
 emb=np.load(RUN/'embeddings.npy');assert emb.shape==(310,384) and np.isfinite(emb).all() and np.allclose(np.linalg.norm(emb,axis=1),1,atol=1e-5)
 dump(RUN/'independent_verification.json',{'status':'PASS','models_verified':checks,'stability_all_seed_pairs_verified':True,'NPMI_synthetic_checks':2,'reference_windows':323,'frozen_classification_files_unchanged':nf,'protected_files_unchanged':len(protected),'model_source_hashes_verified':len(protocol['embedding']['source_sha256']),'corpus_source_rows':400,'included':310,'excluded':90,'same_vocabulary_both_methods':783,'reserved_group_overlap':0,'independent_test_opened':False,'no_additional_fit':True,'protocol_metric_note':'Actual UMAP metric=cosine; HDBSCAN metric=euclidean, verified in all9 models; protocol generic metric key refers to HDBSCAN.'})
 print('PASS:18 models, independent metrics, all seed pairs, frozen artifacts',nf,flush=True)
if __name__=='__main__':main()
