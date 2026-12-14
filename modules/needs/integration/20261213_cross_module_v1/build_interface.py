from pathlib import Path
import csv,json,gzip,hashlib,shutil,re,datetime,collections,sys
from openpyxl import load_workbook,Workbook
from openpyxl.styles import PatternFill,Font,Alignment
from openpyxl.worksheet.datavalidation import DataValidation
ROOT=Path(__file__).resolve().parents[4];OUT=Path(__file__).resolve().parent
DESKTOP=Path(r'C:\Users\wongc\Desktop\tea-sentiment-analysis-main2\tea-sentiment-analysis-main')
V3=ROOT/'modules/needs/experiments/runs/20261213_topics_v3'
USER=Path(r'C:\Users\wongc\Downloads\topics_v3_16个细粒度主题.xlsx')
for d in ['data','review','sources','reports']: (OUT/d).mkdir(exist_ok=True)
if (OUT/'COMPLETE.json').exists():raise SystemExit('Completed interface version exists; create a new version instead of overwriting.')
csv.field_size_limit(10000000)
DEPS=[];TABLES={}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def dependency(p,role,authority,status):
 p=p.resolve();entry={'dependency_id':f'S{len(DEPS)+1:03d}','path':str(p),'sha256':sha(p),'role':role,'authority':authority,'acceptance_status':status,'bytes':p.stat().st_size}
 DEPS.append(entry);return entry

def read(p,role,authority,status='source_snapshot_only'):
 dep=dependency(p,role,authority,status)
 op=gzip.open if p.suffix=='.gz' else open
 with op(p,'rt',encoding='utf-8-sig',newline='') as f:
  r=csv.DictReader(f);data=list(r)
 dep['rows']=len(data);return data,dep

def write(name,rows,fields=None,pk=None,unit='',sources='',status='audit_only'):
 fields=fields or (list(rows[0]) if rows else [])
 assert fields,name
 p=OUT/'data'/f'{name}.csv'
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields,extrasaction='raise');w.writeheader();w.writerows(rows)
 TABLES[name]={'path':str(p.relative_to(OUT)),'rows':len(rows),'fields':fields,'primary_key':pk or [],'unit':unit,'sources':sources,'status':status}
 return rows

def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def bools(v):return 'true' if v else 'false'
def cleanbool(v):return str(v).lower() in ['true','1']
def iso(v):
 try:return datetime.date.fromisoformat(v) if v else None
 except ValueError:return None

def wbrows(s):
 rows=list(s.values);headers=list(rows[0]);return [dict(zip(headers,row)) for row in rows[1:] if any(x is not None for x in row)]
def sval(v):return '' if v is None else str(v)
# A is the sole authoritative metadata source. No reconstructed front-end records used.
docs,adep=read(ROOT/'dataset/processed/documents.csv','A_authoritative_documents','A','authoritative_metadata')
assert len(docs)==77060 and len({r['doc_id'] for r in docs})==77060
dm={r['doc_id']:r for r in docs}
corpus,ddep=read(V3/'data/corpus.csv','D_frozen_topics_v3_corpus','D','frozen')
assert len(corpus)==310 and len({r['sentence_id'] for r in corpus})==310
cm={r['sentence_id']:r for r in corpus};ids={r['doc_id'] for r in corpus};assert len(ids)==302 and ids<=set(dm)
manual,tdep=read(V3/'data/manual26_snapshot.csv','D_original26_manual_themes','D','formal_legacy_taxonomy')
legacy,lmapdep=read(V3/'data/original400_to399_mapping.csv','D_original400_to399_map','D','frozen_mapping')
lm={r['original_sentence_id']:r for r in legacy};assert len(lm)==400
manual_by_id={r['topic_id']:r for r in manual};assert len(manual_by_id)==26
legacy400,legacy400dep=read(V3/'data/legacy400_snapshot.csv','D_legacy400_full_context','D','frozen_historical_source')
legacy400byid={r['sentence_id']:r for r in legacy400}
write('a_documents_302',[dm[id] for id in sorted(ids)],pk=['doc_id'],unit='document',sources=adep['dependency_id'],status='authoritative_metadata_snapshot')
contexts=[]
for id in sorted(ids):
 a=dm[id]
 contexts.append({'doc_id':id,'note_id':a['note_id'],'doc_type':a['doc_type'],'doc_primary_brand':a['brand_primary'],'doc_brands_all':a['brands_all'],'doc_brand_attribution':a['brand_attribution'],'doc_brand_suspect':a['brand_suspect'],'doc_date':a['date'],'doc_month':a['month'],'doc_time_source':a['time_source'],'doc_categories':a['categories'],'doc_products':a['products'],'doc_source_id':a['source_id'],'doc_likes':a['likes'],'doc_is_low_info':a['is_low_info'],'doc_is_dup_text':a['is_dup_text'],'source_dependency_id':adep['dependency_id']})
