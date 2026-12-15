# 整合版协作规则

先读根目录PROJECT_CONTEXT_FOR_CODEX.md及README_DELIVERY.md，以代码和最新验证为准。本目录当前入口为React/Express server.ts，不是历史Streamlit app.py。

- 用户负责D消费者需求洞察；保留B/C/E原算法成果。共享文档权威来源只有dataset/processed/documents.csv，禁止编造品牌日期。
- 冻结805句分类数据、四分类方法结果、topics_v2/v3全部模型与原26类；语义修订仅用独立显示层。
- 最新用户授权允许单人复核：250句已预测，235句明确标签已评分（AI辅助、单人确认，94%覆盖率），15句不确定保留；不得声称双人盲标或完整250句金标准，不计算Kappa。禁止用测试结果调参、重训、改提示词/阈值或改标签。
- 当前留出测试证据在docs/d_final_single_20261215_v2，私有明细在.local-test/final_single_v2。新单人协议及三个single_v2脚本已经冻结，不重跑覆盖；旧双人协议与门禁是历史版本，保留不改。
- 机密及.local-test、.local、.venv-*、模型权重不得提交普通Git；不打印密钥。
- 项目根目录的环境和模型已经在本机恢复，其他电脑应重建环境，不能直接复制虚拟环境后承诺可用。
- 重要修改后更新交接记录，报告实际运行命令、验证与阻碍。未经用户授权不push或合并main。
