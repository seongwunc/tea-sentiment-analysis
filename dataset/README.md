# 数据底座 dataset/

> 项目：基于文本挖掘的新茶饮品牌舆情监测与竞品洞察系统
> 负责人：A（汇总 / 看板整合）
> 构建脚本：`scripts/build_dataset.py`（仅依赖 Python 标准库）
> 构建版本：1.0.0 ｜ 生成时间见 `MANIFEST.json`

本目录是四个分析模块（口碑 / 竞品 / 需求 / 营销）共用的唯一数据源。所有模块
**只读** `processed/documents.csv` 与 `stats/`，不要各自再解析原始 CSV，避免口径
不一致。

---

## 1. 目录结构

```
dataset/
├── README.md                     ← 本文档（字段、口径、用法、限制）
├── MANIFEST.json                 ← 输入文件 sha256、输出清单、版本
├── dictionary/
│   ├── brands.csv                ← 品牌池与别名
│   ├── products.csv              ← SKU 词典（55 个），含所属品牌与品类
│   └── categories.csv            ← 品类关键词（奶茶/果茶/纯茶/咖啡）
├── processed/
│   ├── documents.csv             ← ★统一分析单元（77,060 行，48 列）
│   ├── notes.csv                 ← 笔记子集（2,592 行，同字段）
│   ├── comments.csv              ← 评论子集（74,468 行，同字段）
│   └── data_quality.json         ← 覆盖率、归因分布、清洗告警
├── stats/
│   ├── brand_summary.csv         ← 品牌总表（5 行）
│   ├── brand_month.csv           ← 品牌 × 月（声量趋势）
│   ├── brand_category.csv        ← 品牌 × 品类 × 文档类型
│   ├── brand_product.csv         ← 品牌 × SKU × 文档类型
│   ├── brand_mentions.csv        ← 品牌"被提及"与"主品牌"两种口径
│   ├── product_summary.csv       ← SKU 汇总（所属品牌、品类、讨论品牌）
│   ├── month_coverage.csv        ← 月度覆盖与头部品牌
│   └── brand_comention.csv       ← 品牌共现（竞品推荐 / 替代网络底座）
└── eval/
    ├── recognition_sample_300.csv ← 300 条分层抽样，gold 已填（AI 预标注待抽检）
    └── eval_report.md / .json     ← 运行 scripts/eval_recognition.py 后生成
```

**统一分析单元**：一行 = 一条笔记或一条评论。评论保留 `note_id`，可回连笔记；
笔记通过 `note_title` 为空区分。所有计数默认指"文档数"，不是"人数"或"帖子数"。

---

## 2. 快速开始

```bash
# 重新构建（幂等，raw 文件只读）
python -I scripts/build_dataset.py

# 标注完成后计算识别效果
python -I scripts/eval_recognition.py
```

`-I` 让 Python 忽略用户环境变量与当前目录的模块，读取外部 CSV 时建议保留。

最小读取示例（标准库）：

```python
import csv
rows = list(csv.DictReader(open("dataset/processed/documents.csv", encoding="utf-8-sig")))
valid = [r for r in rows if r["is_low_info"] == "0" and r["is_dup_text"] == "0"]
```

pandas 示例（装好 pandas 后）：

```python
import pandas as pd
docs = pd.read_csv("dataset/processed/documents.csv")
docs["month"] = pd.to_datetime(docs["month"], errors="coerce")
valid = docs.query("is_low_info == 0 and is_dup_text == 0")
```

---

## 3. documents.csv 字段说明

### 3.1 标识与时间

| 字段 | 说明 |
|---|---|
| `doc_id` | 主键，`n_<note_id>` / `c_<comment_id>` |
| `doc_type` | `note` 或 `comment` |
| `platform` | 固定 `xiaohongshu` |
| `source_id` | 原始笔记/评论 ID |
| `note_id` | 所属笔记 ID（评论用于回连笔记） |
| `parent_comment_id` | 父评论 ID（楼中楼），顶层评论为空 |
| `author`, `author_id` | 昵称 / 稳定用户 ID（去重人数优先用 `author_id`） |
| `publish_time` | 原始时间字符串；评论缺失时回退笔记时间 |
| `date`, `month`, `week` | `YYYY-MM-DD` / `YYYY-MM` / `YYYY-Www`，均为 ISO 口径 |
| `time_source` | `own`=自身时间，`note`=回退笔记时间，`empty`=缺失 |

