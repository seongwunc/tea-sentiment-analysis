"""Package issue assessment and an unexecuted topics_v3 plan."""
import json,shutil,re,csv
from datetime import datetime
from pathlib import Path
from prepare_annotation import ROOT,read_csv,write_csv,sha
from audit_topic_source_issues import OUT,OLD,BASE,check_old,load,dump

def main():
 assert not (OUT/'COMPLETE.json').exists();check_old();chain=load(OUT/'N0091_processing_chain_and_token_comparison.json');emb=load(OUT/'N0091_embedding_diagnostic.json');lda=load(OUT/'N0091_lda_frozen_inference_check.json');scenarios=load(OUT/'counterfactual_corpus_statistics.json');records=read_csv(OUT/'issue_source_records.csv')
 # Separate status overlay only: no old source label mutated.
 status=[{'sentence_id':'D0216-01','status':'任务范围待人工确认','old_need_type_gold':'痛点','old_topic_label_gold':'服务改进','action_taken':'保留原标签和原311语料；只新增本状态记录','decision_required':'消费者产品/购买/服务体验范围是否覆盖该职场权益讨论','assistant_recommendation':'当前证据不足以作为明确消费者需求；建议未来新语料排除或另列品牌社会议题，待人工最终决定','new_corpus_needed_if_approved':'排除则需要新版本','topic_retraining_if_approved':'新语料同协议重跑两方法全部18组'}, {'sentence_id':'N0091','status':'表情边界修复方案待确认','old_need_type_gold':'痛点','old_topic_label_gold':'配料升级','action_taken':'仅离线对照补齐]后的预处理及冻结模型推理；不写回旧数据','decision_required':'是否在新版摘录补齐]并沿用原clean去除完整表情','assistant_recommendation':'补齐可追溯原文字符边界；不改正文需求含义或旧需求标签','new_corpus_needed_if_approved':'修改实际model_text/句向量输入则需要新版本','topic_retraining_if_approved':'BERTopic输入改变需重跑；公平新版本比较两方法全部重跑，LDA单独词袋不变无需修复性重训'}]
 write_csv(OUT/'issue_status_overlay.csv',list(status[0]),status)
 plan_dir=OUT/'topics_v3_preparation';plan_dir.mkdir();protocol=load(OLD/'protocol.json');shutil.copy2(OLD/'protocol.json',plan_dir/'parent_topics_v2_protocol_snapshot.json')
 # Correct ambiguous generic key explicitly while preserving the actual executed method parameters.
 planned={**protocol,'status':'PREPARED_NOT_EXECUTED_PENDING_HUMAN_DECISIONS','parent_run':'20261213_topics_v2','intended_run':'20261213_topics_v3','corpus_sha256':None,'n':None,'frozen_at':None,'parent_protocol_sha256':sha(OLD/'protocol.json'),'new_corpus_built':False,'training_started':False,'initialization_note':'Protocol outline only. After approved corpus is built, fill n/corpus_sha256/freeze time before any fitting. Never train with null corpus hash.','manual_decisions_required':{'D0216-01':'pending_scope_confirmation; retain current version until decided','N0091':'pending_approval_to_append_closing_bracket_to_excerpt_and_apply_unchanged_clean'},'classification_data_policy':'601train/204dev labels and splits unchanged; no independent test access','trial_policy':'same 18 configs, all three seeds and all attempts retained; no old checkpoints continued','cleaning_rule_policy':'clean() and tokenizer/stopwords/HMM/min_df1/max_df.85 unchanged; source excerpt changes only if approved','evaluation_version_policy':'same NPMI algorithm/top10/window20, diversity and seed stability; fit-time model evaluation uses its new corpus. Report corpus/denominator shift separately; optionally evaluate old+new keyword lists on one frozen common reference after the run, clearly labeled extra analysis.','storage_policy':'new run only, no write under topics_v2 or original26; old models and metrics preserved','compute_budget':'18 topic fits; 311 or310 sentence embeddings in canonical order, local source fixed revision; CUDA encoding and CPU clustering; no paid API; actual runtime measured after execution'}
 planned['bertopic']={**planned['bertopic'],'umap_metric':'cosine','hdbscan_metric':'euclidean','metric_key_explanation':'legacy generic metric key euclidean is HDBSCAN, not UMAP'}
 dump(plan_dir/'topics_v3_pending_protocol.json',planned)
 dump(plan_dir/'conditional_patch_plan.json',{'status':'NOT_APPLIED','do_not_modify_original_labels':True,'source_parent_corpus_sha256':sha(OLD/'data/corpus.csv'),'source_parent_annotation_sha256':sha(OLD/'data/legacy400_snapshot.csv'),'patches':[{'sentence_id':'D0216-01','if':'human decision excludes consumer scope','action':'mark exclusion_reason=out_of_consumer_need_scope_human_confirmed in new all400 audit; omit from new eligible model corpus; preserve original row/labels and decision provenance in exclusions','requires_human_reviewer_and_decision_record':True},{'sentence_id':'N0091','if':'human approves source-boundary repair','action':'append exactly one ] after terminal [哭惹R in new excerpt; rebuild model_text using unchanged clean and new normalized source-match flag; keep original excerpt alongside corrected excerpt and source offset','original_excerpt':chain['legacy_snapshot_excerpt'],'corrected_excerpt':chain['counterfactual_repaired_excerpt'],'expected_tokens':chain['repaired_tokens'],'requires_human_reviewer_and_decision_record':True}],'anticipated_scenarios':scenarios,'original400_total_always_preserved_in_audit':True,'when_both_approved_accounting':'400 original=310 modeled+89 short exclusions+1 scope exclusion;399 active eligible-for-quality-review=310+89; not same concept as399 old display rows','new_raw_source_document_deletions':False})
 methodology='''# topics_v3条件性清理与重跑清单（未执行）

1. 先记录真实人工决定/审阅人/时间：D0216任务范围，N0091是否补齐原文边界。两项均未获最终决定前不创建正式v3语料、不启动训练。
2. 以topics_v2历史400摘录及391来源快照为基准，在新run保存原值、修订值、理由、来源偏移和人工决定。D0216若排除，旧标签仍保留在新排除表，不能改成分类负例；N0091仅补]，不改口味/配料标签。不得直接编辑全局annotation或展示文件。
3. 保持原clean、jieba品牌词、STOP、HMM=False、词长、min_df1/max_df.85规则；重新构建两方法共同语料/词表/计数矩阵，不沿用旧词表掩盖排除的影响。若两项都批准，400=310建模+89短摘录排除+1范围排除，词表预计783，来源文档302，NPMI窗口323；这些是离线语料统计预测，不是训练结果。
4. 仅查看封存组ID预留表，重新检查文档/讨论组与重复簇，无须也不得读取250正文/答案。冻结新语料ID顺序、哈希、版本与协议；分类601/204原数据和成绩不改。
5. 使用固定e8f8c211226b894fcb81acc59f3b34ba3efd5f42句向量源与同版本依赖，重新生成统一向量快照，避免混入旧N0091向量。两方法从头在同一新语料执行；不继续旧拟合模型。
6. LDA K6/10/14，各seed42/2026/20261212，batch40iter；BERTopic min_cluster_size8/15/25，相同3seed，明确language multilingual、UMAP cosine/15邻居/5维/200epoch/min_dist0、HDBSCAN euclidean/min_samples3/eom、同词表cTFIDF top10、无离群回收。完整18有效配置及技术失败全保留，不只跑主选配置。
7. 原固定选择规则：只以seed42的NPMI/多样性/覆盖率依序选择，其他seed仅稳定性。评测同方法NPMI滑窗20/top10、diversity、离群率/实际主题数、关键词/代表句、配对稳定性、时间/资源；不引入分类dev F1调参。
8. 新语料改变共现窗口/词表与分母，v2/v3分数差异不可全归因算法。主表分别注明语料量；可另做共同参考语料上的新旧关键词NPMI重评（清楚标为附加诊断，不替换v2原指标）。报告保留相同311/310范围差异及原因。
9. 新模型全部保存、重载和指标独立复算，核验旧分类/主题/页面哈希不变，更新交接后才宣告v3完成。预期类别/主题变化在运行前均未知，不预写成绩。

当前未生成正式topics_v3目录、未拟合LDA/BERTopic、未变更原26类或任何分类标签。pending_protocol不是可直接训练的正式冻结协议，需先填写经批准的新语料n/hash/freeze time。
'''
 (plan_dir/'topics_v3_清理与公平重跑方案_未执行.md').write_text(methodology,encoding='utf-8')
 bw=[r for r in read_csv(OUT/'classification_related_records.csv') if r['issue_sentence_id']=='D0216-01'];nr=[r for r in read_csv(OUT/'classification_related_records.csv') if r['issue_sentence_id']=='N0091'];assert len(bw)==3 and len(nr)==1
 definitions=[{'file':'annotation/标注说明.md','location':'3.1/3.2','meaning':'需求是对产品/服务/体验的具体痛点/期望/建议/未满足；服务差计入，但未明确界定职场权益讨论。'}, {'file':'modules/needs/experiments/run_five_brand_qwen.py','location':'SYSTEM_PROMPT','meaning':'目标文本表达消费者对茶饮产品、购买、门店服务或消费体验的需求；员工求职或内部工作处境不自动算消费者需求。仅作当前冻结任务定义旁证，不能用模型预测充当人工标签。'}]
 dump(OUT/'task_definition_sources.json',definitions)
 report=f'''# D0216-01与N0091：来源核查与版本影响评估

本次只审查、构建反事实预处理统计及冻结模型前向推理。没有重新拟合LDA/BERTopic、没有修改旧标签、原26主题、601/204分类数据，也没有读取独立250正文/答案。当前topics_v2全部300文件哈希及681分类产物/16受保护页面数据核验不变。

## D0216-01：任务范围待人工确认

- 来源文档ID：`c_6a33488d0000000028033a5c`，真实note_id：`68b14f1e000000001b030107`，品牌蜜雪冰城。
- 原摘录：**{records[0]['raw_excerpt']}**。
- 来源全文：{records[0]['source_snapshot_text_raw']}
- 旧需求类型/主题：痛点／服务改进；source_kind=继承原表；review_status=原表标签；人工确认范围以原文件为准。原标签保留，仅issue_status_overlay.csv标“任务范围待人工确认”。
- 按annotation/标注说明.md第3节，任务是产品/服务/体验的具体问题；当前冻结需求定义还明确员工内部工作处境不自动计需求。摘录主要是职场骚扰讨论，不包含明确饮品、购买、消费者服务痛点；全文有品牌门店抵制表达，也不能直接证明作者在陈述消费者服务经历。因此当前证据不足以把它当明确消费者需求；是否扩大范围至品牌社会责任，由人工最终确认，不自动改负例或删除。
- 它已进入311段：tokens为{records[0]['tokens_json']}，参与LDA词袋及BER句向量。排除会使语料311→310、文档303→302、词表788→783，移除5个仅由它带入的词：性骚扰、职场、违法、骚扰、黄腔；NPMI窗口324→323。主题分配、主题数和分数可能改变，尚未运行，不能预判。

## 是否进入五品牌805句

核验601 train、204 dev，以及61 excluded：两问题均未命中相同sentence_id、doc_id或归一化完整摘录。故不能说D0216的旧服务改进标签已经污染805句训练/开发标签。未做语义近似穷举，不能将精确匹配结论扩大为“毫无语义关联”。

但存在连接关系，详见classification_related_records.csv（行号是CSV逻辑记录号，带换行引号时不等同文本编辑器物理行）：

|问题|关联位置|样本ID|关联类别|原分类标签|
|---|---|---|---|---|
'''
 for row in bw+nr:report+=f"|{row['issue_sentence_id']}|train.csv记录{row['csv_record_number_header_is1']}|{row['sentence_id']}|{'相同真实note_id讨论串' if 'same_actual_note_id' in row['match_reasons'] else '仅连通组ID相同，真实note_id不同'}|{row['has_need_gold']}|\n"
 report+='''
D0216的三条关联记录真实note_id均为6ace0856000000001803a6c1，只是group_id/experiment_group_id与D0216的连通组相同，不是相同评论、也不能称同一原始讨论串；N0091关联“确定这不是水吗？”是真实相同note_id但不同文档。4条均在train，dev无命中。这里未修改任何标签/切分。将来若将这些旧摘录加分类数据，必须按既有连通组/讨论串复核，不能随意划到dev/test。

## N0091：截断发生在哪个环节

'''
 r=records[1];report+=f'''- 来源文档ID：`{r['doc_id']}`，note_id：`{r['note_id']}`，品牌一点点。
- 原文：{r['source_snapshot_text_raw']}
- 历史摘录：{chain['legacy_snapshot_excerpt']}
- 旧标签：痛点／配料升级，保留。
- 可观察链路：来源全文中[哭惹R]完整 → 历史400表的need_sentence已缺末尾] → topics_v2原摘录快照保留残缺 → clean不能匹配不闭合表情，model_text仍保留[哭惹R → 展示doc_needs句子原样保留。故缺失已发生于摘录保存环节，未发现是topic预处理或展示新截断；当前文件不足以追溯哪次编辑/何人造成。
- 建议只在获批新版本将末尾补]。原clean正则移除完整表情后，新model_text为：`{chain['counterfactual_model_text']}`。

## N0091修复影响：已做离线实测，不是重训

|检查项|结果|含义|
|---|---|---|
|有效中文分词|修复前后均{chain['old_tokens']}|无变化|
|原788词表下计数向量|完全一致|LDA词袋不变，BER cTFIDF文本不变|
|仅修复时重建共同词表|788，无新增或删词|分词/词表范围不变|
|冻结LDA主选模型transform|旧T{lda['old_topic']}，修复T{lda['repaired_topic']}，概率最大差{lda['probability_max_abs_diff']}|仅推理验证；未fit|
|句向量Tokenizer输入|30→26 tokens|完整表情被clean移除，实际encoder输入改变|
|旧/修复句向量余弦相似度|{emb['cosine_old_vs_repaired']:.9f}|接近但非相同；不能保证聚类不变|
|向量L2差|{emb['L2_old_vs_repaired']:.9f}|明确非零输入表示变化|
|原输入重算与旧缓存最大分量差|{emb['recomputed_old_vs_saved_max_abs_diff']:.12g}|约浮点量级，与修复差异区分|
|BERTopic修复后分配/指标|尚未验证|需获批后新版本真实拟合，不能编造“不变”|

同一固定句向量权重revision {emb['model_revision']}，CUDA FP32、batch1分别对两文本推理，保存两向量及token ID；编码约{emb['elapsed_seconds_excludes_model_load']:.3f}秒（不含加载），API调用0。旧缓存batch16，浮点padding/批量差异已单列。没有运行UMAP.fit/HDBSCAN.fit或对新输入近似预测。

若仅修复N0091：在相同词袋/词表和相同概率下，LDA无需为该字符修复专门重训；但BER实际输入发生变化，所以要取得修复后的正式两方法公平比较，应建立新版本并同协议重跑两方法。不能继续沿用旧BER分配/指标，假称来自修复后的语料。

## 条件性topics_v3方案（未执行）

保留400条原始审计账，不直接删除原标签；新语料用显式排除/修订记录。若最终两项均批准，400原摘录=310建模+89原短句排除+1范围排除；活动候选399=310+89。这里的399活动候选并非旧399条展示聚合口径，旧展示完全不改。

仅修复N0091则311文本、303文档、788词、324窗口；仅排除D0216或同时处理两项则310文本、302文档、783词、323窗口。以上为离线预处理统计，不是训练后主题结果。

准备文件topics_v3_preparation/包含旧协议快照、待确认新协议和条件修订清单。保留原18配置（LDA K6/10/14、BER min_cluster8/15/25，各seed42/2026/20261212）、相同固定embedding权重/clean/分词/UMAP/HDBSCAN参数和seed42主选规则，明确UMAP metric=cosine、HDBSCAN=euclidean。新语料需两方法统一；所有配置/失败/模型/逐条分配/质量指标/时间资源保留，再独立复算。旧结果永不覆盖。

改变语料会改变NPMI参考窗口和分母，v2/v3比较必须标注不同语料范围，不能把分数差全部说成算法改善。可另做共同参考语料的关键词重评，标为附加诊断，不覆盖原主指标。当前新协议n/hash/freeze time刻意留空，不能直接启动训练；未生成正式topics_v3语料或模型。

## 待人工决定

1. D0216：是否将任务限定为消费者产品/购买/服务体验，并在新语料排除该职场权益摘录；还是因明确扩展到品牌社会责任而保留？本次状态继续“任务范围待人工确认”，旧标签不变。
2. N0091：是否同意新版仅补齐原文表情末尾]，按原clean规则去除该完整标记？如同意，记录原值/新值/原文字符位置/审阅人/理由。
3. 两项决定冻结后，是否启动独立目录topics_v3全部18组重跑？当前未授权开始训练，不自动执行。

本次代码：audit_topic_source_issues.py init/embedding、package_topic_issue_audit.py。诊断只用旧语料及已暴露train/dev/excluded，不读取独立测试。最终文件哈希、冻结文件保护核验、交接记录另存。
'''
 (OUT/'两条需求记录_来源核查与版本影响评估.md').write_text(report,encoding='utf-8')
 shutil.copy2(__file__,OUT/'code'/Path(__file__).name)
 dump(OUT/'execution_record.json',{'commands_completed':[{'command':'.venv-topics/Scripts/python.exe -X utf8 modules/needs/experiments/audit_topic_source_issues.py init','exit_code':0,'evidence':['init_verification.json','classification_membership_check.json','counterfactual_corpus_statistics.json']},{'command':'.venv-topics/Scripts/python.exe -X utf8 modules/needs/experiments/audit_topic_source_issues.py embedding','exit_code':0,'evidence':['N0091_embedding_diagnostic.json','N0091_old_and_repaired_diagnostic_embeddings.npy']}],'record_time':datetime.now().isoformat(),'topic_fit_calls':0,'classifier_fit_calls':0,'diagnostic_count_vectorizer_fit_only':True,'sentence_encoder_forward_texts':2,'LDA_transform_only_rows':2,'paid_api_calls':0,'test_content_read':False})
 context=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md';oldcontext=sha(context);text=context.read_text(encoding='utf-8');assert '## 44.' not in text
 text+='''\n## 44. 2026-12-13 D0216/N0091专项核查及topics_v3条件方案（未重训）\n\n- 用户要求先核查与影响评估，不训练、不改标签/原26类/250测试。新审查run modules/needs/experiments/runs/20261213_topics_issue_audit_v1/，报告“两条需求记录_来源核查与版本影响评估.md”。audit_topic_source_issues.py init/embedding及package_topic_issue_audit.py保存源文、状态覆盖表、分类匹配、分词/词表/向量对照、条件v3方案；不写topics_v2，原300文件及681分类/16页面数据哈希保持不变。\n- D0216-01来源c_6a33488d0000000028033a5c，note68b14f1e000000001b030107，原句职场骚扰/权益讨论；全文虽提品牌门店抵制，未明确消费者产品或服务需求。按原说明第3节和现冻结需求定义，不应凭品牌出现或负面情绪自动计消费者需求。仅新状态表标“任务范围待人工确认”，保留旧痛点/服务改进及原311输入，不自动删或改0。\n- 检查601train+204dev及61excluded，两问题均无相同sentence_id/doc_id/归一化完整摘录匹配。D0216连通组匹配train三条BW_SENT_V1_0075/0076/0078（CSV逻辑记录318/319/321、gold0），其真实note_id=6ace0856000000001803a6c1，不是D0216原始讨论串，不能混称；N0091同真实note_id匹配train DEV_c_6af2a9b200000000140025b4_0_8（逻辑记录199、gold1、确定这不是水吗？）。均不同文本、dev无命中，未改标签；关联不等于同记录污染。未来追加旧句需重新检查连通组泄漏。\n- N0091完整源文[哭惹R]，历史400的need_sentence已截为[哭惹R，topics预处理/展示继承，不能归咎页面新截断；无法确认更早哪次编辑造成。补]后同clean移除完整表情，jieba有效词仍牛乳/乌龙/难吃、计数向量/788词表不变；冻结LDA主选transform概率完全一致（非fit）。但实际model_text改变，句向量token30→26、旧/新cosine=.983429835、L2=.182044744；原向量重算与缓存最大分量差7.64e-8，修复差异显著大于数值差。只冻结encoder两文本前向，没训LDA/UMAP/HDBSCAN，不能保证BER分配/成绩不变。\n- 条件v3：D0216若人工排除，311→310、303文档→302、788词→783，移除性骚扰/职场/违法/骚扰/黄腔，324NPMI窗口→323；两项都批准则400原审计=310建模+89短句排除+1范围排除，399活动候选不是旧399展示条。仅修N0091分词数量不变但encoder输入变，正式公平对比需新版本两方法全部重跑；LDA单纯词袋修复无需单独修复性重训。\n- topics_v3_preparation/准备原协议快照、pending协议、条件patch清单与方案；保持原18配置3seed、固定句向量权重/clean/分词/参数，明确UMAP cosine和HDBSCAN euclidean。需人工决定后冻结新语料n/hash，重新统一词表/向量、两个方法从头跑全配置，旧结果保留；当前n/hash留空、未创建正式topics_v3语料、训练未启动。新旧语料变化影响NPMI参考分母，比较须注明，不能据旧分数称清理后成绩。\n- 待人工：D0216是否排除/是否扩大任务范围；N0091是否批准补齐表情边界；决定完成后再明确是否启动v3训练。当前仅核查影响，未读取独立250正文/答案。\n'''
 context.write_text(text,encoding='utf-8');dump(OUT/'handoff_update.json',{'section':44,'before_sha256':oldcontext,'after_sha256':sha(context)})
 check_old();assert not (BASE/'runs/20261213_topics_v3').exists(),'Unexpected real v3 run'
 assert len(read_csv(OUT/'classification_related_records.csv'))==4
 assert chain['tokens_unchanged'] and chain['same_existing_vocabulary_count_vector'] and emb['input_token_ids_changed']
 dump(OUT/'COMPLETE.json',{'status':'AUDIT_COMPLETE_NO_RETRAINING','time':datetime.now().isoformat(),'original_labels_changed':False,'scope_status':'任务范围待人工确认','formal_v3_created':False,'independent_test_content_read':False,'frozen_topics_files_unchanged':300,'classification_frozen_files_unchanged':681,'protected_files_unchanged':16,'human_decisions_pending':['D0216_scope','N0091_source_boundary_repair','future_v3_execution']})
 dump(OUT/'final_artifact_sha256.json',{str(p.relative_to(OUT)):sha(p) for p in OUT.rglob('*') if p.is_file()})
 for rel,h in load(OUT/'final_artifact_sha256.json').items():assert sha(OUT/rel)==h
 print('PASS: issue audit packaged; old hashes unchanged; topics_v3 plan only; NO TOPIC TRAINING')
if __name__=='__main__':main()