write('document_context',contexts,pk=['doc_id'],unit='document',sources=adep['dependency_id'],status='A_metadata_aliases_only')
needs=[]
for c in corpus:
 a=dm[c['doc_id']];m=lm[c['sentence_id']]
 assert m['doc_id']==c['doc_id'] and m['v3_excerpt']==c['raw_excerpt']
 assert manual_by_id[m['topic_id']]['topic_label']==c['legacy_topic']
 needs.append({'sentence_id':c['sentence_id'],'doc_id':c['doc_id'],'note_id':a['note_id'],'corpus_version':'topics_v3','raw_excerpt':c['raw_excerpt'],'model_text':c['model_text'],'legacy_sample_brand':c['brand_primary'],'legacy_need_type':c['legacy_type'],'legacy_topic_id':m['topic_id'],'legacy_topic_label':c['legacy_topic'],'legacy_annotator':c['legacy_annotator'],'legacy_review_status':c['legacy_review_status'],'legacy_annotation_scope':'historical_labels_not_revalidated_by_this_interface','need_involved_brands_json':'[]','need_brand_review_status':'not_annotated','need_sentence_sentiment_gold':'','need_sentence_sentiment_status':'not_annotated','legacy_source_dependency_id':ddep['dependency_id']})
write('need_excerpts',needs,pk=['sentence_id'],unit='historical_need_excerpt',sources=ddep['dependency_id']+';'+lmapdep['dependency_id'],status='frozen_content_with_empty_new_annotation_fields')
write('manual26_topics',manual,pk=['topic_id'],unit='manual_taxonomy_topic',sources=tdep['dependency_id'],status='existing_formal_taxonomy_unchanged')
# B remains two explicitly named prediction versions, neither declared official for D.
b1,b1dep=read(ROOT/'modules/voice/output/doc_sentiment.csv','B_output_csv_prediction','B','provisional_unconfirmed')
b2,b2dep=read(DESKTOP/'modules/voice/experiment/doc_sentiment_joined.csv.gz','B_experiment_gzip_prediction','B','version_lineage_unconfirmed')
bmaps={'B_output_csv':{r['doc_id']:r for r in b1},'B_experiment_gzip':{r['doc_id']:r for r in b2}}
assert len(bmaps['B_output_csv'])==len(b1)==67640 and len(bmaps['B_experiment_gzip'])==len(b2)==67640
assert set(bmaps['B_output_csv'])==set(bmaps['B_experiment_gzip'])
bversions=[{'sentiment_version':'B_output_csv','source_dependency_id':b1dep['dependency_id'],'source_sha256':b1dep['sha256'],'unit':'document_prediction','model_lineage_status':'legacy_partial_not_confirmed','chosen_for_formal_integration':'false'},{'sentiment_version':'B_experiment_gzip','source_dependency_id':b2dep['dependency_id'],'source_sha256':b2dep['sha256'],'unit':'document_prediction','model_lineage_status':'new_file_training_lineage_pending','chosen_for_formal_integration':'false'}]
write('b_sentiment_versions',bversions,pk=['sentiment_version'],unit='prediction_file_version',sources=b1dep['dependency_id']+';'+b2dep['dependency_id'])
bpred=[]
for version,mp in bmaps.items():
 for id in sorted(ids):
  if id not in mp:continue
  r=mp[id];bpred.append({'doc_id':id,'sentiment_version':version,'doc_sentiment_prediction':r['sentiment'],'doc_sentiment_score':r['sentiment_score'],'doc_sentiment_confidence':r['confidence'],'aspect_names_raw':r['aspects'],'aspect_sentiments_raw':r['aspect_sentiments'],'is_analyzed':r['is_analyzed'],'label_level':'document_prediction_not_sentence_gold','annotation_status':'model_prediction_not_gold'})