### 3.2 文本

| 字段 | 说明 |
|---|---|
| `title` | 笔记标题（评论为空） |
| `text_raw` | 原文：笔记 = 标题 + 正文；评论 = 评论内容 |
| `text_clean` | 清洗后文本（去 URL、话题标签、@、emoji、多余空白） |
| `text_len` | `text_clean` 字符数 |
| `emoji_count` | 原文 emoji 数量（情感强度辅助特征） |
| `tags` | 笔记话题标签原文（评论为空） |
| `note_title` | 评论所属笔记标题（笔记自身为空） |

### 3.3 互动指标

| 字段 | 说明 |
|---|---|
| `likes` | 解析后的整数（`7.5万` → 75000），评论缺失为 0 |
| `likes_raw` | 原始字符串，便于核对 |
| `collects`, `comment_count`, `share_count` | 仅笔记有值，评论为空 |

### 3.4 品牌（重点）

品牌识别采用"词典 + 别名最长匹配 + 上下文规则"。**"一点点"是副词高频词**，
因此单独做了语境判定（详见 §7）。

| 字段 | 说明 |
|---|---|
| `brands_text` | **本文本自身**显式识别到的品牌（笔记 = 标题+正文+标签+OCR；评论 = 评论内容） |
| `brands_note` | 笔记：原始 `brands` 字段；评论：从所属笔记继承的品牌 |
| `brands_raw` | 合并 `brands_text` + `brands_note`，未经"一点点"清洗 |
| `brands_all` | **最终分析用品牌集合**（`\|` 分隔，可能多个） |
| `brand_primary` | 主品牌，一个；为空表示未归属 |
| `brand_attribution` | 品牌来源，见下表 |
| `brand_suspect` | 1 = 原始品牌值中的"一点点"被上下文规则剔除，建议抽查 |

`brand_attribution` 取值：

| 值 | 含义 | 文档数 |
|---|---|---|
| `text` | 文本中直接识别 | 5,009 |
| `note_single` | 评论继承单品牌笔记 | 63,032 |
| `note_multi_ambiguous` | 评论继承多品牌笔记，主品牌取笔记主品牌 | 5,718 |
| `legacy_single` | 笔记原始标注单品牌 | 2,227 |
| `legacy_multi` | 笔记原始标注多品牌 | 222 |
| `legacy_cleaned` | 原始标注含"一点点"副词，已清洗 | 59 |
| `product_inferred` | 由 SKU 反推品牌 | 26 |
| `none` | 未归属 | 767 |

**关键口径**：评论只有 6.65% 在文本中显式提到品牌，84.64% 的品牌来自笔记继承。
做"品牌提及率"时必须使用 `brands_text`（见 `stats/brand_mentions.csv` 的
`*_mentioning` 列），不能用 `brand_primary` 直接算，否则会把"在某品牌笔记下
说'好喝'"当成主动提及。

### 3.5 产品与品类

| 字段 | 说明 |
|---|---|
| `products` | 识别到的 SKU（`\|` 分隔），词典见 `dictionary/products.csv` |
| `products_legacy` | 原始 `products` 标注（仅笔记，保留溯源） |
| `categories` | 品类，可多值：`奶茶` / `果茶` / `纯茶` / `咖啡` |
| `categories_legacy` | 原始品类标注（仅笔记） |
| `category_source` | `product` > `keyword` > `legacy` > `note_inherited` > `none`，优先级从高到低 |

品类识别优先级说明：先看命中的 SKU（如"伯牙绝弦"→ 奶茶），再看关键词规则，
再用原始标注，最后从笔记继承。一条文档可能同时命中多个品类（如"冰淇淋红茶"
既是奶茶也有纯茶词），下游可按需取第一个或保留多值。

### 3.6 地域与笔记属性

| 字段 | 说明 |
|---|---|
| `ip_region` | IP 属地原文（**省级**，如"广东""上海"） |
| `city` | 规范化后的省份/直辖市；原始数据不含城市级信息 |
| `is_official` | 是否官方号（笔记属性，评论继承所属笔记） |
| `is_ad` | 是否广告（同上） |
| `is_reply` | 评论是否回复（楼中楼） |
| `relevance` | 原始相关性标注（仅笔记）：`matched` / `no_brand` |
| `note_type` | `normal` / `video`（仅笔记） |
| `image_count` | 图片数（仅笔记） |

