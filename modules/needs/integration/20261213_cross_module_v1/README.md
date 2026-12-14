# D跨模块接口准备v1

从reports/跨模块衔接准备完成报告.md开始。这里只是可追溯的接口草稿和审计，不供正式机会排名/前端直接替换。

人工下一步打开review/跨模块衔接_主题签核待办与T14完整8段.xlsx。原始用户回传文件在sources/，不要覆盖；后续回传在新版本导入。

机器入口interface_contract.json；字段表reports/cross_module_field_mapping.csv；质量reports/matching_quality.json；完整51依赖data/source_dependencies.json。重新核验可运行：

```powershell
& '.venv-topics/Scripts/python.exe' -X utf8 modules/needs/integration/20261213_cross_module_v1/validate_interface.py
```

已完成目录不再原地重建，新增数据/签核时另建v2。protect.py读取既有冻结hash清单进行保护验证；不访问独立测试内容。不运行模型或API。
