# 整合主目录交接（2026-12-15）

当前目录C:/Users/wongc/tea-sentiment-analysis-integration是实际开发主目录，React/Express入口server.ts。已恢复模型与三个实验环境，接入新D页面并完成本机运行验证。

请先阅读README_DELIVERY.md及docs/d_delivery_20261215/D模块_本地整合与交付核验报告.md。第1—50节历史记录在docs/d_integration_20261215/D_PROJECT_CONTEXT_HISTORY.md。下方第53节为最新状态，优先于旧记录的“未接入前端/未复制权重”。

最新状态：用户已确认235条标签由本人逐句复核；单人AI辅助留出测试已完成250句预测、235句评分，15句不确定不评分。第51/52节为历史阶段，不再要求补第二位标注员。严禁用测试结果继续调参或改标签。B正式情感版本待组内确认。不改冻结分类/主题产物，不再拿204开发集调参。


## 51. 2026-12-15 本地整合收尾：恢复权重环境、接入页面、准备独立测试门禁

- 用户授权“把上面的全完成”。主目录C:/Users/wongc/tea-sentiment-analysis-integration。未commit/push；其他组员原算法输出未改。
- 恢复131个模型/缓存/预训练文件共8,948,051,142字节（包含原97项遗漏清单）；重建tfidf/bert/topics三环境，topics共享Torch指向整合目录bert；保存原CUDA wheel2,770,971,557bytes及hash。.venv/.local/.local-test/权重保持Git忽略。其他电脑仍需基础Python及重建环境，不保证直接移动虚拟环境。
- 当前真实入口React/Express server.ts；根README改为实际启动说明，原README归档。Windows启动整合版.cmd、production启动及Express5通配路由修复，依赖锁补齐。后台getDataStore改用A权威77,060文档，不再从摘录伪造日期品牌。
- 新D页接入固定204开发集四方法成绩、topics_v3的310摘录302文档、主LDA10/主BER4/辅助BER16主题及B/C/E背景。主品牌/所选竞品按A文档主品牌过滤，日期/品类/类型/有效性联动；观点品牌及需求涉及品牌分开。15语义建议仅应用独立显示层。历史26类HTML及机会图保留静态归档；导出报告附新证据口径。不选正式B版本、不生成新机会分数。
- 三方法204句真实重放完全复现（规则F1 .500000、TFIDF .662069、BERT .724409）；Qwen只做1句本地BF16加载生成验证，历史四方法204原指标独立复算（Qwen .569948）。未重训。18组主题模型重载及NPMI/diversity/outlier/跨种子稳定性复算通过。
- npm lint/build、77,060元数据逐条核对、筛选、HTTP生产接口、Chrome页面及主题切换、导出报告通过；截图JSON日志存docs/d_delivery_20261215。原1610个D接入文件和74个A/B/C/E/D原输出hash不变。Plotly约4.97MB未压缩包体警告保留。
- 独立250的A/B表只检查表头及gold/标注人/日期列：两份各250条全空。私有副本放.local-test/annotation，不进Git；未用正文预测/调参。门禁返回BLOCKED_MISSING_HUMAN_GOLD，未生成独立成绩。
- scripts/d_final_test_gate.py准备双人完整性、分歧人工裁决、master原句核对及ID/thread/group/重复泄漏审核；d_predict_frozen.py固定离线模型；d_compare_final_test.py原metrics并sklearn复算。final_test_protocol.json冻结29项资产，BERT42 epoch1、Qwen严格v1；真实gold未到位，最终250端到端未执行，不虚称完成。
- 后续仍需：双人250人工标签与裁决、B正式情感版本、原18条逐句证据签核及需求涉及品牌。根README_DELIVERY.md含重建/回收/推理命令；完整交付报告docs/d_delivery_20261215/D模块_本地整合与交付核验报告.md。


## 52. 2026-12-15 独立测试AI参考版回收核查（未释放gold）