write('b_document_sentiments',bpred,pk=['doc_id','sentiment_version'],unit='document_per_prediction_version',sources=b1dep['dependency_id']+';'+b2dep['dependency_id'])
bdiff=[]
for c in corpus:
 p=bmaps['B_output_csv'].get(c['doc_id'],{});q=bmaps['B_experiment_gzip'].get(c['doc_id'],{})
 bdiff.append({'sentence_id':c['sentence_id'],'doc_id':c['doc_id'],'B_output_csv_sentiment':p.get('sentiment',''),'B_experiment_gzip_sentiment':q.get('sentiment',''),'both_matched':bools(bool(p) and bool(q)),'doc_sentiment_differs':bools(bool(p) and bool(q) and p['sentiment']!=q['sentiment']),'relationship':'same_source_document_context_only','need_sentence_sentiment_inferred':'false'})
write('b_excerpt_version_audit',bdiff,pk=['sentence_id'],unit='need_excerpt_sentiment_context_comparison',sources=b1dep['dependency_id']+';'+b2dep['dependency_id'])
# C: preserve opinion-level rows; never collapse opinion brand into document primary brand.
ops,cdep=read(ROOT/'modules/competitor/output/brand_opinions.csv','C_brand_aspect_opinions','C','algorithm_and_manual_review_status_pending')
pairs,cpdep=read(ROOT/'modules/competitor/output/comparison_pairs.csv','C_comparison_pairs','C','not_independently_evaluated')
oprows=[];op_by_doc=collections.defaultdict(list)
for i,r in enumerate(ops,1):
 if r['doc_id'] not in ids:continue
 row={'opinion_id':f'C_OP_{cdep["sha256"][:12]}_{i:06d}','doc_id':r['doc_id'],'opinion_brand':r['brand'],'opinion_aspect':r['dimension'],'opinion_sentiment_prediction':r['sentiment'],'opinion_evidence':r['evidence'],'opinion_date_original':r['date'],'opinion_doc_type_original':r['doc_type'],'evidence_literal_in_A_text_clean':bools(r['evidence'] in dm[r['doc_id']]['text_clean']),'opinion_brand_equals_doc_primary':bools(r['brand']==dm[r['doc_id']]['brand_primary']),'label_level':'opinion_level_prediction_or_extraction_not_gold','source_dependency_id':cdep['dependency_id'],'source_data_row':i}
 oprows.append(row);op_by_doc[r['doc_id']].append(row)
opfields=['opinion_id','doc_id','opinion_brand','opinion_aspect','opinion_sentiment_prediction','opinion_evidence','opinion_date_original','opinion_doc_type_original','evidence_literal_in_A_text_clean','opinion_brand_equals_doc_primary','label_level','source_dependency_id','source_data_row']
write('c_opinions',oprows,opfields,pk=['opinion_id'],unit='source_opinion_row',sources=cdep['dependency_id'])
clinks=[]
for c in corpus:
 for op in op_by_doc.get(c['doc_id'],[]):
  quote=op['opinion_evidence'];ex=c['raw_excerpt']
  clinks.append({'sentence_id':c['sentence_id'],'opinion_id':op['opinion_id'],'doc_id':c['doc_id'],'association_scope':'same_doc_id_only','opinion_quote_literal_in_need_excerpt':bools(quote in ex),'need_excerpt_literal_in_opinion_quote':bools(ex in quote),'semantic_or_target_brand_match_confirmed':'false','link_reason':'same authoritative A doc_id; same document does not imply same sentence or target brand'})
write('need_c_opinion_links',clinks,['sentence_id','opinion_id','doc_id','association_scope','opinion_quote_literal_in_need_excerpt','need_excerpt_literal_in_opinion_quote','semantic_or_target_brand_match_confirmed','link_reason'],pk=['sentence_id','opinion_id'],unit='excerpt_to_opinion_relation',sources=cdep['dependency_id'])
matched_pairs=[r for r in pairs if r['doc_id'] in ids]
write('c_direct_comparison_pairs',matched_pairs,list(pairs[0]),pk=['pair_id'],unit='explicit_comparison_sentence',sources=cpdep['dependency_id'])
# E: separate exact document evidence, common parent-thread evidence, and weaker brand/date context.
events,edep=read(ROOT/'modules/marketing/output/events.csv','E_events','E','descriptive_context_only')
cases,ecdep=read(ROOT/'modules/marketing/output/event_cases.csv','E_event_cases','E','source_case_evidence')
daily,edaydep=read(ROOT/'modules/marketing/output/event_daily.csv','E_event_daily','E','aggregate_descriptive_only')
impact,eimpdep=read(ROOT/'modules/marketing/output/event_impact.csv','E_event_impact','E','not_causal_estimates')
evm={r['event_id']:r for r in events};observed={r['event_id'] for r in daily};eventout=[]
for e in events:
 eventout.append({**e,'event_brand':e['brand'],'evidence_scope':'sample_observed' if e['event_id'] in observed else 'public_historical_context_only','source_dependency_id':edep['dependency_id']})
