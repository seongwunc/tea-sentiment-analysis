"""差评归因：把负面文档拆成问题句，归并为可派单的问题清单。

方法边界：
- 只处理已标注为负面的文档，不重新判断情感。
- 问题类型由“方面 + 关键词模式”归并；一句可命中多个问题，因此提及数可多于问题句数。
- 所有计数、占比、竞品对照均由本模块计算；页面只负责展示和导出。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

ASPECT_ORDER = ["口味", "价格", "健康", "包装", "服务", "门店", "营销", "品牌", "其他"]

ISSUE_RULES = [
    {
        "key": "food_safety",
        "label": "异物 / 食品安全",
        "aspect": "健康",
        "severity": 3,
        "owner": "品控与门店运营",
        "action": "调取同批次原料与门店监控，24 小时内联系发帖用户核实；同步排查同城门店。",
        "pattern": r"异物|头发|虫子|蟑螂|塑料|钢丝|玻璃|拉肚子|食品安全|变质|过期|发霉|馊|肠胃|肚子疼|医院",
    },
    {
        "key": "quality_control",
        "label": "品控不稳定",
        "aspect": "口味",
        "severity": 3,
        "owner": "品控与研发",
        "action": "抽样复核配方与出品克重，按门店/时段拆分差异，先锁定问题门店。",
        "pattern": r"品控|不稳定|每次不一样|越来越难喝|变味|味道变了|不如以前|以前更好喝|偷工减料|兑水|水加多",
    },
    {
        "key": "ingredients",
        "label": "植脂末 / 添加物",
        "aspect": "健康",
        "severity": 3,
        "owner": "研发与供应链",
        "action": "核对配料表与供应商文件，统一对外口径；对有争议的原料做检测或替换评估。",
        "pattern": r"植脂末|反式脂肪|奶精|添加剂|香精|科技与狠活|勾兑|粉末|奶精粉",
    },
    {
        "key": "false_claim",
        "label": "宣传与实物不符",
        "aspect": "营销",
        "severity": 3,
        "owner": "市场与公关",
        "action": "比对宣发素材与实物，暂停争议素材；对已购用户给出补偿或说明。",
        "pattern": r"照骗|虚假|与实物不符|货不对板|诈骗|噱头|宣传.*(假|夸)|实物.*(差|小)|图片.*(骗|假)|和图片.*不一样",
    },
    {
        "key": "hygiene",
        "label": "门店卫生",
        "aspect": "门店",
        "severity": 3,
        "owner": "门店运营",
        "action": "按门店卫生检查表突击复核，拍整改前后对比；涉及异物按食安流程上报。",
        "pattern": r"卫生|脏|苍蝇|虫子|蟑螂|异味|环境差|不干净|厕所|桌面",
    },
    {
        "key": "service_attitude",
        "label": "服务态度",
        "aspect": "服务",
        "severity": 2,
        "owner": "门店运营",
        "action": "调取门店服务记录与排班，按门店复盘；把该问题纳入店长周会。",
        "pattern": r"态度|服务员|店员|爱答不理|凶|白眼|服务差|服务态度|不理人|甩脸|不耐烦",
    },
    {
        "key": "queue_speed",
        "label": "出餐慢 / 排队",
        "aspect": "服务",
        "severity": 2,
        "owner": "门店运营",
        "action": "按高峰时段看排队与出餐数据，评估排班、预制和点单流程。",
        "pattern": r"排队|等很久|等了.*(分钟|小时)|出餐慢|取餐慢|点单慢|卡单|漏单|做错|少给|催单|等半天",
    },
    {
        "key": "taste_bad",
        "label": "难喝 / 怪味",
        "aspect": "口味",
        "severity": 2,
        "owner": "研发",
        "action": "拉取同产品/同门店差评，复核配方与原料批次；先做小范围盲测。",
        "pattern": r"(?<!不)难喝|不好喝|喝不下去|yue|呕|恶心|怪味|香精味|苦涩|酸味|踩雷|雷品|哒咩|一言难尽",
    },
    {
        "key": "taste_sweet",
        "label": "太甜 / 甜腻",
        "aspect": "口味",
        "severity": 2,
        "owner": "研发",
        "action": "复核糖度档位与默认糖度，评估低糖选项和点单提示。",
        "pattern": r"太甜|甜到|齁|甜腻|甜得|甜度太|三分糖.*甜|少糖.*甜|无糖.*甜|不耐甜|甜味太重|甜过头|(?<!不)腻",
    },
    {
        "key": "taste_weak",
        "label": "太淡 / 没味",
        "aspect": "口味",
        "severity": 2,
        "owner": "研发",
        "action": "复核茶底浓度、冰量和小料配比，抽检出杯一致性。",
        "pattern": r"太淡|没味|寡淡|像水|不浓|茶味淡|奶味淡|味道淡|没茶味|没奶味|水一样",
    },
    {
        "key": "caffeine",
        "label": "失眠 / 咖啡因",
        "aspect": "健康",
        "severity": 2,
        "owner": "研发与市场",
        "action": "核对咖啡因含量与饮用提示，评估在菜单标注咖啡因/建议饮用时间。",
        "pattern": r"失眠|睡不着|心悸|心慌|咖啡因|亢奋|睁眼到|睡不着觉",
    },
    {
        "key": "packaging",
        "label": "漏洒 / 包装破损",
        "aspect": "包装",
        "severity": 2,
        "owner": "供应链与外卖运营",
        "action": "抽检封口与杯盖，和外卖平台核对破损赔付流程。",
        "pattern": r"漏了|洒了|漏出|撒了|破损|包装差|封口|杯子变形|压扁|漏杯|洒一身|袋子破",
    },
    {
        "key": "delivery",
        "label": "配送融化 / 保温差",
        "aspect": "包装",
        "severity": 2,
        "owner": "外卖运营",
        "action": "测试不同配送时长的温度与融化情况，调整保温/冰袋方案。",
        "pattern": r"化了|冰化|不保温|配送慢|外卖.*(化|洒|漏)|送到.*(化|温)|骑手",
    },
    {
        "key": "franchise",
        "label": "加盟 / 招商争议",
        "aspect": "品牌",
        "severity": 2,
        "owner": "品牌与招商",
        "action": "区分真实加盟咨询与负面舆情，准备统一问答；不在公开评论区争执。",
        "pattern": r"加盟|割韭菜|代理|开店|创业|韭菜",
    },
    {
        "key": "brand_trust",
        "label": "品牌信任 / 脱粉",
        "aspect": "品牌",
        "severity": 2,
        "owner": "品牌与公关",
        "action": "梳理近期触发失望的具体事件，做一次公开回应或产品改进说明。",
        "pattern": r"失望|再也不|脱粉|抵制|塌房|信任|心寒|取关|拉黑|劝退|粉转黑|路转黑",
    },
    {
        "key": "price",
        "label": "贵 / 涨价",
        "aspect": "价格",
        "severity": 1,
        "owner": "定价与产品",
        "action": "拉取涨价前后对比与竞品价格带，评估套餐/优惠或分量调整。",
        "pattern": r"太贵|好贵|贵死|贵了|有点贵|越来越贵|涨价|价格高|不值|性价比|消费不起|钱包|喝不起|贵得",
    },
    {
        "key": "portion",
        "label": "分量少 / 缩水",
        "aspect": "价格",
        "severity": 1,
        "owner": "产品与门店",
        "action": "复核杯型与出品克重，检查是否存在少料/不满杯。",
        "pattern": r"分量少|量少|越来越少|杯子小|半杯|缩水|不满杯|偷工减料|料少",
    },
    {
        "key": "ice",
        "label": "冰量 / 化水",
        "aspect": "口味",
        "severity": 1,
        "owner": "门店与研发",
        "action": "复核默认冰量与非冰选项，减少化水导致的体验落差。",
        "pattern": r"冰太多|冰块多|去冰|少冰|化水|化了|不冰|温的|常温|冰量|冰块",
    },
    {
        "key": "topping",
        "label": "小料口感",
        "aspect": "口味",
        "severity": 1,
        "owner": "研发与门店",
        "action": "复核小料煮制时间与保存时限，抽检口感。",
        "pattern": r"珍珠硬|珍珠夹生|小料少|小料硬|椰果|布丁|麻薯|芋泥|西米|波霸|料少|料越来越|嚼不动",
    },
    {
        "key": "sugar_heat",
        "label": "糖分 / 热量",
        "aspect": "健康",
        "severity": 1,
        "owner": "研发与市场",
        "action": "补充热量与糖分信息，评估低卡/代糖选项。",
        "pattern": r"热量|发胖|长胖|糖分|卡路里|减肥|胖了|碳水|减脂",
    },
    {
        "key": "collab",
        "label": "联名 / 周边",
        "aspect": "营销",
        "severity": 1,
        "owner": "市场",
        "action": "复核周边库存与兑换规则，提前说明限量，减少抢不到的情绪。",
        "pattern": r"联名|周边|限定|抢不到|黄牛|徽章|贴纸|纸袋|杯子.*(丑|难抢)",
    },
    {
        "key": "ads",
        "label": "广告 / 营销过多",
        "aspect": "营销",
        "severity": 1,
        "owner": "市场",
        "action": "区分自然讨论与投放内容，降低同质化种草密度。",
        "pattern": r"广告|营销|推广|刷屏|软广|水军|种草文",
    },
    {
        "key": "store_closed",
        "label": "闭店 / 买不到",
        "aspect": "门店",
        "severity": 1,
        "owner": "渠道运营",
        "action": "核对门店状态与替代门店，更新地图和外卖平台信息。",
        "pattern": r"关门|倒闭|闭店|附近没有|买不到|下架|停售|撤店|关店",
    },
]

_COMPILED = [(rule, re.compile(rule["pattern"])) for rule in ISSUE_RULES]
_SPLIT = re.compile(r"[。！？!?；;\n\r]+")
_SUB_SPLIT = re.compile(r"[，,、]+")
_ASPECTS = {rule["key"]: rule["aspect"] for rule in ISSUE_RULES}
_RULE_BY_KEY = {rule["key"]: rule for rule in ISSUE_RULES}


@dataclass
class IssueBundle:
    brand: str
    negative_docs: int
    sentence_count: int
    issues: pd.DataFrame
    details: dict[str, dict] = field(default_factory=dict)
    trend: pd.DataFrame = field(default_factory=pd.DataFrame)
    warning: str = ""


def _sentences(text: str) -> list[str]:
    text = " ".join(str(text or "").split())
    if not text:
        return []
    parts = []
    for part in _SPLIT.split(text):
        part = part.strip(" -—·")
        if len(part) < 6:
            continue
        if len(part) <= 180:
            parts.append(part)
        else:
            parts.extend(
                sub.strip(" -—·")
                for sub in _SUB_SPLIT.split(part)
                if 6 <= len(sub.strip(" -—·")) <= 180
            )
    return parts


def _match(text: str) -> list[str]:
    return [rule["key"] for rule, regex in _COMPILED if regex.search(text)]


def _prepare(docs: pd.DataFrame, sent: pd.DataFrame) -> pd.DataFrame:
    if docs is None or docs.empty or sent is None or sent.empty:
        return pd.DataFrame()
    doc_cols = [
        c for c in ("doc_id", "date", "month", "brand_primary", "text_clean", "text_raw",
                    "ip_region", "likes", "products", "categories")
        if c in docs.columns
    ]
    sent_cols = [c for c in ("doc_id", "sentiment", "sentiment_score") if c in sent.columns]
    df = docs[doc_cols].merge(sent[sent_cols].drop_duplicates("doc_id"), on="doc_id", how="inner")
    if df.empty or "sentiment" not in df.columns:
        return pd.DataFrame()
    df = df[df["sentiment"] == "neg"].copy()
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if "month" not in df.columns and "date" in df.columns:
        df["month"] = df["date"].dt.strftime("%Y-%m")
    elif "month" in df.columns:
        df["month"] = df["month"].astype(str)
    if "likes" in df.columns:
        df["likes"] = pd.to_numeric(df["likes"], errors="coerce").fillna(0)
    else:
        df["likes"] = 0
    text_col = "text_clean" if "text_clean" in df.columns else "text_raw"
    df["body"] = df[text_col].fillna("").astype(str)
    return df


def _explode(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for row in df.itertuples(index=False):
        for sentence in _sentences(getattr(row, "body", "")):
            keys = _match(sentence)
            if not keys:
                continue
            rows.append({
                "doc_id": row.doc_id,
                "brand": getattr(row, "brand_primary", ""),
                "date": getattr(row, "date", pd.NaT),
                "month": getattr(row, "month", ""),
                "text": sentence,
                "likes": getattr(row, "likes", 0),
                "region": getattr(row, "ip_region", ""),
                "products": getattr(row, "products", ""),
                "categories": getattr(row, "categories", ""),
                "keys": keys,
            })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def _top_values(series: pd.Series, limit: int = 3) -> list[tuple[str, int]]:
    values = []
    for value in series.dropna().astype(str):
        values.extend(v.strip() for v in value.split("|") if v.strip() and v.strip().lower() != "nan")
    if not values:
        return []
    counts = pd.Series(values).value_counts()
    return [(str(k), int(v)) for k, v in counts.head(limit).items()]


def _keywords(texts: list[str], limit: int = 8) -> list[str]:
    joined = "。".join(texts)
    if not joined:
        return []
    try:
        import jieba.analyse

        tags = jieba.analyse.extract_tags(
            joined, topK=limit * 3, allowPOS=("n", "nz", "vn", "an", "a", "ad", "v")
        )
    except Exception:
        tags = []
    blocked = {
        "一点点", "喜茶", "蜜雪冰城", "霸王茶姬", "茉莉奶白", "奶茶",
        "好喝", "好难", "觉得", "一杯", "捂脸", "真的", "就是", "没有",
        "一个", "感觉", "但是", "可以", "这个", "那个", "什么", "怎么",
        "不是", "还是", "已经", "现在", "今天", "有点", "很多", "非常",
    }
    out = []
    for tag in tags:
        tag = tag.strip()
        if len(tag) < 2 or tag in blocked:
            continue
        out.append(tag)
        if len(out) >= limit:
            break
    return out


def analyze(docs: pd.DataFrame, sent: pd.DataFrame, brand: str,
            competitors: list[str] | None = None) -> IssueBundle:
    competitors = [b for b in (competitors or []) if b and b != brand]
    neg = _prepare(docs, sent)
    if neg.empty:
        return IssueBundle(brand=brand, negative_docs=0, sentence_count=0,
                           issues=pd.DataFrame(), warning="当前筛选下没有可分析的负面文档。")

    main_neg = neg[neg["brand_primary"] == brand]
    sentences = _explode(neg)
    if sentences.empty or main_neg.empty:
        return IssueBundle(brand=brand, negative_docs=len(main_neg), sentence_count=0,
                           issues=pd.DataFrame(), warning="负面文档里没有提取到可归因的问题句。")

    main_sent = sentences[sentences["brand"] == brand].copy()
    exploded = main_sent.explode("keys").rename(columns={"keys": "key"})
    exploded = exploded[exploded["key"].notna()]

    rows = []
    for key, rule in _RULE_BY_KEY.items():
        sub = exploded[exploded["key"] == key]
        if sub.empty:
            continue
        docs_hit = sub["doc_id"].nunique()
        rows.append({
            "key": key,
            "label": rule["label"],
            "aspect": rule["aspect"],
            "severity": rule["severity"],
            "owner": rule["owner"],
            "action": rule["action"],
            "mentions": len(sub),
            "docs": docs_hit,
            "share": docs_hit / len(main_neg) if len(main_neg) else 0.0,
            "likes": int(sub.drop_duplicates("doc_id")["likes"].sum()),
            "score": len(sub) * rule["severity"],
        })
    issues = pd.DataFrame(rows)
    if not issues.empty:
        issues["aspect"] = pd.Categorical(issues["aspect"], categories=ASPECT_ORDER, ordered=True)
        issues = issues.sort_values(["score", "mentions"], ascending=False).reset_index(drop=True)

    details = {}
    for row in issues.itertuples(index=False):
        sub = exploded[exploded["key"] == row.key].copy()
        docs_sub = main_neg[main_neg["doc_id"].isin(sub["doc_id"])]
        examples = (
            sub.drop_duplicates("text")
            .sort_values(["likes", "date"], ascending=[False, False])
            .head(6)
        )
        comp_rows = []
        for name in [brand] + competitors:
            b_neg = neg[neg["brand_primary"] == name]
            b_docs = sentences[(sentences["brand"] == name) & (sentences["keys"].apply(lambda ks: row.key in ks))]
            comp_rows.append({
                "brand": name,
                "negative_docs": len(b_neg),
                "issue_docs": b_docs["doc_id"].nunique(),
                "share": b_docs["doc_id"].nunique() / len(b_neg) if len(b_neg) else 0.0,
            })
        comp = pd.DataFrame(comp_rows)
        if not comp.empty and len(comp) > 1:
            comp["diff_pp"] = [
                (row.share - comp.loc[comp["brand"] != row.brand, "share"].mean()) * 100
                for row in comp.itertuples(index=False)
            ]
        details[row.key] = {
            "examples": examples[["doc_id", "date", "region", "products", "categories", "likes", "text"]],
            "products": _top_values(docs_sub.get("products", pd.Series(dtype=str))),
            "regions": _top_values(docs_sub.get("ip_region", pd.Series(dtype=str))),
            "categories": _top_values(docs_sub.get("categories", pd.Series(dtype=str))),
            "keywords": _keywords(sub["text"].tolist()),
            "competitors": comp,
            "trend": (
                sub.groupby("month").size().reset_index(name="mentions")
                .sort_values("month")
            ),
        }

    trend = (
        exploded.groupby(["month", "key"]).size().reset_index(name="mentions")
        .sort_values("month")
    )
    if not issues.empty:
        def peer_diff(key: str) -> float:
            comp = details.get(key, {}).get("competitors")
            if comp is None or comp.empty or "diff_pp" not in comp.columns:
                return 0.0
            hit = comp[comp["brand"] == brand]
            return float(hit["diff_pp"].iloc[0]) if not hit.empty else 0.0

        issues["vs_peer"] = issues["key"].map(peer_diff).fillna(0.0)

    warning = ""
    if len(main_neg) < 20:
        warning = f"当前筛选下负面文档只有 {len(main_neg)} 条，问题清单仅供粗看。"

    return IssueBundle(
        brand=brand,
        negative_docs=len(main_neg),
        sentence_count=len(main_sent),
        issues=issues,
        details=details,
        trend=trend,
        warning=warning,
    )


def kpis(bundle: IssueBundle) -> dict:
    if bundle.issues is None or bundle.issues.empty:
        return {"negative_docs": bundle.negative_docs, "sentences": bundle.sentence_count,
                "issues": 0, "high": 0, "top": ""}
    high = int((bundle.issues["severity"] >= 3).sum())
    top = str(bundle.issues.iloc[0]["label"])
    return {
        "negative_docs": bundle.negative_docs,
        "sentences": bundle.sentence_count,
        "issues": len(bundle.issues),
        "high": high,
        "top": top,
    }


def issue_markdown(bundle: IssueBundle, key: str) -> str:
    if bundle.issues is None or bundle.issues.empty or key not in bundle.details:
        return ""
    row = bundle.issues[bundle.issues["key"] == key].iloc[0]
    detail = bundle.details[key]
    lines = [
        f"# {bundle.brand} · {row['label']} 差评工单",
        "",
        f"- 问题方面：{row['aspect']}",
        f"- 严重度：{'高' if row['severity'] >= 3 else '中' if row['severity'] == 2 else '低'}",
        f"- 建议牵头：{row['owner']}",
        f"- 问题句：{int(row['mentions'])} 条；涉及负面文档：{int(row['docs'])} 条"
        f"（占当前负面文档 {row['share']:.1%}）",
        f"- 相关文档点赞合计：{int(row['likes']):,}",
        "",
        "## 建议动作",
        "",
        str(row["action"]),
        "",
        "## 原文证据",
        "",
    ]
    for i, ev in enumerate(detail["examples"].itertuples(index=False), start=1):
        date = pd.Timestamp(ev.date).strftime("%Y-%m-%d") if pd.notna(ev.date) else "日期未知"
        region = ev.region if str(ev.region) not in ("", "nan") else "未知"
        lines.append(f"{i}. {ev.text}（{date}，{region}，赞 {int(ev.likes)}）")
    if detail["keywords"]:
        lines += ["", f"高频词：{'、'.join(detail['keywords'])}"]
    if detail["products"]:
        lines += [f"相关商品：{'、'.join(f'{k}({v})' for k, v in detail['products'])}"]
    if detail["regions"]:
        lines += [f"相关地区：{'、'.join(f'{k}({v})' for k, v in detail['regions'])}"]
    lines += [
        "",
        "> 说明：问题类型由方面标签与关键词规则归并，一句可命中多个问题；处置前请人工复核原文。",
        "",
    ]
    return "\n".join(lines)


def bundle_markdown(bundle: IssueBundle, limit: int = 10) -> str:
    if bundle.issues is None or bundle.issues.empty:
        return f"# {bundle.brand} · 差评工单\n\n当前筛选下没有可归因的负面问题。\n"
    lines = [
        f"# {bundle.brand} · 差评工单",
        "",
        f"- 负面文档：{bundle.negative_docs:,} 条",
        f"- 可归因问题句：{bundle.sentence_count:,} 条",
        f"- 问题类型：{len(bundle.issues)} 类",
        f"- 严重度高：{int((bundle.issues['severity'] >= 3).sum())} 类",
        "",
        "| 严重度 | 问题 | 方面 | 问题句 | 涉及文档 | 占负面 | 竞品差 pp | 建议牵头 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in bundle.issues.head(limit).itertuples(index=False):
        sev = "高" if row.severity >= 3 else "中" if row.severity == 2 else "低"
        lines.append(
            f"| {sev} | {row.label} | {row.aspect} | {row.mentions} | {row.docs} | {row.share:.1%} | {row.vs_peer:+.1f} | {row.owner} |"
        )
    lines += ["", "> 排序 = 问题句数 × 严重度权重；问题句可多标签，因此合计可多于总句数。", ""]
    return "\n".join(lines)