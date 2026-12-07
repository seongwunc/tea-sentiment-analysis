"""差评归因页面：问题清单、证据、竞品对照与派单卡。"""

from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import streamlit as st

from modules import issue_miner

_CSS = """
<style>
.issue-hero{
  background:
    radial-gradient(circle at 88% 8%, rgba(168,237,189,.16), transparent 30%),
    linear-gradient(135deg,#163b2e 0%,#1b4a38 62%,#163b2e 100%);
  color:#f4f6ef;border-radius:19px;padding:27px 32px 23px;margin:2px 0 18px;
  position:relative;overflow:hidden;box-shadow:0 12px 30px rgba(22,59,46,.12);
}
.issue-hero::after{content:"";position:absolute;right:-50px;top:-70px;width:230px;height:230px;
  border:1px solid rgba(168,237,189,.16);border-radius:50%}
.issue-kicker{font-size:10.5px;letter-spacing:.22em;color:#a8edbd;font-weight:700;
  display:flex;align-items:center;gap:10px}
.issue-kicker::before{content:"";width:24px;height:1px;background:#a8edbd;display:inline-block}
.issue-hero h2{font-family:"Noto Serif SC","Songti SC",serif;font-size:31px;line-height:1.28;
  margin:9px 0 7px;font-weight:600;color:#fffefa}
.issue-hero p{max-width:780px;margin:0;color:rgba(244,246,239,.78);font-size:13.5px;line-height:1.75}
.issue-meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:17px}
.issue-meta span{font-size:11.5px;color:rgba(244,246,239,.72);border:1px solid rgba(226,239,228,.18);
  border-radius:999px;padding:4px 11px;background:rgba(255,255,255,.04)}
.issue-flow{display:flex;flex-wrap:wrap;gap:0;margin-top:18px;border-top:1px solid rgba(226,239,228,.16);padding-top:13px}
.issue-flow span{font-size:11.5px;color:rgba(244,246,239,.62);padding-right:24px;position:relative}
.issue-flow span:not(:last-child)::after{content:"→";position:absolute;right:8px;color:rgba(168,237,189,.55)}
.issue-flow b{color:#dff3e3;font-weight:600;margin-right:4px}
.issue-kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:4px 0 20px}
.issue-kpi{background:#fffefa;border:1px solid #dce5dd;border-radius:13px;padding:13px 15px 12px;
  box-shadow:0 3px 10px rgba(22,59,46,.035)}
.issue-kpi span{display:block;font-size:10.5px;letter-spacing:.08em;color:#7b8a7f;font-weight:600}
.issue-kpi b{display:block;font-family:"Noto Serif SC","Songti SC",serif;font-size:23px;color:#163b2e;
  line-height:1.25;margin-top:7px;white-space:nowrap}
.issue-kpi em{display:block;font-style:normal;font-size:11.5px;color:#8b968d;margin-top:5px}
.issue-kpi em.bad{color:#b23c2e}
.issue-sec-head{margin:26px 0 12px;padding-bottom:9px;border-bottom:1px solid #dce5dd}
.issue-sec-head span{font-size:10.5px;font-weight:700;letter-spacing:.16em;color:#1e6749}
.issue-sec-head h3{font-family:"Noto Serif SC","Songti SC",serif;font-size:20px;color:#163b2e;margin:4px 0 3px}
.issue-sec-head p{margin:0;color:#7b8a7f;font-size:12px;line-height:1.6}
.issue-detail{background:#fffefa;border:1px solid #dce5dd;border-radius:15px;padding:20px 22px;margin:10px 0 14px;
  box-shadow:0 5px 16px rgba(22,59,46,.04)}
.issue-detail-top{display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap}
.issue-detail-top h3{font-family:"Noto Serif SC","Songti SC",serif;font-size:23px;color:#163b2e;margin:0}
.issue-sev{font-size:11px;border-radius:999px;padding:3px 10px;font-weight:700;white-space:nowrap}
.issue-sev.high{background:#f6ddd7;color:#9d2f23}
.issue-sev.mid{background:#f6e8c9;color:#8a5d12}
.issue-sev.low{background:#e2efe4;color:#1e6749}
.issue-detail-top .issue-owner{margin-left:auto;font-size:12px;color:#8b968d;padding-top:7px}
.issue-detail p{margin:10px 0 0;color:#46564a;font-size:13px;line-height:1.75}
.issue-detail-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:15px}
.issue-detail-grid div{background:#f4f6ef;border-radius:10px;padding:10px 12px}
.issue-detail-grid span{display:block;font-size:10.5px;color:#7b8a7f;letter-spacing:.04em}
.issue-detail-grid b{display:block;font-size:17px;color:#163b2e;margin-top:4px;font-variant-numeric:tabular-nums}
.issue-evidence{background:#fffefa;border:1px solid #e2e9e2;border-left:3px solid #b8cdbb;border-radius:10px;
  padding:11px 14px;margin:8px 0}
.issue-evidence-meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:11px;color:#7b8a7f}
.issue-evidence-meta b{color:#1e6749;font-weight:700;letter-spacing:.06em}
.issue-evidence p{margin:7px 0 4px;color:#2f3b33;font-size:13px;line-height:1.7}
.issue-evidence-id{font-size:10.5px;color:#a5ada6;font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.issue-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.issue-chips span{font-size:11.5px;color:#2f4a38;background:#edf4ec;border:1px solid #dce5dd;
  border-radius:999px;padding:3px 9px}
.issue-action{background:#163b2e;color:#f4f6ef;border-radius:14px;padding:18px 20px;margin:14px 0 8px}
.issue-action span{font-size:10.5px;letter-spacing:.16em;font-weight:700;color:#a8edbd}
.issue-action h3{font-family:"Noto Serif SC","Songti SC",serif;font-size:18px;margin:7px 0 5px;color:#fffefa}
.issue-action p{margin:0;color:rgba(244,246,239,.82);font-size:13px;line-height:1.7}
.issue-note{background:#f4f6ef;border:1px solid #dce5dd;border-radius:12px;padding:14px 16px;
  color:#46564a;font-size:12.5px;line-height:1.75}
.issue-empty{background:#fffefa;border:1px solid #dce5dd;border-radius:14px;padding:22px 24px;margin:10px 0 16px}
.issue-empty h3{font-family:"Noto Serif SC","Songti SC",serif;color:#163b2e;margin:0 0 6px;font-size:20px}
.issue-empty p{color:#7b8a7f;font-size:13px;line-height:1.7;margin:0}
</style>
"""


