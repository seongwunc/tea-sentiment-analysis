# 其他组员数据与D模块衔接审查

审查对象：`C:/Users/wongc/Desktop/tea-sentiment-analysis-main2/tea-sentiment-analysis-main`。D主版本继续为Downloads目录。审查日期2026-12-13。本次实际执行CSV/GZIP逐行核对、SHA-256比较、来源回连和后端构造逻辑复现；未启动整个网页服务、未重训、未调用API、未读取独立250句测试文件。

**结论：需要共用A的数据底座，并在需求洞察应用阶段结合B情感、C竞品证据和E活动背景。当前不应把桌面版本整体覆盖主版本，也不应把情感标签或规则问题标签当成需求识别金标准。四方法分类实验和topics_v3继续冻结。**

## 1. 哪些数据需要用

| 来源 | 实际核对 | D的用途 | 接入状态 |
|---|---|---|---|
| A统一documents.csv | 77,060行、77,060独立doc_id，2,592笔记+74,468评论；与D主版本字节哈希相同、逐字段零差异 | 来源全文、所属讨论串、品牌、日期、品类、SKU、去重与低信息口径 | 已经共用，继续使用；无需搬入一份新数据 |
| A品牌/产品/品类词典及data_quality | 所查文件与D主版本字节相同 | 统一筛选、数据局限说明 | 可继续共用；识别结果不是人工真值 |
| B正式文档情感输出 | 67,640行，完整覆盖A有效集；与D主版本相同 | 需求来源文档的情感背景、痛点交叉证据 | 临时版本，可做标明局限的探索；正式接入待B确认 |
| B实验目录新情感文件 | 同67,640ID，但19,725条文档情感与正式输出不同 | 可能作为后续正式情感候选 | 暂缓选择，须核对训练数据/模型/生成脚本及版本 |
| B新增标注 | 1,500条，每品牌300；label_source统一写human_annotated_v1 | B自己的情感建模；帮助核对消费者情感，不是D has_need标签 | 文件自报人工，尚缺人工来源签核和正式产物链 |
| C品牌方面观点 | 13,708行/11,381文档；全部evidence均为统一来源text_clean原文子串 | 同品牌/竞品的口味、健康、价格等证据 | 可作为可追溯候选证据，需核对观点及品牌归属 |
| C比较句/替代边 | 19比较句/19文档，14条聚合边；没有benchmark.json | 有明确比较原句时支持竞品比较 | 数据量小、缺评测；不能当作市场份额/真实迁移 |
| E活动数据 | 6事件、12影响记录、20证据、82日记录；与主版本相同 | 解释联名、周边、回归等讨论背景 | 辅助背景；不证明营销因果或未满足需求 |

A的300条识别评测在`dataset/eval/eval_report.json`明示Claude-AI预标注待人工复核。品牌/品类/SKU虽可共用，但不能称全量人工准确标注。

## 2. B模块存在实质版本冲突

路径均相对桌面仓库：

- `modules/voice/output/doc_sentiment.csv`：neg=10,146、neu=45,520、pos=11,974。
- `modules/voice/experiment/doc_sentiment_joined.csv.gz`：neg=16,024、neu=36,100、pos=15,516。
- 两者doc_id集合一致、来源全文一致、方面字段相同，但19,725条文档分类不同（约29.16%），不能混算同一组情感比例。独立重读已复算。
- `modules/voice/output/summary.json`仍status=partial，明示临时预标注、主交付TF-IDF+LR；`benchmark.json`仍sample_size=583、Macro-F1=.628。
- `modules/voice/experiment/labels_v2.csv`已由主版本583条claude_prelabel_v1_mapped变为1,500条human_annotated_v1；所有ID均存在统一文档。238条text不与documents.text_clean逐字符相同，需由B解释清洗/截断/修订口径，不据此判定标签错误。当前没有逐人签核/仲裁记录可独立证明1500条的确认状态。
- `cv_summary.csv`中TF-IDF Macro-F1=.623、Accuracy=.645；重算`cv_folds.csv`五折均值为.628251805、.737533156，汇总和逐折记录不一致。
- `bert_cv_result.json`自报1500条、bert-base-chinese、Macro-F1=.653535796、Accuracy=.672；`output/benchmark.json`中的BERT另报.677/.723。1500结果仅检查文件及折均值算术，未复现训练；包内缺引用的06_bert_colab.py及对应训练checkpoint。

代码证据：`01_labels_v2.py`仍把Claude预标注映射并写label_source；`03_predict_deliver.py`顶层读取docs_slim.csv.gz和labels_v2.csv，调用`sentiment_model.train_main_model()`、`TfidfModel.predict_sentiment()`及`predict_aspects()`，写正式CSV/GZIP和583时代的描述模板；缺docs_slim.csv.gz等输入，因此原命令目前不能直接完整重放。`04_monitor_v2.py`顶层读取实验GZIP，可能与正式CSV消费不同情感版本。`comment_analysis_tab._load_model()`则加载当前labels_v2.csv即时调用`train_main_model()`，上传分析也不能自动视为与已保存全量情感同模型。

**不能凭文件放在experiment里、行数较新或label_source的名称，就断言GZIP由1500人工标注模型生成；须补模型及数据哈希和运行日志。**

## 3. 对D topics_v3的直接影响

