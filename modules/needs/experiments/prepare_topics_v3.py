"""Build approved topics_v3 corpus from immutable historical snapshots."""
import collections,json,re,shutil,unicodedata,subprocess,sys
from datetime import datetime
from pathlib import Path
import numpy as np
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import CountVectorizer
from prepare_annotation import ROOT,read_csv,write_csv,sha
BASE=ROOT/'modules/needs/experiments'
OLD=BASE/'runs/20261213_topics_v2';RUN=OLD.parent/'20261213_topics_v3'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def initialize(runner):
 from run_topics_v3 import clean,norm,STOP
 import jieba
 assert not RUN.exists();prior=load(OLD/'final_artifact_sha256.json')
 for rel,h in prior.items():assert sha(OLD/rel)==h,rel
 RUN.mkdir();
 for name in ['data','code','logs','trials','visualizations','review','comparison']: (RUN/name).mkdir()
 dump(RUN/'parent_topics_v2_manifest.json',prior)
 histories=['20261213_topics_review_v1','20261213_topics_issue_audit_v1'];history={}
 for name in histories:
  manifest=load(OLD.parent/name/'final_artifact_sha256.json')
  for rel,h in manifest.items():assert sha(OLD.parent/name/rel)==h
  history[name]=manifest
 dump(RUN/'prior_review_audit_manifests.json',history)
 for filename in ['classification_frozen_before.json','protected_before.json','requirements.lock.txt','environment.json','hardware.json']:
  shutil.copy2(OLD/filename,RUN/filename)
 for name in ['legacy400_snapshot.csv','source_documents.csv','manual26_snapshot.csv','stopwords.txt']:
  shutil.copy2(OLD/'data'/name,RUN/'data'/name)
 shutil.copy2(ROOT/'modules/needs/output/doc_needs.csv',RUN/'data/original399_dashboard_snapshot.csv')
 original=read_csv(RUN/'data/legacy400_snapshot.csv');auditold={r['sentence_id']:r for r in read_csv(OLD/'data/corpus_audit_all400.csv')};sources={r['doc_id']:r for r in read_csv(RUN/'data/source_documents.csv')}
 reservations={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
 jid=jieba.Tokenizer();jid.initialize()
 for brand in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']:jid.add_word(brand,freq=100000)
 stop=set(STOP);assert stop==set((RUN/'data/stopwords.txt').read_text(encoding='utf-8').splitlines())
 approved='用户本轮明确决定：D0216范围排除；N0091仅补齐表情末尾]；允许topics_v3按原18组配置重跑'
 revisions=[];rows=[];seen={}
 for rawrow in original:
  sid=rawrow['sentence_id'];r=dict(auditold[sid]);raw=rawrow['need_sentence'];corrected=raw+']' if sid=='N0091' else raw
  if sid=='N0091':assert raw.endswith('[哭惹R') and corrected in sources[r['doc_id']]['text_raw']
  text=clean(corrected);tokens=[w for w in jid.lcut(text,HMM=False) if len(w)>=2 and re.fullmatch(r'[\u4e00-\u9fff]+',w) and w not in stop];reasons=[]
  if r['corpus_group_id'] in reservations:reasons.append('sealed_test_reserved_group')
  if corrected not in rawrow['text']:reasons.append('not_in_stored_original_source')
  if len(tokens)<2:reasons.append('fewer_than_two_informative_tokens')
  normalized=norm(corrected)
  if normalized in seen:reasons.append('normalized_exact_duplicate_of_'+seen[normalized])
  if not normalized:reasons.append('empty_normalized_text')
  if sid=='D0216-01':reasons.append('outside_current_consumer_product_purchase_service_scope')
  r.update(raw_excerpt=corrected,model_text=text,tokens_json=json.dumps(tokens,ensure_ascii=False),token_text=' '.join(tokens),token_count=len(tokens),clause_count=len([x for x in re.split(r'[。！？!?；;\n]+',corrected) if x.strip()]),source_original_contains_excerpt=corrected in rawrow['text'],current_clean_contains_normalized_excerpt=norm(corrected) in norm(sources[r['doc_id']]['text_clean']),included=not reasons,excluded_reasons='|'.join(reasons))
  r.update(original_raw_excerpt=raw,corpus_version='topics_v3',revision_status='user_approved' if sid in ['D0216-01','N0091'] else 'unchanged',revision_reason=('不属于当前消费者产品、购买及服务体验需求范围' if sid=='D0216-01' else ('仅补齐截断表情末尾]，不改写其他文本' if sid=='N0091' else '')))
  if sid in ['D0216-01','N0091']:
   revisions.append({'sentence_id':sid,'doc_id':r['doc_id'],'note_id':r['note_id'],'old_raw_excerpt':raw,'new_raw_excerpt':corrected,'old_included':auditold[sid]['included'],'new_included':r['included'],'old_model_text':auditold[sid]['model_text'],'new_model_text':text,'reason':r['revision_reason'],'source_char_start':sources[r['doc_id']]['text_raw'].find(corrected),'source_char_end_exclusive':sources[r['doc_id']]['text_raw'].find(corrected)+len(corrected),'review_status':'user_explicitly_approved_in_current_request','reviewer':'用户（本对话明确修订决定；未代填其他人工签核）','decision_recorded_at':datetime.now().isoformat(),'original_need_type_gold':rawrow['need_type_gold'],'original_topic_label_gold':rawrow['topic_label_gold'],'original_human_labels_changed':False})
  rows.append(r)
  if not reasons:seen[normalized]=sid
 eligible=[r for r in rows if r['included']];excluded=[r for r in rows if not r['included']]
 assert len(rows)==400 and len(eligible)==310 and len(excluded)==90 and len({r['doc_id'] for r in eligible})==302
 oldincluded=read_csv(OLD/'data/corpus.csv');assert {r['sentence_id'] for r in oldincluded}-{r['sentence_id'] for r in eligible}=={'D0216-01'}
 for r in eligible:
  old=auditold[r['sentence_id']]
  if r['sentence_id']!='N0091':assert r['raw_excerpt']==old['raw_excerpt'] and r['token_text']==old['token_text']
 write_csv(RUN/'data/corpus_audit_all400.csv',list(rows[0]),rows);write_csv(RUN/'data/corpus.csv',list(rows[0]),eligible);write_csv(RUN/'data/excluded.csv',list(rows[0]),excluded);write_csv(RUN/'data/revision_log.csv',list(revisions[0]),revisions)
 # Historical 400-to399 mapping retains the original display grouping, separate from new modeling eligibility.
 standard=read_csv(RUN/'data/original399_dashboard_snapshot.csv');topicids={r['topic_label']:r['topic_id'] for r in read_csv(RUN/'data/manual26_snapshot.csv')}
 display={(r['doc_id'],r['need_type'],r['topic_id']):r for r in standard};mapping=[];groups=collections.defaultdict(list)
 for r in original:groups[(r['doc_id'],r['need_type_gold'],topicids[r['topic_label_gold']])].append(r)
 assert len(groups)==399 and len(standard)==399
 for index,(key,members) in enumerate(groups.items(),1):
  d=display[key];assert d['sentence']==' || '.join(dict.fromkeys(r['need_sentence'] for r in members))
  for member in members:
   row=next(r for r in rows if r['sentence_id']==member['sentence_id']);mapping.append({'historical_display_group_index':index,'doc_id':key[0],'need_type':key[1],'topic_id':key[2],'historical_display_sentence':d['sentence'],'original_sentence_id':member['sentence_id'],'original_excerpt':member['need_sentence'],'v3_excerpt':row['raw_excerpt'],'original_group_excerpt_count':len(members),'v3_included':row['included'],'v3_exclusion_reason':row['excluded_reasons'],'old_human_labels_changed':False})
 write_csv(RUN/'data/original400_to399_mapping.csv',list(mapping[0]),mapping)
 vec=CountVectorizer(tokenizer=str.split,preprocessor=None,token_pattern=None,lowercase=False,min_df=1,max_df=.85);X=vec.fit_transform([r['token_text'] for r in eligible]);vocab=vec.get_feature_names_out().tolist();assert X.shape==(310,783) and np.all(np.asarray(X.sum(axis=1)).ravel()>0)
 save_npz(RUN/'data/counts.npz',X);dump(RUN/'data/vocabulary.json',vocab)
 pairs=[]
 from difflib import SequenceMatcher
 for i,a in enumerate(eligible):
  na=norm(a['raw_excerpt'])
  for b in eligible[i+1:]:
   nb=norm(b['raw_excerpt'])
   if min(len(na),len(nb))>=12:
    ratio=SequenceMatcher(None,na,nb).ratio()
    if ratio>=.9:pairs.append({'a':a['sentence_id'],'b':b['sentence_id'],'ratio':ratio})
 write_csv(RUN/'data/near_duplicate_pairs.csv',['a','b','ratio'],pairs)
 protocol=load(OLD/'protocol.json');protocol.update(frozen_at=datetime.now().isoformat(),corpus_sha256=sha(RUN/'data/corpus.csv'),n=310,corpus_version='topics_v3',parent_run='20261213_topics_v2',parent_protocol_sha256=sha(OLD/'protocol.json'),approved_revisions=approved,classification_policy='unchanged601train204dev and four methods; no further classification selection; independent250 sealed')
 protocol['bertopic']={**protocol['bertopic'],'umap_metric':'cosine','hdbscan_metric':'euclidean','language':'multilingual; unchanged from successful v2 runs'}
 protocol['implementation_correction']={'note':'v2 Chinese-language correction already applied before v3; v3 uses unchanged successful multilingual pipeline, no new repair or score-driven tuning'}
 protocol['embedding']={**protocol['embedding'],'cache_policy':'Encode all310 corrected model_text inputs afresh; no v2 embeddings reused'}
 dump(RUN/'protocol.json',protocol)
 audit={'historical_excerpt_audit_rows':400,'historical_display_groups':399,'historical_full_source_docs_preserved':391,'model_rows':310,'model_docs':302,'excluded_rows':90,'excluded_reasons':dict(collections.Counter(r['excluded_reasons'] for r in excluded)),'brand_counts':dict(collections.Counter(r['brand_primary'] for r in eligible)),'vocabulary_size':783,'reserved_group_overlap':sum(r['corpus_group_id'] in reservations for r in rows),'normalized_exact_duplicates_removed':sum('normalized_exact_duplicate' in r['excluded_reasons'] for r in excluded),'near_duplicate_pairs':len(pairs),'model_source_normalized_mismatches':sum(not r['current_clean_contains_normalized_excerpt'] for r in eligible),'historical_labels_modified':False,'old_display_modified':False,'mapping_rows':len(mapping),'source_documents_deleted':False,'user_approved_revision_rows':2,'manual_topic_signoff_not_inferred':True,'blind_test_contents_opened':False}
 dump(RUN/'data_audit.json',audit)
 assert audit['reserved_group_overlap']==0 and audit['near_duplicate_pairs']==0 and audit['model_source_normalized_mismatches']==0
 for p in [runner,Path(__file__),BASE/'prepare_annotation.py']:shutil.copy2(p,RUN/'code'/p.name)
 dump(RUN/'data_snapshot_sha256.json',{str(p.relative_to(RUN)):sha(p) for p in (RUN/'data').iterdir() if p.is_file()})
 print(json.dumps(audit,ensure_ascii=False,indent=2))
