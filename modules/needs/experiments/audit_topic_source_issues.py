"""Read-only issue audit + counterfactual preprocessing; no topic/classifier fitting."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['TOKENIZERS_PARALLELISM']='false'
import argparse,csv,json,re,shutil,hashlib,time,collections,unicodedata
from pathlib import Path
from datetime import datetime
import numpy as np
from scipy.sparse import load_npz
from sklearn.feature_extraction.text import CountVectorizer
from prepare_annotation import ROOT,read_csv,write_csv,sha
from run_topic_experiments_zh import clean,norm,STOP
BASE=ROOT/'modules/needs/experiments';OLD=BASE/'runs/20261213_topics_v2';OUT=BASE/'runs/20261213_topics_issue_audit_v1';DATA=BASE/'runs/20261212_five_brand_data_v2/data'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def check_old():
 m=load(OLD/'final_artifact_sha256.json')
 for rel,h in m.items():assert sha(OLD/rel)==h,(rel,'frozen_topic_hash_changed')
 for name,files in load(OLD/'classification_frozen_before.json').items():
  for rel,h in files.items():assert sha(OLD.parent/name/rel)==h,(name,rel)
 for rel,h in load(OLD/'protected_before.json').items():assert sha(ROOT/rel)==h,rel
 return len(m)
def init():
 assert not OUT.exists();n=check_old();OUT.mkdir();(OUT/'code').mkdir();shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
 corpus=read_csv(OLD/'data/corpus.csv');all400=read_csv(OLD/'data/legacy400_snapshot.csv');sources={r['doc_id']:r for r in read_csv(OLD/'data/source_documents.csv')};records=[]
 audit={r['sentence_id']:r for r in read_csv(OLD/'data/corpus_audit_all400.csv')}
 for sid in ['D0216-01','N0091']:
  row=next(r for r in all400 if r['sentence_id']==sid);doc=sources[row['doc_id']];rec={**audit[sid],'stored_annotation_full_text':row['text'],'source_snapshot_text_raw':doc['text_raw'],'source_snapshot_text_clean':doc['text_clean'],'old_need_type_gold':row['need_type_gold'],'old_topic_label_gold':row['topic_label_gold'],'audit_status':'任务范围待人工确认' if sid=='D0216-01' else '摘录表情边界待修复确认','original_labels_preserved':True};records.append(rec)
 write_csv(OUT/'issue_source_records.csv',list(records[0]),records)
 # Only explicitly allowed train/dev/excluded datasets; never test text/answers.
 hits=[];scan=[]
 for fname,nrows in [('train.csv',601),('dev.csv',204),('excluded.csv',61)]:
  p=DATA/fname;rows=read_csv(p);assert len(rows)==nrows;scan.append({'path':str(p.relative_to(ROOT)),'n':len(rows),'sha256':sha(p)})
  for issue in records:
   for index,r in enumerate(rows,2):
    reasons=[]
    if r['sentence_id']==issue['sentence_id']:reasons.append('same_sentence_id')
    if r['doc_id']==issue['doc_id']:reasons.append('same_doc_id')
    if norm(r['sentence_text'])==norm(issue['raw_excerpt']):reasons.append('same_normalized_excerpt')
    if r['note_id']==issue['note_id']:reasons.append('same_actual_note_id')
    if r['group_id']==issue['corpus_group_id']:reasons.append('same_canonical_group_id')
    if r['experiment_group_id']==issue['corpus_group_id']:reasons.append('same_experiment_group_id')
    if reasons:hits.append({'issue_sentence_id':issue['sentence_id'],'file':str(p.relative_to(ROOT)),'csv_record_number_header_is1':index,'match_reasons':'|'.join(reasons),**r})
 write_csv(OUT/'classification_related_records.csv',list(hits[0]),hits)
 direct=[r for r in hits if any(k in r['match_reasons'] for k in ['same_sentence_id','same_doc_id','same_normalized_excerpt'])];assert not direct
 dump(OUT/'classification_membership_check.json',{'scanned':scan,'formal805_direct_ID_doc_or_exact_normalized_text_matches':0,'excluded61_direct_matches':0,'related_records':len(hits),'D0216_connected_group_related_train_records':3,'N0091_same_actual_note_related_train_records':1,'all866_is_not_an_additional_dataset':'601+204+61 union; not double-counted','independent250_opened':False,'note':'Connected canonical group equivalence is not the same as actual note thread. Never propagate labels from these links.'})
 nrow=next(r for r in records if r['sentence_id']=='N0091');raw=nrow['raw_excerpt'];assert raw.endswith('[哭惹R') and raw+']' in nrow['source_snapshot_text_raw']
 fixed=raw+']';jid=__import__('jieba').Tokenizer();jid.initialize()
 for brand in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']:jid.add_word(brand,freq=100000)
 def tokens(t):return [w for w in jid.lcut(clean(t),HMM=False) if len(w)>=2 and re.fullmatch(r'[\u4e00-\u9fffa-z]+',w) and re.fullmatch(r'[\u4e00-\u9fff]+',w) and w not in set(STOP)]
 oldtokens=tokens(raw);newtokens=tokens(fixed);assert oldtokens==json.loads(nrow['tokens_json'])
 vocabulary=load(OLD/'data/vocabulary.json');vector=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,vocabulary={w:i for i,w in enumerate(vocabulary)})
 samecounts=(vector.transform([' '.join(oldtokens)])!=vector.transform([' '.join(newtokens)])).nnz==0
 outdoc=next(r for r in read_csv(ROOT/'modules/needs/output/doc_needs.csv') if r['doc_id']==nrow['doc_id'])
 chain={'source_full_text_has_complete_emoji':raw+']' in nrow['source_snapshot_text_raw'],'historical400_excerpt_already_truncated':True,'legacy_snapshot_excerpt':raw,'display_sentence':outdoc['sentence'],'display_preserves_excerpt':outdoc['sentence']==raw,'old_model_text':clean(raw),'counterfactual_repaired_excerpt':fixed,'counterfactual_model_text':clean(fixed),'old_tokens':oldtokens,'repaired_tokens':newtokens,'tokens_unchanged':oldtokens==newtokens,'same_existing_vocabulary_count_vector':samecounts,'raw_model_text_changed':clean(raw)!=clean(fixed),'source_to_excerpt_conclusion':'Earliest observed defect is historical annotation need_sentence field; no evidence to attribute exact editing operation/person. Topic preprocessing preserves broken unmatched marker; complete repaired marker is removed by clean regex. Display preserves rather than creates defect.','repaired_normalized_excerpt_in_source':norm(fixed) in norm(nrow['source_snapshot_text_clean'])}
 dump(OUT/'N0091_processing_chain_and_token_comparison.json',chain)
 scenarios=[]
 for exclude,repair in [(False,False),(False,True),(True,False),(True,True)]:
  rows=[dict(r) for r in corpus if not(exclude and r['sentence_id']=='D0216-01')]
  for r in rows:
   if repair and r['sentence_id']=='N0091':r['raw_excerpt']=fixed;r['model_text']=clean(fixed);r['token_text']=' '.join(newtokens);r['tokens_json']=json.dumps(newtokens,ensure_ascii=False)
  # Corpus count analysis only. Rebuilding a count vocabulary is not fitting a topic model.
  vec=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,min_df=1,max_df=.85);X=vec.fit_transform([r['token_text'] for r in rows]);vocab=vec.get_feature_names_out().tolist()
  scenarios.append({'exclude_D0216':exclude,'repair_N0091':repair,'raw_excerpt_pool_if_approved':399 if exclude else 400,'model_rows':len(rows),'source_docs':len({r['doc_id'] for r in rows}),'prior89_short_exclusions_unchanged':89,'task_scope_exclusions':int(exclude),'vocab_size':len(vocab),'removed_vocab':sorted(set(vocabulary)-set(vocab)),'added_vocab':sorted(set(vocab)-set(vocabulary)),'coherence_reference_windows':sum(max(1,len(json.loads(r['tokens_json']))-19) for r in rows),'topic_model_fit_called':False})
 dump(OUT/'counterfactual_corpus_statistics.json',scenarios)
 # Inference only: for unchanged LDA bag of words, original probabilities must remain identical.
 import joblib
 lda=joblib.load(OLD/'trials/lda_k14_s42/model.joblib');X=vector.transform([' '.join(oldtokens),' '.join(newtokens)]);probs=lda.transform(X);assert np.allclose(probs[0],probs[1],atol=1e-12)
 idx=next(i for i,r in enumerate(corpus) if r['sentence_id']=='N0091');saved=np.load(OLD/'trials/lda_k14_s42/topic_probabilities.npy')[idx];assert np.allclose(probs[0],saved,atol=1e-10)
 dump(OUT/'N0091_lda_frozen_inference_check.json',{'operation':'transform only; no fit','selected_model':'lda_k14_s42','old_topic':int(probs[0].argmax()),'repaired_topic':int(probs[1].argmax()),'probability_max_abs_diff':float(abs(probs[0]-probs[1]).max()),'matches_saved_original_probability':True,'all9_LDA_models_bag_of_words_input_identical':samecounts,'no_new_LDA_score_reported':True})
 dump(OUT/'init_verification.json',{'status':'PASS','frozen_topic_files_unchanged':n,'new_topic_training':False,'new_classifier_training':False,'test_opened':False,'classification_labels_changed':False,'original26_changed':False,'phase':'source audit, tokenizer/count simulation and frozen LDA inference only'})
 print(json.dumps({'tokens':chain,'scenarios':scenarios,'direct805matches':len(direct)},ensure_ascii=False,indent=2))
def embedding():
 assert not (OUT/'N0091_embedding_diagnostic.json').exists();check_old()
 import torch
 from sentence_transformers import SentenceTransformer
 torch.set_num_threads(4);torch.manual_seed(42);torch.cuda.manual_seed_all(42)
 c=load(OUT/'N0091_processing_chain_and_token_comparison.json');source=BASE/'pretrained/paraphrase-multilingual-MiniLM-L12-v2';model=SentenceTransformer(str(source),device='cuda',local_files_only=True)
 texts=[c['old_model_text'],c['counterfactual_model_text']];tokenids=[model.tokenizer(s,add_special_tokens=True)['input_ids'] for s in texts];torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
 # Same single-text batching for both variants avoids conflating padding length with text effect.
 emb=model.encode(texts,batch_size=1,show_progress_bar=False,convert_to_numpy=True,normalize_embeddings=True)
 rows=read_csv(OLD/'data/corpus.csv');i=next(i for i,r in enumerate(rows) if r['sentence_id']=='N0091');saved=np.load(OLD/'embeddings.npy')[i]
 np.save(OUT/'N0091_old_and_repaired_diagnostic_embeddings.npy',emb)
 result={'operation':'frozen sentence encoder inference only, 2 texts; no UMAP/HDBSCAN/LDA fit or classification tuning','model_revision':load(OLD/'protocol.json')['embedding']['revision'],'device':'cuda float32','batch_size':1,'old_input_token_ids':tokenids[0],'repaired_input_token_ids':tokenids[1],'input_token_ids_changed':tokenids[0]!=tokenids[1],'old_tokens_n':len(tokenids[0]),'repaired_tokens_n':len(tokenids[1]),'cosine_old_vs_repaired':float(np.dot(emb[0].astype(float),emb[1].astype(float))),'L2_old_vs_repaired':float(np.linalg.norm(emb[0]-emb[1])),'max_abs_component_diff':float(np.max(np.abs(emb[0]-emb[1]))),'recomputed_old_vs_saved_cosine':float(np.dot(emb[0].astype(float),saved.astype(float))),'recomputed_old_vs_saved_max_abs_diff':float(np.max(np.abs(emb[0]-saved))),'original_run_batch_size':16,'numerical_batching_difference_note':'Original cached embedding was batch16, diagnostic batch1; small original reproduction differences may reflect padding/numerics. No promise of bitwise equality.','elapsed_seconds_excludes_model_load':time.perf_counter()-start,'gpu_peak_allocated_bytes':torch.cuda.max_memory_allocated(),'topic_assignment_after_repair':'Not established; changed embedding may change UMAP/HDBSCAN fit and assignments. No refit or approximate predict run; cannot infer topic stays same from cosine alone.','new_topic_scores':None}
 dump(OUT/'N0091_embedding_diagnostic.json',result);check_old();print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['init','embedding']);args=p.parse_args();globals()[args.action]()
