"""Generate stage1 delivery documents from saved audit/test outputs, never rewrites originals."""
from stage_common import *
import datetime

def text(name,content):
 p=STAGE/name;p.parent.mkdir(exist_ok=True,parents=True)
 with p.open('x',encoding='utf-8') as f:f.write(content.strip()+'\n')

parts=[json.loads((STAGE/f'acceptance_runs/final/test_results_{x}.json').read_text(encoding='utf-8')) for x in ['core','cli','edge']]
parts.append(json.loads((STAGE/'test_results_extra.json').read_text(encoding='utf-8')))
checks=[c for p in parts for c in p['checks']]
protected=json.loads((STAGE/'original_files_verified.json').read_text(encoding='utf-8'))
dump(STAGE/'test_results.json',{'scope':'工程功能验收，不是准确率评测；全部演示文本为人工编写，未加入训练','passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks),'checks':checks,'protected':protected,'final_acceptance_directory':'acceptance_runs/final','original_experiment_modified':False,'training_performed':False,'web_integrated':False})
audit=json.loads((STAGE/'audit/group327_audit.json').read_text(encoding='utf-8'))
cat=json.loads((STAGE/'model_catalog.json').read_text(encoding='utf-8'))
rows=[json.loads(s) for s in (STAGE/'acceptance_runs/final/results/batch_with_bert.jsonl').read_text(encoding='utf-8').splitlines()]
summary=[{k:r.get(k) for k in ['doc_id','text','binary_prediction','binary_score','binary_disagreement','type_candidate','type_prediction','type_score','topic_candidate','formal_topic_prediction','topic_score','topic_margin','status','human_confirmed']} for r in rows]
dump(STAGE/'examples/prediction_summary.json',summary)

text('README.md',r'''
# D模块第一阶段离线预测交付

交付日期：2026-12-16。工程功能已验证，预测结果仍须人工审核。没有重新训练，没有接入网页、接口或爬虫，也没有修改历史需求统计。

## 资源边界

本目录不是独立安装包。必须保留项目中的原二分类权重、四分类权重、397条例句索引、26类合法标签、MiniLM编码器，以及原实验 predict.py/common.py/audit.py。相对路径与SHA256见 model_catalog.json；运行环境见 environment.json。默认在CPU离线运行；没有安装依赖或下载模型。`.venv-topics`是已验证环境；仅复制本目录无法直接运行。绝对路径可以变更，但需维持项目内相对结构并配置兼容环境。joblib/pickle只加载可信项目文件。

默认：冻结TF-IDF＋LR二分类 → 已保存TF-IDF＋LR四类候选 → MiniLM正式主题例句检索。规则法参与分歧记录；BERT seed42用 --with-bert 启用，不投票、不替换主模型判断。

## Windows PowerShell：单条

```powershell
cd 'C:\Users\wongc\tea-sentiment-analysis-integration'
$stage = 'modules/needs/experiments/runs/20261216_needs_classification_extension/delivery_stage1'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/predict_offline.py" --text '这杯奶茶太甜了，希望以后可以增加三分糖选项。' --doc-id 'DEMO_single' --brand '演示品牌' --source 'synthetic_demo' --with-bert --out "$stage/results/my_single_$stamp.jsonl"
```

所有DEMO文本都是功能示例，不是真实消费者数据或独立测试集。输出必须在delivery_stage1内，每次使用新文件名，已存在时拒绝覆盖。

## CSV / JSON / JSONL批量

```powershell
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/predict_offline.py" --input "$stage/examples/batch.csv" --out "$stage/results/my_csv_$stamp.jsonl"
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/predict_offline.py" --input "$stage/examples/batch.json" --out "$stage/results/my_json_$stamp.jsonl"
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/predict_offline.py" --input "$stage/examples/batch.jsonl" --out "$stage/results/my_jsonl_$stamp.jsonl"
```

示例故意包含无效记录，CSV有9条、JSON有12条、JSONL另有一行损坏JSON，用于检验逐条错误隔离。正常批量预测请使用自己的UTF-8文件。输出统一为UTF-8 JSONL，不自动写CSV、业务表或人工标签。

## 错误记录重试

```powershell
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/predict_offline.py" --retry-errors "$stage/acceptance_runs/final/results/cli_json.jsonl" --out "$stage/results/retry_$stamp.jsonl"
```

重试error、partial_pending_review、blocked_resource_error行，成功行原样保留；需要恢复模型资源或修正输入才能解决根因。pending_review表示正常待审预测，不会被错误重试反复改写。CLI写出记录后返回0代表文件生成成功，不代表每条预测成功；检查stdout的error_or_partial_rows及每条status/errors。参数错误、试图覆盖输出等返回非0。

## 复现验收（新目录，分三次运行）

```powershell
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$testRun = "$stage/acceptance_runs/recheck_$stamp"
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_delivery.py" core --run-dir $testRun
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_delivery.py" cli --run-dir $testRun
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_delivery.py" edge --run-dir $testRun
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/verify_originals.py" --out "$stage/originals_recheck_$stamp.json"
```

三阶段依次执行，后阶段复用前阶段结果。core/cli/edge合计37项；另4项资源清单异常、嵌套来源和语法检查记录在test_results_extra.json，总计41项。本轮最终结果在acceptance_runs/final；initial_*和早期results保留开发过程，首轮长命令曾超时，不计作最终验收依据。禁止重跑原目录的训练/审计生成脚本覆盖旧成果。prepare_delivery.py为首次建档脚本，audit_group.py为只读审计生成脚本；已有输出时拒绝覆盖。

阅读顺序：FINAL_REPORT.md → MODEL_INVENTORY.md → INPUT_OUTPUT_SCHEMA.md → audit/GROUP327_REPORT.md → TEST_REPORT.md。完整文件与交付校验见FILE_MANIFEST.csv及delivery_sha256.json。
''')

text('INPUT_OUTPUT_SCHEMA.md',r'''
# 输入与输出规范

## 输入

--text接受单条字符串；--input接受.csv、.json、.jsonl。CSV必须有text列，UTF-8或UTF-8 BOM；JSON接受单个对象或对象数组；JSONL每行一个对象，损坏行单独记录。所有输入均视为未经审核的新数据，不可传入私有冻结.local-test目录。

|字段|规则|
|---|---|
|text|必需，非空字符串；不转换数字或补造文本|
|doc_id|可缺省并输出null，但增加缺失来源审核原因；CSV原值保持字符串|
|brand|原样保留，缺失时不猜测；不自动核验品牌真实性|
|source|可为字符串或JSON对象；CSV通常是字符串|
|record_id|可选的输入记录键|
|其他字段|通过input_metadata保留，不作为额外模型特征或人工标签|

示例：
```json
{"doc_id":"DEMO_001","brand":"演示品牌","source":{"platform":"synthetic_demo"},"text":"这杯奶茶太甜了，希望以后可以增加三分糖选项。"}
```

## 输出：每条一行JSON

|字段|实际含义|
|---|---|
|binary_prediction|第一层0/1自动判断；等价has_need_prediction；失败时null|
|binary_model / binary_score|冻结二分类版本，class=1概率；未校准，不是需求强度|
|binary_comparators|规则与TF-IDF；可选BERT的原始判断/分数/logits|
|binary_disagreement|启用方法是否有分歧；默认含规则，BERT未启用时不声称检测了BERT分歧|
|type_candidate / type_candidates|第二层最高候选及全部4类概率，与模型classes_对应|
|type_prediction|通过既有拒判规则的机器类别；不通过时null；始终不是人工确认结果|
|type_score / type_margin / type_model|原模型概率、前两类差值及版本|
|topic_candidate / topic_top3|第三层26类中最高候选及不同主题前3候选；带相似度、reference_id、doc_id、reference_text|
|formal_topic_prediction|通过原拒判规则的机器主题；不通过时null，绝非正式业务确认标签|
|topic_tfidf_top3|词法检索对照候选，不投票覆盖语义检索|
|topic_score / topic_margin / topic_method|余弦相似度、前两个不同主题分差及方法版本|
|topic_unknown|主题未解决/拒判标记，不代表已经发现新主题；无需求或层未运行时可null|
|status|pending_review、no_need_prediction_unconfirmed、error、blocked_resource_error；可透传partial_pending_review|
|requires_human_review / human_confirmed|始终true / false，包括机器预测无需求的文本|
|review_reasons / errors|分歧、低可信、缺失来源等审核原因与运行错误|
|doc_id / text / brand / source / record_id / input_metadata|输入与来源追溯信息|
|pipeline_version / model_versions / resource_catalog_sha256|封装版本、各模型资源版本及校验清单摘要|
|inference_device / score_interpretation|CPU及分数解释，禁止当作满意度或机会分数|
|bert_input_tokens / bert_truncated|启用BERT时记录；冻结512 token上限不改，截断会增加审核提示|

二分类小于0.5时下游不运行，四类与主题字段为空。类型接受条件：最高概率≥0.60且前两类差≥0.15；主题接受条件：最高余弦≥0.50且前两个不同主题差≥0.05。均沿用原实验性规则，没有用测试文本调阈值，没有验证其最优性或校准质量。

默认必需资源任一缺失/哈希不符，整条链阻断并输出空预测和resource_errors，不偷偷换模型。启用BERT时BERT也是必需资源；未启用时不加载。结构损坏的清单也会产生明确阻断记录。基础Python依赖无法导入时仍需先修复环境，不能保证在完全缺失依赖的机器上生成结构化输出。

字典、list等可JSON序列化的额外字段原样保留；不支持内存中任意Python对象。输出只允许delivery_stage1范围，排他创建防覆盖。跨进程相同输入在已测试CPU环境下数值一致，不承诺不同硬件/库版本位级相同。SHA锁定已有参考向量；本轮CPU查询向量与旧GPU生成参考向量可能有末位浮点差。
''')

inventory=['# 模型清单与实际加载状态','', '权重没有复制或修改；下面为model_catalog.json中的相对引用。所有文件带SHA256、字节数和版本。默认与BERT实际运行见最终验收记录；LDA/BERTopic本轮未重新执行transform，引用上一轮已存在的验证证据。','','|资源|版本|当前用途/验证|主要文件|','|---|---|---|---|']
for name,r in cat['resources'].items():
 status='本轮实际加载并预测' if name in ['binary_tfidf','rules','type_tfidf_lr','topic_index','semantic_encoder','bert_comparator'] else ('本轮实际反序列化，非默认链路' if name in ['type_svm','type_embedding_lr'] else ('已有topic_newtext_checks.json与verification.json验证，本轮仅登记引用' if name in ['lda','bertopic_main','bertopic_fine'] else '本轮直接复用'))
 inventory.append(f"|{name}|{r['version']}|{status}|`{r['files'][0]['path']}`，共{len(r['files'])}文件|")
inventory+=['','实际类型概率列顺序：建议、期望、未满足、痛点；取自已保存模型classes_。正式合法主题来自models/formal26_labels.json；397条参考文本、向量形状397×384，不是397条新增人工需求。','', '环境：Windows，Python3.14.7；torch2.11.0+cu128、transformers4.57.6、scikit-learn1.10.0、sentence-transformers3.4.1等完整版本见environment.json。运行选CPU，无网络下载和付费API。','', 'LDA与BERTopic的主题ID不是正式26类标签，也不参与默认候选链路。Qwen保留历史零样本对比成果，本轮没有调用或新增推理；四分类SVM和向量LR不替换默认TF-IDF LR。']
text('MODEL_INVENTORY.md','\n'.join(inventory))

bridges='\n'.join(f"|{b['shared_normalized']}|{b['doc_count']}|{b['note_count']}|`{b['example_doc_ids'].split('|')[0]}`|" for b in audit['full_source_graph']['top_bridges'])
text('audit/GROUP327_REPORT.md',f'''
# 327条异常关联组：证据审计

## 结论

存在明确的过度合并。327条不是327条互为重复的需求，也不等于同一实际讨论串。它们继承的源语料连通组包含57,103篇文档，主要风险来自通用短句连接讨论串后的传递闭包；不是本轮交付重新产生的组。

## 形成过程与数量

四分类衍生数据644条，G0000占327条（50.8%），来自307个doc_id、235个note_id。类别为痛点250、未满足41、期望30、建议6。完整644条中建议仅10条、3个独立组，不能可靠支持自动建议分类。

追溯全部1205条来源记录，关联组包含525条原始记录（805_train259条、formal400266条），全部已经共享原始group_id=67ca93220000000029008fce。本轮重放新实验合并：成功连接边中继承组288、note147、doc89；成功边只记连接树，不代表其余规则完全没有匹配。

源图按原算法在77,060篇文档上无标签重建：1,525个连通分量；最大组57,103篇；525/525条原始来源成员与该重建组完全对应。没有读取私有250句标签或文本。

## 原始规则与代码证据

- modules/needs/experiments/prepare_annotation.py:44：文本规范化。
- 同文件:62：并查集，:139–152：以note_id或doc_id为节点，全文规范化后长度≥4的精确重复连边，句子长度≥12的精确重复连边，最终传递合并。
- 父实验audit.py:38–42：继承805的experiment_group_id及400的corpus_group_id；:54–57：doc、note、继承group、规范化精确文本连接；:60–68：近重复补充连接。
- 本轮audit_group.py：重放连接并生成成员、边、源图与敏感性诊断。冻结数据未重写。

最直观的跨讨论串桥接证据：

|重复全文|来源文档数|不同笔记数|一个真实doc_id示例|
|---|---:|---:|---|
{bridges}

这些精确重复是真实的文字重复，但“好的谢谢”“我也觉得”等不足以证明不同笔记是同一实际讨论，产品名重复也不代表整段需求重复。跨品牌出现可在source_graph_top_shared_bridges.csv查看，不推导真实用户身份。

## 敏感性诊断：没有重分训练折或重算成绩

|诊断|全部训练数据最大分量|训练分量数|原327条拆为几组|拆分后原组最大大小|
|---|---:|---:|---:|---:|
|重放原规则|327|231|1|327|
|仅忽略继承组|14|465|235|6|
|仅doc/note|14|465|235|6|
|保留继承组但去掉精确/近重复连接|327|231|1|327|

这说明本组大小主要由继承源图造成，不是新实验近重复阈值直接造成。这些是用于定位原因的内存诊断，不是建议直接使用的新划分，也未据此训练或挑选更高分数。

## 对评测的影响

已有外层折大小327/158/159，327条全在fold0一起留出。按现有定义，已保存验证记录未出现组、doc或规范化精确文本跨折；不据此声称排除了所有语义泄漏。当前问题是过度保守分组与类别/来源不平衡，某些折缺少独立的少数类别训练来源，降低稳定性和推广解释力。

旧TF-IDF LR分组CV Macro-F1=0.4745保持不变，仅作为原协议探索结果；嵌套方法选择Macro-F1约0.4231，建议类别F1=0。主题检索评测也沿用保守分组，不能当成新时间段独立金标准效果。不得把修复分组后的预期提高当作已有结果。

## 后续独立实验建议

另建实验版本，先审核短通用全文与模板桥接规则，再定义doc/实际讨论串/实质文本重复的拆分单元，做不依赖模型成绩的分组诊断和泄漏审计；收集建议及其他稀有类的独立来源标注；建立真正未见、人工复核的评测集。不能为了拆小组直接忽略真实重复、也不能通过挑选成绩最好的拆分确认方案。本阶段不实施。

## 附件

- group327_members.csv：327条训练成员和来源。
- group327_successful_union_edges.csv：525条来源的成功合并证据。
- source_graph_top_shared_bridges.csv：完整源图最主要60条共享文本桥。
- source_graph_successful_union_tree.csv：源大组1,041条成功连接边。
- group327_audit.json：可机读统计与诊断。
''')

text('CAPABILITIES_LIMITATIONS.md','''
# 当前能力与限制

能执行：新文本需求有无判断、可选二分类分歧记录、四类候选及概率、正式26类前3候选和例句来源、拒判、错误隔离、版本溯源、单条和批量文件输入输出。成功推理只是生成机器记录，绝不更新人工确认语料、正式统计或审核状态。

不能保证：准确识别所有需求、可靠区分四类、可靠发现新主题、自动确认业务标签。原四分类训练644条，痛点522、期望47、建议10、未满足65；建议仅3个独立组，各对比模型建议F1=0。最佳LR Macro-F1=0.4745是分组交叉验证探索结果，327条过大组导致明显折不平衡，详情见专项审计。数据标签不是独立双人人工金标准，私有250句本轮未使用，也未用于阈值调整。

正式主题检索采用397条例句、26类，原语义Top1=51.89%，Top3约79.60%，拒判后覆盖约44.58%、接受部分Top1约67.80%；这些来自原交叉验证，不是本轮41项功能测试的准确率。相似度不是正确概率，拒判不是新主题证据，参考句匹配不是当前输入的人工标签。

本轮演示已出现漏检：隐含冰量反馈、回归旧品、可回收材料建议、显示温度请求均可被主二分类判0，因此后续两层不运行。默认关闭BERT时也不能发现所有分歧。负例结果依然需要审核，不应直接丢弃原始输入。

CPU固定编码与已保存参考向量配合；本环境重复测试一致，跨硬件/依赖版本不承诺逐位相同。品牌和来源是调用者提供的元数据，本封装不验证、补造或自动关联统一底座。相似主题差值过小会拒判，即使最高相似度很高也不强行归类。

LDA/BERTopic保留研究推断能力；本轮不作为正式主题分类器使用。已保存模型反序列化需要可信文件与兼容依赖。资源SHA变化会阻断推理，需要人工调查原因，而非自动接受新权重。

不提供：React/Express接入、实时数据采集、定时运行、数据库增量统计、人工审核工作流或自动正式发布。本目录必须依赖原项目模型/代码/编码器，不能称为完全独立交付包。
''')

testtable='\n'.join(f"|{c['name']}|{'通过' if c['passed'] else '失败'}|" for c in checks)
text('TEST_REPORT.md',f'''
# 实际运行验收

日期：2026-12-16。最终封装实际测试41项通过、0项失败；原文件SHA校验3,943项通过。仅工程功能验收，绝不是模型准确率/召回率承诺。

最终测试位置：acceptance_runs/final。core15项、cli10项、edge12项；另4项见test_results_extra.json。测试代码支持--run-dir创建新目录重跑，不覆盖旧结果。JSON/CSV/JSONL/单条都实际启动独立Python进程；BERT、LR及MiniLM实际加载并预测；两个非默认类型基线实际加载。

默认资源缺失/摘要不符、BERT缺失、清单缺少必需项、清单损坏、清单不存在均产生阻断记录；模拟只改本目录测试清单，未移动、删除或修改任何权重。无效JSONL行单独留错；整文件损坏输出文件级错误。加载资源失败时不伪造0或改用替代模型。

|检查|结果|
|---|---|
{testtable}

早期长命令因执行时限中断，保存于initial_examples/initial_results；后台启动尝试未形成最终验收结果。改为三段运行后完成，上述统计只来自最终完整记录。曾有一次临时检查因脚本搜索路径未加入交付目录而导入失败，修正调用路径后四项附加检查全部运行完成；没有修改环境或权重。

需要人工判断的质量问题仍存在：演示建议句被主二分类漏检，四分类建议F1为0，主题候选不稳定。它们不属于软件崩溃，却是禁止自动写正式统计的实质限制。缺少依赖、迁移到其他机器和真实生产负载未验收；LDA/BERTopic本轮引用已有transform证据，没有重复执行。
''')

r=rows[0]
small={k:r.get(k) for k in ['doc_id','binary_prediction','binary_score','binary_disagreement','type_candidate','type_prediction','type_score','topic_candidate','formal_topic_prediction','topic_score','topic_margin','requires_human_review','human_confirmed']}
text('FINAL_REPORT.md',f'''
# 第一阶段最终交付报告

## 1. 完成状态

离线交付工程任务完成：41项功能检查通过，0项失败；3,943个原文件SHA256一致。没有训练、改标签、覆盖旧报告、接网页、调用付费API或git commit。工程验收通过不代表模型质量足以无人审核。交付依赖原项目资源，不是独立安装包。

## 2. 实际预测链路

冻结TF-IDF LR二分类实际加载并预测；原TF-IDF LR四分类实际加载，输出合法四类候选及概率；MiniLM实际加载并用397条参考句检索26类候选。规则分歧记录与可选BERT seed42实际运行。SVM和固定向量LR已加载验证，不替换默认链路。LDA/BERTopic保留原模型及上一轮新文本transform证据，非默认链路，本轮未重跑。

版本、文件校验、依赖见model_catalog.json、MODEL_INVENTORY.md、environment.json。读取路径相对于项目位置解析；MiniLM等底层依赖仍需完整的本地资源。任一默认资源不可靠则拒绝推理，不偷偷退回其他模型。

## 3. 327条关联组

327/644条来自307篇文档、235个笔记，继承同一个57,103篇文档的保守源关联组。真实通用短评“好的谢谢”“我也觉得”等精确重复连接不同笔记，传递合并造成过大组。去掉继承连接的诊断中原327条分为235组，最大6条，未用于重新训练或改旧指标。

它是过度合并的证据，不是已发现跨折泄漏的证据。原组共同留在fold0，外层折327/158/159不平衡；旧Macro-F1=0.4745只能按原保守协议解释，不能视为可靠总体自动分类效果。“建议”F1=0仍是主要限制。完整成员、连接树、源doc_id和代码位置见audit/GROUP327_REPORT.md。

## 4. 真实执行输出

演示输入（非真实消费者、非独立测试金标准）：

> 这杯奶茶太甜了，希望以后可以增加三分糖选项。

规则1，TF-IDF1，BERT0；TF-IDF概率{r['binary_score']:.9f}，BERT概率{r['binary_comparators']['bert_seed42']['probability_need']:.9f}。不通过投票或改阈值消除分歧。

```json
{json.dumps(small,ensure_ascii=False,indent=2)}
```

类型候选痛点的概率不足0.60，因此type_prediction为空；主题虽然相似度较高，但不同主题之间差值不足0.05，因此formal_topic_prediction仍为空。全部人工确认状态保持false。

其他演示实际结果见examples/prediction_summary.json、acceptance_runs/final/results/batch_with_bert.jsonl。例如普通路过句预测无需求；隐含冰量反馈与材料建议也被判无需求，显示真实漏检限制，不把功能测试写成效果评测。

## 5. 交付目录与复现

目录：modules/needs/experiments/runs/20261216_needs_classification_extension/delivery_stage1/。

README.md包含可复制PowerShell单条/CSV/JSON/JSONL/重试/三段验收/原文件验证命令。predict_offline.py是稳定入口；INPUT_OUTPUT_SCHEMA.md说明字段。FILE_MANIFEST.csv和delivery_sha256.json提供新增文件清单、大小与摘要。所有输出限定本目录且拒绝覆盖。

## 6. 距离第二阶段还差什么

- 导入与预测接口：批次ID、原始输入保存、幂等记录键、模型版本；服务端作业处理，模型驻留与失败日志，禁止直接写正式分析表。
- 分离存储：原始评论、机器各层预测/分数/候选证据、人工审核记录、已审核标签各自保留；人工更改留审核人、时间和理由，机器human_confirmed永远false。
- 审核界面：展示来源、分歧、候选和拒判；审核者单独确认需求有无/类型/主题，不能默认接受模型结果；未知需求进入待核查队列。
- 统计准入：仅明确审核通过且范围一致的数据进入新增统计，来源文档doc_id去重；历史400段/391篇与新增批次分开标识，版本化汇总、避免重复导入。
- 模型质量：改善稀有类独立标注、分组策略和真正未见评测后，才能讨论减少人工审核。本阶段没有实现这些网页、接口、表或新训练。

现在能自动执行的是“提出需求判断和候选、附原句/来源与审核提示、保存结构化离线结果”。不能自动完成的是“可靠确认需求类型、确认正式主题、发现并批准新类别、更新正式业务统计”。
''')
print('Documents generated',len(checks))
