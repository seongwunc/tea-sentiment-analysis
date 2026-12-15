"""Exploratory need topic mining, separate from binary classification selection."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['NUMBA_NUM_THREADS']='4';os.environ['TOKENIZERS_PARALLELISM']='false';os.environ['OMP_NUM_THREADS']='4';os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
import argparse,collections,csv,hashlib,json,math,platform,re,shutil,subprocess,sys,time,unicodedata
from pathlib import Path
import numpy as np
from prepare_annotation import ROOT,read_csv,write_csv,sha
RUN=ROOT/'modules/needs/experiments/runs/20261213_topics_v2'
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
 import jieba
 from sklearn.feature_extraction.text import CountVectorizer
 assert not RUN.exists();RUN.mkdir(parents=True)
 for n in ['data','code','trials','logs','visualizations']: (RUN/n).mkdir()
 dump(RUN/'classification_frozen_before.json',manifests())
 protected=[ROOT/'app.py',ROOT/'scripts/build_needs_output.py',ROOT/'scripts/build_needs_report.py',ROOT/'annotation/need_sentences_400_confirmed.csv']
 protected+= [p for p in (ROOT/'modules/needs/output').rglob('*') if p.is_file()]
 dump(RUN/'protected_before.json',{str(p.relative_to(ROOT)):sha(p) for p in protected})
 a=read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv');standard=read_csv(ROOT/'modules/needs/output/doc_needs.csv');topics=read_csv(ROOT/'modules/needs/output/need_topics.csv')
 queue={r['review_id']:r for r in read_csv(ROOT/'modules/needs/experiments/runs/20261211_v1/review/legacy700_review_queue.csv') if r['source_dataset']=='legacy400'}
 reservations={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
 # Only snapshot the selected 391 existing needs source documents; no blind packet opened.
 targetdocs={r['doc_id'] for r in a};docs={r['doc_id']:r for r in read_csv(ROOT/'dataset/processed/documents.csv') if r['doc_id'] in targetdocs}
 assert len(a)==400 and len(standard)==399 and len(topics)==26 and len(docs)==391
 grouped=collections.defaultdict(list)
 for r in a:grouped[(r['doc_id'],r['need_type_gold'],r['topic_label_gold'])].append(r)
 assert len(grouped)==399
 jid=jieba.Tokenizer();jid.initialize()
 for brand in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']:jid.add_word(brand,freq=100000)
 stop=set(STOP);(RUN/'data/stopwords.txt').write_text('\n'.join(sorted(stop))+'\n',encoding='utf-8')
 records=[];seen={};eligible=[]
 for r in a:
  q=queue[r['sentence_id']];doc=docs[r['doc_id']];raw=r['need_sentence'];text=clean(raw)
  tokens=[w for w in jid.lcut(text,HMM=False) if len(w)>=2 and re.fullmatch(r'[\u4e00-\u9fff]+',w) and w not in stop]
  reasons=[]
  if q['corpus_group_id'] in reservations:reasons.append('sealed_test_reserved_group')
  if raw not in r['text']:reasons.append('not_in_stored_original_source')
  if len(tokens)<2:reasons.append('fewer_than_two_informative_tokens')
  normalized=norm(raw)
  if normalized in seen:reasons.append('normalized_exact_duplicate_of_'+seen[normalized])
  if not normalized:reasons.append('empty_normalized_text')
  cleancontains=norm(raw) in norm(doc['text_clean'])
  rec={'sentence_id':r['sentence_id'],'doc_id':r['doc_id'],'note_id':doc['note_id'],'corpus_group_id':q['corpus_group_id'],'brand_primary':r['brand_primary'],'raw_excerpt':raw,'model_text':text,'tokens_json':json.dumps(tokens,ensure_ascii=False),'token_text':' '.join(tokens),'token_count':len(tokens),'clause_count':len([x for x in re.split(r'[。！？!?；;\n]+',raw) if x.strip()]),'legacy_type':r['need_type_gold'],'legacy_topic':r['topic_label_gold'],'legacy_annotator':r['annotator'],'legacy_review_status':r['review_status'],'source_kind':r['source_kind'],'source_original_contains_excerpt':raw in r['text'],'current_clean_contains_normalized_excerpt':cleancontains,'source_brand_matches_current':doc['brand_primary']==r['brand_primary'],'is_low_info_current':doc['is_low_info'],'is_dup_text_current':doc['is_dup_text'],'included':not reasons,'excluded_reasons':'|'.join(reasons)}
  records.append(rec)
  if not reasons:eligible.append(rec);seen[normalized]=r['sentence_id']
 write_csv(RUN/'data/corpus_audit_all400.csv',list(records[0]),records);write_csv(RUN/'data/corpus.csv',list(eligible[0]),eligible)
 excluded=[r for r in records if not r['included']];write_csv(RUN/'data/excluded.csv',list(records[0]),excluded)
 # Full source snapshots kept outside model inputs, solely for source verification.
 write_csv(RUN/'data/source_documents.csv',list(next(iter(docs.values()))),list(docs.values()))
 shutil.copy2(ROOT/'annotation/need_sentences_400_confirmed.csv',RUN/'data/legacy400_snapshot.csv')
 shutil.copy2(ROOT/'modules/needs/output/need_topics.csv',RUN/'data/manual26_snapshot.csv')
 # Strict same word vocabulary and tokenization for LDA and BERTopic c-TF-IDF.
 vec=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,min_df=1,max_df=.85)
 X=vec.fit_transform([r['token_text'] for r in eligible]);vocab=vec.get_feature_names_out().tolist();dump(RUN/'data/vocabulary.json',vocab)
 assert np.all(np.asarray(X.sum(axis=1)).ravel()>0),'Some rows empty in shared min_df1 vocabulary'
 from scipy.sparse import save_npz
 save_npz(RUN/'data/counts.npz',X)
 # Near-duplicate audit only; no ad-hoc reweighting by an observed score.
 from difflib import SequenceMatcher
 pairs=[]
 for i,r in enumerate(eligible):
  x=norm(r['raw_excerpt'])
  for rr in eligible[i+1:]:
   y=norm(rr['raw_excerpt'])
   if min(len(x),len(y))>=12 and min(len(x),len(y))/max(len(x),len(y))>=.8:
    sim=SequenceMatcher(None,x,y,autojunk=False).ratio()
    if sim>=.9:pairs.append({'sentence_id_a':r['sentence_id'],'sentence_id_b':rr['sentence_id'],'similarity':sim,'same_doc':r['doc_id']==rr['doc_id']})
 write_csv(RUN/'data/near_duplicate_pairs.csv',['sentence_id_a','sentence_id_b','similarity','same_doc'],pairs)
 bsummary=load(ROOT/'modules/voice/output/summary.json');bbench=load(ROOT/'modules/voice/output/benchmark.json')
 audit={'legacy_excerpt_rows':400,'standard_dashboard_rows':399,'merged_dashboard_groups':sum(len(v)>1 for v in grouped.values()),'manual_topics':26,'source_docs':391,'model_rows':len(eligible),'excluded_rows':len(excluded),'excluded_reason_counts':dict(collections.Counter(x for r in excluded for x in r['excluded_reasons'].split('|'))),'model_docs':len(set(r['doc_id'] for r in eligible)),'brands':dict(collections.Counter(r['brand_primary'] for r in eligible)),'legacy_review_status':dict(collections.Counter(r['review_status'] for r in a)),'sentence_units':'original author-selected excerpts, may contain multiple clauses; no automatic splitting or full-document expansion','multi_clause_excerpt_count':sum(r['clause_count']>1 for r in eligible),'exact_normalized_duplicates_removed':sum('normalized_exact_duplicate' in r['excluded_reasons'] for r in excluded),'near_duplicate_pairs_flagged_not_removed':len(pairs),'current_clean_excerpt_mismatch_count':sum(not r['current_clean_contains_normalized_excerpt'] for r in records),'current_brand_mismatch':sum(not r['source_brand_matches_current'] for r in records),'source_selected_low_info':sum(r['is_low_info_current']=='1' for r in records),'source_selected_duplicate_marked':sum(r['is_dup_text_current']=='1' for r in records),'reserved_test_group_overlap_before_filter':sum(r['corpus_group_id'] in reservations for r in records),'blind_files_opened':False,'B_status':bsummary.get('status'),'B_notes':bsummary.get('notes'),'B_benchmark_notes':bbench.get('notes'),'B_negative_filter_used':False,'manual26_used_in_fit':False,'vocabulary_size':len(vocab),'limitations':'historical single-human/AI-assisted confirmation uncertain; selected positives exploratory only, not binary test gold or market prevalence'}
 dump(RUN/'data_audit.json',audit)
 configs=[{'id':f'lda_k{k}_s{s}','method':'lda','k':k,'seed':s} for k in [6,10,14] for s in SEEDS]+[{'id':f'bertopic_m{m}_s{s}','method':'bertopic','min_cluster_size':m,'seed':s} for m in [8,15,25] for s in SEEDS]
 protocol={'frozen_at':__import__('datetime').datetime.now().isoformat(),'primary_seed':42,'seeds':SEEDS,'configs':configs,'corpus_sha256':sha(RUN/'data/corpus.csv'),'n':len(eligible),'selection':'seed42 configurations per method: max mean top10 sliding-window NPMI, then diversity, then assigned coverage, then first config. Other seeds stability only; no classification F1 used. All configurations retained.','lda':{'learning_method':'batch','max_iter':40,'doc_topic_prior':'1/K default','topic_word_prior':'1/K default','n_jobs':1},'bertopic':{'umap_n_neighbors':15,'n_components':5,'min_dist':0.,'metric':'cosine','n_epochs':200,'n_jobs':1,'hdbscan_min_samples':3,'metric':'euclidean','cluster_selection_method':'eom','prediction_data':True,'nr_topics':None,'calculate_probabilities':False,'representation':'c-TF-IDF same shared word vocabulary, top_n_words10','outliers':'retain -1; no reduce_outliers or forced reassignment'},'preprocessing':{'jieba_version':__import__('importlib.metadata',fromlist=['version']).version('jieba'),'HMM':False,'brands_added_only_to_remove_as_stopwords':True,'tokens':'Chinese terms length>=2; frozen stopwords; shared unigram vocab min_df1 max_df.85','no_manual_topic_terms_added':True,'short_filter':'fewer than2 informative tokens removed','dedup':'normalized exact once; near duplicates>=.9 flagged and retained, report their effect as limitation'},'embedding':{'model':'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2','revision':load(SOURCE/'source_metadata.json')['sha'],'source_sha256':load(SOURCE/'sha256.json'),'device':'cuda FP32','encoding':'native max_seq_length; long texts split by fast-tokenizer character offsets into <=limit chunks; token-count weighted normalized mean, no suffix truncation'},'coherence':{'name':'c_npmi','reference':'same corpus segmented token lists, contiguous windows20; short texts one window','pair_formula':'ln(P(wi,wj)/(P(wi)*P(wj)))/(-ln(P(wi,wj))); zero co-occurrence=-1; no smoothing; top10 words; per-topic pair mean then unweighted topic mean; exclude outlier topic','evaluation_scope':'in-sample unsupervised intrinsic diagnostic, not generalization accuracy'},'diversity':'unique words among top10 lists / total words in those lists; exclude outlier -1','stability':'all seed pairs, Hungarian mean keyword-Jaccard with unmatched topics scored0; ARI on commonly non-outlier documents and all-doc ARI separately; coverage reported','classification_policy':'BERT42 provisional candidate only, no further dev204 F1 selection','independent_test_opened':False,'B_sentiment_used':False,'paid_api_calls':0}
 dump(RUN/'protocol.json',protocol)
 freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True);(RUN/'requirements.lock.txt').write_text(freeze.stdout,encoding='utf-8')
 import importlib.metadata as im
 dump(RUN/'environment.json',{'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'versions':{n:im.version(n) for n in ['bertopic','sentence-transformers','umap-learn','hdbscan','numba','jieba','scikit-learn','scipy','numpy','torch','transformers','matplotlib','plotly','psutil']},'isolated_topics_venv':True,'read_only_shared_torch_path':str(ROOT/'.venv-bert/Lib/site-packages'),'LDA_implementation':'sklearn LatentDirichletAllocation, not gensim'})
 for name in [Path(__file__).name,'prepare_annotation.py']:shutil.copy2(Path(__file__).with_name(name),RUN/'code'/name)
 print(json.dumps(audit,ensure_ascii=False,indent=2),flush=True)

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