write('e_events',eventout,pk=['event_id'],unit='event',sources=edep['dependency_id'])
caseout=[]
for i,r in enumerate(cases,1):
 a=dm.get(r['doc_id'],{})
 caseout.append({'event_case_id':f'E_CASE_{ecdep["sha256"][:12]}_{i:04d}',**r,'source_note_id':a.get('note_id',''),'case_source_found_in_A':bools(bool(a)),'source_dependency_id':ecdep['dependency_id'],'source_data_row':i})
write('e_event_cases',caseout,pk=['event_case_id'],unit='event_to_source_document_case',sources=ecdep['dependency_id'])
elinks=[]
for c in corpus:
 a=dm[c['doc_id']]
 for case in caseout:
  scope='same_doc_id' if c['doc_id']==case['doc_id'] else 'same_note_id_different_doc' if a['note_id'] and a['note_id']==case['source_note_id'] else ''
  if scope:
   elinks.append({'sentence_id':c['sentence_id'],'doc_id':c['doc_id'],'event_id':case['event_id'],'event_case_id':case['event_case_id'],'case_doc_id':case['doc_id'],'association_scope':scope,'link_reason':'exact doc_id of E case' if scope=='same_doc_id' else 'A note_id equals E case source note_id; related discussion thread only','source_case_reason':case['reason'],'need_sentence_activity_mention_verified':'false','source_dependency_id':ecdep['dependency_id']})
write('need_e_case_links',elinks,['sentence_id','doc_id','event_id','event_case_id','case_doc_id','association_scope','link_reason','source_case_reason','need_sentence_activity_mention_verified','source_dependency_id'],pk=['sentence_id','event_case_id'],unit='excerpt_to_event_case_relation',sources=ecdep['dependency_id'])
# Fixed descriptive context window mirrors E's 7-day pre/post scope; no keyword rule or causal assertion.
context=[]
for c in corpus:
 a=dm[c['doc_id']];date=iso(a['date'])
 for e in events:
  if e['event_id'] not in observed or not a['brand_primary'] or a['brand_primary']!=e['brand']:continue
  start=iso(e['start_date'])
  if date is None or start is None:continue
  delta=(date-start).days
  if -7<=delta<=7:
   context.append({'sentence_id':c['sentence_id'],'doc_id':c['doc_id'],'event_id':e['event_id'],'doc_primary_brand':a['brand_primary'],'event_brand':e['brand'],'doc_date':a['date'],'doc_time_source':a['time_source'],'days_from_event_start':delta,'window_days':7,'association_scope':'brand_date_context_candidate_only','link_reason':'A document primary brand equals E event brand and authoritative date is within event start +/-7 days; no activity keyword match required','activity_mention_verified':'false','causal_claim_allowed':'false','source_dependency_id':edep['dependency_id']})
write('need_e_context_candidates',context,['sentence_id','doc_id','event_id','doc_primary_brand','event_brand','doc_date','doc_time_source','days_from_event_start','window_days','association_scope','link_reason','activity_mention_verified','causal_claim_allowed','source_dependency_id'],pk=['sentence_id','event_id'],unit='unverified_excerpt_event_background_candidate',sources=edep['dependency_id'])
# All 18 frozen assignments, never reload/train a model.
allassign=[]
for p in sorted((V3/'trials').glob('*/assignments.csv')):
 ar,dep=read(p,'D_frozen_topic_assignments_'+p.parent.name,'D','frozen_unsupervised_output')
 assert len(ar)==310 and {r['sentence_id'] for r in ar}==set(cm)
 for r in ar:
  c=cm[r['sentence_id']];assert r['doc_id']==c['doc_id'] and r['raw_excerpt']==c['raw_excerpt']
  allassign.append({'sentence_id':r['sentence_id'],'doc_id':r['doc_id'],'corpus_version':'topics_v3','trial':p.parent.name,'model_topic_id':r['topic_id'],'model_topic_key':f'topics_v3:{p.parent.name}:{r["topic_id"]}','model_confidence':r['confidence'],'topic_status':'outlier' if r['topic_id']=='-1' else 'unsupervised_cluster','legacy_label_used_for_fit':'false','source_dependency_id':dep['dependency_id']})