- 冻结语料310段、302来源文档全部回连A documents.csv，全部同时匹配B两份情感文件。
- 以段计，旧正式情感为183负/74中/53正；实验GZIP为202负/46中/62正。这是来源文档情感投影到段，**不是需求句情感金标准**。
- 两种版本导致96段（93个独立来源文档）对应文档的情感不同。若用负面情感筛需求痛点，语料范围和机会图都可能变化，必须先冻结正式B版本。
- C观点覆盖topics_v3的173个来源文档；19条明确比较句与topics_v3没有相同doc_id；E20条案例也无同doc_id。这不表示跨模块无用，只表示必须区分“同原文直接交叉印证”与“按品牌/主题/时间补充背景”。
- 不能要求所有需求句均为负面；期望和建议也可能是中性/正面。B不是D需求识别的替代标签，C/E同理。

## 4. 新看板的数据构造会改变D统计

桌面版本实际是React/Vite+Express（`package.json`、`server.ts`、`src/`），本包没有README所写的app.py和requirements.txt。

`server/dataStore.ts:getDataStore()`没有加载77,060行documents.csv；它按以下路径构造运行内存文档：

1. 2,592条原始notes.csv。
2. 从C的brand_opinions中补10,466个文档，文本是观点证据拼接；品类/SKU留空，品牌取首条观点品牌。
3. 再从旧D doc_needs补118个文档，缺品牌时默认喜茶，日期统一2026-11-01，品类/SKU空、likes=1。

对真实输入按代码顺序静态复现，唯一ID合计13,176，较统一底座缺63,884个文档；67,640情感ID中55,553个未进这个内存集合。这里不是新爬虫全量清洗成果；不可以把此集合的比例冒充全量77,060范围。未启动完整Web服务验证页面最终渲染。

在D v3的302来源文档中：80来自原始笔记、123来自C观点证据拼接、99来自D兜底。与A统一文档相比，76个品牌字段不同、99个日期不同、243个品类字段不同、27个SKU字段不同、76个正文不同。232个内存来源品类为空（A原本仅23个为空）；D兜底99个中93个品牌为喜茶，包含显式匹配及默认回退，不能将93都断言为误归属。差异明细见`v3_frontend_metadata_differences.csv`，品牌差异也可能来自C观点品牌与文档主品牌口径不同，需区分。

`filterDocs()`会实际使用这些构造日期与品类筛选；后端`/api/needs/data`又用筛选后的doc_id选择D记录，因此筛选联动存在，但其来源底座不统一。`server/issueMiner.ts:analyzeIssues()`先筛负面，再`splitSentences()`及`ISSUE_RULES`正则匹配，是“情感过滤+规则问题归并”；不能冒充D BERT需求识别或LDA/BERTopic。后续系统整合应让后端读取A统一documents.csv并保持真实元数据，再接入D经审核的结果。

## 5. 具体接入顺序

1. D继续完成topics_v3人工主题语义/证据签核；保留26正式人工主题。无需为适配桌面数据重训现有四方法或topics_v3。
2. 请B确认并交付一套正式版本：1500标注人工复核范围与来源；最终训练代码/配置/checkpoint或可重建方案；全量doc_sentiment.csv、相同版本GZIP、summary、benchmark、逐折/OOF结果、依赖/运行日志、输入模型文件哈希。统一冲突后冻结版本；是否重训由B按原实验协议处理，不由D擅自代做。
3. 与A确认主数据仍为当前相同hash的documents.csv，前端可以换技术但不能重造品牌/日期/品类和文档分母。先做无覆盖的接口兼容验证再安排合并。
4. 与C确认观点/比较/替代边算法和人工审核范围、聚合分母；与E确认样本内4事件和2公开历史案例的区分。E文件声称ready只代表本模块交付状态，不能代替因果评估。
5. B版本正式确认前，可以建两份情感版本的只读敏感性分析，不覆盖topics_v3或旧机会图；正式洞察再按同一doc_id交叉核对B情感与C原句，并明确竞品样本不均匀和时间限制。
6. 最终独立测试须另行完成人工金标准确认、分组防泄漏和统一冻结评测协议；本审查未打开该250句正文/答案。应用整合不必等待测试完成才能设计接口，但不得宣称最终测试已完成。

## 6. 本次产物与运行范围

新增审查脚本和报告，仅写D主仓库docs/cross_module_audit_20261213与交接文档新记录；其他组员仓库只读。

- `audit_shared_data.py`：明确白名单文件的CSV/GZIP结构、哈希、ID/来源连接。
- `audit_provenance_and_frontend.py`：标注来源声明、情感版本冲突、CV均值、C原句字面回连、TS文档构造及字段差异。
- `finalize_audit.py`：独立重读预测复算19,725差异、310/302数量、BERT提供折均值算术及审查归档。
- `data_audit.json`：全部统计与字段、输入哈希。
- `v3_frontend_metadata_differences.csv`：D来源在新前端中的字段差异，正文不复制。
- `verification.json`、`source_file_sha256.json`、`artifact_sha256.json`：复核及来源/产物哈希。

执行命令：`.venv-topics/Scripts/python.exe -X utf8 docs/cross_module_audit_20261213/audit_provenance_and_frontend.py`；随后同环境执行`finalize_audit.py`。入口启动初次使用系统python别名失败，改用已有独立实验环境；附加脚本初始化导入错误已修复后成功运行，不影响项目或实验文件。本次没有安装依赖、模型拟合、付费调用、界面变更或标签回写。
