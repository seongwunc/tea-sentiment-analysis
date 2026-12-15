from pathlib import Path
import json,csv,hashlib,collections
BASE=Path(__file__).resolve().parent
catalog=json.loads((BASE/'data/table_catalog.json').read_text(encoding='utf-8'))
q=json.loads((BASE/'reports/matching_quality.json').read_text(encoding='utf-8'))
def read(name):
 with (BASE/catalog[name]['path']).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def put(name,rows,fields,pk,unit,sources,status='audit_only'):
 p=BASE/'data'/f'{name}.csv'
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 catalog[name]={'path':str(p.relative_to(BASE)),'rows':len(rows),'fields':fields,'primary_key':pk,'unit':unit,'sources':sources,'status':status}
# Explicit duplicate equivalence map. Original C rows and links are preserved.
ops=read('c_opinions');groups=collections.defaultdict(list)
columns=['doc_id','opinion_brand','opinion_aspect','opinion_sentiment_prediction','opinion_evidence','opinion_date_original','opinion_doc_type_original']
for op in ops:
 key=json.dumps([op[c] for c in columns],ensure_ascii=False,separators=(',',':'))
 groups[key].append(op)
grows=[];mapping=[]
for key,members in groups.items():
 gid='C_DUP_'+hashlib.sha256(key.encode()).hexdigest()[:20]
 grows.append({'opinion_duplicate_group_id':gid,'doc_id':members[0]['doc_id'],'member_count':len(members),'representative_opinion_id':members[0]['opinion_id'],'duplicate_definition':'exact doc_id/brand/aspect/sentiment/evidence/date/doc_type','dedup_applied_to_source':'false'})
 for op in members:mapping.append({'opinion_id':op['opinion_id'],'opinion_duplicate_group_id':gid,'representative_opinion_id':members[0]['opinion_id']})
