# 实际运行验收

日期：2026-12-16。最终封装实际测试41项通过、0项失败；原文件SHA校验3,943项通过。仅工程功能验收，绝不是模型准确率/召回率承诺。

最终测试位置：acceptance_runs/final。core15项、cli10项、edge12项；另4项见test_results_extra.json。测试代码支持--run-dir创建新目录重跑，不覆盖旧结果。JSON/CSV/JSONL/单条都实际启动独立Python进程；BERT、LR及MiniLM实际加载并预测；两个非默认类型基线实际加载。

默认资源缺失/摘要不符、BERT缺失、清单缺少必需项、清单损坏、清单不存在均产生阻断记录；模拟只改本目录测试清单，未移动、删除或修改任何权重。无效JSONL行单独留错；整文件损坏输出文件级错误。加载资源失败时不伪造0或改用替代模型。

|检查|结果|
|---|---|
|default_and_optional_bert_loaded|通过|
|resource_hashes_match|通过|
|type_labels_match|通过|
|formal26_and_index|通过|
|single_positive_prediction|通过|
|negative_skips_downstream|通过|
|known_disagreement_retained|通过|
|four_type_candidates|通过|
|type_rejection_preserves_candidate|通过|
|topic_rejection_preserves_candidate|通过|
|legal_formal_candidates_only|通过|
|all_machine_unconfirmed|通过|
|versions_and_provenance|通过|
|invalid_records_explicit_errors|通过|
|repeat_same_process_exact|通过|
|cli_json|通过|
|cli_json_repeat_score|通过|
|cli_csv|通过|
|cli_csv_repeat_score|通过|
|cli_jsonl|通过|
|cli_jsonl_repeat_score|通过|
|cli_single|通过|
|file_error_malformed.json|通过|
|file_error_unsupported.txt|通过|
|file_error_not_found.json|通过|
|resource_failure_missing|通过|
|resource_failure_sha|通过|
|resource_failure_omitted|通过|
|resource_failure_bert_missing|通过|
|missing_metadata_not_inferred|通过|
|cli_refuses_overwrite|通过|
|outside_output_rejected|通过|
|private_test_input_rejected_without_access|通过|
|retry_keeps_good_rows|通过|
|possible_unknown_not_forced|通过|
|minority_case_executed_no_quality_claim|通过|
|optional_type_baselines_load|通过|
|catalog_malformed_fails_closed|通过|
|catalog_missing_fails_closed|通过|
|nested_source_metadata_retained|通过|
|delivery_python_sources_syntax|通过|

早期长命令因执行时限中断，保存于initial_examples/initial_results；后台启动尝试未形成最终验收结果。改为三段运行后完成，上述统计只来自最终完整记录。曾有一次临时检查因脚本搜索路径未加入交付目录而导入失败，修正调用路径后四项附加检查全部运行完成；没有修改环境或权重。

需要人工判断的质量问题仍存在：演示建议句被主二分类漏检，四分类建议F1为0，主题候选不稳定。它们不属于软件崩溃，却是禁止自动写正式统计的实质限制。缺少依赖、迁移到其他机器和真实生产负载未验收；LDA/BERTopic本轮引用已有transform证据，没有重复执行。
