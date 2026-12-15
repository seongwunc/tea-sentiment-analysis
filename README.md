## D模块最新离线模型与交付记录（2026-12-16）

此节记录D模块模型侧的最新状态；下方原有网页说明与历史记录保留。新增模型没有接入网页，不能据此认为当前页面已经支持新增评论自动分析。

- **分类扩展实验（上一轮已完成）**：新增并保存TF-IDF＋逻辑回归、TF-IDF＋线性SVM、固定语义向量＋逻辑回归三种四类需求候选模型；标签为痛点、期望、建议、未满足。新增26类正式主题的TF-IDF与语义例句候选检索，允许拒判。详情见[原实验README](modules/needs/experiments/runs/20261216_needs_classification_extension/README.md)及[实验报告](modules/needs/experiments/runs/20261216_needs_classification_extension/REPORT.md)。
- **数据与标注**：原805句、400段/391篇/26类、独立250句及人工标签未修改。805与400未直接拼接；排除冲突、重复等后形成644条独立版本四分类记录（痛点522、期望47、建议10、未满足65），保留原来源；正式主题检索参考库397条。衍生数据不是新增人工标注，预测也不是人工确认。
- **第一阶段交付（本轮完成）**：仅在`delivery_stage1/`新增离线封装、模型引用与SHA256清单、输入输出规范、示例、测试、审计和报告。默认复用冻结TF-IDF二分类、已保存TF-IDF四分类与MiniLM例句检索；BERT seed42可选记录分歧。没有重新训练或修改原模型代码/权重。
- **验证**：实际完成41项工程功能测试；第一阶段结束时3,943个原文件SHA256一致。当前补写README是随后经用户授权的文档更新，根README摘要会相应变化，不代表原数据或模型被改动。修订范围与摘要见[README更新记录](modules/needs/experiments/runs/20261216_needs_classification_extension/delivery_stage1/readme_update_20261216/verification.json)。
- **能力边界**：四分类原CV Macro-F1=0.4745，但建议类F1=0；327条大组存在继承分组过度合并。语义主题检索原拒判前Top1=51.89%。所有机器输出保持`human_confirmed=false`，仍须人工审核；不能自动写正式历史统计。
- **保护与范围**：没有改React/Express、其他模块、原始标注、冻结实验和历史分数，没有git commit。权重与本地环境仍受原Git忽略规则控制；写入README不代表模型文件已上传GitHub。

- **Git交付准备（2026-12-16）**：新增忽略规则`modules/needs/experiments/**/runtime_cache/`，排除可重建的运行缓存；源码、报告、审计与功能验收记录纳入当前D分支提交。原权重、预训练文件、向量缓存和私有测试数据继续按既有规则排除；推送后组员仍须准备本地模型资源，不能把源码上传理解为模型权重已上传。

完整新增文件清单、模型路径、运行命令与限制统一见[D模块交付README](modules/needs/experiments/runs/20261216_needs_classification_extension/delivery_stage1/README.md)。

---

GitHub交付与换机验收说明：[D模块交付指南](docs/d_github_delivery_20261215/README.md)。

> **2026-12-15 最新状态（覆盖下方旧测试准备说明）：** 用户已确认235条0/1标签均由本人逐句复核。已完成四方法250句预测，对同一235句评分（70正、165负），15句不确定保留，覆盖率94%。标签有AI辅助，属于单人复核，不是双人盲标。BERT F1=0.6240，TF-IDF=0.604938，Qwen=0.470046，规则=0.344828；不据测试结果继续调参。详见[本次报告](docs/d_final_single_20261215_v2/D模块_单人复核留出测试_四方法报告.md)。下方双人协议和标注待回收描述为此前阶段的历史记录；实际最终状态以新目录COMPLETE.json为准。页面与报告导出已分表呈现开发集及留出测试聚合成绩，私有正文/标签不公开。

# 新茶饮文本挖掘分析系统 · 本地整合版

当前运行入口为 **React + Express**，不是旧版 Streamlit。组员的原始说明保存在 `docs/d_delivery_20261215/README_upstream_historical.md`。

在 Windows 上双击 `启动整合版.cmd`，然后打开 `http://127.0.0.1:3000`。已验证 Node.js v24.19.0。

命令行启动：

```powershell
npm ci --no-audit --no-fund
npm run build
npm start
```

- 权威文档表：`dataset/processed/documents.csv`，77,060条，不再从需求或竞品摘录拼接文档及推测日期、品牌。
- D动态页面：四方法204句开发集实验、topics_v3主题、原句证据和B/C/E背景，原26类历史报告保留在归档区。
- 当前独立250句测试尚无人工金标准，未推理、未计算最终测试成绩。
- 本地完整目录包含权重、实验环境及封存标注表；这些文件被Git排除，不会随普通源码提交发布。

交付说明、环境重建、测试流程和限制见 [README_DELIVERY.md](README_DELIVERY.md)。
开发协作请先阅读 `PROJECT_CONTEXT_FOR_CODEX.md`。
