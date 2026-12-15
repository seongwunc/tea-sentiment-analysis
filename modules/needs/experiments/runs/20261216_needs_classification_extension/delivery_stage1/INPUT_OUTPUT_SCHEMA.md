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
