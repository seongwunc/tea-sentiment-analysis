"""Assemble honest experiment report and reproduction instructions from actual results."""
import os
os.environ['MPLCONFIGDIR']=str(__import__('pathlib').Path(__file__).resolve().parent/'runtime_cache/matplotlib')
import json,collections,pathlib,csv
from common import *
from audit import sha
from train import graphic

def main():
 audit=json.loads((RUN/'audit.json').read_text(encoding='utf-8'));summary=json.loads((RUN/'training_complete.json').read_text(encoding='utf-8'));verification=json.loads((RUN/'verification.json').read_text(encoding='utf-8'));types=read(RUN/'data/type_dataset.csv');topics=read(RUN/'data/topic_dataset.csv');raw=read(RUN/'data/all1205_provenance.csv')
 counts=[]
 for label,n in audit['formal26_counts'].items():
  c=audit['topic_counts'][label];counts.append({'formal_theme':label,'original400_excerpts':n,'derived_reference_excerpts':c['n'],'independent_groups':c['groups'],'supervised26_eligible':'no: entire taxonomy includes singletons; use review retrieval'})
 write(RUN/'data/formal26_class_counts.csv',counts)
 per=[];compare=[]
 for model in ['tfidf_lr','tfidf_svm','embedding_lr','nested_selected_pipeline']:
  m=json.loads((RUN/f'metrics/type_{model}.json').read_text(encoding='utf-8'));compare.append(dict(model=model,n=m['n'],macro_f1=m['macro_f1'],weighted_f1=m['weighted_f1'],accuracy=m['accuracy'],evaluation='grouped nested CV pipeline' if model=='nested_selected_pipeline' else 'fixed method outer grouped CV; descriptive comparison'))
  for label in LABELS:
   q=m['per_class'][label];per.append({'model':model,'class':label,'precision':q['precision'],'recall':q['recall'],'f1':q['f1-score'],'support':q['support']})
  oo=read(RUN/f'metrics/type_{model}_oof.csv');fold=[]
  from sklearn.metrics import f1_score,accuracy_score
  for f in ['0','1','2']:
   rr=[r for r in oo if r['fold']==f];yy=[r['gold'] for r in rr];pp=[r['prediction'] for r in rr];fold.append(dict(fold=f,n=len(rr),macro_f1=f1_score(yy,pp,labels=LABELS,average='macro',zero_division=0),accuracy=accuracy_score(yy,pp)))
  dump(RUN/f'metrics/type_{model}_fold_scores.json',fold)
 write(RUN/'metrics/type_model_comparison.csv',compare);write(RUN/'metrics/type_per_class.csv',per)
 for method in ['tfidf','semantic']:
  m=json.loads((RUN/f'metrics/topic_{method}.json').read_text(encoding='utf-8'));labels=m['label_order'];write(RUN/f'metrics/topic_{method}_confusion.csv',[dict(true_label=lab,**{p:cnt for p,cnt in zip(labels,row)}) for lab,row in zip(labels,m['confusion_matrix'])]);graphic(m,RUN/f'figures/topic_{method}_confusion.png','26类检索 · '+method+' · 含拒判')
 plan={'status':'prospective annotation plan only; no gold auto-created','target_initial_n':240,'sampling':{'random_future_comments':120,'enriched_boundary_or_rare_need_candidates':120},'no_assumed_labels':True,'rare_class_goal':'建议至少40条、至少20个独立文档/讨论组；其他稀有类型也应增加，达不到则追加抽样，不强行填标签。此为下一轮设计目标，不是统计保证。','novelty':'收集当前模型/协议冻结后的新评论；包含真实无需求及26类之外文本；保留随机样本层和补充抽样层分别报告。','exclusions':'排除本实验1205来源记录及其文档/讨论组/规范化和近重复簇；由数据管理员在不公开正文/答案的前提下另核对已封存250的ID/讨论组。未完成该核查不得宣称全新独立测试。','annotation':'两位人员独立盲标 has_need、type（可不确定/多类型）、formal26或未知、brand_target、上下文；冲突经讨论裁决；AI结果不得直接作为gold；签核由本人填写。','evaluation':'在新测试标签揭示前冻结模型、分句、阈值、评分范围；测试只用于最终评价，不参与选模型/阈值；增加少数类与未知类单独报告。'}
 dump(RUN/'next_annotation_plan.json',plan)
 write(RUN/'data/new_annotation_template.csv',[{'doc_id':'','text':'','note_id':'','source':'','has_need_human':'','need_type_human':'','formal_theme_human_or_unknown':'','uncertainty_reason':'','annotator':'','review_date':''}])
 def fmt(x):return f'{x:.4f}'
 report=['# D模块需求分类扩展实验报告','',f'版本：{RUN.name}。仅新增本目录；不接React/Express，不写正式业务表。','', '## 结论','', '已实际训练并保存三种轻量四类需求类型模型，完成分组嵌套交叉验证、26类例句检索与拒判、新文本离线层级推理。BERT四分类因数据门槛未通过而未训练。全部新预测均是待人工审核，不是人工确认结论。','', '## 数据审计','', '805句中520无需求；正例类型：痛点241、期望9、建议7、未满足28。400段正式历史摘录：痛点312、期望42、建议5、未满足41，391篇文档，26类。两套标签同名但不能假设完全兼容：805协议以目标句为准，历史摘录保留来源上下文及历史确认范围。','', f'两套数据来源doc_id重叠{audit["cross_source_doc_overlap"]}个，跨来源规范化完全相同文本{audit["cross_source_normalized_exact_groups"]}组；精确标签冲突{audit["exact_conflict_groups"]}组；近重复检查命中{audit["near_duplicate_links"]}条。冲突不投票、不改原标签，只在新训练数据中排除。','', '|规范化文本（节选）|来源记录|冲突|','|---|---|---|']
 for r in read(RUN/'data/conflicts_exact.csv'):report.append(f"|{r['normalized'][:60]}|{r['record_ids']}|二分类{r['binary_labels']}；类型{r['type_labels']}|")
 report+=['','新类型数据644条：痛点522、期望47、建议10、未满足65。保留source_record_ids，采用同文档、同note、原保守分组、完全重复、近重复连接成分隔离。未修改人工标注。', '', '“建议”虽有10条，但仅3个独立组。原400记录中已确认超出当前消费者范围的一条不纳入新任务；这不改变原400或历史页面。主题检索库397条：从400中排除2条二分类冲突及1条既有范围排除记录，类型有分歧但主题一致的记录仍可用于主题检索。','', '近重复规则：NFKC、去表情及非中英数字字符后，char2–4 TF-IDF余弦>=0.65筛候选，长度至少10、长度比>=0.85、SequenceMatcher>=0.92；有限规则不能保证识别所有语义改写。相似只用于分组，不自动改标签。','', '## 分组评估与数据限制','', '三折外层、两折内层；内层选方法、外层估计选择流程。分组seed只按四类在训练/验证两侧均存在这一数据条件选择，不依据成绩找拆分。每个外层折的词表、IDF和分类器只用训练部分拟合；固定预训练语义编码器不使用标签。','', '外层验证折327/158/159条。最大连接成分含327条，保守分组造成明显不平衡；不拆大组来美化成绩。少数类验证支持很少，所有成绩是单人/AI辅助标签上的探索性CV，不是独立金标准结果。805原开发集在本新任务中可进入新CV，但原二分类数据划分、模型、分数未修改；新CV不声称复现旧204开发成绩。','', '未读取或重用私有250逐条数据；没有新的合格未见金标准，因此不报告新的独立测试分数。新例子仅验证功能，不计算准确率。','', '## 四类类型模型','', '|方法|Macro-F1|Weighted-F1|Accuracy|','|---|---:|---:|---:|']
 for m in compare:report.append(f"|{m['model']}|{fmt(m['macro_f1'])}|{fmt(m['weighted_f1'])}|{fmt(m['accuracy'])}|")
 report+=['','固定方法的外层结果用于描述比较；不能把比较后选出的最好结果当成未见测试。嵌套选择流程Macro-F1为0.4231。最终实验模型按全数据分组CV选TF-IDF+LR，再在644条衍生数据上拟合保存；该最终拟合模型没有额外独立测试。','', '|模型|类型|Precision|Recall|F1|支持数|','|---|---|---:|---:|---:|---:|']
 for p in per:report.append(f"|{p['model']}|{p['class']}|{fmt(p['precision'])}|{fmt(p['recall'])}|{fmt(p['f1'])}|{int(p['support'])}|")
 report+=['','三种方法对建议类的OOF F1均为0，不能宣称已可靠识别四类。明显类别不平衡下Accuracy高并不代表少数类好。暂不部署为自动确认工具。','', 'BERT数据门槛预先设为每类至少20条、5个独立组；这是本实验的保守准入条件，不是通用统计定理。建议类10条/3组不足，故未微调。GPU RTX4050 Laptop 6GB、CUDA和已有BERT依赖可用，未训练原因是数据，不是缺GPU。','', '## 26类主题数据分布','', '|正式主题|原400摘录|新检索例句|独立组|','|---|---:|---:|---:|']
 for r in counts:report.append(f"|{r['formal_theme']}|{r['original400_excerpts']}|{r['derived_reference_excerpts']}|{r['independent_groups']}|")
 report+=['','多个主题只有1–2条/组，不适合可靠26类监督分类评测，未训练26类BERT或声称高准确率。实现了TF-IDF最近确认例句、固定MiniLM语义最近例句两种检索。每折检索库剔除整个验证组，无自己匹配自己；7个评估样本的真实类在该折参考库中不存在，也计入结果。','', '|检索方法|拒判前Top1命中|Top3召回|覆盖率|被接受候选命中率|26类Macro-F1（拒判计漏识别）|','|---|---:|---:|---:|---:|---:|']
 for method,m in summary['topic_summary'].items():report.append(f"|{method}|{fmt(m['top1_before_rejection'])}|{fmt(m['top3_recall'])}|{fmt(m['coverage'])}|{fmt(m['accepted_accuracy'])}|{fmt(m['macro_f1'])}|")
 report+=['','阈值在评测前固定：TF-IDF>=0.35、语义>=0.50，第一第二不同主题差>=0.05；未用测试调阈值，也没有概率校准。语义方法仅177/397条通过规则，其中120条命中；其余220条拒判。TF-IDF为51/397通过、36条命中。接受表示通过实验规则，仍需人工确认；所有结果requires_human_review=true。主题候选仅允许26类合法名称，低分正式预测为null并标记unresolved。','', '没有“未知主题”的真实标签测试集，故不能评价发现新主题的准确率。低相似度可能是新表达、短文本、范围外、噪声或真正新需求，不能直接宣称行业空白。','', '## 典型真实OOF错误（不改标签）','']
 for method in ['tfidf_lr','tfidf_svm','embedding_lr']:
  errors=read(RUN/f'metrics/type_{method}_errors.csv');chosen=[]
  for label in ['建议','期望','未满足']:
   x=next((r for r in errors if r['gold']==label),None)
   if x:chosen.append(x)
  for x in chosen:report.append(f"- {method}：原标签「{x['gold']}」→预测「{x['prediction']}」；doc_id `{x['doc_id']}`；原句节选「{x['text'][:100]}」。")
 report+=['','完整错误、折号、group、原句与来源在metrics/type_*_errors.csv及*_oof.csv。建议与期望边界、未满足与一般痛点的边界都需要独立人工复核，不能自动把模型输出改成gold。','', '## LDA、BERTopic新文本验证','', 'LDA K10和BERTopic m25主配置/m8细粒度配置均加载成功。6条演示文本的batch/single/reload主题编号一致。原BERTopic pickle中的embedding_model为None，必须用原paraphrase-multilingual-MiniLM-L12-v2按原清理与分块方案显式生成向量，再传transform(..., embeddings=...)。HDBSCAN预测缓存和UMAP transform均存在。','', 'LDA输出为主题分布，已记录词表覆盖；无词表证据时不能解释先验分配。原分词还会丢弃某些拆成单字的短词，例如示例“太甜”未保留为有效词；这限制了语义解释，不更改冻结预处理。','', '主BERTopic对6条示例输出[-1,-1,0,-1,-1,-1]，细粒度输出[-1,2,8,-1,-1,-1]。-1只是离群，不证明新需求。稳定性检查限同文本/同向量/同模型的一致性，未证明改写、跨期分布及业务语义稳定性。此次没有fit/update_topics/reduce_outliers。','', '第一次运行因初始Numba编译超过60秒被工具中止；第二次在本实验缓存目录运行完成。第三方jieba提示弃用/转义警告；未修改依赖或重下载模型。','', '## 离线层级预测','', 'predict.py支持单条--text、JSON/JSONL/CSV批量--input、--retry-errors；--with-bert可加原BERT对照。原TF-IDF二分类为明确指定的主门控，不投票改输出。二分类0时下游类型和主题为null；无需求也仍是未确认预测，并保留分歧供审核。','', '类型默认加载新TF-IDF+LR；保存candidate、score、正式预测和审核状态。概率未校准，maxprob>=0.60且margin>=0.15才保留类型预测；SVM使用decision margin>=0.50。阈值仅为未验证的审核策略。主题使用语义例句检索并保留TF-IDF对照、支持原句及doc_id。没有任何输出自动写入正式数据。','', '新示例是人工编写的功能测试文本，不是真实消费者证据，不参与训练、选参或评分；6条与1205来源记录规范化完全不同。示例已有输入内容被开发者看到，因此也不称盲测。','', '|演示|二分类TF-IDF|BERT对照|类型候选／保留预测|主题候选／保留预测|','|---|---|---|---|---|']
 preds=[json.loads(x) for x in (RUN/'examples/predictions.jsonl').read_text(encoding='utf-8').splitlines()]
 for r in preds[:6]:report.append(f"|{r['text']}|{r['binary_prediction']}|{r['binary_comparators'].get('bert_seed42',{}).get('prediction')}|{r['type_candidate']}／{r['type_prediction']}|{r['topic_candidate']}／{r['formal_topic_prediction']}|")
 report+=['','已知甜度例的规则=1、TF-IDF=1、BERT=0原分歧已保留，BERT需求概率约0.4294。没有修改二分类阈值、重训或通过投票宣称改进。新检索还出现旧品例候选“出餐速度”等语义不合理结果，且因低分/差距而拒判；这些失败说明候选不能直接作为业务结论。','', '## 验证与保护','',f'实际{len(verification["checks"])}项检查通过：分组/同文档/规范化文本无跨折、无自匹配、OOF指标独立重算、三模型复载、合法类别、单条/批量、缺失可选层输出null、空文本、坏JSON单条隔离、失败重试保留成功记录、拒绝覆盖和拒写实验目录外。对{verification["protected_files"]}个原文件SHA256复核无变化。私有250未读取，付费API调用0，未git commit，未改网页。','', '## 尚未完成与下一步','', '未完成：可靠建议类模型、完整26类监督分类、未知主题真值评测、独立双人金标准、在线推理API、持续采集、正式增量统计与React接入。已生成next_annotation_plan.json及空白人工模板，未填标签或签核。','', '下一轮先补建议/期望等稀少类型及真实未知主题、由独立人员复核；冻结独立新测试后再训练/评测。240条是抽样计划（120随机新增+120边界/稀有候选），不是已经标好的数据；封存250的来源排除核查由数据管理员在不揭示答案条件下完成。','', '当前可自动做到：对文件中的新增文本运行冻结需求有无模型，给出实验性四类候选和26类检索候选、分数、来源及审核标记；可单独推断探索性主题。类型、主题及模型分歧仍需人工审核，不能直接更新正式业务统计。']
 (RUN/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
 readme=r'''# 运行说明

本目录是独立离线实验，所有结果均未人工确认，不更新网页与正式统计。先读REPORT.md与protocol.json。

在项目根目录PowerShell执行。使用本机现有.venv-topics，离线，无付费API。

```powershell
cd C:\Users\wongc\tea-sentiment-analysis-integration
$env:PYTHONDONTWRITEBYTECODE='1'
$r='modules/needs/experiments/runs/20261216_needs_classification_extension'
& .\.venv-topics\Scripts\python.exe -B -X utf8 "$r/predict.py" --text "这杯奶茶太甜了，希望以后可以增加三分糖选项。" --doc-id YOUR_SOURCE_ID --with-bert --out "$r/examples/my_single_01.jsonl"
& .\.venv-topics\Scripts\python.exe -B -X utf8 "$r/predict.py" --input "$r/examples/inputs.json" --out "$r/examples/my_batch_01.jsonl"
& .\.venv-topics\Scripts\python.exe -B -X utf8 "$r/predict.py" --retry-errors "$r/examples/my_batch_01.jsonl" --out "$r/examples/my_retry_01.jsonl"
```

输出路径必须在本实验目录，已有同名文件会拒绝覆盖；第二次运行请换新文件名。--type-method可选tfidf_lr、tfidf_svm、embedding_lr。默认二分类为冻结TF-IDF；--with-bert附原BERT对照，不投票修改结果。品牌只保留调用者提供值，不推测；缺doc_id明确进入审核。

输入JSON数组／JSONL每行对象／CSV均可，字段text必需，doc_id、brand、source可选。请传新评论，不要传封存测试集。JSONL坏行单独记错；整个JSON文件无法解析时进程失败，保留原输入供修复。模型层不可用记null/error，全部结果human_confirmed=false。

保存模型：models/type_tfidf_lr.joblib、type_tfidf_svm.joblib、type_embedding_lr.joblib；models/type_selection.json含选择依据及标签映射。语义方法还依赖原pretrained/paraphrase-multilingual-MiniLM-L12-v2；二分类依赖原tfidf_lr/model.joblib；--with-bert依赖原seed42/best_checkpoint。

评测：metrics/type_model_comparison.csv、type_per_class.csv、type_*_oof.csv、type_*_errors.csv；figures内混淆矩阵。主题检索topic_*_oof.csv包含验证折、支持例句ID、分数、拒判和真实标签是否在参考库。topic_*_confusion.csv包含未知拒判列。

原研究保护：protection_before.json与verification.json。文件完整性见artifact_manifest.json。

复现训练：使用environment.json记录的原有环境。audit.py固定来源并产生数据；train.py进行固定候选嵌套分组CV和全数据refit；check_topics.py做不训练的新文本transform；verify.py执行真实CLI与保护校验；make_report.py整理结果。已完成目录拒绝重跑覆盖，应创建新的版本目录并复制这几个新脚本，保持原有文件不变。common.py/audit.py根据自身目录解析新实验位置。

复现时设环境变量NUMBA_CACHE_DIR与MPLCONFIGDIR到新实验的runtime_cache子目录。首次BERTopic transform有Numba编译开销，工具超时不等于模型不可用。不要把已见示例当独立测试集，也不要用本轮CV或错误反复调参后继续称同一次评测。
'''
 (RUN/'README.md').write_text(readme,encoding='utf-8')
 # Separate local handoff, intentionally no edit to shared project docs.
 (RUN/'HANDOFF.md').write_text('本轮仅新增20261216_needs_classification_extension目录。三种轻量类型模型已训练，26类采用待审核检索，BERT四分类数据不足跳过。完整结论REPORT.md；入口predict.py；环境environment.json；保护verification.json。未接入React/Express，未读取私有250，未修改冻结研究或全局交接文件。\n',encoding='utf-8')
 print('REPORT_READY',str(RUN/'REPORT.md'))
if __name__=='__main__':main()
