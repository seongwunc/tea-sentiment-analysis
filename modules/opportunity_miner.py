"""新品机会包：把需求主题、竞品分布与方面口碑合成可立项的机会卡。

方法边界：
- 需求记录来自 D 模块的确认需求句，按 doc_id 回连主表后随顶部筛选过滤。
- 机会分 = 本品牌需求频次（品牌内最高主题归一）× 不满度，只用于排序。
- 品牌特异度 = 本品牌该主题占比 − 其余品牌平均占比；正数表示本品牌更突出。
- 竞品分布是“各品牌消费者提到该主题的比例”，不是市场份额。
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

BRANDS = ["喜茶", "蜜雪冰城", "霸王茶姬", "茉莉奶白", "一点点"]

TOPIC_ASPECT = {
    "T01": "口味", "T03": "口味", "T04": "口味", "T09": "口味",
    "T05": "口味", "T06": "口味", "T14": "口味", "T18": "口味", "T19": "口味",
    "T21": "口味", "T22": "口味", "T23": "口味",
    "T07": "价格", "T10": "价格",
    "T02": "健康", "T12": "健康",
    "T08": "服务", "T16": "服务", "T27": "服务",
    "T13": "门店", "T15": "门店", "T20": "门店",
    "T11": "包装", "T24": "包装",
    "T25": "营销", "T26": "营销",
}

ASPECT_PLAYBOOK = {
    "口味": {
        "product": ["复核配方、茶底与出品克重，先锁定差异来自配方还是门店执行"],
        "price": ["优先用规格、加料或糖度选项解决，不直接降价"],
        "comms": ["在菜单标注茶底、糖度与建议饮用方式，降低预期落差"],
        "validation": "盲测偏好度 + 同门店差评率变化",
    },
    "价格": {
        "product": ["复核杯型、克重与用料，确认是否存在缩水"],
        "price": ["用套餐、第二杯优惠或会员价替代直接降价"],
        "comms": ["明示容量与主要原料，减少“不值”的感知"],
        "validation": "客单价、转化率与价格类差评占比",
    },
    "健康": {
        "product": ["评估低糖、低卡或低咖啡因 SKU，标注关键成分"],
        "price": ["健康向产品可做小幅溢价，但需给出明确理由"],
        "comms": ["在菜单和点单页标注糖分、热量或咖啡因提示"],
        "validation": "健康向 SKU 点单占比 + 相关差评变化",
    },
    "包装": {
        "product": ["抽检封口、杯盖与杯型，测试外卖配送时长"],
        "price": ["包装升级成本优先内部消化，避免直接转嫁"],
        "comms": ["在详情页说明保温/防漏措施"],
        "validation": "外卖破损率与包装类差评占比",
    },
    "服务": {
        "product": ["按高峰时段复核排班、预制与点单流程"],
        "price": ["不建议用补贴掩盖服务问题"],
        "comms": ["统一门店话术与出餐进度提示"],
        "validation": "高峰出餐时长与门店评分",
    },
    "门店": {
        "product": ["核对门店状态、覆盖与卫生检查表"],
        "price": ["闭店/缺货问题优先用渠道调整，不靠降价"],
        "comms": ["更新地图与外卖平台的门店状态"],
        "validation": "门店可达性与相关差评占比",
    },
    "营销": {
        "product": ["复核活动规则、库存与兑换链路"],
        "price": ["把优惠说清楚，避免规则复杂度抵消吸引力"],
        "comms": ["活动前公布限量、城市与时间，降低抢不到的情绪"],
        "validation": "活动参与率、规则类差评与复购",
    },
    "品牌": {
        "product": ["把品牌承诺落到具体产品或服务动作"],
        "price": ["避免用短期促销透支品牌信任"],
        "comms": ["对近期争议做一次公开说明或改进汇报"],
        "validation": "品牌提及情感与脱粉类文本变化",
    },
    "其他": {
        "product": ["先小范围验证，再决定是否扩大"],
        "price": ["不做直接降价，优先调整规格或组合"],
        "comms": ["用原文证据校准对外表述"],
        "validation": "小范围试点 + 差评回看",
    },
}

TOPIC_PLAYBOOK = {
    "T18": {
        "product": ["按门店与批次复核配方、茶底和出品克重", "挑 2–3 家高差评门店做两周盲测"],
        "price": ["不直接降价，先看能否用规格或加料解决"],
        "comms": ["菜单标注茶底、糖度与建议饮用方式"],
        "validation": "盲测偏好度 + 同门店差评率变化",
    },
    "T14": {
        "product": ["挑呼声最高的 1–2 款做限时返场，先小范围试水"],
        "price": ["返场款不做大幅提价，避免消耗情怀"],
        "comms": ["提前公布返场城市、日期与限量规则"],
        "validation": "返场首周复购率 + 相关负面占比",
    },
    "T03": {
        "product": ["增加低糖/零卡糖档位，复核默认糖度"],
        "price": ["低糖选项不额外加价"],
        "comms": ["点单页标清各档甜度与推荐搭配"],
        "validation": "低糖档位点单占比 + 甜度类差评",
    },
    "T07": {
        "product": ["复核杯型与用料，先确认价格感知是否有依据"],
        "price": ["用套餐、第二杯优惠或会员价替代直接降价"],
        "comms": ["明示容量与主要原料，减少“不值”的感知"],
        "validation": "客单价、转化率与价格类差评占比",
    },
    "T10": {
        "product": ["复核杯型、出品克重与小料配比", "门店抽检是否存在不满杯"],
        "price": ["不加价的前提下恢复分量，或明示容量标准"],
        "comms": ["在菜单标注杯型容量"],
        "validation": "门店抽检 + 分量类差评占比",
    },
    "T12": {
        "product": ["评估低咖啡因 SKU 或无咖啡因替代"],
        "price": ["健康提示不额外收费"],
        "comms": ["标注咖啡因含量与建议饮用时间"],
        "validation": "失眠/心悸类差评占比",
    },
    "T16": {
        "product": ["按高峰时段复核排班、预制与点单流程"],
        "price": ["不建议用补贴掩盖服务问题"],
        "comms": ["统一门店话术与出餐进度提示"],
        "validation": "高峰出餐时长与门店评分",
    },
    "T05": {
        "product": ["评估奶基底、小料与原料升级，先做小范围替换测试"],
        "price": ["升级款可做小幅加价，但需明确差异"],
        "comms": ["在菜单说明原料升级点"],
        "validation": "升级款复购 + 口感类差评",
    },
    "T22": {
        "product": ["把配方与出品 SOP 固化为门店检查项", "按门店/时段拆分差异"],
        "price": ["品控问题不靠降价补偿"],
        "comms": ["对连续差评门店做公开整改说明"],
        "validation": "门店间口味差异与差评率",
    },
    "T08": {
        "product": ["高峰前预制、拆分点单与取餐动线"],
        "price": ["不建议用补贴掩盖出餐问题"],
        "comms": ["点单页给出预计出餐时间"],
        "validation": "高峰出餐时长与排队类差评",
    },
    "T01": {
        "product": ["增加甜度档位，复核默认糖度"],
        "price": ["甜度调整不额外加价"],
        "comms": ["点单页标清各档甜度"],
        "validation": "甜度档位使用分布",
    },
    "T09": {
        "product": ["复核奶基底与茶奶比例"],
        "price": ["优先用配方调整，不直接降价"],
        "comms": ["菜单标注奶基底类型"],
        "validation": "奶香类差评占比",
    },
}


@dataclass
class OpportunityCard:
    topic_id: str
    title: str
    aspect: str
    records: int
    docs: int
    share: float
    dissatisfaction: float
    score: float
    global_score: float
    specificity_pp: float
    peer_share: dict[str, float]
    evidence: pd.DataFrame
    trend: pd.DataFrame
    aspect_neg_rate: float | None
    summary: str
    product: list[str]
    price: list[str]
    comms: list[str]
    validation: str
    risk: str
    rank: int = 0


@dataclass
class OpportunityBundle:
    brand: str
    competitors: list[str] = field(default_factory=list)
    date_span: str = ""
    total_records: int = 0
    total_docs: int = 0
    cards: list[OpportunityCard] = field(default_factory=list)
    map_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    warning: str = ""


def _clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = " ".join(str(value).split())
    return "" if text.lower() in ("nan", "none") else text


def _prepare(doc_needs: pd.DataFrame, docs_sel: pd.DataFrame) -> pd.DataFrame:
    if doc_needs is None or doc_needs.empty or docs_sel is None or docs_sel.empty:
        return pd.DataFrame()
    cols = [c for c in ("doc_id", "brand_primary", "date", "month", "likes") if c in docs_sel.columns]
    merged = doc_needs.merge(docs_sel[cols], on="doc_id", how="inner")
    if merged.empty:
        return merged
    merged["date"] = pd.to_datetime(merged.get("date"), errors="coerce")
    merged["likes"] = pd.to_numeric(merged.get("likes", 0), errors="coerce").fillna(0)
    merged["sentence"] = merged.get("sentence", "").fillna("").astype(str)
    return merged


def _aspect_rates(sent: pd.DataFrame, docs_sel: pd.DataFrame, brand: str) -> dict[str, float]:
    if sent is None or sent.empty or "aspects" not in sent.columns:
        return {}
    ids = set(docs_sel.loc[docs_sel["brand_primary"] == brand, "doc_id"])
    sub = sent[sent["doc_id"].isin(ids)]
    if sub.empty:
        return {}
    counts: dict[str, list[int]] = {}
    for row in sub.itertuples(index=False):
        aspects = getattr(row, "aspects", "")
        labels = getattr(row, "aspect_sentiments", "")
        if pd.isna(aspects):
            continue
        aspect_list = [_clean(a) for a in str(aspects).split("|")]
        label_list = [] if pd.isna(labels) else [_clean(s) for s in str(labels).split("|")]
        for i, aspect in enumerate(aspect_list):
            if not aspect:
                continue
            counts.setdefault(aspect, [0, 0])
            counts[aspect][1] += 1
            if i < len(label_list) and label_list[i] == "neg":
                counts[aspect][0] += 1
    return {a: neg / total for a, (neg, total) in counts.items() if total}


def _summary(label: str, brand: str, share: float, diss: float, spec: float) -> str:
    if spec >= 3:
        lead = f"这是{brand}相对同业更突出的需求"
    elif spec <= -3:
        lead = f"「{label}」更像行业共性，{brand}并不比同业更突出"
    else:
        lead = f"「{label}」在{brand}与同业都较普遍"
    if diss >= 0.8 and spec <= -3:
        mood = "不满度高，属行业共同痛点，适合作为基础项跟进"
    elif diss >= 0.8 and spec >= 3:
        mood = "不满度高，且更突出，适合优先验证"
    elif diss >= 0.8:
        mood = "不满度高，适合优先验证"
    elif diss >= 0.5:
        mood = "不满度中等，可结合竞品动作判断"
    else:
        mood = "不满度不高，暂作观察"
    return f"{lead}：本品牌 {share:.1%} 的需求记录提到「{label}」，{mood}。"


def build(doc_needs: pd.DataFrame, need_topics: pd.DataFrame, opportunity: pd.DataFrame,
          docs_sel: pd.DataFrame, sent: pd.DataFrame, brand: str,
          competitors: list[str] | None = None, limit: int = 5) -> OpportunityBundle:
    competitors = [c for c in (competitors or []) if c and c != brand]
    merged = _prepare(doc_needs, docs_sel)
    if merged.empty:
        return OpportunityBundle(brand=brand, competitors=competitors,
                                 warning="当前筛选下没有可用的需求记录。")

    if need_topics is not None and not need_topics.empty and "topic_label" in need_topics.columns:
        labels = dict(zip(need_topics["topic_id"], need_topics["topic_label"]))
    else:
        labels = {}

    main = merged[merged["brand_primary"] == brand]
    if main.empty:
        return OpportunityBundle(brand=brand, competitors=competitors,
                                 warning=f"当前筛选下没有 {brand} 的需求记录。")

    diss = {}
    global_score = {}
    if opportunity is not None and not opportunity.empty:
        diss = {
            str(k): float(v) for k, v in zip(opportunity["topic_id"], opportunity["dissatisfaction"])
            if pd.notna(v)
        }
        global_score = {
            str(k): float(v) for k, v in zip(opportunity["topic_id"], opportunity["opportunity_score"])
            if pd.notna(v)
        }

    brands = [b for b in BRANDS if b in set(merged["brand_primary"].dropna())]
    brand_totals = merged.groupby("brand_primary").size().to_dict()
    topic_brand = merged.groupby(["topic_id", "brand_primary"]).size()

    def peer_share(topic_id: str, other: str) -> float:
        total = brand_totals.get(other, 0)
        return float(topic_brand.get((topic_id, other), 0)) / total if total else 0.0

    stats = main.groupby("topic_id").agg(records=("doc_id", "size"), docs=("doc_id", "nunique"))
    max_records = max(int(stats["records"].max()), 1)
    stats["share"] = stats["records"] / len(main)
    stats["diss"] = [diss.get(str(t), 0.5) for t in stats.index]
    stats["score"] = stats["records"] / max_records * stats["diss"]
    stats["specificity"] = [
        (row.share - sum(peer_share(str(t), b) for b in brands if b != brand)
         / max(len([b for b in brands if b != brand]), 1)) * 100
        for t, row in stats.iterrows()
    ]

    dates = merged["date"].dropna()
    span = f"{dates.min():%Y-%m-%d} → {dates.max():%Y-%m-%d}" if not dates.empty else "当前筛选"

    map_df = pd.DataFrame([
        {
            "topic_id": str(t),
            "label": labels.get(str(t), str(t)),
            "share_pct": row.share * 100,
            "dissatisfaction": row.diss,
            "records": int(row.records),
            "specificity_pp": row.specificity,
            "score": float(row.score),
        }
        for t, row in stats.iterrows()
    ]).sort_values(["score", "records"], ascending=False)

    candidates = stats[stats["records"] >= 2]
    if len(candidates) < 3:
        candidates = stats[stats["records"] >= 1]
    candidates = candidates.sort_values(["score", "records"], ascending=False).head(limit)

    rates = _aspect_rates(sent, docs_sel, brand)
    ranks = {str(t): i for i, t in enumerate(map_df["topic_id"], start=1)}
    cards = []
    for topic_id, row in candidates.iterrows():
        topic_id = str(topic_id)
        aspect = TOPIC_ASPECT.get(topic_id, "其他")
        playbook = TOPIC_PLAYBOOK.get(topic_id, ASPECT_PLAYBOOK.get(aspect, ASPECT_PLAYBOOK["其他"]))
        rows = main[main["topic_id"] == topic_id].copy()
        evidence = (
            rows.sort_values(["likes", "date"], ascending=[False, False])
            .drop_duplicates("sentence")
            .head(3)
        )
        trend = (
            rows.dropna(subset=["month"]).groupby("month").size().reset_index(name="records")
            .sort_values("month") if "month" in rows.columns else pd.DataFrame()
        )
        aspect_rate = rates.get(aspect)
        records = int(row.records)
        if records < 5:
            risk = f"样本只有 {records} 条需求记录，只作方向参考，不宜外推。"
        elif aspect_rate is not None and aspect_rate >= 0.5:
            risk = f"{brand}「{aspect}」方面负面率 {aspect_rate:.1%}，说明不只是个别声音。"
        else:
            risk = "需求记录来自标注样本，不代表全部用户；立项前需用更大样本验证。"

        cards.append(OpportunityCard(
            topic_id=topic_id,
            title=labels.get(topic_id, topic_id),
            aspect=aspect,
            records=records,
            docs=int(row.docs),
            share=float(row.share),
            dissatisfaction=float(row.diss),
            score=float(row.score),
            global_score=float(global_score.get(topic_id, 0.0)),
            specificity_pp=float(row.specificity),
            peer_share={b: peer_share(topic_id, b) for b in brands},
            evidence=evidence[["doc_id", "date", "need_type", "sentence", "likes"]]
            if not evidence.empty else pd.DataFrame(),
            trend=trend,
            aspect_neg_rate=aspect_rate,
            summary=_summary(labels.get(topic_id, topic_id), brand, float(row.share),
                              float(row.diss), float(row.specificity)),
            product=list(playbook.get("product", [])),
            price=list(playbook.get("price", [])),
            comms=list(playbook.get("comms", [])),
            validation=str(playbook.get("validation", "")),
            risk=risk,
            rank=ranks.get(topic_id, 0),
        ))

    warning = ""
    if len(cards) < 3:
        warning = f"当前范围内 {brand} 只有 {len(cards)} 个可成卡的需求主题，机会包偏薄，建议放宽时间或品类。"

    return OpportunityBundle(
        brand=brand,
        competitors=competitors,
        date_span=span,
        total_records=len(main),
        total_docs=int(main["doc_id"].nunique()),
        cards=cards,
        map_df=map_df,
        warning=warning,
    )


def to_markdown(bundle: OpportunityBundle) -> str:
    lines = [
        f"# {bundle.brand} · 新品机会包",
        "",
        f"- 数据范围：{bundle.date_span}",
        f"- 需求记录：{bundle.total_records} 条，覆盖 {bundle.total_docs} 篇文档",
        f"- 对比品牌：{'、'.join(bundle.competitors) if bundle.competitors else '未选择'}",
        "- 排序口径：本品牌机会分 = 需求频次（品牌内归一）× 不满度，只用于排序",
        "",
    ]
    if bundle.warning:
        lines += [f"> 注意：{bundle.warning}", ""]
    if not bundle.cards:
        lines += ["当前范围没有可生成的机会卡。", ""]
        return "\n".join(lines)

    if not bundle.map_df.empty:
        lines += ["## 机会地图", "", "| 主题 | 方面 | 需求占比 | 不满度 | 同业差 pp | 记录数 |",
                  "| --- | --- | ---: | ---: | ---: | ---: |"]
        for row in bundle.map_df.itertuples(index=False):
            lines.append(
                f"| {row.label} | {TOPIC_ASPECT.get(str(row.topic_id), '其他')} | "
                f"{row.share_pct:.1f}% | {row.dissatisfaction:.2f} | "
                f"{row.specificity_pp:+.1f} | {int(row.records)} |"
            )
        lines.append("")

    lines += ["## 机会卡", ""]
    for i, card in enumerate(bundle.cards, start=1):
        lines += [
            f"### {card.rank or i:02d} · {card.title}（{card.aspect}）",
            "",
            card.summary,
            "",
            f"- 需求占比：{card.share:.1%}；记录 / 文档：{card.records} / {card.docs}",
            f"- 不满度：{card.dissatisfaction:.2f}；同业差：{card.specificity_pp:+.1f} pp",
            f"- 同业分布：" + "、".join(
                f"{b} {s:.1%}" for b, s in card.peer_share.items()
            ),
        ]
        if card.aspect_neg_rate is not None:
            lines.append(f"- {card.aspect}方面负面率：{card.aspect_neg_rate:.1%}")
        lines += ["", "**原文证据**", ""]
        for ev in card.evidence.itertuples(index=False):
            day = pd.Timestamp(ev.date).strftime("%Y-%m-%d") if pd.notna(ev.date) else "日期未知"
            text = " ".join(str(ev.sentence).split())
            lines.append(f"- {text}（{day}，赞 {int(ev.likes)}，`{ev.doc_id}`）")
        lines += ["", "**建议方向**", ""]
        for item in card.product:
            lines.append(f"- 产品：{item}")
        for item in card.price:
            lines.append(f"- 价格：{item}")
        for item in card.comms:
            lines.append(f"- 沟通：{item}")
        lines += ["", f"**验证方式**：{card.validation}", "", f"**边界**：{card.risk}", ""]
    lines += [
        "> 说明：本机会包由需求主题、竞品分布与方面口碑合成，只用于方向判断；"
        "样本与规则都存在误差，立项前请回看原文并做小范围验证。",
        "",
    ]
    return "\n".join(lines)