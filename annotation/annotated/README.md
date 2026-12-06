# 标注回收目录

B/C/D 完成标注后，把 CSV 放到这里，命名：

- `sentiment_800_<姓名>.csv`
- `comparison_300_<姓名>.csv`
- `need_400_<姓名>.csv`

要求：

- 保留候选池原列，只填 gold / `annotator` / `notes`；
- 不要改 `candidate_id`、`doc_id`、文本；
- UTF-8 CSV，多值用 `|`；
- 每份文件在群里同步一句：有效条数、跳过原因、存疑条目编号。

A 会按 `candidate_id` 合并、抽查 10%，并运行一致性统计。