put('c_opinion_duplicate_groups',grows,list(grows[0]),['opinion_duplicate_group_id'],'exact_duplicate_equivalence_class',catalog['c_opinions']['sources'])
put('c_opinion_duplicate_members',mapping,list(mapping[0]),['opinion_id'],'opinion_row_to_equivalence_class',catalog['c_opinions']['sources'])
q['C']['unique_matched_opinion_equivalence_classes']=len(grows)
q['C']['duplicate_equivalence_groups_gt1']=sum(r['member_count']>1 for r in grows)
q['B']['missing_docs_each']={k:q['need_source_docs']-v for k,v in q['B']['matched_docs_each'].items()}
q['B']['missing_excerpt_versions']=q['need_excerpts']*2-q['B']['matched_excerpt_versions']
# Frozen metric/report files are not interface fields. No score formula is introduced.
# Topic inventory and empirical manual26-to-cluster crosswalk: co-membership, not semantic equivalence.
deps=json.loads((BASE/'data/source_dependencies.json').read_text(encoding='utf-8'))
ROOT=BASE.parents[3];V3=ROOT/'modules/needs/experiments/runs/20261213_topics_v3'
def filehash(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
topiccatalog=[];assignments=read('d_all18_assignments')
for trial in sorted({r['trial'] for r in assignments}):
 path=V3/'trials'/trial/'topics.csv'
 with path.open(encoding='utf-8-sig',newline='') as f:topics=list(csv.DictReader(f))
 dep=next((d for d in deps if d['path']==str(path)),None)
 if dep is None:
  dep={'dependency_id':f'S{len(deps)+1:03d}','path':str(path),'sha256':filehash(path),'role':'D_frozen_topic_catalog_'+trial,'authority':'D','acceptance_status':'frozen_unsupervised_output','bytes':path.stat().st_size,'rows':len(topics)};deps.append(dep)
 rows=[r for r in assignments if r['trial']==trial]
 for t in topics:
  topiccatalog.append({'corpus_version':'topics_v3','trial':trial,'model_topic_id':t['topic_id'],'model_topic_key':f'topics_v3:{trial}:{t["topic_id"]}','assigned_texts':t['assigned_texts'],'unique_source_docs':t['unique_source_docs'],'keywords':t['keywords'],'topic_status':'unsupervised_cluster','source_dependency_id':dep['dependency_id']})
 out=[r for r in rows if r['model_topic_id']=='-1']
 if out:topiccatalog.append({'corpus_version':'topics_v3','trial':trial,'model_topic_id':'-1','model_topic_key':f'topics_v3:{trial}:-1','assigned_texts':str(len(out)),'unique_source_docs':str(len({r['doc_id'] for r in out})),'keywords':'','topic_status':'outlier_not_a_need_category','source_dependency_id':next(r['source_dependency_id'] for r in out)})
put('d_topic_catalog',topiccatalog,list(topiccatalog[0]),['model_topic_key'],'frozen_trial_topic_including_explicit_outlier','per-row source_dependency_id')
needs={r['sentence_id']:r for r in read('need_excerpts')};cross=collections.defaultdict(list)
for ar in assignments:
 if ar['trial']=='bertopic_m8_s42_zh':cross[(needs[ar['sentence_id']]['legacy_topic_id'],ar['model_topic_key'])].append(ar)
crossrows=[]
for (manualid,modelkey),members in sorted(cross.items()):
 crossrows.append({'manual26_topic_id':manualid,'model_topic_key':modelkey,'excerpt_count':len(members),'source_doc_count':len({r['doc_id'] for r in members}),'sentence_ids_json':json.dumps([r['sentence_id'] for r in members],ensure_ascii=False),'mapping_basis':'same frozen excerpts carry legacy manual label and unsupervised assignment','semantic_equivalence_confirmed':'false'})
put('d_manual26_fine_topic_crosswalk',crossrows,list(crossrows[0]),['manual26_topic_id','model_topic_key'],'empirical_legacy_label_and_aux_cluster_comembership','D frozen corpus and bertopic_m8_s42_zh assignments')
(BASE/'data/source_dependencies.json').write_text(json.dumps(deps,ensure_ascii=False,indent=2),encoding='utf-8')
# Extend the dependency CSV for the newly read topic inventories.
with (BASE/'reports/data_version_dependencies.csv').open(encoding='utf-8-sig',newline='') as f:dep_csv=list(csv.DictReader(f))
known={r['dependency_id'] for r in dep_csv}
for dep in deps:
 if dep['dependency_id'] not in known:dep_csv.append({**dep,'other_tree_counterpart':'','same_hash_as_counterpart':'not_available_or_not_applicable'})
with (BASE/'reports/data_version_dependencies.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(dep_csv[0]));w.writeheader();w.writerows(dep_csv)
q['frozen_topic_catalog_rows_including_outliers']=len(topiccatalog)
q['legacy26_fine_topic_comembership_rows']=len(crossrows)
foreign_keys=[
 {'table':'d_all18_assignments','fields':['model_topic_key'],'references':'d_topic_catalog','reference_fields':['model_topic_key']},
 {'table':'d_manual26_fine_topic_crosswalk','fields':['model_topic_key'],'references':'d_topic_catalog','reference_fields':['model_topic_key']},
 {'table':'d_manual26_fine_topic_crosswalk','fields':['manual26_topic_id'],'references':'manual26_topics','reference_fields':['topic_id']},
 {'table':'document_context','fields':['doc_id'],'references':'a_documents_302','reference_fields':['doc_id']},
 {'table':'need_excerpts','fields':['doc_id'],'references':'a_documents_302','reference_fields':['doc_id']},
 {'table':'need_excerpts','fields':['legacy_topic_id'],'references':'manual26_topics','reference_fields':['topic_id']},
 {'table':'b_document_sentiments','fields':['doc_id'],'references':'a_documents_302','reference_fields':['doc_id']},
 {'table':'b_document_sentiments','fields':['sentiment_version'],'references':'b_sentiment_versions','reference_fields':['sentiment_version']},
 {'table':'b_excerpt_version_audit','fields':['sentence_id'],'references':'need_excerpts','reference_fields':['sentence_id']},
 {'table':'c_opinions','fields':['doc_id'],'references':'a_documents_302','reference_fields':['doc_id']},
 {'table':'need_c_opinion_links','fields':['sentence_id'],'references':'need_excerpts','reference_fields':['sentence_id']},
 {'table':'need_c_opinion_links','fields':['opinion_id'],'references':'c_opinions','reference_fields':['opinion_id']},
 {'table':'e_event_cases','fields':['event_id'],'references':'e_events','reference_fields':['event_id']},
 {'table':'need_e_case_links','fields':['sentence_id'],'references':'need_excerpts','reference_fields':['sentence_id']},
 {'table':'need_e_case_links','fields':['event_case_id'],'references':'e_event_cases','reference_fields':['event_case_id']},
 {'table':'need_e_case_links','fields':['event_id'],'references':'e_events','reference_fields':['event_id']},
 {'table':'need_e_context_candidates','fields':['sentence_id'],'references':'need_excerpts','reference_fields':['sentence_id']},
 {'table':'need_e_context_candidates','fields':['event_id'],'references':'e_events','reference_fields':['event_id']},
 {'table':'d_all18_assignments','fields':['sentence_id'],'references':'need_excerpts','reference_fields':['sentence_id']},
 {'table':'d_T14_all8_members','fields':['sentence_id'],'references':'need_excerpts','reference_fields':['sentence_id']},
 {'table':'c_opinion_duplicate_members','fields':['opinion_id'],'references':'c_opinions','reference_fields':['opinion_id']},
 {'table':'c_opinion_duplicate_members','fields':['opinion_duplicate_group_id'],'references':'c_opinion_duplicate_groups','reference_fields':['opinion_duplicate_group_id']}
]
# Detailed mapping for critical semantics; all other fields carry exact source/table lineage.
explicit={
 ('document_context','doc_primary_brand'):('A.documents.brand_primary','document_primary_brand','A主品牌；可能由笔记继承，不是句子明确指向品牌；空值保留'),
 ('document_context','doc_date'):('A.documents.date','authoritative_document_metadata','不回退到固定日期；缺失保留空'),
 ('document_context','doc_time_source'):('A.documents.time_source','date_provenance','保留本级或继承的时间来源'),
 ('document_context','doc_categories'):('A.documents.categories','dictionary_or_rule_metadata','原值保留；多值|分隔；不是人工真值'),
 ('need_excerpts','legacy_sample_brand'):('topics_v3.corpus.brand_primary','historical_sampling_brand','仅历史采样/归属字段，不代表需求指向'),
 ('need_excerpts','need_involved_brands_json'):('new unannotated nullable relationship','need_target_brand','当前空数组；不得从文档主品牌或观点品牌直接复制'),
 ('need_excerpts','need_brand_review_status'):('new interface status','annotation_status','not_annotated；不虚构已人工确认'),
 ('need_excerpts','need_sentence_sentiment_gold'):('new unannotated sentence field','sentence_gold_not_available','当前全空；不得填B文档情感或C观点情感'),
 ('need_excerpts','legacy_topic_id'):('original400_to399_mapping.topic_id','manual26_topic_assignment_legacy','只按原句ID映射历史标签，不用无监督簇覆盖'),
 ('need_excerpts','legacy_need_type'):('topics_v3.corpus.legacy_type','historical_need_type_label','保留人工/AI辅助历史限制，本次未重新确认'),
 ('b_document_sentiments','doc_sentiment_prediction'):('B file.sentiment','document_model_prediction','两个版本并列，不是需求句gold'),
 ('b_document_sentiments','aspect_sentiments_raw'):('B file.aspect_sentiments','aspect_rule_or_model_prediction','原字段原样保留，不迁移为需求句标签'),
 ('c_opinions','opinion_brand'):('C.brand_opinions.brand','opinion_target_brand','C观点涉及品牌；可能不同于A文档主品牌'),
 ('c_opinions','opinion_sentiment_prediction'):('C.brand_opinions.sentiment','opinion_prediction_or_extraction','保留观点粒度；不声称人工gold'),
 ('c_opinions','opinion_evidence'):('C.brand_opinions.evidence','literal_source_evidence','原句不改写；与A全文字面校验'),
 ('need_c_opinion_links','association_scope'):('exact doc_id join','document_cooccurrence_relation','同文档只证明共同来源；语义/需求指向未签核'),
 ('need_e_case_links','association_scope'):('A doc_id / A note_id join to E case','source_or_thread_relation','同文档与同线程不同文档分开；不自动确认句中活动提及'),
 ('need_e_context_candidates','association_scope'):('A primary brand and date +/-7 E observed event','weak_context_candidate','只是背景候选；不是活动命中或因果'),
 ('d_all18_assignments','model_topic_key'):('topics_v3 + trial + model_topic_id','namespaced_unsupervised_topic','必须带语料版本和trial，不能只用T14'),
 ('d_all18_assignments','model_confidence'):('frozen trial.assignments.confidence','model_specific_assignment_confidence','LDA与BER概率意义不同，不横向当需求识别置信度'),
 ('d_topic_review_overlay','human_signoff_status'):('returned workbook.human_signoff_status','raw_user_status','仅保存原值；完整性应看normalized_review_state'),
 ('d_topic_review_overlay','human_signoff_status_original'):('returned workbook.human_signoff_status','raw_user_status_copy','保留用户状态声明，不因缺字段抹去原声明'),
 ('d_topic_review_overlay','normalized_review_state'):('returned decision+reviewer+comment completeness','review_audit_state','30项中14项仅状态；同意/需改/不确定分开'),
 ('d_topic_review_overlay','received_at'):('local import execution time','import_metadata_not_human_review_date','不是人工审核日期；human_review_date缺失保留空'),
 ('d_T14_all8_members','raw_excerpt_complete_stored'):('frozen topics_v3.corpus.raw_excerpt','frozen_excerpt_verbatim','完整保存该字段，不替换历史省略号；完整上下文另列A和历史全文'),
 ('d_T14_all8_members','source_full_text_raw_A'):('A.documents.text_raw','authoritative_original_full_text','未截断，不从关键词生成'),
}
fields=[]
for name,meta in catalog.items():
 for field in meta['fields']:
  source,role,note=explicit.get((name,field),(meta['sources']+'; same-named source field or deterministic join metadata','table_level_'+meta['unit'],'保留原值/来源；字段约束见表目录及校验脚本'))
  fields.append({'table':name,'field':field,'primary_key_part':str(field in meta['primary_key']).lower(),'nullable':str(field not in meta['primary_key']).lower(),'unit':meta['unit'],'source_field_or_rule':source,'semantic_role':role,'missing_value_policy':'preserve_empty; no inferred gold/brand/date','source_dependencies':meta['sources'],'notes':note})
with (BASE/'reports/cross_module_field_mapping.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(fields[0]));w.writeheader();w.writerows(fields)
contract={'interface_version':'D_cross_module_v1_draft_20261213','status':'AUDIT_ONLY_NOT_FORMAL_MERGE','authority':{'documents':'A dataset/processed/documents.csv','sha256':json.loads((BASE/'data/source_dependencies.json').read_text(encoding='utf-8'))[0]['sha256'],'expected_rows':77060,'join_key':'doc_id','forbidden_metadata_defaults':{'missing_brand':'do_not_default_to_any_brand','missing_date':'do_not_default_to_fixed_date'}},'brand_roles':['doc_primary_brand','opinion_brand','need_involved_brands_json'],'sentiment_roles':['document_model_prediction','opinion_prediction_or_extraction','sentence_gold_not_available'],'models_unchanged':True,'formal26_taxonomy_unchanged':True,'B_official_version':None,'tables':catalog,'foreign_keys':foreign_keys,'counting_rules':{'need_denominator':'distinct sentence_id = 310','source_doc_denominator':'distinct doc_id = 302','C_source_row':'opinion_id, exact duplicate groups retained separately','C_unique_evidence':'use duplicate-group map explicitly if later aggregating','E_exact':'same_doc_id only','E_thread':'context only; not same sentence','E_brand_time':'unverified background candidate only','topic_grain':'corpus_version + trial + model_topic_id','no_cartesian_flattening':True},'forbidden_outputs':['formal opportunity_score','paid_api_calls','new training','frozen_label_updates','independent250_content','frontend_updates'],'optional_future_evidence_view':{'root_entity':'sentence_id','references':['document_context(doc_id)','manual26_topics(legacy_topic_id)','d_all18_assignments(sentence_id,trial)','d_topic_review_overlay(corpus_version,trial,topic_id)','b_document_sentiments(doc_id,sentiment_version)','need_c_opinion_links(sentence_id,opinion_id)','need_e_case_links(sentence_id,event_case_id)','need_e_context_candidates(sentence_id,event_id)'],'arrays_not_cross_product':True,'public_opportunity_score':None}}
(BASE/'interface_contract.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2),encoding='utf-8')
(BASE/'data/table_catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf-8')
(BASE/'reports/matching_quality.json').write_text(json.dumps(q,ensure_ascii=False,indent=2),encoding='utf-8')
# Human-facing comparison; row units and absent links are made explicit.
rows=[['A统一元数据','310摘录/302文档','310/302','0','doc_id；元数据唯一权威'],['B正式输出候选','文档情感','302文档/310摘录','0','只做版本审计，不选正式'],['B实验GZIP候选','文档情感','302文档/310摘录','0','与另一版93文档/96摘录情感不同'],['C观点原句','源观点行',str(q['C']['matched_opinion_rows'])+'行/173文档','129文档/135摘录无观点','91完全重复行保留；228唯一等价类'],['C需求-观点关系','关系行',str(q['C']['excerpt_opinion_links']),'不适用','175摘录关联观点；不能用321作需求分母'],['C明确比较句','比较句','0','302文档无直接匹配','不能伪造同句比较'],['E同文档案例','需求来源文档','0','302文档','20案例并不覆盖D来源'],['E同讨论串案例','关系行','2关系/1需求文档','301文档无同线程匹配','只作线程背景'],['E同品牌日期候选','需求-事件候选','47关系/47摘录/46文档','263摘录无候选','前后7天；活动提及均未确认'],['D原26主题','历史分类','310摘录全部映射','0','不是无监督主题命名'],['D18组模型分配','模型×摘录','5580行','0','不重训，不覆盖'],['D主题签核','主题','16有决定/审核人/意见','14缺明细','9同意/6需改/1不确定；18证据仍pending']]
md=['# 跨模块匹配质量报告','', '这是独立接口草稿和只读审计，不是正式系统合并；不生成正式机会分数。','', '| 来源 | 单位 | 匹配 | 缺失/限制 | 说明 |','|---|---|---|---|---|']
md += ['|'+'|'.join(row)+'|' for row in rows]
md += ['',f"C的319行中，228个完全相同字段的等价类；91行属于额外重复。{q['C']['duplicate_equivalence_groups_gt1']}组含多行。全部319行原文都在A的text_clean中。2行观点品牌不同于文档主品牌，这是需保留的角色差异，不直接判错。",'', '302个来源文档中6个含多段需求，最多4段；C的95个来源文档含多行观点，最多8行。直接左连接C会把310段扩为456行（多146行），再连B两版本和E可能进一步膨胀。因此保存独立实体表和关系表，分母使用distinct sentence_id或distinct doc_id，绝不以展开后的行数计需求。','', 'E背景窗口固定为活动起始日前后7天，与E描述性前后比较范围一致；仅限event_daily存在的4个样本内事件，公开历史2事件不用于造匹配。时间与品牌均取A原值；不要求或假称关键词命中，活动提及确认字段全false。note_id关联只表示同讨论串，不说明句子在谈活动。','', '16项细粒度意见是用户回传且审核人自填“本人”，按单人审核来源保存；没有新增独立双人签核，也没有推断人工审核日期。14项LDA/主BER仅状态改为已签核，决定/人/意见缺失，规范化状态仍为明细不完整。','', 'T14完整8段均已从冻结分配表提取，并附A text_raw/text_clean和历史来源全文，不按5条代表句代替。D0373-01原句是“万幸没腹泻”，包含否定；D0342-01另含睡不着。整体仍有风味、甜度及饮后感受混杂，不能把关键词腹泻当成医学主题。D0130-01等原始摘录已有省略号，保持原样，另提供全文上下文；不擅自补写正文。','', '当前保留30项原始人工状态与完整意见；6项需修改的名称/解释抽为未应用建议，T14仍待确认，原18证据逐句状态不从主题级审核自动继承。']
(BASE/'reports/匹配质量报告.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
# Detailed interface proposal and mapping table.
plan='''# D模块跨模块接口草案与整合方案

当前状态：仅准备数据接口、版本审计和人工复核材料。D主版本、所有冻结实验、26正式主题和展示页面保持原样。桌面React版不合并。

**权威与字段角色**

- A的77,060条documents.csv是唯一文档底座。doc_id唯一；note_id用于同讨论串关联。导出a_documents_302保留48个原字段；document_context仅作明确命名的元数据别名。
- 文档主品牌doc_primary_brand来自A；观点品牌opinion_brand来自C；需求涉及品牌need_involved_brands_json目前[]、not_annotated。legacy_sample_brand只保留历史采样归属，不能当需求指向。
- 日期、品类、SKU、品牌归属/疑似标记和时间来源均保留A原值；缺失保留空，不用喜茶或2026-11-01填充。
- B的doc_sentiment_prediction是文档模型预测，C的opinion_sentiment_prediction是观点粒度结果；need_sentence_sentiment_gold保持空。自动主题簇和人工26主题分别命名，不冒充has_need_gold或相互覆盖。

**数据结构**

以need_excerpts的sentence_id为根引用A文档、原26主题。自动主题键必须包含topics_v3、trial、model_topic_id；保存18组5580行分配，允许后续选择展示层证据，但本次不选择新模型或调整参数。30项人工意见独立overlay，保留原始声明和规范化审核状态；6项命名建议尚未应用。

B按(doc_id,sentiment_version)存两版预测。C观点按来源hash+源数据行号生成稳定opinion_id；需求-观点另表，完全重复行另有等价组。E事件、案例、同文档/同线程关系与同品牌时间候选分开，候选不能升级为明确活动命中。

未来展示一个需求摘录时应返回对象+数组：document、manual26_topic、v3_topic_assignments[]、review_overlay[]、B_versions[]、C_opinions[]、E_case_links[]、E_context_candidates[]。不要将这些数组做笛卡尔连接为一张计数表。

**映射表与机器校验**

完整逐字段定义在reports/cross_module_field_mapping.csv；表主键、粒度、外键、禁用默认值、空值策略和统计口径在interface_contract.json。validate_interface.py独立读取磁盘CSV和原始来源，校验数量、主外键、A逐字段不变、B预测一致、C原句与重复簇、E关系理由和时间窗口、18组分配、30项意见和T14完整性、空gold/空需求品牌、禁止机会分数及冻结哈希。

**后续正式整合的前置条件**

A确认后端统一底座和筛选字段，不使用桌面拼凑文档；B统一1500标注来源、预测、模型与基准版本；C补抽取方法、观点品牌口径及审核/评测；E确认事件映射规则与样本内/公开案例范围；D补14项签核明细、复看T14及逐句证据状态，再考虑将6项人工建议作为非冻结的语义说明overlay。需求指向品牌如果要用于正式品牌统计，需另行标注确认。

正式机会分析必须另行冻结口径，结合原句、情感限制、竞品证据及采样局限；本阶段没有频率×情感机会公式，也不把高频主题称为未满足需求或新品机会。
'''
(BASE/'reports/统一数据接口与整合方案.md').write_text(plan,encoding='utf-8')
# Short table locating changes required from teammates, no communication is sent.
pending=[]
with (BASE/'reports/pending_items.csv').open(encoding='utf-8-sig',newline='') as f:pending=list(csv.DictReader(f))
lines=['# 待其他组员确认事项','', '| 成员 | 待确认问题 | 需要的交付 | 阻塞范围 |','|---|---|---|---|']
for r in pending:
 if r['owner']!='D':lines.append('|'+ '|'.join([r['owner'],r['reason'],r['required_action'],r['blocking_scope']])+'|')
lines += ['', '本文件只是待确认清单；未通过任何工具向组员发送消息。', '', 'D自身待办见pending_items.csv与review目录Excel：14项签核明细、6项语义修订未应用、T14完整8段复核、原18证据状态、需求指向品牌口径。']
(BASE/'reports/待其他组员确认事项.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
# Make source dependency table readable with row units and acceptance state.
deps=json.loads((BASE/'data/source_dependencies.json').read_text(encoding='utf-8'))
lines=['# 数据版本依赖表','', '依赖按文件SHA-256绑定；不是根据文件夹名称推断正式版本。完整路径/字节/行数及主副树哈希对照见data_version_dependencies.csv。','', '| ID | 用途 | 来源 | 行数 | 接入状态 | SHA256前16位 |','|---|---|---|---:|---|---|']
for d in deps:lines.append('|'+ '|'.join([d['dependency_id'],d['role'],d['authority'],str(d.get('rows','')),d['acceptance_status'],d['sha256'][:16]])+'|')
lines += ['', 'B两个版本均未指定正式；C/E沿用D主版本的已存在标准输出，主副树相同hash可查。只读取桌面B GZIP作为独立审计来源，不搬入它的前端或拼凑文档。用户回传表为新review来源，冻结topics_v3表没有修改。']
(BASE/'reports/数据版本依赖表.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
# The table catalog covers all emitted normalized CSV tables.
print(json.dumps({'tables':len(catalog),'mapped_fields':len(fields),'C_unique_equivalence_classes':len(grows),'C_duplicate_groups_gt1':q['C']['duplicate_equivalence_groups_gt1'],'foreign_key_rules':len(foreign_keys)},ensure_ascii=False))