def _label(row) -> str:
    sev = "高" if row.severity >= 3 else "中" if row.severity == 2 else "低"
    return f"{sev}｜{row.label}｜{int(row.mentions)} 句"


def _clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "未知"
    text = str(value).strip()
    return "未知" if text in ("", "nan", "None") else text


def _chips(items) -> str:
    return "".join(f"<span>{html.escape(str(k))} · {v}</span>" for k, v in items)


def _kpi_html(bundle: issue_miner.IssueBundle) -> str:
    k = issue_miner.kpis(bundle)
    top = html.escape(k["top"]) if k["top"] else "暂无"
    return f"""
<div class="issue-kpis">
  <div class="issue-kpi"><span>负面文档</span><b>{k['negative_docs']:,}</b><em>当前筛选范围内</em></div>
  <div class="issue-kpi"><span>可归因问题句</span><b>{k['sentences']:,}</b><em>已命中问题模式</em></div>
  <div class="issue-kpi"><span>问题类型</span><b>{k['issues']}</b><em>按方面 + 关键词归并</em></div>
  <div class="issue-kpi"><span>高严重度</span><b>{k['high']}</b><em class="bad">食安 / 品控 / 宣传</em></div>
  <div class="issue-kpi"><span>当前最突出</span><b style="font-size:16px;white-space:normal">{top}</b><em>按影响分排序</em></div>
</div>
"""


