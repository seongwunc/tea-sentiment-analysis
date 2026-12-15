> **2026-12-16 小组更新同步：** D交付分支已整合main提交12e09b0中的新版竞品报告及iframe高度修复，26项浏览器整合验收通过。[整合报告](docs/d_main_merge_20261216/REPORT.md)。当前仍为交付分支，主分支发布须完成PR合并。

> **2026-12-16 D业务页面交付更新：** 当前需求洞察采用四个业务板块：主要需求、五品牌差异、具体需求探索、产品验证方向。正式口径400段/391篇/26类与补充探索310段/302篇分别统计；模型实验保留在文件中，不在业务主页面展示。历史标签散点已退出业务页面，月度趋势默认折叠。最终语义核查、前后截图与真实浏览器验收见 [核查报告](docs/d_semantic_final_20261215/REPORT.md)。顶部筛选控制补充探索，报告内部品牌按钮控制历史正式统计。下方较早的页面描述以本条及项目交接最新记录为准。

> **2026-12-15 最新状态（覆盖下方旧测试准备说明）：** 用户已确认235条0/1标签均由本人逐句复核。已完成四方法250句预测，对同一235句评分（70正、165负），15句不确定保留，覆盖率94%。标签有AI辅助，属于单人复核，不是双人盲标。BERT F1=0.6240，TF-IDF=0.604938，Qwen=0.470046，规则=0.344828；不据测试结果继续调参。详见[本次报告](docs/d_final_single_20261215_v2/D模块_单人复核留出测试_四方法报告.md)。下方双人协议和标注待回收描述为此前阶段的历史记录；实际最终状态以新目录COMPLETE.json为准。页面与报告导出已分表呈现开发集及留出测试聚合成绩，私有正文/标签不公开。

# D模块整合与交付说明（2026-12-15）

## 1. 当前可运行内容

根目录是React/Express主项目。`npm start`使用跨平台生产启动脚本，默认只监听127.0.0.1:3000。`npm run dev`用于开发。Windows可双击`启动整合版.cmd`。首次需要Node.js及npm；本机已安装依赖并构建`dist`。普通页面不需要Python、GPU或API密钥。界面中的可选AI解读功能可能调用外部服务，本轮验证未启用、未调用。

需求页默认显示：四方法固定204句开发集指标、按顶部主品牌/竞品/日期/品类/有效性/文档类型过滤的topics_v3需求证据、三个主题方案及独立语义说明层、B双版本差异、C去重观点、E背景候选。开发集指标始终全量固定，不随业务筛选变化。文档主品牌、观点品牌、需求涉及品牌分开保存；未标注的需求涉及品牌保持未知。

历史26类HTML及原机会分数在折叠归档中保留，标明静态全量口径。未生成新机会分数。B正式情感版本仍待组内确认。

## 2. 本地权重与实验环境

- `modules/needs/experiments/pretrained/`包含BERT、Qwen及多语句向量预训练文件，不复制下载分块。
- 历史清单中97项本地模型/状态/数值缓存恢复到原相对路径；预训练文件与之合计131项，逐项SHA256验证。
- `.venv-tfidf`、`.venv-bert`、`.venv-topics`已在当前目录重新建立，复用原安装包内容；topics的共享Torch路径改为指向本整合目录中的bert环境。没有修改原D环境。
- `.local/wheels/`保存原CUDA Torch wheel及校验记录，约2.77GB。
- 本机Python3.14.7，PyTorch2.11.0+cu128，Transformers4.57.6；实际包清单在`docs/d_delivery_20261215/venv-*.requirements.lock.txt`。
- 可移植依赖清单为`requirements-*.portable.txt`，已去掉旧D目录的绝对wheel安装路径。

