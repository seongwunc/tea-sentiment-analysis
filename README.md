# 新茶饮品牌舆情监测与竞品洞察系统

> 文本挖掘课程作业　｜　数据源：小红书　｜　品牌池：喜茶 / 蜜雪冰城 / 霸王茶姬 /
> 茉莉奶白 / 一点点

五人分工：

| 角色 | 负责 | 交付 |
|---|---|---|
| **A** | 汇总 / 看板整合 | 数据底座 `dataset/`、Streamlit 看板、接口规范、标注统筹 |
| B | 模块一 口碑 | 方面级情感引擎、口碑总览页数据、800 条情感标注 |
| C | 模块二 竞品 | 比较句抽取、竞品对比页数据、300 条比较句标注 |
| D | 模块三 需求 | 需求主题、机会图、400 条需求句标注 |
| E | 模块四 营销 | 活动时间线、前后对比、活动日期整理 |

---

## 1. 当前进度

- [x] 数据底座：`dataset/processed/documents.csv`（77,060 条，48 字段）
- [x] 统计表：8 张（品牌、月度、品类、SKU、共现等）
- [x] 词典：5 品牌 / 55 SKU / 4 品类
- [x] 300 条品牌-产品-品类识别评测样本
- [x] 接口契约 v1.0 + 模板 + 校验脚本
- [x] 标注候选池：情感 1,000 / 比较 500 / 需求 600
- [x] Streamlit 看板（顶部控制列 + 四个分页 + 一键报告）
- [x] 自由成果通道：词云 / 图表 / HTML / 表格自动嵌入分页
- [x] 模块四 营销（E）已接入：6 个事件 / 12 条影响记录 / 20 条案例（校验 ERROR 0）
- [x] 模块一 口碑（B）已接入：67,640 条文档情感 / 方面标注（校验 ERROR 0）
- [x] 模块二 竞品（C）已接入：交互单页成果（方式 A，校验 ERROR 0）
- [x] 模块三 需求（D）已接入：400 条需求句 / 26 个主题 / 机会图（校验 ERROR 0）
- [x] 300 条识别样本标注与 P/R/F1 报告（品牌 F1 0.82；SKU 词典内 F1 0.57；品类 F1 0.45。
  AI 预标注，待人工抽检）
- [x] 差评归因：负面原声拆句、问题归并、竞品对照（一键报告章节，无独立分页）
- [x] AI 解读升级：跨模块找印证与矛盾、排优先级、证据编号绑定与数字回查

---

## 2. 目录

```
.
├── app.py                         Streamlit 看板入口
├── requirements.txt
├── notes.csv / comments.csv       原始数据（只读，随仓库附带）
├── dataset/
│   ├── README.md                  ★字段说明、口径、已知限制
│   ├── processed/documents.csv    ★统一分析单元
│   ├── processed/notes.csv
│   ├── processed/comments.csv
│   ├── processed/data_quality.json
│   ├── dictionary/                品牌 / SKU / 品类词典
│   ├── stats/                     预聚合统计表
│   └── eval/                      300 条识别评测样本与报告
├── scripts/
│   ├── build_dataset.py           ★构建数据底座
│   ├── eval_recognition.py        识别 P/R/F1
│   ├── build_annotation_pools.py  生成 B/C/D 标注池
│   ├── contract_schema.json       机读接口契约
│   ├── init_module_templates.py   生成模块空模板
│   └── validate_module_output.py  模块交付校验
├── modules/
│   ├── _templates/                模块模板（标准表 + artifacts.json + assets/）
│   ├── ai_insight.py              AI 解读：证据包、结构化输出、数字与证据校验
│   ├── issue_miner.py             差评归因计算（拆句 / 问题归并 / 证据 / 竞品对照）
│   ├── issue_view.py              差评归因页面渲染（未挂到分页，保留备用）
│   ├── voice/output/              B 交付目录（标准表 / assets）
│   ├── competitor/output/         C 交付目录
│   ├── needs/output/              D 交付目录
│   └── marketing/output/          E 交付目录
├── annotation/
│   ├── 标注说明.md                ★三人共用的标注口径
│   ├── sentiment_pool_1000.csv
│   ├── comparison_pool_500.csv
│   ├── need_pool_600.csv
│   └── pools_manifest.json
└── docs/
    └── 接口规范.md                ★四模块数据契约
```

---

## 3. 新版网页快速开始

在仓库根目录使用 Node.js 24 和 Python 3.10–3.13 运行下列命令。

```powershell
npm.cmd install
python -m pip install -r requirements-comments.txt
npm.cmd run dev
```

浏览器打开 `http://localhost:3000`，选择顶部「评论分析」。载入示例或上传 CSV / XLSX，
选择工作表及评论列后点击「开始分析」。情感分布和方面汇总在上方，逐条结果可分页筛选，
完整结果可下载为 CSV。每次最多上传 50 MB、10 万行，评论分析无需 API 密钥。

评论分析使用 `modules/voice/experiment/labels_v2.csv` 的 1,500 条人工标注训练 TF-IDF + LR，
并调用口碑模块的方面词典。页面显示使用的标签来源、样本数和数据版本。上传结果与
`modules/voice/experiment/doc_sentiment_joined.csv.gz` 的重跑口径一致。
「口碑总览」及既有报告使用 `modules/voice/output/` 中的离线成果。

