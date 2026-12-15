# 最新main整合验收（2026-12-16）

用户授权将最新main整合进D交付分支，处理冲突、验证并推送。此轮只更新integration/d-needs-20261215，不直接向main推送。

## 合并来源及备份

- 合并前D提交：e0139d940ef60ab915c87e4f229ceec03f565d72。
- main来源：12e09b0；含新版竞品报告/模型复评结果、竞品报告入口、AutoIframe高度反馈循环修复。
- 合并前备份分支：backup/d-needs-before-main-20261216。
- git merge --no-commit --no-ff origin/main 自动成功，无文本冲突。server.ts自动合并保留D只读接口与C报告入口。没有选择整文件覆盖任何一方。

## 验证

- npm run lint、npm run build均通过；保留已有前端大包提示。
- 独立3031端口运行合并后的React/Express生产系统。
- node scripts/verify-d-main-integration.mjs实际Chrome26项验收通过，详见verification.json。
- 原23项D验收完整复用：400正式/310探索分开，全部310段含离群逐页核对来源全文，品牌/日期/品类筛选、热力双模式、三产品证据、弹窗及1920/1440正常。
- 新增3项：D iframe高度8秒连续采样均为4590px；竞品tab的新报告链接可用且接口200返回与上游HTML逐字一致；B/E报告接口均200。
- 概览、热力、历史月度和D品牌切换DOM与原D基线完全一致；详见原D断言。
- C提交的报告、模型评测JSON、CompetitorTab与AutoIframe逐一匹配origin/main的Git blob；D展示、接口、App、统一文档底座与原报告匹配合并前Git blob，见preservation.json。
- 无新增业务控制台/接口错误；全局缺失favicon可作为已知外围警告记录，未修改整站图标。

## 文件与保护

从main带入6个文件：竞品课程测试报告、新版竞品HTML、model_evaluation.json、server.ts中的C路由、AutoIframe.tsx、CompetitorTab.tsx。另新增本轮验收脚本、报告/截图，并更新交接文档。

没有重训、修改D冻结实验/分类数据/人工标签/签核，未读取独立250句测试明细。未直接合并main；交付分支推送后仍应通过GitHub PR完成主分支审核。

## 运行及截图

复验命令（默认需3031生产服务已启动）：node scripts/verify-d-main-integration.mjs。可以通过环境变量D_VERIFY_BASE_URL指定其他已运行地址。

- [1920宽完整页面](after-full-1920.png)
- [1440宽完整页面](after-full-1440.png)
- [D线索区域](after-explorer-1920.png)
- [产品改进方向](after-actions-1920.png)
- [iframe/C/B/E整合检查](integration.json)
