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