macOS 或 Linux 将 `npm.cmd` 改为 `npm`。如果本机 Python 命令为 `python3`，
将 `COMMENT_PYTHON` 环境变量设为 `python3` 或对应解释器路径。

### 旧版 Streamlit 项目参考

仓库已附带运行所需的**全部数据**（数据底座 `documents.csv`、原始素材、各模块成果表），
clone 后无需重建数据。密钥不入库，按下面第 2 步配置后即可启动：

```bash
# 1) 安装依赖（Python 3.10+）
python -m pip install -r requirements.txt

# 2) 配置 DeepSeek key（仅 AI 解读需要；报告功能不需要）
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# 编辑 .streamlit/secrets.toml，把 api_key 换成自己的；
# 或者设置环境变量 DEEPSEEK_API_KEY（优先级最高）

# 3) 启动看板
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。顶部切换主品牌 / 竞品 / 时间范围后，
点「生成报告」出报告，点工具条「AI 解读」出决策摘要（置顶写回报告），
点「下载简报」得一页版（一句话结论 + 三个数字 + 三个问题 + 三个动作）。
报告按问题组织：结论先行 → 态势 → 问题诊断 → 竞品位置 → 用户需求 → 营销效果 →
行动建议；差评归因在「问题诊断」一章（负面原声拆句、问题归并、竞品对照），
不需要实时数据。
简报默认由系统计算生成；生成 AI 解读后，简报的一句话结论、三个问题、三个动作
改用 AI 解读内容（数字仍由系统计算并回查）。

> **数据完整性**：`dataset/processed/documents.csv`（看板主数据）、
> `notes.csv` + `comments.csv`（原始素材）均已入库，因此 `streamlit run app.py`
> 可直接运行；`modules/` 下四个模块的成果表也已附带。
>
> **AI 解读配置**：仓库只提供 `.streamlit/secrets.toml.example`，真实 key 放在
> `.streamlit/secrets.toml`（已被 `.gitignore` 忽略）或环境变量 `DEEPSEEK_API_KEY` 中。
> 没有 key 时报告功能照常，只是解读区提示未配置。
>
> ⚠️ **安全提示**：任何曾提交到公开仓库的 key 都应视为已泄露，请到平台轮换或限额；
> 不要把填好的 `secrets.toml` 再提交进来。

其他常用命令：

```bash
# 识别效果评测（gold 已填，直接重算报告）
python -I scripts/eval_recognition.py

# 重新生成标注候选池（固定种子 2026）
python -I scripts/build_annotation_pools.py

# 生成模块空模板
python -I scripts/init_module_templates.py

# 校验各模块交付
python -I scripts/validate_module_output.py

# 可选：从原始素材重建数据底座（已随仓库附带，仅在需要重新生成时执行）
python -I scripts/build_dataset.py