### 3.7 质量标记（下游过滤用）

| 字段 | 说明 |
|---|---|
| `is_low_info` | 1 = 清洗后长度 < 2 或纯表情/停用词，建议剔除 |
| `is_dup_text` | 1 = 同类型文档中存在完全相同文本 |
| `dup_group_size` | 该文本重复次数（含自身），> 1 即重复组 |

推荐分析口径：`is_low_info == 0 and is_dup_text == 0` → **67,640 条有效文档**。
若研究"声量"而非"内容"，可保留重复文本，但要意识到水军/刷屏影响。

---

## 4. 各模块推荐用法

### 模块一 口碑（B）

- 分析单元：`documents.csv` 中 `brand_primary == 主品牌` 的行。
- 情感分析对象：`text_clean`；强度辅助：`emoji_count`、`likes`。
- 时间趋势：按 `month` 聚合，注意 §7 的时间偏斜。
- 方面级分析：建议只对 `text_len >= 5` 的文档跑，短文本噪声大。
- 变点检测：用 `stats/brand_month.csv` 的 `valid`（或 `docs`）序列，不要用全量
  原始评论数。

### 模块二 竞品（C）

- 品牌对比：`brand_primary` 分组 + `stats/brand_category.csv`、`brand_product.csv`。
- 共现/替代：`stats/brand_comention.csv` 给出两两共现文档数（笔记 + 评论分列）。
- 多品牌文档：`brands_all` 含 2 个及以上品牌的文档（笔记 252 条）是比较句抽取
  的重点池。
- 注意：`brand_product.csv` 以文档主品牌分组，跨品牌讨论（如在茉莉奶白笔记里
  提伯牙绝弦）会记到主品牌名下；需要 SKU 自身品牌时用
  `stats/product_summary.csv` 的 `product_brand`。

### 模块三 需求（D）

- 需求句候选：`text_clean` 中含"想要/希望/能不能/建议/缺点/太…了"等模式的
  文档，建议在有效文档内先粗筛再人工标注。
- 痛点定位：结合 `brand_primary` + `categories` + `products` 做交叉。
- 低频需求：不要只看 `likes`，评论大量为 0，需用文档频次而非点赞加权。

### 模块四 营销（E）

- 事件对齐：用 `date`（日级）而非 `month`；评论时间已回退笔记时间，`time_source`
  可区分。
- 活动前后对比：同一 `brand_primary` 下按日窗口聚合，需排除 `is_ad == 1` 或
  单列展示。
- 官号内容：`is_official == 1` 单独标记，避免把官方宣发当作用户口碑。

### 看板（A）

- 顶部控制列：主品牌单选（5 个）、竞品多选、时间范围（`month`）、品类多选。
- 所有分页统一从 `documents.csv` 过滤后的 DataFrame 渲染，模块只提供"数据契约"
  约定的表，不直接画图。契约见 `docs/接口规范.md`。

---

## 5. stats/ 表说明

| 文件 | 粒度 | 关键列 | 用途 |
|---|---|---|---|
| `brand_summary.csv` | 品牌 | `docs/notes/comments/valid_docs/users/first_month/last_month/likes_sum/likes_median_nonzero/avg_text_len` | 品牌总览卡片 |
| `brand_month.csv` | 月 × 品牌 | `notes/comments/docs/valid` | 声量趋势、变点检测输入 |
| `brand_category.csv` | 品牌 × 品类 × 类型 | `docs` | 品类结构对比 |
| `brand_product.csv` | 品牌 × SKU × 类型 | `docs` | 爆品对比 |
| `brand_mentions.csv` | 品牌 | `notes_mentioning/comments_mentioning/docs_mentioning/notes_primary/comments_primary` | 区分"被提及"与"主品牌" |
| `product_summary.csv` | SKU | `product_brand/category/docs/notes/comments/doc_brand_top` | SKU 热度与跨品牌讨论 |
| `month_coverage.csv` | 月 | `docs/valid_docs/share_of_all_docs_pct/active_days/top_brand` | 数据覆盖诊断 |
| `brand_comention.csv` | 品牌对 | `note_docs/comment_docs/total_docs` | 竞品推荐、替代网络 |

`brand_summary.docs` 之和 = 76,293 = `brand_primary` 非空文档数；与总文档
77,060 的差额 767 即 `brand_attribution == none`，口径自洽。

