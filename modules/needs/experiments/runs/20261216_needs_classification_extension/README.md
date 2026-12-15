# 运行说明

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