# 可选：从竞品 HTML 重建比较句/品牌观点契约表
# （已随仓库附带，仅在重跑竞品模块 HTML 后需保持同步时执行）
python -I scripts/extract_competitor_csv.py
```

---

## 4. 看板功能

**顶部控制列**（所有分页共用）：

- 主品牌单选（5 个）
- 竞品多选（默认按 C 的比较句频次推荐；C 未接入时按品牌共现，再退回声量）
- 时间范围（默认最近 180 天，可改）
- 品类多选（奶茶 / 果茶 / 纯茶 / 咖啡）
- **生成报告**：一键生成 Markdown 报告，可预览、下载
  - 结构：结论先行（确定性结论 + 来源与样本量）→ 一、态势 → 二、问题诊断 →
    三、竞品位置 → 四、用户需求 → 五、营销效果 → 六、行动建议 → 附录
  - 行动建议固定三列：动作 / 牵头 / 验证指标（当前值），不设无依据的目标值
- **下载简报**：报告生成后可用，一页版（一句话结论 + 三个数字 + 三个问题 +
  三个动作），可下载或预览；生成 AI 解读后自动采用其结论，数字仍回查系统报告

**四个分页**：

| 分页 | 内容 | 数据来源 |
|---|---|---|
| 口碑总览 | B 的完整 HTML 报告（情感引擎、品牌健康指数、方面净好评率、变点） | `modules/voice/output/dashboard.html` |
| 竞品对比 | C 的完整 HTML 单页（商品/品牌竞品分析、证据与推荐） | `modules/competitor/output/assets/competitor_report.html` |
| 需求洞察 | D 的完整 HTML 报告（400 条需求句、主题、机会、趋势、改款方向与来源证据） | `modules/needs/output/assets/需求洞察报告.html` |
| 营销分析 | E 的完整 HTML 复盘（事件时间线、日声量、前后对比、案例） | `modules/marketing/output/marketing_report.html` |

口碑、竞品、需求、营销四页均以模块交付成果为主视图；需求页还保留可展开的联动图表。
顶部筛选用于一键报告和需求页的可展开联动图表；需求单页有自己的品牌切换控件。
口碑页在 `dashboard.html` 上追加了一层与营销页一致的吸顶分节导航（概览 / 方法对比 /
声量趋势 / 健康指数 / 情感构成 / 词云 / 方面口碑 / 变点 / 口径敏感性）：点击平滑跳到
对应小节，滚动时自动高亮当前小节，导航贴在 Streamlit 顶栏下方；源 HTML 不改动。

模块文件缺失时，对应区域显示"待接入"，不会中断看板。

### 4.1 AI 解读：跨模块找矛盾，而不是复述报告

工具条「AI 解读」在报告生成后可用。挖掘和数字都由系统完成，AI 只负责跨模块比较与表达。

- **证据包**：从当前筛选里抽取最多 16 条带编号的证据（E1…），覆盖口碑（按点赞排序的
  正/负/中原文）、竞品（涉及主品牌的比较句）、需求（主品牌需求句）和营销（主品牌活动），
  每条证据都带来源标签。AI 只能引用这些编号，不能自己编证据。
- **结构化输出**：要求模型返回 JSON，包含一句话结论、关键发现（claim + 模块 + 证据编号）、
  跨模块矛盾（哪两个模块互相打架）、行动建议（动作 + 牵头 + 依据）和边界说明；
  前端按卡片渲染，不直接展示原始 JSON。
- **校验**：抽取输出中的所有数字，逐个回查报告与证据原文；找不到的标为“待核”。
  证据编号必须在 E1…E16 范围内；未引用任何编号或没有数字的结论会给出警告。
  首次解析失败会自动请求一次 JSON 修复；仍失败则提示错误，不影响报告本体。
- **写回**：解读生成后作为「决策摘要」置顶写入报告，下载的 Markdown 与预览保持一致；
  筛选变化后缓存自动失效，不会把旧结论挂在新数据上。

**不选竞品也能出报告**：竞品多选留空时，报告照常生成，只是竞品章节只剩主品牌声量，
比较句、胜场矩阵、替代网络为空；看板不会报错。

### 4.2 识别评测：P/R/F1 与词典覆盖

样本 `dataset/eval/recognition_sample_300.csv`（300 条：60 笔记 / 240 评论），
`python -I scripts/eval_recognition.py` 生成 `eval_report.md` / `.json`。

| 字段 | P | R | F1 | 说明 |
|---|---:|---:|---:|---|
| 品牌（最终，含评论继承） | 0.71 | 0.98 | **0.82** | 继承拉高召回，也带来假阳性 |
| 品牌（评论纯文本） | 0.92 | 0.35 | 0.51 | 评论几乎不点名品牌 |
| 产品（整体） | 0.43 | 0.16 | 0.23 | 含词典外新品，预测不可能召回 |
| 产品（词典内子集） | 0.43 | 0.87 | **0.57** | 词典覆盖的 SKU 抽取能力 |
| 品类 | 0.31 | 0.83 | 0.45 | 多标签过度预测，精确率低 |

关键结论：标注里 92 个不同 SKU 只有 17 个在词典内（**覆盖率 18.5%**），
68/80 条有产品标注的文档至少提到一个词典外新品。产品整体 F1 低主要是词典覆盖问题，
不是抽取逻辑；补词典比改规则更有效。品牌侧的问题则是评论继承过宽——纯玩梗/抽奖评论
也被挂上笔记品牌，导致精确率降到 0.71。

> 标注来源：AI 预标注（`annotator` 列已标明），尚未人工复核；引用前按 10%–20% 抽检。

---

## 5. 模块接入（B/C/D/E 看这里）

看板是"框"，**不规定你们用什么方法、画什么图**。两种交付方式，任选或混用：

| 方式 | 适合 | 要交什么 | 看板怎么显示 |
|---|---|---|---|
| **A 自由成果** | 词云、matplotlib/seaborn 图、pyecharts/plotly、任意表格与结论 | `artifacts.json` + `assets/` 下的文件 | 原样嵌进对应分页底部 |
| **B 标准数据表** | 想和顶部品牌/时间/品类筛选联动、进一键报告、做跨模块对比 | 固定字段的 `doc_id` 表 | 自动生成内置图表 |

只做 A 能交付，只做 B 也能交付，两者都做最完整。目录名固定：
`voice`（B）/ `competitor`（C）/ `needs`（D）/ `marketing`（E）。

### 5.1 四步交付（两种方式通用）

```bash
# 1) 复制模板（保留文件名和表头）
cp -r modules/_templates/voice/output modules/voice/output

# 2) 填内容：标准表 CSV，或把词云/图表放进 assets/

# 3) 校验（把 voice 换成你的模块名）
python -I scripts/validate_module_output.py --module voice