- 用户回传Downloads/独立测试_标注员A_AI辅助参考版.xlsx与B同名版。仅核查表头、说明、ID、标签/类型/身份/日期/疑难说明状态，未读取目标句语义、未推理或调参。原文件按字节备份到.local-test/intake_ai_reference_20261215（Git忽略），保存hash及核查JSON。
- 两表各250个唯一ID，同一ID集合但顺序不同；按ID标签完全相同：165负、70正、15uncertain。两表标注人均为黄俊乐、日期均2026-12-15，不能据文件名A/B宣称两人独立标注。
- 说明页仍写同一轮ChatGPT参考、gold应空白，但实际gold已填、AI附列不存在，存在文档说明与表格状态冲突。需要用户确认是否本人逐句人工审核、两表是否同一次标注副本及AI暴露情况，不能推断标签系AI代填或已人工独立确认。
- gold未释放；15uncertain保持，不强行改0/1、不删除后冒充完整250测试。第二独立标注尚无证据。具体待确认ID清单仅存私有目录；原冻结29项协议/脚本、模型、805和前端未改。


## 53. 2026-12-15 单人复核授权及四方法留出测试完成

- 用户确认235条明确0/1标签均已本人逐句阅读原句并作最终判断。两份A/B表为同一标注人黄俊乐的版本，不是双人独立标注。改用单人复核、AI辅助的独立版本协议；不计算Kappa、不声称双人盲标。此授权取代此前尚待双人标注的执行条件，原双人协议/报告保留为历史。
- 首次预测前冻结新协议、235句评分掩码与29项原资产及3个新脚本哈希。250句输入，70正165负15 uncertain，235句统一评分，覆盖率94%；15条不确定保留但不强行裁决。原master ID/正文/来源/位置匹配通过；与866条开发候选及历史400摘录的文档、讨论串、分组、精确及指定阈值近重复检查均未发现重叠；不保证排除所有语义或预训练污染。
- 本地真实运行规则/TF-IDF/BERT/Qwen各250句；输入文件无gold，所有方法完成后统一评分，无训练、调参、阈值或Prompt修改。BERT预先固定seed42/epoch1，Qwen保持原严格解析与失败回退0。BERT首次在bert环境启动因缺psutil于预测前失败，随后使用既有兼容topics环境运行成功，详见报告。
- 同一235句成绩（P/R/F1/Macro-F1/Accuracy）：规则 .882353/.214286/.344828/.598001/.757447；TF-IDF .532609/.700000/.604938/.698573/.727660；BERT .709091/.557143/.624000/.743884/.800000；Qwen .346939/.728571/.470046/.507750/.510638。TN/FP/FN/TP分别为163/2/55/15、122/43/21/49、149/16/31/39、69/96/19/51。
- BERT本次子集F1最高，比TF-IDF高1.91个百分点，未做显著性检验，不代表各品牌最优；霸王茶姬BERT F1=.444444。规则严重漏报55句，Qwen误报96句。Qwen全250句63次格式失败（25.2%），评分235句62次失败（26.383%），原始返回与解析状态全部保留。API调用与费用均0，电费未测。
- 新公开汇总：docs/d_final_single_20261215_v2/。报告D模块_单人复核留出测试_四方法报告.md；protocol.json、COMPLETE.json、independent_verification.json、四方法及品牌指标、格式和资源记录。release_summary.json中的test_scores_not_yet_generated描述的是预测前释放时点；最终状态以COMPLETE.json为准，不能改写原冻结记录。
- 私有原句/标签/逐条预测/真实FP-FN/原始输出/日志：.local-test/final_single_v2/；结果工作簿D模块_单人复核留出测试_四方法结果.xlsx。保持Git忽略。新脚本d_release_single_v2.py、d_predict_single_v2.py、d_score_single_v2.py已冻结，不在测试后修改。
- 页面/API/导出报告接入公开聚合测试成绩，并与204句开发集分表；不公开测试正文、答案或私有逐条结果。原805句、四方法开发成绩、topics_v2/v3、18组主题模型、原26类和其他组员算法成果保持冻结。
- 后续不得用本次测试集继续改模型、Prompt、阈值或人工标签来提高成绩；若要改进，需要新的开发数据与另设评估数据。当前15条不确定、B正式情感版本、历史18条逐句证据签核及需求涉及品牌仍待处理，未代签。
- 尚未commit/push；本地模型、环境和测试明细继续排除普通Git。最后验证见本版本delivery_protection_validation.json与web_runtime_validation.json，历史第51/52节保留其阶段状态。