assert len(allassign)==5580
write('d_all18_assignments',allassign,pk=['sentence_id','trial'],unit='excerpt_per_frozen_topic_trial',sources='D frozen assignments; see source_dependency_id')
# User-returned workbook is a new source; existing frozen review stays unchanged.
u_dep=dependency(USER,'D_user_returned_theme_review','D_user','user_declared_completed; per-row detail audited')
original=V3/'review/topics_v3_新主题与原句对应_待人工签核.xlsx'
o_dep=dependency(original,'D_original_v3_review_workbook','D','frozen_blank_review')
shutil.copy2(USER,OUT/'sources'/USER.name)
u=load_workbook(USER,data_only=False);o=load_workbook(original,data_only=False)
assert u.sheetnames==o.sheetnames
original_rows=wbrows(o.worksheets[0]);returned=wbrows(u.worksheets[0]);assert len(original_rows)==len(returned)==30
orig_keys={(sval(r['trial']),sval(r['topic_id'])):r for r in original_rows}
assert set(orig_keys)=={(sval(r['trial']),sval(r['topic_id'])) for r in returned}
cellchanges=[];immutable_changes=[]
for us,os in zip(u.worksheets,o.worksheets):
 assert (us.max_row,us.max_column)==(os.max_row,os.max_column)
 headers=[x.value for x in us[1]]
 for row in us:
  for cell in row:
   old=os.cell(cell.row,cell.column).value
   if cell.value!=old:
    field=sval(headers[cell.column-1])
    change={'sheet':us.title,'cell':cell.coordinate,'field':field,'old_value':sval(old),'new_value':sval(cell.value)}
    cellchanges.append(change)
    if us!=u.worksheets[0] or field not in ['human_signoff_status','human_decision','human_reviewer','human_comment']:immutable_changes.append(change)
assert not immutable_changes,'Non-review source fields changed; inspect before import.'
review=[];issues=[];refinements=[]
for r in returned:
 key=(sval(r['trial']),sval(r['topic_id']));decision=sval(r['human_decision']);reviewer=sval(r['human_reviewer']);comment=sval(r['human_comment'])
 detailed=bool(decision and reviewer and comment)
 state='reviewed_uncertain_needs_more_evidence' if detailed and decision=='不确定' else 'reviewed_revision_pending_application' if detailed and decision=='需修改' else 'reviewed_agree_with_comment_scope' if detailed and decision=='同意' else 'incomplete_signoff_details'
 row={k:sval(v) for k,v in r.items()}
 row.update({'human_signoff_status_original':sval(r['human_signoff_status']),'normalized_review_state':state,'review_source_dependency_id':u_dep['dependency_id'],'review_attribution':'user_returned_workbook; reviewer self-reported as '+reviewer if reviewer else 'not supplied','human_review_date':'','received_at':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'review_date_status':'not_supplied_do_not_infer_from_file_mtime','approval_scope':'topic semantics of provided evidence; not all member labels, need brand, sentiment, new taxonomy approval, or model retraining'})
 review.append(row)
 if state=='incomplete_signoff_details':issues.append({'item_id':f'REVIEW_{key[0]}_{key[1]}','owner':'D','priority':'P1','reason':'Status says signed, but human_decision/reviewer/comment missing','trial':key[0],'topic_id':key[1],'required_action':'补充主题决定、审核人及意见；保留原状态但不自动当作实质签核完成','blocking_scope':'30项完整人工签核'})
 if decision=='不确定':issues.append({'item_id':f'REVIEW_{key[0]}_{key[1]}','owner':'D','priority':'P1','reason':comment,'trial':key[0],'topic_id':key[1],'required_action':'查看完整8段成员及来源上下文后重新决定；不得新增腹泻主题','blocking_scope':'T14边界确认'})
 if decision=='需修改':
  m=re.search('建议改为[“\"]([^”\"]+)[”\"]',comment)
  refinements.append({'trial':key[0],'topic_id':key[1],'original_proposed_label':sval(r['proposed_label']),'human_suggested_label':m.group(1) if m else '', 'human_comment':comment,'application_status':'proposal_only_not_applied_to_frozen_model_or_formal26','reviewer':reviewer})
  issues.append({'item_id':f'RENAME_{key[0]}_{key[1]}','owner':'D','priority':'P2','reason':comment,'trial':key[0],'topic_id':key[1],'required_action':'将人工命名/范围修订另存展示层overlay，审核后再使用，不修改聚类成员或26正式主题','blocking_scope':'语义说明修订；不是重训需求'})