# 4) ERROR 为 0 后，把 modules/voice/output/ 整个文件夹发给 A
```

Windows 不用命令行也行：在资源管理器里把 `modules/_templates/voice/output`
整个文件夹复制到 `modules/voice/` 下，改名为 `output`。

### 5.2 方式 A：自由成果（推荐给做词云 / 图表的同学）

**不限制分析方法和图表类型。** 把文件丢进 `modules/<模块>/output/assets/` 就行，
看板会自动扫描并显示在对应分页底部。

支持格式：

| 文件 | 类型 | 例子 |
|---|---|---|
| `.png` `.jpg` `.jpeg` `.webp` `.gif` | 图片 | 词云、matplotlib / seaborn / wordcloud 输出 |
| `.html` | 交互页 | pyecharts、plotly 导出、任意自包含 HTML |
| `.json` | plotly 图 | `fig.to_json()` 的结果 |
| `.csv` | 表格 | 主题表、统计表 |
| `.md` | 文字 | 结论、方法说明 |

不想写配置就不写：**文件名就是标题**，顺序按文件名排。

想控制标题、说明、高度和顺序，加一个 `artifacts.json`：

```json
{
  "module": "voice",
  "owner": "B",
  "updated_at": "2026-11-28",
  "items": [
    {"title": "整体词云", "type": "image", "file": "assets/wordcloud.png",
     "caption": "全部有效笔记"},
    {"title": "主题网络", "type": "html", "file": "assets/network.html",
     "height": 520},
    {"title": "情感趋势", "type": "plotly", "file": "assets/trend.json"},
    {"title": "主题表", "type": "table", "file": "assets/topics.csv"},
    {"title": "结论", "type": "markdown", "file": "assets/findings.md"}
  ]
}
```

- `type` 支持 `image` / `html` / `plotly` / `table` / `markdown` / `metric`
- `metric` 是简单 JSON 对象，如 `{"正面率":"62%","负面率":"18%"}`，按指标卡展示
- 每个成果一个折叠块，第一项默认展开
- `html` 会在 iframe 里执行脚本，**只放自己生成的文件**，不要贴来源不明的 HTML

这种方式交的东西**不随顶部筛选变化**，看板会标注"补充成果"。

Jupyter 里的图：matplotlib 用 `plt.savefig("assets/xxx.png", dpi=150, bbox_inches="tight")`，
plotly 用 `fig.write_html("assets/xxx.html")` 或 `fig.write_json(...)`，不用交 notebook 本身。

### 5.3 方式 B：标准数据表（需要联动 / 进报告时）

标准表用于让看板的内置图表跟随顶部筛选、自动进一键报告。以下字段规则只约束
方式 B；方式 A 的自由成果不受这些字段限制。

1. 编码 UTF-8（带不带 BOM 都行），逗号分隔；**文件名、列名一个字都不要改**。
2. 多值字段一律用 `|` 分隔，不要用逗号（会和 CSV 分隔符冲突）。
3. 枚举只能用契约里的词，见各模块说明。
4. 文档级表只放 `doc_id` + 本模块标签，**不要重复存品牌/时间/品类**，
   看板会用 `doc_id` 回连主表。
5. `doc_id` 必须来自 `dataset/processed/documents.csv`，不要自己编。
6. 只交付真正分析过的行；覆盖率写进 `summary.json.coverage`，不要用空壳凑数。
7. 不要修改 `dataset/`。`summary.json.data_version` 填 `MANIFEST.json` 里的
   `build_version`（当前 `1.0.0`）。

### 5.4 模块一 口碑（B）→ `modules/voice/output/`

> 看板渲染时会在 `dashboard.html` 上追加一层吸顶分节导航（概览 / 方法对比 / 声量趋势 /
> 健康指数 / 情感构成 / 词云 / 方面口碑 / 变点 / 口径敏感性）。点击导航平滑滚动到对应
> 小节，滚动页面时自动高亮当前小节；导航位于 Streamlit 顶栏下方，不修改源 HTML。

**必交 `doc_sentiment.csv`**（主键 `doc_id`，一篇文档一行）

| 列 | 必填 | 类型 / 取值 | 说明 |
|---|---|---|---|
| `doc_id` | 是 | 主表 doc_id | 笔记或评论 |
| `sentiment` | 是 | `pos` / `neu` / `neg` | 文档整体情感 |
| `sentiment_score` | 是 | -1 ~ 1 | 负面到正面 |
| `confidence` | 否 | 0 ~ 1 | 置信度 |
| `aspects` | 否 | 口味/价格/健康/包装/服务/门店/营销/品牌/其他，多值，用竖线分隔 | 提到的方面 |
| `aspect_sentiments` | 否 | `pos` / `neu` / `neg`，多值，用竖线分隔 | **与 `aspects` 一一对应、顺序一致** |
| `is_analyzed` | 是 | `0` / `1` | 1=确实分析过；0=未分析占位 |

```csv
doc_id,sentiment,sentiment_score,confidence,aspects,aspect_sentiments,is_analyzed
n_6aed8b26000000002b03407d,pos,0.62,0.81,口味|价格,pos|neg,1
c_6aeed8b60000000012035e4d,neu,0.0,0.55,,,1
```

可选文件：`aspect_lexicon.csv`（`aspect,keywords,notes`）、
`changepoints.csv`（`brand,month,metric,score,direction,note`，direction=`up`/`down`）。

**覆盖率**：这张表是唯一要求接近全量的表。有效文档 67,640 条，覆盖低于 50% 会告警。
至少覆盖主品牌文档；没跑到的文档可以不出现，但要在 `coverage` 里说明。

```json
{
  "module": "voice",
  "owner": "B",
  "status": "ready",
  "updated_at": "2026-11-28T20:00:00",
  "data_version": "1.0.0",
  "rows": {"doc_sentiment": 67640},
  "coverage": {"analyzed_docs": 67640, "valid_docs": 67640, "ratio": 1.0},
  "metrics": {"macro_f1": 0.78, "kappa": 0.72},
  "notes": "词典+规则，人工抽检 200 条"
}
```

`benchmark.json`：`{"task":"sentiment","sample_size":800,"metrics":{...}}`。

### 5.5 模块二 竞品（C）→ `modules/competitor/output/`

**必交 `comparison_pairs.csv`**（主键 `pair_id`，一条比较句一行）

> 当前 C 按方式 A 交付：`modules/competitor/output/assets/competitor_report.html`
> （自包含交互单页），标准表尚未交付；看板在竞品分页以该单页为主视图展示。
> 看板渲染时会在原单页末尾追加一层增强样式：沿用模块一的编辑式排版（深绿标题区、
> Noto Serif 标题、细分隔线、薄荷绿强调、去掉多层卡片边框），只保留必要的筛选与
> 对比控件。图表和表格统一放进浅色画布，保留 Plotly 的悬停数值、图例交互与框选缩放。
> 页面顶部生成「竞品对比结论」：口味 / 价格 / 健康三项跨品牌对比，
> 加一张五品牌方面口碑矩阵（含声量份额与样本量）。
> 结论默认跟随看板顶部「主品牌」，也提供「观察品牌」快捷切换；两者会同步商品
> 品牌筛选，切换后结论、商品分析与日期筛选实时重算，不再固定展示喜茶。
> 「商品竞品分析」区改为 概览 / 原文证据 / 逐项对比 三个子页，概览用双栏网格
> 组织商品档案、相似商品与分维度口碑，避免长页平铺；当前数据中没有商品级直接比较
> 与商品事件记录，这两个小节不再单列。
> 已知 C 原单页的「观察品牌」下拉未初始化：脚本用 `if ($('single')) {...} else {...}`
> 判断，但合并页里 `#single` 和 `#overview` 同时存在，`else` 不会执行。看板增强层
> 会按商品品牌列表补齐选项并绑定 `overview()`；建议 C 在源文件把该判断改成两个
> 独立的 `if`。