## 54. 2026-12-15 GitHub交付准备与提交

- 用户授权开始GitHub交付。交付分支integration/d-needs-20261215；从既有de29092基线保留小组成果，不直接合并main。
- 交付D实验源码、公开评测/主题产物、跨模块接口与React页面、启动/校验脚本和交接文档；模型权重/缓存/虚拟环境/私有测试正文标签预测不入Git。
- 再次运行lint、build、verify:d通过，保留Plotly大包警告；扫描待交付文件未发现疑似密钥、禁止路径或超过10MiB单文件。GitHub连接曾重置/失败，实际发布结果以远程分支验证及后续交付状态记录为准。
- 换机运行与验收说明：docs/d_github_delivery_20261215/README.md。原实验及模型不重训。

- 第54节交付实际状态：本地交付提交e4853556a8b97b589229198a3dbb98eb9f3c2ca2已完成，GitHub随后可读但远程交付分支不存在；非交互推送明确因无用户名/登录凭据失败。需用户本人登录有写权限的GitHub账号再推送，不能声称已发布。设备登录准备中，未收到授权完成证据。记录docs/d_github_delivery_20261215/publication_status.json。

## 55. 2026-12-15 GitHub连接诊断

- 用户重试直连仍报443连接失败。发现本机HTTP代理127.0.0.1:7897正在监听，使用命令级http.proxy并启用TLS后ls-remote/fetch成功；没有修改全局Git/系统代理。远程main更新到555719c（竞品报告/模型结果、server.ts和CompetitorTab），仅获取、不合并。
- 通过代理实际推送仍因缺GitHub凭据而阻断；需要用户本人登录有写权限的账号。交付分支尚未发布。代理端口为当前机器实际检测值，其他机器不应照搬。

## 56. 2026-12-15 GitHub??????

- ??????????????integration/d-needs-20261215???????3da0cfb214157bd3b54460ccfb0402eb643b4600????HEAD????????????origin???
- Pull Request???https://github.com/taelly73/tea-sentiment-analysis/pull/new/integration/d-needs-20261215 ?????main??????????

## 57. 2026-12-15 D模块原有可视化恢复

- 排查确认原始`modules/needs/output/assets/需求洞察报告.html`未删除，需求类型分布、高频主题、需求频次×不满二维图、五品牌主题对照、月度趋势、原句证据和机会/改款建议均仍在原HTML中。原因是`src/App.tsx`将iframe放在默认关闭的details中，并把新证据组件放在前面，导致用户首先看到简化证据面板。
- 已将原始需求HTML iframe恢复为“需求洞察”页面首要展示，取消默认折叠；保留`NeedsSupportPanel`和`NeedsExperimentPanel`在原始完整可视化之后。原HTML内部五品牌按钮继续负责历史图表筛选。
- 明确标注旧可视化口径：400条需求摘录、391个来源文档、原26个人工主题及旧机会图；topics_v3、A模块77060文档筛选和跨模块原句证据仍在下方补充面板，旧机会图不冒充新版机会分数。
- 修改前备份在本机`.local/visual_restore_backup_20261215/`，Git忽略；原HTML、topics_v2/v3、805句分类数据和独立测试集未改。
- 验证：`npm run lint`、`npm run build`、`npm run verify:d`通过；`scripts/verify-d-visual-restore.mjs`真实Chrome验证通过，7个原始展示节点均有内容、原HTML五品牌切换有效、主品牌/竞品证据接口有效、控制台无异常。截图和JSON见`docs/d_visual_restore_20261215/`。
