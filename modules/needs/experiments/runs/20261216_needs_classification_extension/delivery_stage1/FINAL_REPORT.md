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

规则1，TF-IDF1，BERT0；TF-IDF概率0.573978139，BERT概率0.429375947。不通过投票或改阈值消除分歧。

```json
{
  "doc_id": "DEMO_explicit",
  "binary_prediction": 1,
  "binary_score": 0.5739781392682386,
  "binary_disagreement": true,
  "type_candidate": "痛点",
  "type_prediction": null,
  "type_score": 0.4627560715348637,
  "topic_candidate": "口味改进",
  "formal_topic_prediction": null,
  "topic_score": 0.7910219430923462,
  "topic_margin": 0.012328565120697021,
  "requires_human_review": true,
  "human_confirmed": false
}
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