| 列 | 必填 | 类型 / 取值 | 说明 |
|---|---|---|---|
| `pair_id` | 是 | 唯一字符串，如 `P0001` | 主键 |
| `doc_id` | 是 | 主表 doc_id | 句子来源 |
| `sentence` | 是 | 原文句子 | 用于看板展示 |
| `brand_a` | 是 | 品牌池或"其他" | 被比较的基准品牌 |
| `brand_b` | 是 | 品牌池或"其他" | 对照品牌，**不能等于 brand_a** |
| `dimension` | 是 | 口味/价格/健康/包装/服务/门店/营销/品牌/其他 | 比较维度 |
| `winner` | 是 | `a` / `b` / `tie` / `none` | **相对 brand_a** 的胜负 |
| `confidence` | 否 | 0 ~ 1 | 置信度 |
| `source` | 否 | `note` / `comment` / `rule` 等 | 来源说明 |

```csv
pair_id,doc_id,sentence,brand_a,brand_b,dimension,winner,confidence,source
P0001,n_6aed8b26000000002b03407d,喜茶比霸王茶姬便宜一点,喜茶,霸王茶姬,价格,a,0.82,comment
P0002,c_6aeed8b60000000012035e4d,还是霸王茶姬的伯牙绝弦更好喝,霸王茶姬,喜茶,口味,a,0.76,comment
```

注意：同一品牌不同 SKU 的对比（如"伯牙绝弦比某某好喝"）**不算**竞品比较，不要收。

**必交 `substitution_edges.csv`**（主键 `source_brand + target_brand`）

| 列 | 必填 | 类型 | 说明 |
|---|---|---|---|
| `source_brand` | 是 | 品牌池 | 流出品牌 |
| `target_brand` | 是 | 品牌池 | 流入品牌 |
| `weight` | 是 | ≥0 | 网络图边权，可用 doc_count 或加权值 |
| `doc_count` | 是 | ≥0 整数 | 支撑边权的文档数 |
| `evidence_doc_ids` | 否 | doc_id 多值，用竖线分隔 | 证据文档 |

**覆盖率**：比较句天然只覆盖少数文档，不要按全量算；`summary.json.coverage`
写"候选池大小 / 抽到的比较文档数"。这张表不会触发覆盖率告警。

### 5.6 模块三 需求（D）→ `modules/needs/output/`
**本次提交已接入 400 条确认需求句。**
- 可追溯标注：`annotation/need_sentences_400_confirmed.csv`（编辑版在 `annotation/annotated/需求句逐句明细_400条_确认版.xlsx`）。
- 生成脚本：`python -I scripts/build_needs_output.py`；同时更新标准表、改款方向表和完整 HTML 报告，输出到 `modules/needs/output/`。
- 模块统计：400 条标注，391 篇来源文档，26 个主题。同文档中相同主题与类型的两句在 `doc_needs.csv` 合并，因此标准表为 399 行。
- 校验：`python -I scripts/validate_module_output.py --module needs`。统计口径见 `modules/needs/output/assets/数据口径与结果.md`。


