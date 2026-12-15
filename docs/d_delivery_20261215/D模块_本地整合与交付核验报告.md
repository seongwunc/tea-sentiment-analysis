# D模块本地整合与交付核验报告

日期：2026-12-15。目录：`C:/Users/wongc/tea-sentiment-analysis-integration`。状态：本机页面和实验交付核验通过，独立测试等待人工金标准；没有commit或push。

| 工作 | 实际结果 | 证据 |
|---|---|---|
| 大型权重及历史数值缓存 | 恢复131个文件，8,948,051,142字节，逐项SHA256一致；原97项遗漏清单全部恢复，另外补齐预训练文件 | local_model_manifest.json |
| 虚拟环境 | 当前目录重建tfidf/bert/topics三环境，topics共享Torch指向整合目录；保留原环境 | environment_*.json、requirements-*.portable.txt |
| CUDA安装包 | 保留原2,770,971,557字节wheel，校验原SHA256；不放Git | local_torch_wheel.json |
| 文档底座 | 77,060条A权威元数据；删除后台从摘录拼接文档和默认日期/品牌逻辑 | server/dataStore.ts:getDataStore；runtime_data_validation.json |
| D页面 | 新增实验、310段摘录/302文档、主题与B/C/E背景；可按主品牌/竞品、日期、品类、文档类型和有效性过滤 | server/needsEvidence.ts:getNeedsEvidence；src/components/NeedsExperimentPanel.tsx |
| 语义修订 | 15项已确认语义建议仅应用到显示说明层；30项审阅、T14八成员及不确定项保留，未改模型成员 | semantic_display_overlay.csv |
| 历史成果 | 原26类HTML和机会分数放在静态归档区；没有生成新机会分数 | src/App.tsx；原modules/needs/output |
| 导出报告 | 追加D新增实验、当前筛选证据数量和证据边界，开发集与最终测试明确区分 | buildDDeliverySummary；/api/report |
| 规则/TF-IDF/BERT | 在整合目录重新推理全部204句，各方法逐条与冻结预测一致；未训练 | replay_*/execution.json |
| Qwen | BF16 CUDA原协议1句加载生成验证；历史204条指标独立复算，未重跑全量 | replay_qwen_smoke；final_delivery_validation.json |
| 主题模型 | 18组全部重载，NPMI/多样性/离群与跨种子稳定性验证通过，无重训 | topics_model_reload_validation.json |
| 浏览器与接口 | 生产服务实际启动；Chrome需求页面、主题切换、报告与其他模块入口通过，无页面运行异常 | web_runtime_validation.json；需求洞察页面_运行验证.png |
| 成果保护 | 原1610个D接入文件以及74个A/B/C/E/D原输出文件hash不变 | final_delivery_validation.json |
| 独立测试表 | 2份250行文件置于.local-test/annotation，表头/标签状态检查发现两份各250个标签全空，标注人和日期也空 | test_gate_status.json |
| 最终测试流程 | 冻结29项资产；准备双人回收、分歧裁决、原始master核对、泄漏检查、四模型推理、相同口径独立复算代码 | final_test_protocol.json；scripts/d_final_test_gate.py；scripts/d_compare_final_test.py |
| 最终测试成绩 | 未生成。没有人工金标准，回收门禁正确阻断，测试正文未用于预测/调参 | BLOCKED_MISSING_HUMAN_GOLD |

四方法原204句开发集：

| 方法 | Precision | Recall | F1 | Macro-F1 | Accuracy | TN/FP/FN/TP |
|---|---:|---:|---:|---:|---:|---|
| 规则v1 | 0.862069 | 0.352113 | 0.500000 | 0.668831 | 0.754902 | 129/4/46/25 |
| TF-IDF+LR | 0.648649 | 0.676056 | 0.662069 | 0.737879 | 0.759804 | 107/26/23/48 |
| BERT seed42 | 0.821429 | 0.647887 | 0.724409 | 0.799927 | 0.828431 | 123/10/25/46 |
| Qwen严格v1 | 0.450820 | 0.774648 | 0.569948 | 0.591951 | 0.593137 | 66/67/16/55 |

这些仍是开发集成绩。BERT仅为开发阶段候选。没有使用开发集继续改超参数，没有改805句数据、四种原分类成果或topics_v2/v3。

## 仍需人工或组内协作

1. 两名标注员各自独立完成同250句的has_need_gold、标注人和日期；有分歧时人工裁决。不能让AI直接代填独立测试金标准。回收流程需在真实完整标签到位后运行。
2. B负责人确定正式情感预测版本。目前310段来源中的93个文档在两版间情感不一致，仅做差异审计。
3. 原18项逐句证据签核及需求涉及品牌尚未代签。D0234-01不确定意见保留。它们不改变当前分类模型，但会影响更强的需求洞察与品牌解释。
4. 本机运行已验证；换机安装脚本、完整离线pip依赖仓库未在第二台机器验证。Git源码包不携带本地大模型和虚拟环境，须另附模型包与依赖说明。

## 运行记录与限制

- 实际执行npm install修复依赖锁不一致，npm run lint、npm run build通过。Express5生产通配路由和Windows不兼容启动命令已修复。TypeScript检查覆盖scripts中的新TS入口。
- 执行npm run verify:d、node scripts/verify-d-web.mjs、scripts/verify_d_topics_local.py、scripts/verify_d_delivery.py均通过。
- 本地权重准备、环境准备、开发集推理均未修改原D目录实验文件。原D目录只追加交接记录。
- 构建保留Plotly约4.97MB未压缩包体警告；不影响本轮启动，通过情况不等于已做部署性能优化。
- API付费调用0。Qwen1句验证不代表新204句评测，更不代表最终250句成绩。

启动方式：双击根目录`启动整合版.cmd`，浏览器打开`http://127.0.0.1:3000`。详情见根目录README_DELIVERY.md。
