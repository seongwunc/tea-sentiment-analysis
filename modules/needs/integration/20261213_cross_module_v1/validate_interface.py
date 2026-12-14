from pathlib import Path
import csv,json,gzip,hashlib,datetime,collections
from openpyxl import load_workbook
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3];V3=ROOT/'modules/needs/experiments/runs/20261213_topics_v3'
FAIL=[];CHECKS=[]
def check(condition,name,detail=''):
 CHECKS.append({'check':name,'passed':bool(condition),'detail':detail})
 if not condition:FAIL.append(name)
def read(path):
 op=gzip.open if path.suffix=='.gz' else open
 with op(path,'rt',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def js(p):return json.loads(p.read_text(encoding='utf-8'))
contract=js(BASE/'interface_contract.json');catalog=js(BASE/'data/table_catalog.json')
data={name:read(BASE/meta['path']) for name,meta in catalog.items()}
for name,meta in catalog.items():
 rows=data[name];keys=[tuple(r[k] for k in meta['primary_key']) for r in rows]
 check(len(rows)==meta['rows'],name+' row count')
 check(all(all(part!='' for part in k) for k in keys) and len(keys)==len(set(keys)),name+' primary key')
 check(all(set(r)==set(meta['fields']) for r in rows),name+' exact field set')
 check('opportunity_score' not in meta['fields'],name+' no formal score')
for fk in contract['foreign_keys']:
 target={tuple(r[k] for k in fk['reference_fields']) for r in data[fk['references']]}
 check(all(tuple(r[k] for k in fk['fields']) in target for r in data[fk['table']]),'FK '+fk['table']+':'+','.join(fk['fields']))
check(contract['B_official_version'] is None,'B no formal version selected')
check(contract['authority']['expected_rows']==77060,'A authority protocol 77060')
deps=js(BASE/'data/source_dependencies.json');depm={d['dependency_id']:d for d in deps}
check(len(deps)==len(depm),'source dependency IDs unique')
for d in deps:check(sha(Path(d['path']))==d['sha256'],'source hash '+d['dependency_id'])
# Re-read authoritative sources independently of builder containers.
a=read(ROOT/'dataset/processed/documents.csv');am={r['doc_id']:r for r in a}
check(len(a)==len(am)==77060,'A complete authority row and unique ID count')
check(all(r==am[r['doc_id']] for r in data['a_documents_302']),'A all48 fields copied verbatim')
check(len(data['a_documents_302'])==302,'A snapshot302')
contexts={r['doc_id']:r for r in data['document_context']}
aliases={'doc_primary_brand':'brand_primary','doc_brands_all':'brands_all','doc_brand_attribution':'brand_attribution','doc_brand_suspect':'brand_suspect','doc_date':'date','doc_month':'month','doc_time_source':'time_source','doc_categories':'categories','doc_products':'products','doc_source_id':'source_id','doc_likes':'likes','doc_is_low_info':'is_low_info','doc_is_dup_text':'is_dup_text','note_id':'note_id','doc_type':'doc_type'}
check(all(all(r[k]==am[r['doc_id']][v] for k,v in aliases.items()) for r in contexts.values()),'A aliases unchanged including missing fields and brand/date')
corpus=read(V3/'data/corpus.csv');cm={r['sentence_id']:r for r in corpus};needs=data['need_excerpts'];nm={r['sentence_id']:r for r in needs};ids={r['doc_id'] for r in needs}
check(len(needs)==len(nm)==310 and len(ids)==302,'D310 unique excerpts302docs')
check(set(nm)==set(cm),'frozen corpus same IDs')
check(all(r['doc_id']==cm[r['sentence_id']]['doc_id'] and r['raw_excerpt']==cm[r['sentence_id']]['raw_excerpt'] and r['model_text']==cm[r['sentence_id']]['model_text'] for r in needs),'D raw and model input unchanged')
check(all(r['need_involved_brands_json']=='[]' and r['need_brand_review_status']=='not_annotated' for r in needs),'no inferred need target brands')
check(all(r['need_sentence_sentiment_gold']=='' and r['need_sentence_sentiment_status']=='not_annotated' for r in needs),'no copied sentence sentiment gold')
check(all(r['note_id']==am[r['doc_id']]['note_id'] for r in needs),'canonical note_id used for D joins')
manual=read(V3/'data/manual26_snapshot.csv');check(data['manual26_topics']==manual,'manual26 unchanged')
legacy=read(V3/'data/original400_to399_mapping.csv');lm={r['original_sentence_id']:r for r in legacy}
check(len(legacy)==400 and len({r['historical_display_group_index'] for r in legacy})==399,'400audit399display units independently counted')
check(all(lm[r['sentence_id']]['topic_id']==r['legacy_topic_id'] for r in needs),'manual26 assignment exact original ID mapping')
# B: use full source versions, not joined labels synthesized by builder.
bsource={}
for version in data['b_sentiment_versions']:
 dep=depm[version['source_dependency_id']];source=read(Path(dep['path']));bsource[version['sentiment_version']]={r['doc_id']:r for r in source}
 check(len(source)==len(bsource[version['sentiment_version']])==67640,'B unique source67640 '+version['sentiment_version'])
 check(version['chosen_for_formal_integration']=='false','B candidate flag '+version['sentiment_version'])
for r in data['b_document_sentiments']:
 s=bsource[r['sentiment_version']][r['doc_id']]
 check(all(r[k]==s[v] for k,v in {'doc_sentiment_prediction':'sentiment','doc_sentiment_score':'sentiment_score','doc_sentiment_confidence':'confidence','aspect_names_raw':'aspects','aspect_sentiments_raw':'aspect_sentiments','is_analyzed':'is_analyzed'}.items()),'B exact source row '+r['sentiment_version']+' '+r['doc_id'])
check(len(data['b_document_sentiments'])==604,'B604document_version rows')
changed={id for id in ids if bsource['B_output_csv'][id]['sentiment']!=bsource['B_experiment_gzip'][id]['sentiment']}
check(len(changed)==93,'B93changed source docs')
check(sum(r['doc_id'] in changed for r in needs)==96,'B96changed excerpts')
check(all((r['doc_sentiment_differs']=='true')==(r['doc_id'] in changed) for r in data['b_excerpt_version_audit']),'B delta audit flags correct')
check(sum(bsource['B_output_csv'][id]['sentiment']!=bsource['B_experiment_gzip'][id]['sentiment'] for id in bsource['B_output_csv'])==19725,'B19725fullsource differences')
# C source row locators and all many-to-many links independently enumerated.
csource=read(ROOT/'modules/competitor/output/brand_opinions.csv');ops=data['c_opinions'];om={r['opinion_id']:r for r in ops}
check(len(ops)==319 and len({r['doc_id'] for r in ops})==173,'C319rows173docs')
for r in ops:
 original=csource[int(r['source_data_row'])-1]
 check(all(r[k]==original[v] for k,v in {'doc_id':'doc_id','opinion_brand':'brand','opinion_aspect':'dimension','opinion_sentiment_prediction':'sentiment','opinion_evidence':'evidence','opinion_date_original':'date','opinion_doc_type_original':'doc_type'}.items()),'C exact source row '+r['opinion_id'])
check(all(r['opinion_evidence'] in am[r['doc_id']]['text_clean'] for r in ops),'C all319literal source quotes')
expectedlinks={(n['sentence_id'],op['opinion_id']) for n in needs for op in ops if n['doc_id']==op['doc_id']}
check({(r['sentence_id'],r['opinion_id']) for r in data['need_c_opinion_links']}==expectedlinks,'C complete relation set no dropped or invented links')
check(len(expectedlinks)==321,'C321relation rows')
check(len({r['sentence_id'] for r in data['need_c_opinion_links']})==175,'C175matched excerpts')
for r in data['need_c_opinion_links']:
 n=nm[r['sentence_id']];op=om[r['opinion_id']]
 check(r['doc_id']==n['doc_id']==op['doc_id'] and r['semantic_or_target_brand_match_confirmed']=='false','C relation preserves only document association '+r['opinion_id']+' '+r['sentence_id'])
cols=['doc_id','opinion_brand','opinion_aspect','opinion_sentiment_prediction','opinion_evidence','opinion_date_original','opinion_doc_type_original']
actualgroups=collections.defaultdict(set)
for r in ops:actualgroups[tuple(r[k] for k in cols)].add(r['opinion_id'])
check(len(ops)-len(actualgroups)==91 and len(actualgroups)==228,'C91duplicate rows228equivalence classes')
groupmembers=collections.defaultdict(set)
for r in data['c_opinion_duplicate_members']:groupmembers[r['opinion_duplicate_group_id']].add(r['opinion_id'])
check({frozenset(v) for v in actualgroups.values()}=={frozenset(v) for v in groupmembers.values()},'C duplicate groups exact partition')
check(not data['c_direct_comparison_pairs'],'C zero direct comparative sentence matches')
# E: direct links and related-thread evidence do not get upgraded to sentence mentions.
events={r['event_id']:r for r in data['e_events']};cases=data['e_event_cases'];casem={r['event_case_id']:r for r in cases}
expected_e=set()
for n in needs:
 for c in cases:
  direct=n['doc_id']==c['doc_id'];thread=am[n['doc_id']]['note_id'] and am[n['doc_id']]['note_id']==am[c['doc_id']]['note_id']
  if direct or thread:expected_e.add((n['sentence_id'],c['event_case_id'],'same_doc_id' if direct else 'same_note_id_different_doc'))
check({(r['sentence_id'],r['event_case_id'],r['association_scope']) for r in data['need_e_case_links']}==expected_e,'E exact doc and thread relation set')
check(len(expected_e)==2 and not any(r['association_scope']=='same_doc_id' for r in data['need_e_case_links']),'E2thread links zero direct')
check(all(r['need_sentence_activity_mention_verified']=='false' and r['source_case_reason']==casem[r['event_case_id']]['reason'] for r in data['need_e_case_links']),'E source reasons and uncertain sentence-mention flags')
daily=read(ROOT/'modules/marketing/output/event_daily.csv');observed={r['event_id'] for r in daily}
expected_context=set()
for n in needs:
 a=am[n['doc_id']]
 for id,e in events.items():
  if id not in observed or a['brand_primary']!=e['event_brand'] or not a['date'] or not e['start_date']:continue
  delta=(datetime.date.fromisoformat(a['date'])-datetime.date.fromisoformat(e['start_date'])).days
  if -7<=delta<=7:expected_context.add((n['sentence_id'],id))
context=data['need_e_context_candidates']
check({(r['sentence_id'],r['event_id']) for r in context}==expected_context,'E context exact brand/date candidate rule')
check(len(context)==47 and len({r['doc_id'] for r in context})==46,'E47context candidates46docs')
check(all(r['activity_mention_verified']==r['causal_claim_allowed']=='false' and r['association_scope']=='brand_date_context_candidate_only' for r in context),'E no unverified mention or causal upgrade')
# Full frozen membership for every trial, verified from saved CSVs only.
assign=data['d_all18_assignments'];check(len(assign)==5580 and len({r['trial'] for r in assign})==18,'D18x310assignment rows')
for trial in sorted({r['trial'] for r in assign}):
 original=read(V3/'trials'/trial/'assignments.csv');rm={r['sentence_id']:r for r in original};subset=[r for r in assign if r['trial']==trial]
 check(len(subset)==310 and {r['sentence_id'] for r in subset}==set(cm),'D full310same corpus '+trial)
 check(all(r['doc_id']==rm[r['sentence_id']]['doc_id'] and r['model_topic_id']==rm[r['sentence_id']]['topic_id'] and r['model_confidence']==rm[r['sentence_id']]['confidence'] for r in subset),'D frozen labels and confidences exact '+trial)
# User workbook: substantive detailed reviews vs status-only, original names and comments preserved.
workbook_source=next(d for d in deps if d['role']=='D_user_returned_theme_review');uw=load_workbook(workbook_source['path'],data_only=False)
source_rows=list(uw.worksheets[0].values);uh=source_rows[0];ur={(str(dict(zip(uh,row))['trial']),str(dict(zip(uh,row))['topic_id'])):dict(zip(uh,row)) for row in source_rows[1:]}
reviews=data['d_topic_review_overlay'];check(len(reviews)==30,'30review rows')
for r in reviews:
 src=ur[r['trial'],r['topic_id']]
 check(all(r[k]==('' if src[k] is None else str(src[k])) for k in ['human_decision','human_reviewer','human_comment','human_signoff_status','proposed_label','representative_quotes']),'review original cell values '+r['trial']+':'+r['topic_id'])
check(sum(bool(r['human_decision'] and r['human_reviewer'] and r['human_comment']) for r in reviews)==16,'16substantive reviews')
check(sum(r['normalized_review_state']=='incomplete_signoff_details' for r in reviews)==14,'14statusonly incomplete')
check(collections.Counter(r['human_decision'] for r in reviews)==collections.Counter({'':14,'同意':9,'需修改':6,'不确定':1}),'9agree6revise1uncertain14blank')
check(all(not r['human_review_date'] for r in reviews),'no fabricated human review dates')
check(len(data['d_human_label_proposals'])==6 and all(r['application_status']=='proposal_only_not_applied_to_frozen_model_or_formal26' for r in data['d_human_label_proposals']),'6unapplied human label proposals')
# T14 exhaustiveness, original text, full contexts and empty human member fields.
t14=data['d_T14_all8_members'];expected14={r['sentence_id'] for r in assign if r['trial']=='bertopic_m8_s42_zh' and r['model_topic_id']=='14'}
check(len(t14)==8 and {r['sentence_id'] for r in t14}==expected14,'T14complete8notrepresentative5')
for r in t14:
 check(r['raw_excerpt_complete_stored']==cm[r['sentence_id']]['raw_excerpt'] and r['source_full_text_raw_A']==am[r['doc_id']]['text_raw'] and r['source_full_text_clean_A']==am[r['doc_id']]['text_clean'],'T14full unchanged texts '+r['sentence_id'])
 check(all(not r[k] for k in ['human_member_decision','human_member_reviewer','human_member_comment','human_member_review_date']),'T14no invented member signoff '+r['sentence_id'])
check(any('万幸没腹泻' in r['raw_excerpt_complete_stored'] for r in t14),'T14negated diarrhea evidence preserved')
reviewbook=load_workbook(BASE/'review/跨模块衔接_主题签核待办与T14完整8段.xlsx',data_only=False)
rs=reviewbook['T14完整8段与来源上下文'];rh=list(next(rs.values));rrows=[dict(zip(rh,row)) for row in list(rs.values)[1:]]
check(len(rrows)==8 and all(r['raw_excerpt_complete_stored']==next(t['raw_excerpt_complete_stored'] for t in t14 if t['sentence_id']==r['sentence_id']) and r['source_full_text_raw_A']==am[r['doc_id']]['text_raw'] for r in rrows),'T14Excelfulltext roundtrip no truncation')
check(all(r.get('v3_human_signoff')=='pending' for r in data['d_prior18_evidence_review']),'18evidence pending not silently approved')
check(not any(cell.data_type=='f' for sheet in reviewbook for row in sheet for cell in row),'review workbook contains no executable formulas')
# Compare reported quality to independent sets, preventing empty defaultdict keys from becoming matches.
quality=js(BASE/'reports/matching_quality.json')
check(quality['C']['matched_source_docs']==len({r['doc_id'] for r in ops})==173,'qualityCmatched doc count')
check(quality['C']['missing_docs']==len(ids-{r['doc_id'] for r in ops})==129,'qualityCmissing doc count')
check(quality['C']['naive_left_join_rows']==sum(max(1,sum(op['doc_id']==n['doc_id'] for op in ops)) for n in needs)==456,'qualityCartesian row inflation independently counted')
# Per-row readable audit log is separate from the compact result.
result={'status':'PASS' if not FAIL else 'FAIL','checks':len(CHECKS),'failed_checks':FAIL,'data_tables':len(catalog),'source_dependencies':len(deps),'forbidden_test_content_opened':False,'model_training_performed':False,'B_official_selected':False}
(BASE/'validation_checks.json').write_text(json.dumps(CHECKS,ensure_ascii=False,indent=2),encoding='utf-8')
(BASE/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
if FAIL:raise SystemExit(1)