write('d_topic_review_overlay',review,pk=['corpus_version','trial','topic_id'],unit='returned_topic_review',sources=u_dep['dependency_id'],status='separate_review_overlay_not_frozen_edits')
write('d_human_label_proposals',refinements,['trial','topic_id','original_proposed_label','human_suggested_label','human_comment','application_status','reviewer'],pk=['trial','topic_id'],unit='unapplied_human_semantic_revision',sources=u_dep['dependency_id'])
with (OUT/'review/workbook_cell_changes.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['sheet','cell','field','old_value','new_value']);w.writeheader();w.writerows(cellchanges)
# 18 evidence rows were not independently signed merely because cluster review returned.
evidence=wbrows(u.worksheets[1]);assert len(evidence)==18
write('d_prior18_evidence_review',evidence,pk=['sentence_id'],unit='legacy_evidence_quote_review_position',sources=u_dep['dependency_id'],status='preserve_source_pending_states_no_inferred_signoff')
# T14: all members, not representative top 5. Source full context preserved verbatim from A.
t14assign=[r for r in allassign if r['trial']=='bertopic_m8_s42_zh' and r['model_topic_id']=='14'];assert len(t14assign)==8
t14=[]
for ar in t14assign:
 c=cm[ar['sentence_id']];a=dm[c['doc_id']]
 t14.append({'sentence_id':c['sentence_id'],'doc_id':c['doc_id'],'note_id':a['note_id'],'trial':ar['trial'],'model_topic_id':'14','doc_primary_brand':a['brand_primary'],'raw_excerpt_complete_stored':c['raw_excerpt'],'source_full_text_raw_A':a['text_raw'],'source_full_text_clean_A':a['text_clean'],'historical_source_full_text':legacy400byid[c['sentence_id']]['text'],'legacy_topic':c['legacy_topic'],'legacy_need_type':c['legacy_type'],'stored_excerpt_contains_ellipsis':bools('…' in c['raw_excerpt'] or '...' in c['raw_excerpt']),'scope_note':'Full stored excerpt plus authoritative A full context; historical ellipsis is not silently reconstructed','human_member_decision':'','human_member_reviewer':'','human_member_comment':'','human_member_review_date':''})
write('d_T14_all8_members',t14,pk=['sentence_id'],unit='all_members_of_frozen_auxiliary_T14',sources=ddep['dependency_id']+';'+adep['dependency_id'],status='full_member_evidence_pending_human_review')
# Save metadata and quality measurements before constructing documentation.
counts=collections.Counter(r['normalized_review_state'] for r in review)
c_per_doc=collections.Counter(r['doc_id'] for r in oprows);ex_per_doc=collections.Counter(c['doc_id'] for c in corpus)
naive_rows=sum(max(1,c_per_doc[c['doc_id']]) for c in corpus)
case_scope=collections.Counter(r['association_scope'] for r in elinks)
quality={'authority_document_rows':len(docs),'authority_unique_doc_ids':len(dm),'need_excerpts':len(corpus),'need_source_docs':len(ids),'missing_A_docs':len(ids-set(dm)),'source_docs_with_multiple_need_excerpts':sum(n>1 for n in ex_per_doc.values()),'max_need_excerpts_per_doc':max(ex_per_doc.values()),'B':{'versions':2,'matched_docs_each':{v:len(ids&set(mp)) for v,mp in bmaps.items()},'matched_excerpt_versions':len(bdiff)*2,'full_67640_disagreements':sum(bmaps['B_output_csv'][id]['sentiment']!=bmaps['B_experiment_gzip'][id]['sentiment'] for id in bmaps['B_output_csv']),'disagreeing_excerpts':sum(r['doc_sentiment_differs']=='true' for r in bdiff),'disagreeing_docs':len({r['doc_id'] for r in bdiff if r['doc_sentiment_differs']=='true'}),'official_version_selected':False},'C':{'source_rows':len(ops),'matched_opinion_rows':len(oprows),'matched_source_docs':len(op_by_doc),'missing_docs':len(ids-set(op_by_doc)),'matched_need_excerpts':sum(bool(op_by_doc.get(c['doc_id'],[])) for c in corpus),'unmatched_need_excerpts':sum(not op_by_doc.get(c['doc_id'],[]) for c in corpus),'excerpt_opinion_links':len(clinks),'source_docs_with_multiple_opinions':sum(n>1 for n in c_per_doc.values()),'max_opinions_per_doc':max(c_per_doc.values(),default=0),'identical_source_opinion_rows_global':len(ops)-len({tuple(r.items()) for r in ops}),'identical_source_opinion_rows_matched':len(oprows)-len({(r['doc_id'],r['opinion_brand'],r['opinion_aspect'],r['opinion_sentiment_prediction'],r['opinion_evidence'],r['opinion_date_original'],r['opinion_doc_type_original']) for r in oprows}),'matched_opinion_brand_not_doc_primary':sum(r['opinion_brand_equals_doc_primary']=='false' for r in oprows),'literal_in_A_text_clean':sum(r['evidence_literal_in_A_text_clean']=='true' for r in oprows),'naive_left_join_rows':naive_rows,'naive_left_join_inflation_over310':naive_rows-310,'direct_comparison_pairs':len(matched_pairs)},'E':{'events':len(events),'observed_events':len(observed),'public_context_events':len(events)-len(observed),'cases':len(caseout),'case_links':len(elinks),'links_by_scope':dict(case_scope),'direct_matched_docs':len({r['doc_id'] for r in elinks if r['association_scope']=='same_doc_id'}),'thread_matched_docs':len({r['doc_id'] for r in elinks if r['association_scope']=='same_note_id_different_doc'}),'context_candidate_links':len(context),'context_candidate_excerpts':len({r['sentence_id'] for r in context}),'context_candidate_docs':len({r['doc_id'] for r in context}),'context_event_mention_confirmed':0,'missing_direct_case_docs':len(ids-{r['doc_id'] for r in elinks if r['association_scope']=='same_doc_id'})},'D_review':{'rows':30,'decision_counts':dict(collections.Counter(sval(r['human_decision']) or '(blank)' for r in returned)),'normalized_states':dict(counts),'substantive_review_rows':sum(bool(r['human_decision'] and r['human_reviewer'] and r['human_comment']) for r in review),'review_date_provided':sum(bool(r['human_review_date']) for r in review),'only_status_changed_not_substantive':sum(r['normalized_review_state']=='incomplete_signoff_details' for r in review),'changed_cells':len(cellchanges),'immutable_source_cell_changes':len(immutable_changes),'T14_members':len(t14),'T14_member_decisions_completed':0,'prior18_evidence_explicit_pending':sum(sval(r.get('v3_human_signoff'))=='pending' for r in evidence)},'frozen_model_assignment_rows':len(allassign),'frozen_trials':len({r['trial'] for r in allassign}),'need_brand_confirmed_rows':0,'new_sentence_sentiment_gold_rows':0,'opportunity_scores_generated':False}
dump(OUT/'reports/matching_quality.json',quality)
dump(OUT/'data/source_dependencies.json',DEPS)
dump(OUT/'data/table_catalog.json',TABLES)
# Attach dependency table with current/desktop equivalence where relevant, without importing desktop module files.
dep_rows=[]
for dep in DEPS:
 p=Path(dep['path']);counterpart=DESKTOP/p.relative_to(ROOT) if p.is_relative_to(ROOT) else ROOT/p.relative_to(DESKTOP) if p.is_relative_to(DESKTOP) else None
 dep_rows.append({**dep,'rows':dep.get('rows',''),'other_tree_counterpart':str(counterpart) if counterpart else '', 'same_hash_as_counterpart':bools(sha(counterpart)==dep['sha256']) if counterpart and counterpart.is_file() else 'not_available_or_not_applicable'})
with (OUT/'reports/data_version_dependencies.csv').open('w',encoding='utf-8-sig',newline='') as f:
 fields=list(dep_rows[0]);w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(dep_rows)
# D pending issues and other-team dependencies are explicit work items, no fabricated signoff.
issues.extend([
 {'item_id':'D_NEED_BRAND','owner':'D','priority':'P2','reason':'310需求涉及品牌尚未独立标注；不能继承A主品牌或C观点品牌','trial':'','topic_id':'','required_action':'先制定需求指向品牌标注口径，按原句及上下文确认；未确认保持空数组','blocking_scope':'按需求指向品牌汇总'},
 {'item_id':'D_EVIDENCE18','owner':'D','priority':'P2','reason':'原18证据表仍明确pending，主题级意见不等于逐句签核','trial':'','topic_id':'','required_action':'如要使用逐句证据结论，补相应签核；不得搬用旧v2签核','blocking_scope':'正式细分证据说明'},
 {'item_id':'B_OFFICIAL_VERSION','owner':'B','priority':'P1','reason':'两份文档预测19725条分类不同，当前310段有96段受影响','trial':'','topic_id':'','required_action':'确认1500标注来源和复核范围，统一模型/预测CSV/GZIP/评测/日志及hash；说明238条标注正文差异','blocking_scope':'正式情感背景与机会分析'},
 {'item_id':'A_METADATA_CONTRACT','owner':'A','priority':'P1','reason':'桌面前端未直接使用77060底座，存在固定品牌/日期回退','trial':'','topic_id':'','required_action':'确认后端以documents.csv为唯一文档底座；缺失保持空，不改真实值；区分三种品牌角色','blocking_scope':'后续正式看板整合'},
 {'item_id':'C_OPINION_PROVENANCE','owner':'C','priority':'P1','reason':'观点行可回连，但算法/人工审核/竞品边聚合分母与评测未确认','trial':'','topic_id':'','required_action':'提供抽取代码/规则、人工审核范围、观点品牌口径、比较句/替代边计算和评测版本','blocking_scope':'正式竞品结论'},
 {'item_id':'E_EVENT_LINK_SCOPE','owner':'E','priority':'P2','reason':'同线程/同品牌日期候选不能证明摘录涉及活动','trial':'','topic_id':'','required_action':'确认事件匹配规则、活动帖映射和版本，区分4样本内事件/2公开历史案例；提供需要时的完整文档事件映射','blocking_scope':'活动关联解释'}])
with (OUT/'reports/pending_items.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(issues[0]));w.writeheader();w.writerows(issues)
dump(OUT/'review/import_summary.json',{'source_workbook':str(USER),'source_sha256':u_dep['sha256'],'source_user_statement':'这个是标注好了的','source_is_user_returned':True,'no_human_date_inferred':True,'changed_cells':len(cellchanges),'only_allowed_review_fields_changed':not immutable_changes,'states':dict(counts),'human_decisions':quality['D_review']['decision_counts']})
# Review workbook: imported data preserved, remaining decision cells empty and highlighted.
book=Workbook();book.remove(book.active)
def sheet(name,rows,fields=None,blanks=(),heights=70):
 s=book.create_sheet(name);headers=fields or list(rows[0]);s.append(headers)
 for r in rows:s.append([r.get(k,'') for k in headers])
 s.freeze_panes='C2';s.auto_filter.ref=s.dimensions
 for cell in s[1]:cell.fill=PatternFill('solid',fgColor='164B3B');cell.font=Font(color='FFFFFF',bold=True)
 for j,key in enumerate(headers,1):
  s.column_dimensions[s.cell(1,j).column_letter].width=65 if any(k in key for k in ['comment','text','excerpt','reason','note','quotes']) else 28
  for i in range(2,s.max_row+1):
   cell=s.cell(i,j)
   if cell.data_type=='f':cell.data_type='s'
   cell.alignment=Alignment(vertical='top',wrap_text=True)
   if key in blanks and not cell.value:cell.fill=PatternFill('solid',fgColor='FFF2CC')
 for i in range(2,s.max_row+1):s.row_dimensions[i].height=heights
 return s
sheet('30项签核现状',review,blanks=['human_decision','human_reviewer','human_comment'])
st=sheet('T14完整8段与来源上下文',t14,blanks=['human_member_decision','human_member_reviewer','human_member_comment','human_member_review_date'],heights=180)
dv=DataValidation(type='list',formula1='"同意,需修改,不确定"',allow_blank=True);st.add_data_validation(dv)
col=list(t14[0]).index('human_member_decision')+1;dv.add(f'{st.cell(2,col).column_letter}2:{st.cell(9,col).column_letter}9')
sheet('6项人工修改建议未应用',refinements)
sheet('原18证据仍待签核',evidence)
sheet('未完成事项',issues)
book.save(OUT/'review/跨模块衔接_主题签核待办与T14完整8段.xlsx')
# Save next documentation inputs, no official score or UI artifact produced.
dump(OUT/'build_summary.json',{'status':'DATA_PREPARED_PENDING_VALIDATION','quality':quality,'pending_items':len(issues),'sources':len(DEPS),'tables':len(TABLES),'generated_at':datetime.datetime.now().astimezone().isoformat()})
print(json.dumps(quality,ensure_ascii=False,indent=2))
print('Prepared tables',len(TABLES),'dependencies',len(DEPS),'pending items',len(issues))
