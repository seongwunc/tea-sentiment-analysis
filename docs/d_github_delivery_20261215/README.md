# D模块 GitHub 交付说明

交付分支：`integration/d-needs-20261215`。主目录：当前仓库。交付包含D实验源码、冻结开发集/主题结果、单人复核留出测试聚合报告、跨模块证据接口与React页面，以及启动和校验脚本。

## 获取和运行

```powershell
git clone --branch integration/d-needs-20261215 https://github.com/taelly73/tea-sentiment-analysis.git
cd tea-sentiment-analysis
npm ci
npm run lint
npm run build
npm run verify:d
npm start
```

浏览器打开`http://127.0.0.1:3000`，进入需求洞察。默认页面读取已保存的实验结果，无需Python、GPU、模型权重或API密钥。`npm run verify:d`仅核对数据接口，不执行模型训练或打开私有测试明细。可选AI解读属于外部服务功能，需自行配置，验收无需启用。

## 验收要点

- A权威底座77,060文档；topics_v3共310段需求摘录、302来源文档。主品牌、日期、品类等条件筛选证据；实验表保持固定样本口径。
- 五品牌开发集204句与单人AI辅助留出测试235句分表展示。留出预测共250句，15句不确定排除评分、覆盖率94%；BERT F1=.6240，非双人盲标。
- 保留原26人工主题、18组主题模型结果及历史页面；新主题说明为独立显示层。B两版本情感仅供审计，C观点/E背景不冒充需求句人工标签。
- 805句分类数据和冻结实验不变；不根据测试结果继续调参；未生成新的正式机会分数。

## 仓库与本地文件边界

Git包含运行页面所需的CSV/JSON、源码、配置、评测汇总、日志与交付说明。大型模型权重、句向量/数值缓存、训练checkpoint、Python虚拟环境、node_modules和私有测试正文/标签/逐条预测均被Git忽略，不代表这些实验未完成。

重跑模型需另外恢复匹配哈希的本地模型包并重建Python环境，详见`README_DELIVERY.md`；单人留出测试完整逐条记录仅存提交者本机`.local-test/final_single_v2/`。本仓库不提供这些私有明细，不应把源码克隆称为包含全部大型实验资产的离线包。

## 本次验证

`npm run lint`、`npm run build`、`npm run verify:d`均通过。真实HTTP/Chrome页面验证、模型冻结哈希和235句指标独立复算通过，见`docs/d_final_single_20261215_v2/`。构建保留现有Plotly大包警告。源码扫描未发现疑似密钥，不包含被禁止的本地路径或模型文件。

B正式情感版本、历史18条逐句证据签核及需求涉及品牌仍待组内确认；不影响已完成实验的如实交付。通过分支交付，组长审阅后再合并main。

## 推送账号授权

本地交付提交已完成，远程推送需要由本人登录具备该仓库写权限的GitHub账号。若设备登录无法连接，可在项目目录的终端运行以下命令，并在Git Credential Manager/浏览器窗口完成GitHub登录：

```powershell
git -c http.sslVerify=true push --set-upstream origin integration/d-needs-20261215
```

不在聊天中提供密码或token。当前机器原全局Git配置关闭证书验证，上述命令为本次推送明确启用，不修改全局设置。推送后应核验远程分支提交与本地HEAD一致，不能仅凭本地commit判定GitHub交付完成。
