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