def _trend_chart(bundle: issue_miner.IssueBundle, key: str):
    detail = bundle.details.get(key)
    if not detail or detail["trend"].empty:
        return
    df = detail["trend"].copy()
    df["mentions"] = pd.to_numeric(df["mentions"], errors="coerce").fillna(0)
    fig = px.line(df, x="month", y="mentions", markers=True)
    fig.update_traces(line=dict(color="#1e6749", width=2.4), marker=dict(size=5, color="#1e6749"))
    fig.update_layout(
        height=250, margin=dict(l=8, r=8, t=16, b=8),
        paper_bgcolor="#fffefa", plot_bgcolor="#f4f6ef",
        font=dict(family="Noto Sans SC", color="#46564a", size=11),
        xaxis_title="", yaxis_title="问题句", showlegend=False,
    )
    fig.update_xaxes(
        showgrid=False, type="category",
        tickmode="array", tickvals=df["month"].tolist(), ticktext=df["month"].tolist(),
    )
    fig.update_yaxes(gridcolor="#dfe8df", zeroline=False)
    st.plotly_chart(fig, width="stretch", key=f"issue_trend_{key}")


def render(docs_sel: pd.DataFrame, sent: pd.DataFrame, brand: str, competitors=None) -> None:
    competitors = list(competitors or [])
    st.html(_CSS)
    bundle = issue_miner.analyze(docs_sel, sent, brand, competitors)

    dates = pd.to_datetime(docs_sel["date"], errors="coerce").dropna() if "date" in docs_sel.columns else pd.Series(dtype="datetime64[ns]")
    span = f"{dates.min():%Y-%m-%d} → {dates.max():%Y-%m-%d}" if not dates.empty else "当前筛选"
    st.html(f"""
<div class="issue-hero">
  <div class="issue-kicker">VOC ISSUE DESK · 差评归因</div>
  <h2>{html.escape(brand)} · 差评工单台</h2>
  <p>把散落在笔记和评论里的负面原声拆成问题句，按方面与关键词归并，再用提及量、严重度和竞品对照排出可派单的清单。不是实时监控，是对当前筛选范围的一次批量归因。</p>
  <div class="issue-meta"><span>数据范围 {span}</span><span>竞品 {html.escape('、'.join(competitors)) if competitors else '未选择'}</span><span>口径 仅负面文档</span></div>
  <div class="issue-flow"><span><b>01</b>拆句</span><span><b>02</b>归并</span><span><b>03</b>定级</span><span><b>04</b>派单</span></div>
</div>
""")
    st.html(_kpi_html(bundle))

    if bundle.warning:
        st.caption(bundle.warning)

    if bundle.issues is None or bundle.issues.empty:
        st.html("""
<div class="issue-empty">
  <h3>当前范围没有可归因的负面问题</h3>
  <p>可能是筛选范围内没有负面文档，或负面文本没有命中问题模式。可以放宽时间、品类或品牌筛选后再看。</p>
</div>
""")
        return

    aspects = ["全部"] + [a for a in issue_miner.ASPECT_ORDER if (bundle.issues["aspect"].astype(str) == a).any()]
    c1, c2 = st.columns([1, 1.2])
    with c1:
        aspect = st.radio("问题方面", aspects, horizontal=True, key="issue_aspect_filter")
    with c2:
        sort_options = ["影响分", "提及数", "涉及文档"] + (["竞品差"] if competitors else [])
    sort_label = st.radio("排序", sort_options, horizontal=True, key="issue_sort")
    view = bundle.issues.copy()
    if aspect != "全部":
        view = view[view["aspect"].astype(str) == aspect]
    sort_col = {"影响分": "score", "提及数": "mentions", "涉及文档": "docs", "竞品差": "vs_peer"}[sort_label]
    view = view.sort_values(sort_col, ascending=False).reset_index(drop=True)
    if view.empty:
        st.info("这个方面下没有可展示的问题。")
        return

    left, right = st.columns([1.55, 1], gap="large")
    with left:
        st.markdown("### 问题清单")
        st.caption("按影响分排序：问题句数 × 严重度权重。一个问题句可以同时命中多个问题。")
        top = view.head(10).sort_values("mentions")
        fig = px.bar(
            top, x="mentions", y="label", orientation="h", text="mentions",
            color="severity", color_continuous_scale=["#cfe3d2", "#d4a84a", "#b23c2e"],
            hover_data={"docs": True, "share": ":.1%", "vs_peer": ":.1f", "severity": False},
        )
        fig.update_layout(
            height=max(300, 34 * len(top)),
            margin=dict(l=8, r=18, t=8, b=8),
            paper_bgcolor="#fffefa", plot_bgcolor="#f4f6ef",
            font=dict(family="Noto Sans SC", color="#46564a", size=11),
            coloraxis_showscale=False,
            xaxis_title="问题句数", yaxis_title="",
        )
        fig.update_xaxes(gridcolor="#dfe8df", zeroline=False)
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(fig, width="stretch")
    with right:
        st.markdown("### 怎么读这张清单")
        st.html("""
<div class="issue-note">
<p><b>影响分</b> = 问题句数 × 严重度权重。它回答“先处理什么”，不是统计显著性。</p>
<p><b>占比</b> = 涉及该问题的文档数 / 当前品牌负面文档数。同一句可命中多个问题，所以各问题占比相加可能超过 100%。</p>
<p><b>竞品差</b> = 主品牌该问题占比 − 其余竞品平均占比。正数表示主品牌更突出，负数表示更像行业共性。</p>
</div>
""")

    st.markdown('<div class="issue-sec-head"><span>ISSUE LIST</span><h3>选择一个问题，查看证据与派单卡</h3><p>原句保留，不做二次改写；处置前请人工复核。</p></div>', unsafe_allow_html=True)

    keys = view["key"].tolist()
    if st.session_state.get("issue_key") not in keys:
        st.session_state["issue_key"] = keys[0]
    picked = st.pills(
        "选择问题",
        options=keys,
        format_func=lambda k: _label(view[view["key"] == k].iloc[0]),
        selection_mode="single",
        default=st.session_state["issue_key"],
        key="issue_pick",
    )
    if picked:
        st.session_state["issue_key"] = picked
    key = st.session_state["issue_key"]
    row = bundle.issues[bundle.issues["key"] == key].iloc[0]
    detail = bundle.details[key]
    sev_class = "high" if row["severity"] >= 3 else "mid" if row["severity"] == 2 else "low"
    sev_text = "高严重度" if row["severity"] >= 3 else "中严重度" if row["severity"] == 2 else "低严重度"

    peer_txt = f"{row['vs_peer']:+.1f} pp" if competitors else "未选竞品"
    st.html(f"""
<div class="issue-detail">
  <div class="issue-detail-top">
    <h3>{html.escape(str(row['label']))}</h3>
    <span class="issue-sev {sev_class}">{sev_text}</span>
    <span class="issue-owner">建议牵头：{html.escape(str(row['owner']))}</span>
  </div>
  <p>{html.escape(brand)} 的负面文档中，有 <b>{row['share']:.1%}</b> 提到「{html.escape(str(row['label']))}」；
  共 <b>{int(row['mentions'])}</b> 个问题句，涉及 <b>{int(row['docs'])}</b> 篇文档。方面：{html.escape(str(row['aspect']))}；
  与同业差 <b>{peer_txt}</b>。</p>
  <div class="issue-detail-grid">
    <div><span>问题句</span><b>{int(row['mentions'])}</b></div>
    <div><span>涉及负面文档</span><b>{int(row['docs'])}</b></div>
    <div><span>占负面文档</span><b>{row['share']:.1%}</b></div>
    <div><span>相关点赞</span><b>{int(row['likes']):,}</b></div>
  </div>
</div>
""")

    ev_col, side_col = st.columns([1.55, 1], gap="large")
    with ev_col:
        st.markdown("**原文证据**")
        for ev in detail["examples"].itertuples(index=False):
            date = pd.Timestamp(ev.date).strftime("%Y-%m-%d") if pd.notna(ev.date) else "日期未知"
            region = _clean(ev.region)
            products = _clean(ev.products)
            meta = f"{date} · {region}"
            if products != "未知":
                meta += f" · {products}"
            st.html(f"""
<div class="issue-evidence">
  <div class="issue-evidence-meta"><b>原声</b><span>{html.escape(meta)}</span><span>赞 {int(ev.likes):,}</span></div>
  <p>{html.escape(str(ev.text))}</p>
  <div class="issue-evidence-id">{html.escape(str(ev.doc_id))}</div>
</div>
""")
        if detail["keywords"]:
            st.markdown("**高频词**")
            st.html(f'<div class="issue-chips">{"".join(f"<span>{html.escape(k)}</span>" for k in detail["keywords"])}</div>')
    with side_col:
        st.markdown("**分布**")
        dist = []
        if detail["products"]:
            dist.append(("相关商品", _chips(detail["products"])))
        if detail["regions"]:
            dist.append(("相关地区", _chips(detail["regions"])))
        if detail["categories"]:
            dist.append(("相关品类", _chips(detail["categories"])))
        if dist:
            for label, chips in dist:
                st.caption(label)
                st.html(f'<div class="issue-chips">{chips}</div>')
        else:
            st.caption("当前问题没有可用的商品/地区分布。")

        st.markdown("**竞品对照**")
        comp = detail["competitors"].copy()
        if comp.empty:
            st.caption("未选择竞品。")
        else:
            comp["share"] = (comp["share"] * 100).round(1)
            if "diff_pp" in comp.columns:
                comp["diff_pp"] = comp["diff_pp"].round(1)
            comp = comp.rename(columns={
                "brand": "品牌", "negative_docs": "负面文档", "issue_docs": "涉及问题",
                "share": "占负面 %", "diff_pp": "与同业差 pp",
            })
            st.dataframe(comp, hide_index=True, width="stretch")
            st.caption("与同业差 = 该品牌占比 − 其余品牌平均；正数表示更突出。")

    st.markdown("**时间趋势**")
    _trend_chart(bundle, key)

    st.html(f"""
<div class="issue-action">
  <span>ACTION · 建议动作</span>
  <h3>{html.escape(str(row['owner']))}</h3>
  <p>{html.escape(str(row['action']))}</p>
</div>
""")

    d1, d2, d3 = st.columns([1, 1, 1.2])
    with d1:
        st.download_button(
            "下载这张工单",
            data=issue_miner.issue_markdown(bundle, key).encode("utf-8"),
            file_name=f"{brand}_差评工单_{row['label']}.md",
            mime="text/markdown",
            icon=":material/download:",
        )
    with d2:
        csv = bundle.issues[[
            "label", "aspect", "severity", "mentions", "docs", "share", "vs_peer", "likes", "owner", "action"
        ]].rename(columns={
            "label": "问题", "aspect": "方面", "severity": "严重度", "mentions": "问题句",
            "docs": "涉及文档", "share": "占负面", "vs_peer": "竞品差 pp",
            "likes": "相关点赞", "owner": "建议牵头", "action": "建议动作",
        })
        st.download_button(
            "导出问题清单 CSV",
            data=csv.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{brand}_差评问题清单.csv",
            mime="text/csv",
            icon=":material/table_view:",
        )
    with d3:
        st.download_button(
            "下载全部工单",
            data=issue_miner.bundle_markdown(bundle).encode("utf-8"),
            file_name=f"{brand}_差评工单.md",
            mime="text/markdown",
            icon=":material/description:",
        )

    with st.expander("方法与口径"):
        st.markdown(
            "1. 只取 `doc_sentiment.csv` 中情感为负面的文档，不重新判断情感。\n"
            "2. 按中文标点拆句，每句匹配一个或多个问题模式；一句可命中多个问题，因此问题句合计可多于总问题句数。\n"
            "3. 占比分母是当前品牌在当前筛选下的负面文档数，不是全部文档数。\n"
            "4. 竞品对照用同一时间/品类筛选下的负面文档，比较各品牌“该问题文档 / 该品牌负面文档”。\n"
            "5. 问题类型是方面标签与关键词规则的归并，存在误判；处置前必须回看原文。\n"
            "6. 这是相关性归因，不是因果判断；不能据此认定某条评论导致销量或口碑变化。"
        )