Python虚拟环境依赖本机基础Python，不能承诺直接移动到另一台电脑后仍能运行。其他电脑应安装兼容Python3.14，恢复校验过的模型及wheel，在干净目录重新建环境：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore_d_environment.ps1 -Environment tfidf -Python "C:\path\to\python.exe"
powershell -ExecutionPolicy Bypass -File scripts/restore_d_environment.ps1 -Environment bert -Python "C:\path\to\python.exe"
powershell -ExecutionPolicy Bypass -File scripts/restore_d_environment.ps1 -Environment topics -Python "C:\path\to\python.exe"
```

此重建脚本会联网安装其余锁定依赖，已有环境时拒绝覆盖。本机已运行环境不需要再执行。CUDA wheel仅适合cp314/Windows x64；BERT可在CPU推理，原Qwen固定协议要求支持BF16的CUDA，不能静默切换精度后冒充同一实验。完整离线pip包仓库未制作；换机安装脚本尚未在另一台机器上验证。

冻结训练脚本与旧日志中的历史绝对路径保留为原始证据，不保证这些历史训练脚本可以直接换机重训。新的推理、评测与页面入口以当前项目目录解析路径。可以执行：

```powershell
.venv-tfidf\Scripts\python.exe -X utf8 scripts/d_predict_frozen.py --method tfidf --out .local/replay-new-tfidf
.venv-bert\Scripts\python.exe -X utf8 scripts/d_predict_frozen.py --method bert --out .local/replay-new-bert
```

这些默认仅重放已公开开发集，不打开测试集，不训练；已有输出目录拒绝覆盖。

## 3. 独立250句测试：人工金标准尚缺

本地副本：`.local-test/annotation/独立测试_标注员A.xlsx`与`独立测试_标注员B.xlsx`。两人分别独立填写，不相互看答案；每人250句，不是一人125句。正式二分类必须填写`has_need_gold`（0/1）、标注人和日期；`need_type_gold`可用于需求类型扩展，但不是本次has_need二分类评分的必填条件。可疑句先记说明，不强行编成标签，正式启封前由人裁决为明确0/1。

本轮仅检查表头和金标准/标注人/日期状态列，两份各250行均空。测试正文没有用于模型预测、提示词或调参。当前脚本应返回`BLOCKED_MISSING_HUMAN_GOLD`，这是正确的阻断结果。

固定协议及29项模型/代码哈希：`docs/d_delivery_20261215/final_test_protocol.json`。BERT固定seed42/epoch1；Qwen固定原零样本严格解析v1，非法格式与生成超限按旧协议回退0。不采用Qwen宽松v2，不重训，不用测试挑选阈值。

标注回收步骤：

```powershell
.venv-topics\Scripts\python.exe -X utf8 scripts/d_final_test_gate.py status --a ".local-test/annotation/独立测试_标注员A.xlsx" --b ".local-test/annotation/独立测试_标注员B.xlsx"
.venv-topics\Scripts\python.exe -X utf8 scripts/d_final_test_gate.py collect --a ".local-test/annotation/独立测试_标注员A.xlsx" --b ".local-test/annotation/独立测试_标注员B.xlsx" --master "C:\Users\wongc\Downloads\tea-sentiment-analysis-main\annotation\needs_experiment_20261209\management\test_master.csv"
```

仅当两份金标准、身份和日期完整后，collect才核对正文与原始master，检查ID/文档/讨论串/分组、精确及字符三元组近重复泄漏。分歧生成`.local-test/adjudication_required.xlsx`，需人工填写裁决者、日期、原因；再次collect时追加`--adjudication`。审核通过才生成`.local-test/gold.csv`和`gold_release.json`。原始master继续保存在原D目录；回收前不需要打开正文。未来可在授权启封时转移到受控本地目录。

金标准释放后才执行以下命令；本次没有执行：

```powershell
.venv-tfidf\Scripts\python.exe -X utf8 scripts/d_predict_frozen.py --method rules --final-gold .local-test/gold.csv --out .local-test/runs/rules
.venv-tfidf\Scripts\python.exe -X utf8 scripts/d_predict_frozen.py --method tfidf --final-gold .local-test/gold.csv --out .local-test/runs/tfidf
.venv-bert\Scripts\python.exe -X utf8 scripts/d_predict_frozen.py --method bert --final-gold .local-test/gold.csv --out .local-test/runs/bert
.venv-bert\Scripts\python.exe -X utf8 scripts/d_predict_frozen.py --method qwen --final-gold .local-test/gold.csv --out .local-test/runs/qwen
.venv-topics\Scripts\python.exe -X utf8 scripts/d_compare_final_test.py --runs .local-test/runs --out .local-test/final-comparison
```

统一脚本使用原evaluate_rules.metrics，并以sklearn独立复核P/R/F1/Macro-F1/Accuracy和混淆矩阵，输出各品牌及Qwen失败情况。真实独立集尚不能验证这些端到端最终成绩；不得把开发集重放称为独立测试。collect流程尚未在真实已完成的双人金标准上执行。

## 4. 真实验证证据

- `runtime_data_validation.json`：77,060元数据逐条核对、310摘录302文档、品牌/品类/日期/类型/有效性过滤。
- `web_runtime_validation.json`与页面PNG：生产HTTP接口、真实Chrome需求页、主题切换，无运行异常；没有付费API。
- `replay_rules`、`replay_tfidf`、`replay_bert`：204句重新推理与历史逐条一致，无训练。
- `replay_qwen_smoke`：仅1句本地CUDA BF16加载/生成及解析验证，不是新全量成绩；历史204条冻结预测与指标另有保护复算。
- `topics_model_reload_validation.json`：18模型重载、c_npmi、多样性、离群及跨种子稳定性复算通过，无重训。
- `local_model_manifest.json`、`local_torch_wheel.json`：本地交付文件hash；`final_delivery_validation.json`：最终保护与核验。

## 5. Git与交付边界

大型权重、虚拟环境、wheel及`.local-test`被Git排除。源码仓库+报告可提交Git，完整本地目录适合本机演示；要发给另一台机器应另行提供模型包，并按依赖说明重建环境。未自动commit/push/合并main。

B正式版本、原18条逐句证据签核及需求涉及品牌的人工判定仍待对应人员完成；本轮没有代签。只有当这些证据与情感版本明确后，才适合重新制定正式机会分数。原模型与数据冻结不受本次接入影响。