`brand_category.csv` / `brand_product.csv` 按"文档命中的每个标签"计数：一条文档
有多个品类或多个 SKU 时会出现在多行，**列求和会大于 `docs`**。算占比时用文档数
或先做行归一，不要直接把各标签数相加当总量。

`users` 按 `author_id`（缺失时用昵称）去重，是"发帖/评论用户数"，不是触达人数。

---

## 6. 词典与标注

- `dictionary/brands.csv`：5 个品牌池 + 别名。新增品牌只需加一行并重跑脚本。
- `dictionary/products.csv`：55 个 SKU，`brand=通用` 表示多品牌共有 SKU
  （如拿铁、珍珠奶茶），`brand_candidates` 列出可能品牌。
- `dictionary/categories.csv`：品类关键词；咖啡规则排除"咖啡因"。
- `eval/recognition_sample_300.csv`：按"5 品牌 + 未归属"× 50 分层，每层
  10 条笔记 + 40 条评论，固定随机种子 42，可复现。已填写
  `brands_gold / products_gold / categories_gold / annotator / notes`，多值用 `|`。
  `brands_pred` 是下游实际使用的最终品牌集合（评论含笔记继承），
  `brands_pred_text` 是评论纯文本识别结果，用于区分"识别能力"与"继承贡献"。
- `scripts/eval_recognition.py`：计算品牌/产品/品类的 micro & macro P/R/F1、
  完全匹配率、主品牌准确率，并按笔记/评论拆分；另给出产品 SKU 的词典覆盖率与
  "词典内子集"指标，用来区分"词典没收录"和"规则没抽对"。

**标注口径建议**：
- `brands_gold`：文档实际讨论的品牌（评论结合 `note_title` 判断）；纯玩梗、
  无品牌指向填空。
- `products_gold`：文本明确出现的 SKU；只说"奶茶"不算 SKU。
- `categories_gold`：按产品/原料判断，可多值。
- 判不准的样本在 `notes` 写明原因，不要猜。

---

## 7. 已知限制（必须在报告里写）

1. **时间严重偏斜**：2026-11 占 30.0%、2026-10 占 16.49%、2026-09 占 8.18%，
   前三月合计 54.77%；2025 年上半年每月不足 1%。做同比/环比前必须按月归一，
   或直接截取 2026-06 之后的高覆盖区间。
2. **评论品牌主要靠继承**：仅 6.65% 的评论文本显式提品牌。评论级"品牌声量"
   本质是"笔记品牌声量"，不能解释为评论者主动讨论该品牌。
3. **"一点点"副词污染**：原始 `brands` 字段把"加一点点糖"等误标为品牌。已在
   `brands_all` 清洗 58 条笔记、1,504 条评论，并以 `brand_suspect=1` 标记；
   但原始字段仍脏，引用旧统计时需注意。
4. **SKU 覆盖低**：笔记 40.86%、评论 4.49%。SKU 级结论只适合笔记和高频评论，
   不能外推到全量。
5. **地域只到省**：`ip_region` 为省级，不能做城市级分析。
6. **品类为规则判定**：多值、边界模糊（如"冰淇淋红茶"），下游展示建议保留多值
   或明确取首个。
7. **互动指标不可比**：笔记有赞藏评转，评论只有赞；跨类型汇总 `likes_sum`
   会被笔记主导，品牌间对比建议分类型。
8. **未做去重合并**：`is_dup_text` 只标同文重复，未做近重复/模板文识别；营销号
   批量内容可能仍影响声量。
9. **样本规模低于策划目标**：实际入库 2,592 条笔记、74,468 条评论，约为策划书
   "25 万条评论"目标的 30%；报告应按实际样本表述，不要沿用目标数字。
10. **最后一个月不完整**：2026-11 仅覆盖到 22 日，月度环比会被低估，需在图表
    或报告中注明。

---

## 8. 版本与复现

- 输入：`notes.csv`（2,592 行，sha256 见 `MANIFEST.json`）、`comments.csv`
  （74,468 行）。
- 构建：`python -I scripts/build_dataset.py`，输出确定性（抽样种子 42）。
- 变更词典后必须重跑，并在 `MANIFEST.json` 的 `generated_at` 确认版本。
- 下游模块请记录所用 `build_version`，避免跨版本比较统计口径。