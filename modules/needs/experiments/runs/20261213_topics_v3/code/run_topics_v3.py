"""Exploratory need topic mining, separate from binary classification selection."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['NUMBA_NUM_THREADS']='4';os.environ['TOKENIZERS_PARALLELISM']='false';os.environ['OMP_NUM_THREADS']='4';os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
import argparse,collections,csv,hashlib,json,math,platform,re,shutil,subprocess,sys,time,unicodedata
from pathlib import Path
import numpy as np
from prepare_annotation import ROOT,read_csv,write_csv,sha
RUN=ROOT/'modules/needs/experiments/runs/20261213_topics_v3'
SOURCE=ROOT/'modules/needs/experiments/pretrained/paraphrase-multilingual-MiniLM-L12-v2'
SEEDS=[42,2026,20261212]
STOP='的 了 是 在 我 你 他 她 它 我们 你们 他们 自己 这个 那个 这样 那样 什么 怎么 这么 那么 还是 不是 没有 不会 不能 一个 一杯 一点 一下 一些 这种 那种 每次 现在 以前 今天 昨天 然后 但是 而且 因为 所以 如果 时候 时候 之后 之前 已经 一直 真的 感觉 觉得 就是 也是 还有 也有 可以 可能 应该 其实 确实 反正 结果 发现 直接 甚至 只是 比较 还是 不过 特别 非常 有点 有些 大家 朋友 姐妹 啊 哈哈 哈哈哈 呜呜 呜呜呜 吧 呢 啦 呀 哦 嗯 嘛 哎 唉 嘿 嘻嘻 奶茶 茶饮 喝到 喝过 喝完 喝着 喝喝 喝杯 这杯 那杯 一款 这款 那款 喜茶 蜜雪冰城 霸王茶姬 茉莉奶白 一点点 蜜雪 冰城 霸王 茶姬 茉莉 奶白'.split()

def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def manifests():
 paths=['20261212_five_brand_data_v2','20261212_five_brand_baselines_v2','20261212_five_brand_bert_v4','20261213_five_brand_qwen_v1']
 result={}
 for name in paths:
  folder=ROOT/'modules/needs/experiments/runs'/name;m=load(folder/'final_artifact_sha256.json')
  for rel,h in m.items():assert sha(folder/rel)==h,(name,rel)
  result[name]=m
 return result

def clean(text):
 text=unicodedata.normalize('NFKC',text)
 text=re.sub(r'\[[^\[\]\n]{1,35}R\]',' ',text);text=re.sub(r'https?://\S+|#[^#\n]{1,70}#|@[\w\u4e00-\u9fff]+',' ',text)
 return re.sub(r'\s+',' ',text).strip()
def norm(text):return re.sub(r'[^\u4e00-\u9fffa-z0-9]','',clean(text).lower())

def init():
 from prepare_topics_v3 import initialize
 initialize(Path(__file__))

def guard():
 assert not (RUN/'COMPLETE.json').exists(),'Completed experiment immutable'
 assert sha(Path(__file__))==sha(RUN/'code'/Path(__file__).name)
 p=load(RUN/'protocol.json');assert sha(RUN/'data/corpus.csv')==p['corpus_sha256'];return p

def embed():
 p=guard();assert not (RUN/'embeddings.npy').exists()
 import torch
 from sentence_transformers import SentenceTransformer
 torch.set_num_threads(4);torch.manual_seed(42);torch.cuda.manual_seed_all(42)
 start=time.perf_counter();model=SentenceTransformer(str(SOURCE),device='cuda',local_files_only=True);limit=model.max_seq_length
 rows=read_csv(RUN/'data/corpus.csv');chunks=[];owners=[];weights=[];audit=[]
 for i,r in enumerate(rows):
  text=r['model_text'];enc=model.tokenizer(text,add_special_tokens=False,return_offsets_mapping=True,truncation=False);offsets=enc['offset_mapping'];step=limit-4;parts=[]
  if len(offsets)+2<=limit:parts=[text]
  else:
   for j in range(0,len(offsets),step):parts.append(text[offsets[j][0]:offsets[min(j+step,len(offsets))-1][1]])
  lengths=[len(model.tokenizer(x,add_special_tokens=True)['input_ids']) for x in parts];assert max(lengths)<=limit
  chunks+=parts;owners+=[i]*len(parts);weights += [max(1,n-2) for n in lengths]
  audit.append({'sentence_id':r['sentence_id'],'full_tokens_including_special':len(offsets)+2,'chunks':len(parts),'native_max_length':limit,'max_chunk_tokens':max(lengths),'no_truncation':True})
 torch.cuda.reset_peak_memory_stats();vec=model.encode(chunks,batch_size=16,show_progress_bar=False,convert_to_numpy=True,normalize_embeddings=True)
 result=np.zeros((len(rows),vec.shape[1]),dtype=np.float32)
 for v,i,w in zip(vec,owners,weights):result[i]+=v*w
 result/=np.linalg.norm(result,axis=1,keepdims=True)
 np.save(RUN/'embeddings.npy',result);write_csv(RUN/'data/embedding_token_audit.csv',list(audit[0]),audit)
 dump(RUN/'embedding_execution.json',{'rows':len(rows),'shape':list(result.shape),'native_max_length':limit,'encoded_chunks':len(chunks),'chunked_rows':sum(x['chunks']>1 for x in audit),'seconds_including_load':time.perf_counter()-start,'peak_gpu_allocated_bytes':torch.cuda.max_memory_allocated(),'dtype':'float32','model_revision':p['embedding']['revision'],'no_truncation':True})
 print('EMBEDDINGS_COMPLETE',load(RUN/'embedding_execution.json'),flush=True)


def reference_windows(rows,window=20):
 result=[]
 for r in rows:
  t=json.loads(r['tokens_json'])
  result += [set(t)] if len(t)<=window else [set(t[i:i+window]) for i in range(len(t)-window+1)]
 return result

def intrinsic(keyword_lists,windows):
 n=len(windows);unigrams=collections.Counter(w for window in windows for w in window);pairs=collections.Counter()
 terms=set(w for words in keyword_lists for w in words)
 for window in windows:
  ws=sorted(window&terms)
  for i,a in enumerate(ws):
   for b in ws[i+1:]:pairs[(a,b)]+=1
 scores=[]
 for words in keyword_lists:
  vals=[]
  for i,a in enumerate(words):
   for b in words[i+1:]:
    joint=pairs[tuple(sorted([a,b]))]/n
    if joint==0:vals.append(-1.)
    elif joint==1:vals.append(1.)
    else:vals.append(math.log(joint/((unigrams[a]/n)*(unigrams[b]/n)))/(-math.log(joint)))
  scores.append(float(np.mean(vals)) if vals else None)
 flat=[w for words in keyword_lists for w in words]
 return {'coherence_c_npmi':float(np.mean([s for s in scores if s is not None])) if scores else None,'topic_npmi':scores,'topic_diversity':len(set(flat))/len(flat) if flat else 0.,'coherence_reference_windows':n,'coherence_top_n':10,'coherence_window_size':20}

def trial(trial_id):
 p=guard();cfg=next(c for c in p['configs'] if c['id']==trial_id);folder=RUN/'trials'/trial_id;assert not folder.exists(),'Never overwrite even failed trial; inspect first'
 folder.mkdir();dump(folder/'config.json',cfg)
 import joblib,psutil,threading
 from sklearn.feature_extraction.text import CountVectorizer
 from scipy.sparse import load_npz
 rows=read_csv(RUN/'data/corpus.csv');texts=[r['token_text'] for r in rows];vocab=load(RUN/'data/vocabulary.json');X=load_npz(RUN/'data/counts.npz')
 peak=[psutil.Process().memory_info().rss];stop=threading.Event()
 def sample():
  while not stop.wait(.05):peak[0]=max(peak[0],psutil.Process().memory_info().rss)
 thread=threading.Thread(target=sample,daemon=True);thread.start();start=time.perf_counter()
 try:
  if cfg['method']=='lda':
   from sklearn.decomposition import LatentDirichletAllocation
   model=LatentDirichletAllocation(n_components=cfg['k'],learning_method='batch',max_iter=40,random_state=cfg['seed'],n_jobs=1,evaluate_every=-1)
   probs=model.fit_transform(X);labels=probs.argmax(axis=1);confidence=probs.max(axis=1)
   topic_words={i:[(vocab[j],float(model.components_[i,j])) for j in np.argsort(model.components_[i])[::-1][:10]] for i in range(cfg['k'])}
   np.save(folder/'topic_probabilities.npy',probs);joblib.dump(model,folder/'model.joblib');model_artifact='model.joblib'
  else:
   from bertopic import BERTopic
   from umap import UMAP
   from hdbscan import HDBSCAN
   emb=np.load(RUN/'embeddings.npy');umap=UMAP(n_neighbors=15,n_components=5,min_dist=0.,metric='cosine',n_epochs=200,random_state=cfg['seed'],transform_seed=cfg['seed'],n_jobs=1,low_memory=True)
   cluster=HDBSCAN(min_cluster_size=cfg['min_cluster_size'],min_samples=3,metric='euclidean',cluster_selection_method='eom',prediction_data=True,core_dist_n_jobs=1)
   vector=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,vocabulary={w:i for i,w in enumerate(vocab)})
   model=BERTopic(language="multilingual",embedding_model=None,umap_model=umap,hdbscan_model=cluster,vectorizer_model=vector,top_n_words=10,calculate_probabilities=False,verbose=False)
   labels,_=model.fit_transform(texts,embeddings=emb);labels=np.asarray(labels);confidence=cluster.probabilities_
   topic_words={int(i):[(w,float(s)) for w,s in model.get_topic(i) if w] for i in sorted(set(labels)) if i!=-1}
   model.save(str(folder/'model.pkl'),serialization='pickle');model_artifact='model.pkl'
   np.save(folder/'reduced_embeddings.npy',umap.embedding_)
  seconds=time.perf_counter()-start;counts=collections.Counter(int(i) for i in labels);keys=sorted(topic_words);ims=intrinsic([[w for w,_ in topic_words[i]] for i in keys],reference_windows(rows))
  representatives=[];topics=[]
  for idx,tid in enumerate(keys):
   ids=np.flatnonzero(labels==tid).tolist();ordered=sorted(ids,key=lambda j:(-float(confidence[j]),rows[j]['sentence_id']))
   topics.append({'topic_id':tid,'assigned_texts':len(ids),'unique_source_docs':len(set(rows[j]['doc_id'] for j in ids)),'share_all':len(ids)/len(rows),'keywords':' | '.join(w for w,_ in topic_words[tid]),'coherence_c_npmi':ims['topic_npmi'][idx]})
   # Full top confidence, plus shortest evidence; not automatically a human ground-truth topic name.
   for rank,j in enumerate(ordered[:5],1):representatives.append({'topic_id':tid,'rank':rank,'sentence_id':rows[j]['sentence_id'],'doc_id':rows[j]['doc_id'],'brand_primary':rows[j]['brand_primary'],'confidence':float(confidence[j]),'raw_excerpt':rows[j]['raw_excerpt'],'legacy_topic_posthoc':rows[j]['legacy_topic']})
  assignments=[{'sentence_id':r['sentence_id'],'doc_id':r['doc_id'],'brand_primary':r['brand_primary'],'raw_excerpt':r['raw_excerpt'],'topic_id':int(labels[j]),'confidence':float(confidence[j]),'legacy_topic_posthoc':r['legacy_topic']} for j,r in enumerate(rows)]
  write_csv(folder/'assignments.csv',list(assignments[0]),assignments);write_csv(folder/'topics.csv',list(topics[0]) if topics else ['topic_id','assigned_texts','unique_source_docs','share_all','keywords','coherence_c_npmi'],topics)
  write_csv(folder/'representatives.csv',['topic_id','rank','sentence_id','doc_id','brand_primary','confidence','raw_excerpt','legacy_topic_posthoc'],representatives)
  dump(folder/'keyword_weights.json',{str(k):v for k,v in topic_words.items()})
  actual=len(set(int(x) for x in labels if x!=-1));result={'config':cfg,'n':len(rows),'topic_count':len(keys),'topics_with_assigned_text':actual,'empty_topic_count':len(keys)-actual,'outlier_count':counts.get(-1,0),'outlier_ratio':counts.get(-1,0)/len(rows),'assigned_coverage':1-counts.get(-1,0)/len(rows),**ims,'seconds_fit_save_excludes_import_and_evaluation':seconds,'cpu_peak_rss_bytes':max(peak[0],psutil.Process().memory_info().rss),'model_artifact':model_artifact,'model_artifact_bytes':(folder/model_artifact).stat().st_size,'embedding_shared_seconds':load(RUN/'embedding_execution.json')['seconds_including_load'] if cfg['method']=='bertopic' else 0,'seed':cfg['seed'],'fit_input_fields':'token_text only; BERTopic receives separately cached embeddings of model_text, no manual labels','independent_test_opened':False}
  dump(folder/'metrics.json',result);dump(folder/'COMPLETE.json',{'completed':True,'model_sha256':sha(folder/model_artifact),'assignments_sha256':sha(folder/'assignments.csv')});print(json.dumps(result,ensure_ascii=False),flush=True)
 except Exception as e:
  dump(folder/'FAILED.json',{'error_type':type(e).__name__,'reason':str(e),'seconds':time.perf_counter()-start});raise
 finally:stop.set();thread.join(timeout=1)


def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=['init','embed','trial']);p.add_argument('--id');a=p.parse_args()
 if a.action=='init':init()
 elif a.action=='embed':embed()
 else:trial(a.id)
if __name__=='__main__':main()
