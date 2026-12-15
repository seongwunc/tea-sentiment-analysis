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

## 复现验收（新目录，分阶段运行）

```powershell
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$testRun = "$stage/acceptance_runs/recheck_$stamp"
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_delivery.py" core --run-dir $testRun
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_delivery.py" cli --run-dir $testRun
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_delivery.py" edge --run-dir $testRun
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/test_extra.py" --run-dir "$testRun/extra"
& '.venv-topics/Scripts/python.exe' -B -X utf8 "$stage/verify_originals.py" --out "$stage/originals_recheck_$stamp.json"
```

三阶段依次执行，后阶段复用前阶段结果。core/cli/edge合计37项；另4项资源清单异常、嵌套来源和语法检查记录在test_results_extra.json，总计41项。本轮最终结果在acceptance_runs/final；initial_*和早期results保留开发过程，首轮长命令曾超时，不计作最终验收依据。禁止重跑原目录的训练/审计生成脚本覆盖旧成果。prepare_delivery.py为首次建档脚本，audit_group.py为只读审计生成脚本；已有输出时拒绝覆盖。

阅读顺序：FINAL_REPORT.md → MODEL_INVENTORY.md → INPUT_OUTPUT_SCHEMA.md → audit/GROUP327_REPORT.md → TEST_REPORT.md。完整文件与交付校验见FILE_MANIFEST.csv及delivery_sha256.json。


## 修改与新增总记录（2026-12-16补齐）

本节区分“上一轮模型训练”与“本轮第一阶段交付”，避免把封装修改说成新训练或新标注。

|范围|实际操作|原文件是否改变|
|---|---|---|
|原二分类TF-IDF LR、BERT seed42、规则、Qwen实验|本轮复用LR/规则，可选加载BERT；Qwen仅保留历史结果|未改原模型、代码、权重或成绩|
|上一轮四分类模型|已训练LR、SVM、固定语义向量LR；本轮加载已有模型，默认使用TF-IDF LR|本轮未重训、未改权重|
|上一轮四分类衍生数据|独立版本644条，来源映射与冲突排除见父目录REPORT.md/data/|本轮未改；不是新人工标注|
|原805句、400段正式需求、独立250句及26类定义|保护；本轮未读取私有250逐条文本/标签|未改标签、定义或原始文件|
|正式主题候选检索|复用397条例句索引、26类合法表与MiniLM编码器|原索引、权重与标签未改|
|LDA/BERTopic及topics_v2/v3|登记原模型，引用上一轮transform验证|本轮未训练、未覆盖冻结实验|
|第一阶段推理代码|新增predict_offline.py、stage_common.py|仅新增本目录文件|
|审计与资源代码|新增prepare_delivery.py、audit_group.py|仅新增；不覆盖原分组或成绩|
|功能验证代码|新增test_delivery.py、test_extra.py、verify_originals.py|仅新增；演示文本不加入训练|
|文档及清单生成|新增build_documents.py、seal_delivery.py|仅新增；首版产物拒绝覆盖|
|网页、接口与其他模块|未接入、未修改|保持原状|
|README补写|本次更新根README.md及本README；保存修改前备份|仅这两份既有文档改变；父实验README/REPORT保持原样|

### 新增封装具体做了什么

- 直接复用父实验Predictor；不修改原predict.py/common.py/audit.py。
- 校验必需资源的存在性与SHA256，资源缺失、清单损坏或不完整时阻断并保留错误。
- 默认固定CPU、复用本地MiniLM，保留原长文本分块逻辑、标签、阈值和候选关系；不下载资源。
- 支持单条、CSV、JSON、JSONL，保留doc_id/品牌/来源及额外元数据；空值或非法记录明确留错。
- 保留四类完整概率、主题前3候选与参考例句/doc_id、模型分歧、版本及低可信拒判。
- 输出只允许本目录，排他创建防覆盖；可重试错误行，成功行原样保留。
- 所有机器结果human_confirmed=false且requires_human_review=true，不更新正式业务表。

### 核查、评测与限制

本轮41项功能检查通过，不是重新评测的准确率。第一阶段原文件校验3,943项一致，首次交付100项文件摘要一致。327条组审计确认：327条训练成员继承一个57,103篇文档的源关联组，通用短句重复与传递连接导致过度合并；没有据此重新分组、训练或改分。四分类建议F1=0、二分类示例漏检及主题候选需审等问题继续保留。

### 全部新增文件与证据索引

- [首版完整文件清单](FILE_MANIFEST.csv)：逐文件列出路径、字节和SHA256，包括模型封装、审计CSV、每次示例输出与验收记录。
- [首版模型资源清单](model_catalog.json)、[模型清单说明](MODEL_INVENTORY.md)：引用现有权重，不复制大模型。
- [输入输出字段](INPUT_OUTPUT_SCHEMA.md)、[功能测试](TEST_REPORT.md)、[功能结果JSON](test_results.json)。
- [327条组审计报告](audit/GROUP327_REPORT.md)、[能力限制](CAPABILITIES_LIMITATIONS.md)、[最终报告](FINAL_REPORT.md)。
- `readme_update_20261216/`：两份README修改前备份、本次文档更新的文件清单、当前交付摘要和原文件差异核验。

首版delivery_sha256.json、original_files_before.json、original_files_final_verified.json均保留为当时快照。本次经用户授权更新两份README后，旧摘要不会再匹配这两份文档；不能称为当前全文件仍完全一致。新的校验记录明确列出允许变化的根README，其余受保护文件必须一致。新增交付摘要见readme_update_20261216/delivery_sha256_readme_revision.json。此次未重新运行模型：推理代码、权重和测试输出均未修改。