**必交三个表**：

`doc_needs.csv`（主键 `doc_id + topic_id + need_type`）

| 列 | 必填 | 类型 / 取值 | 说明 |
|---|---|---|---|
| `doc_id` | 是 | 主表 doc_id | 需求句来源 |
| `need_type` | 是 | `痛点` / `期望` / `建议` / `未满足` | 需求类型 |
| `topic_id` | 是 | 如 `T01` | 必须能在 `need_topics.csv` 找到 |
| `sentence` | 否 | 原文 | 需求句 |
| `intensity` | 否 | 0 ~ 1 | 强度 |
| `sentiment` | 否 | `pos` / `neu` / `neg` | 可留空，等 B 交付后再补 |

`need_topics.csv`（主键 `topic_id`）

| 列 | 必填 | 类型 | 说明 |
|---|---|---|---|
| `topic_id` | 是 | 字符串 | 主题 ID |
| `topic_label` | 是 | 字符串 | 可读主题名，如"希望降价" |
| `keywords` | 是 | 多值，用竖线分隔 | 主题关键词 |
| `doc_count` | 是 | ≥0 整数 | 支撑文档数 |
| `share_pct` | 是 | 0 ~ 100 | 占全部需求文档百分比 |

`opportunity.csv`（主键 `topic_id`）

| 列 | 必填 | 类型 | 说明 |
|---|---|---|---|
| `topic_id` | 是 | 字符串 | 同上 |
| `frequency` | 是 | ≥0 | 频次（可归一） |
| `dissatisfaction` | 是 | ≥0 | 不满程度（可归一） |
| `opportunity_score` | 是 | ≥0 | 机会分，公式在方法里说明 |
| `suggestion` | 否 | 字符串 | 对应建议 |

可选 `new_product_ideas.csv`：`idea_id,idea,target_topic_ids,evidence_doc_ids,rationale`，
其中 `target_topic_ids` 多值，用竖线分隔，且必须指向已有 `topic_id`。

### 5.7 模块四 营销（E）→ `modules/marketing/output/`

> 当前 E 按方式 A 交付：`modules/marketing/output/marketing_report.html`
> （自包含复盘单页）。看板以该单页为主视图，并追加一层与模块一一致的编辑式样式：
> 深绿标题区、Noto Serif 标题、细分隔线、薄荷绿强调、去掉多层卡片边框。
> 页面按「营销结论 → 事件选择 → 单事件报告」重排；结论由看板按品牌注入到
> 内嵌 `#report-data`，切换页面内「选择品牌」时同步刷新结论，不修改源 HTML。
> 趋势图放在浅色画布上与纯文字区分，并补了悬停高亮与数值提示；表格同样放进浅色画布。

**必交 `events.csv`**（主键 `event_id`）

| 列 | 必填 | 类型 / 取值 | 说明 |
|---|---|---|---|
| `event_id` | 是 | 唯一字符串，如 `E001` | 主键 |
| `brand` | 是 | 品牌池 | 活动品牌 |
| `event_name` | 是 | 字符串 | 活动名 |
| `start_date` | 是 | `YYYY-MM-DD` | 开始日 |
| `end_date` | 否 | `YYYY-MM-DD` | 单日活动可空 |
| `event_type` | 是 | `新品` / `联名` / `促销` / `代言` / `门店` / `舆情` / `其他` | 类型 |
| `channel` | 否 | 字符串 | 渠道 |
| `source_url` | 否 | URL | 来源 |
| `notes` | 否 | 字符串 | 备注 |

**必交 `event_impact.csv`**（主键 `event_id + metric + window_days`）

| 列 | 必填 | 类型 | 说明 |
|---|---|---|---|
| `event_id` | 是 | 字符串 | 必须存在于 `events.csv` |
| `window_days` | 是 | ≥1 整数 | 前后窗口天数 |
| `metric` | 是 | 字符串，如 `docs` / `neg_ratio` | 指标名 |
| `pre_value` | 是 | 数值 | 活动前均值 |
| `post_value` | 是 | 数值 | 活动后均值 |
| `lift_pct` | 是 | 数值 | 变化百分比，可正可负 |
| `p_value` | 否 | 0 ~ 1 | 显著性 |
| `conclusion` | 否 | 字符串 | 结论 |

可选 `event_cases.csv`：`event_id,doc_id,case_type,reason`。

### 5.8 哪些字段可以为空

方式 A（自由成果）没有字段要求，这里说的是方式 B（标准表）：

- 每个表里"必填=否"的列，**都可以空着**，但列名要保留。
- 可选文件可以**整个不交**：`voice/aspect_lexicon.csv`、`voice/changepoints.csv`、
  `needs/new_product_ideas.csv`、`marketing/event_cases.csv`。
- `summary.json` / `benchmark.json` 的**键必须存在**，值可以是空对象或空字符串：
  `"metrics": {}`、`"notes": ""` 都合法。
- 只交自由成果时，标准表、`summary.json`、`benchmark.json` 都可以不交，
  校验不会报错。
