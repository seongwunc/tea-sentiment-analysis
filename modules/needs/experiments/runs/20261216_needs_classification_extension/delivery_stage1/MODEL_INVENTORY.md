# 模型清单与实际加载状态

权重没有复制或修改；下面为model_catalog.json中的相对引用。所有文件带SHA256、字节数和版本。默认与BERT实际运行见最终验收记录；LDA/BERTopic本轮未重新执行transform，引用上一轮已存在的验证证据。

|资源|版本|当前用途/验证|主要文件|
|---|---|---|---|
|binary_tfidf|five_brand_baselines_v2/tfidf_lr/lr_02|本轮实际加载并预测|`modules/needs/experiments/runs/20261212_five_brand_baselines_v2/tfidf_lr/model.joblib`，共1文件|
|rules|frozen_rules_v1|本轮实际加载并预测|`modules/needs/experiments/needs_rule_baseline.py`，共1文件|
|type_tfidf_lr|extension_20261216/type_tfidf_lr|本轮实际加载并预测|`modules/needs/experiments/runs/20261216_needs_classification_extension/models/type_tfidf_lr.joblib`，共2文件|
|topic_index|extension_20261216/reference397|本轮实际加载并预测|`modules/needs/experiments/runs/20261216_needs_classification_extension/models/topic_references.csv`，共5文件|
|semantic_encoder|paraphrase-multilingual-MiniLM-L12-v2/local_snapshot|本轮实际加载并预测|`modules/needs/experiments/pretrained/paraphrase-multilingual-MiniLM-L12-v2/1_Pooling/config.json`，共14文件|
|bert_comparator|bert_v4/seed42/selected_epoch1|本轮实际加载并预测|`modules/needs/experiments/runs/20261212_five_brand_bert_v4/seed_42/best_checkpoint/config.json`，共6文件|
|type_svm|extension_20261216/type_tfidf_svm|本轮实际反序列化，非默认链路|`modules/needs/experiments/runs/20261216_needs_classification_extension/models/type_tfidf_svm.joblib`，共1文件|
|type_embedding_lr|extension_20261216/type_embedding_lr|本轮实际反序列化，非默认链路|`modules/needs/experiments/runs/20261216_needs_classification_extension/models/type_embedding_lr.joblib`，共1文件|
|legacy_predictor_code|extension_20261216/source_snapshot|本轮直接复用|`modules/needs/experiments/runs/20261216_needs_classification_extension/predict.py`，共3文件|
|lda|topics_v3/lda_k10_s42|已有topic_newtext_checks.json与verification.json验证，本轮仅登记引用|`modules/needs/experiments/runs/20261213_topics_v3/trials/lda_k10_s42/model.joblib`，共1文件|
|bertopic_main|topics_v3/bertopic_m25_s42_zh|已有topic_newtext_checks.json与verification.json验证，本轮仅登记引用|`modules/needs/experiments/runs/20261213_topics_v3/trials/bertopic_m25_s42_zh/model.pkl`，共1文件|
|bertopic_fine|topics_v3/bertopic_m8_s42_zh|已有topic_newtext_checks.json与verification.json验证，本轮仅登记引用|`modules/needs/experiments/runs/20261213_topics_v3/trials/bertopic_m8_s42_zh/model.pkl`，共1文件|

实际类型概率列顺序：建议、期望、未满足、痛点；取自已保存模型classes_。正式合法主题来自models/formal26_labels.json；397条参考文本、向量形状397×384，不是397条新增人工需求。

环境：Windows，Python3.14.7；torch2.11.0+cu128、transformers4.57.6、scikit-learn1.10.0、sentence-transformers3.4.1等完整版本见environment.json。运行选CPU，无网络下载和付费API。

LDA与BERTopic的主题ID不是正式26类标签，也不参与默认候选链路。Qwen保留历史零样本对比成果，本轮没有调用或新增推理；四分类SVM和向量LR不替换默认TF-IDF LR。