- 整个模块可以先用空目录或"表头 + `status: pending`"占位，看板显示待接入。

### 5.9 最小交付（赶时间版）

| 方式 | 最小集合 |
|---|---|
| A 自由成果 | `assets/` 里放 1 个文件（如图）即可；`artifacts.json` 可不写 |
| B 标准表 · B | `doc_sentiment.csv` + `summary.json` + `benchmark.json` |
| B 标准表 · C | `comparison_pairs.csv` + `substitution_edges.csv`（可先只放表头）+ 两个 JSON |
| B 标准表 · D | `need_topics.csv` + `doc_needs.csv` + `opportunity.csv` + 两个 JSON |
| B 标准表 · E | `events.csv` + `event_impact.csv` + 两个 JSON |

### 5.10 交付前自检清单

方式 A（自由成果）：

- [ ] 文件在 `modules/<模块>/output/assets/` 下，能正常打开
- [ ] 若写了 `artifacts.json`，`module` 等于目录名，`file` 路径相对 `output/`
- [ ] 图片/HTML/JSON 都是自己生成的，没有来源不明的脚本
- [ ] 运行校验脚本，`ERROR 0`

方式 B（标准表）：

- [ ] 文件名、表头与模板完全一致
- [ ] 所有 `doc_id` 都能在 `dataset/processed/documents.csv` 找到
- [ ] 多值字段用竖线分隔，枚举没有越界
- [ ] 主键没有重复
- [ ] `summary.json` 的 `module` 等于目录名，`status` 是 `ready` / `partial` / `pending`
- [ ] `data_version` 为 `1.0.0`，`updated_at` 不早于数据底座生成时间
- [ ] `benchmark.json.sample_size` 是实际标注条数
- [ ] `python -I scripts/validate_module_output.py --module <模块>` 输出 `ERROR 0`

更细的字段解释、方法建议见 `docs/接口规范.md`。

---

## 6. 数据口径与限制（写报告必看）

完整说明见 `dataset/README.md`，最重要的七条：

1. **时间偏斜**：2026-11 占 30.0%、2026-10 占 16.49%、2026-09 占 8.18%，
   近三月合计 54.77%；2025 年上半年样本极少。
2. **评论品牌靠继承**：仅 6.65% 的评论文本显式提品牌，评论级品牌声量≈笔记品牌声量。
3. **"一点点"副词污染**：原始品牌字段把"加一点点糖"误标为品牌，已清洗 58 条笔记 /
   1,504 条评论并打 `brand_suspect` 标记。
4. **SKU 覆盖低**：笔记 40.86%、评论 4.49%，产品级结论只适合笔记与高频评论。
5. **地域只到省**：`ip_region` 是省级 IP 属地，不能做城市级分析。
6. **样本规模低于策划目标**：实际 2,592 条笔记 / 74,468 条评论，约为 25 万评论
   目标的 30%，按实际样本表述。
7. **最后一个月不完整**：2026-11 仅到 22 日，月度环比需注明。

---

## 7. 复现与版本

- 原始输入：`notes.csv`（2,592 行）、`comments.csv`（74,468 行），sha256 见
  `dataset/MANIFEST.json`。
- 构建脚本确定性：分词/抽样种子固定；重跑结果一致。
- 词典变更后必须重跑 `build_dataset.py`，并让各模块确认 `data_version`。
- 下游引用统计时请注明 `build_version` 与筛选口径（是否去低信息/重复）。

---

## 8. D模块最新进展与交付（2026-12-16）

本章补充D模块的最新页面与模型成果；上方完整保留合并前main的README，包含项目介绍、五人分工、当前进度、目录、评论分析启动说明、看板功能及B/C/D/E接口规范。上方关于Streamlit、原机会图和最初交付状态的说明属于项目历史记录；当前应用入口为React＋Express，D业务页面不展示历史机会散点图，原分析成果仍保留。下面的更新不能解读为替换其他组员的说明。

GitHub交付与换机验收说明：[D模块交付指南](docs/d_github_delivery_20261215/README.md)。

> **2026-12-15 最新状态（覆盖下方旧测试准备说明）：** 用户已确认235条0/1标签均由本人逐句复核。已完成四方法250句预测，对同一235句评分（70正、165负），15句不确定保留，覆盖率94%。标签有AI辅助，属于单人复核，不是双人盲标。BERT F1=0.6240，TF-IDF=0.604938，Qwen=0.470046，规则=0.344828；不据测试结果继续调参。详见[本次报告](docs/d_final_single_20261215_v2/D模块_单人复核留出测试_四方法报告.md)。下方双人协议和标注待回收描述为此前阶段的历史记录；实际最终状态以新目录COMPLETE.json为准。页面与报告导出已分表呈现开发集及留出测试聚合成绩，私有正文/标签不公开。

### 8.1 当前React＋Express入口与测试状态

当前运行入口为 **React + Express**，不是旧版 Streamlit。组员的原始说明保存在 `docs/d_delivery_20261215/README_upstream_historical.md`。

在 Windows 上双击 `启动整合版.cmd`，然后打开 `http://127.0.0.1:3000`。已验证 Node.js v24.19.0。

命令行启动：

```powershell
npm ci --no-audit --no-fund
npm run build
npm start
```

- 权威文档表：`dataset/processed/documents.csv`，77,060条，不再从需求或竞品摘录拼接文档及推测日期、品牌。
- D业务页面：主要需求、五品牌差异、具体需求探索、产品改进方向四个板块；正式需求与探索样本分开统计。新增离线分类模型尚未接入页面。
- 独立250句已完成冻结方法预测，其中235句按单人AI辅助复核标签评分，15句不确定；不能称为双人独立人工金标准。本轮新增分类交付未重新读取或使用私有250逐条数据。
- 本地完整目录包含权重、实验环境及封存标注表；这些文件被Git排除，不会随普通源码提交发布。

### 8.2 D模块最新离线模型与交付记录（2026-12-16）

此节记录D模块模型侧的最新状态；原main的项目介绍、分工、进度、目录及第3—7节在上方完整保留。新增模型没有接入网页，不能据此认为当前页面已经支持新增评论自动分析。

- **分类扩展实验（上一轮已完成）**：新增并保存TF-IDF＋逻辑回归、TF-IDF＋线性SVM、固定语义向量＋逻辑回归三种四类需求候选模型；标签为痛点、期望、建议、未满足。新增26类正式主题的TF-IDF与语义例句候选检索，允许拒判。详情见[原实验README](modules/needs/experiments/runs/20261216_needs_classification_extension/README.md)及[实验报告](modules/needs/experiments/runs/20261216_needs_classification_extension/REPORT.md)。
- **数据与标注**：原805句、400段/391篇/26类、独立250句及人工标签未修改。805与400未直接拼接；排除冲突、重复等后形成644条独立版本四分类记录（痛点522、期望47、建议10、未满足65），保留原来源；正式主题检索参考库397条。衍生数据不是新增人工标注，预测也不是人工确认。
- **第一阶段交付（本轮完成）**：仅在`delivery_stage1/`新增离线封装、模型引用与SHA256清单、输入输出规范、示例、测试、审计和报告。默认复用冻结TF-IDF二分类、已保存TF-IDF四分类与MiniLM例句检索；BERT seed42可选记录分歧。没有重新训练或修改原模型代码/权重。
- **验证**：实际完成41项工程功能测试；第一阶段结束时3,943个原文件SHA256一致。当前补写README是随后经用户授权的文档更新，根README摘要会相应变化，不代表原数据或模型被改动。修订范围与摘要见[README更新记录](modules/needs/experiments/runs/20261216_needs_classification_extension/delivery_stage1/readme_update_20261216/verification.json)。
- **能力边界**：四分类原CV Macro-F1=0.4745，但建议类F1=0；327条大组存在继承分组过度合并。语义主题检索原拒判前Top1=51.89%。所有机器输出保持`human_confirmed=false`，仍须人工审核；不能自动写正式历史统计。
- **保护与范围**：离线交付阶段没有改React/Express、其他模块、原始标注、冻结实验和历史分数；该阶段当时未执行git commit，随后按用户授权提交并推送。权重与本地环境仍受原Git忽略规则控制；写入README不代表模型文件已上传GitHub。

- **Git交付准备（2026-12-16）**：新增忽略规则`modules/needs/experiments/**/runtime_cache/`，排除可重建的运行缓存；源码、报告、审计与功能验收记录纳入当前D分支提交。原权重、预训练文件、向量缓存和私有测试数据继续按既有规则排除；推送后组员仍须准备本地模型资源，不能把源码上传理解为模型权重已上传。

- **main合并记录（2026-12-16）**：按用户授权将D分支合入最新main；保留main已有评论上传分析和竞品模块更新，页面入口冲突仅做兼容合并。D离线模型未接网页，权重与私有数据继续排除。此前“没有git commit”描述是模型交付验收时状态，随后已授权提交D分支（f604f6c），本次再创建main合并提交。合并后运行类型检查、构建及D模块运行校验，实际结果见[main合并核验](docs/d_github_main_merge_20261216/README.md)：类型检查、构建及D运行校验均通过，构建保留大包体警告。

完整新增文件清单、模型路径、运行命令与限制统一见[D模块交付README](modules/needs/experiments/runs/20261216_needs_classification_extension/delivery_stage1/README.md)。

### 8.3 README融合修复与Git状态

- 已将D模块成果合入并推送main：合并提交为`a1bf84f`，其中包含离线交付提交`f604f6c`。
- 此前README合并漏掉了原main开头的项目介绍、分工、当前进度和目录；本次以`28528a9`版本README为完整底稿恢复，D内容追加为第8章，没有替换原main正文。
- 修复前文件备份保存在本机`.local/readme_fusion_fix_20261216/`，不随Git上传。
- 本次只修复根README，不改页面、模型、数据、标注、实验报告或其他模块。
- 校验方式：原main的459行非空正文均保留，且原README全文作为连续内容完整存在；本次Git差异仅涉及README.md。原文保留不代表将其中历史阶段描述重新认定为当前状态。
- 权重、虚拟环境、私有测试数据和运行缓存仍未上传；源码和说明可在main取得，组员运行模型需准备README所列资源。
