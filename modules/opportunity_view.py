"""新品机会包页面：机会地图、机会卡与导出。"""

from __future__ import annotations

import html
import math

import pandas as pd
import plotly.express as px
import streamlit as st

from modules import opportunity_miner

_CSS = """
<style>
.opp-cover{
  background:
    radial-gradient(circle at 92% 6%, rgba(168,237,189,.16), transparent 32%),
    linear-gradient(135deg,#163b2e 0%,#1b4a38 62%,#163b2e 100%);
  color:#f4f6ef;border-radius:17px;padding:22px 26px 19px;margin:2px 0 16px;
  position:relative;overflow:hidden;
}
.opp-cover::after{content:"";position:absolute;right:-46px;top:-64px;width:210px;height:210px;
  border:1px solid rgba(168,237,189,.16);border-radius:50%}
.opp-kicker{font-size:10px;letter-spacing:.22em;color:#a8edbd;font-weight:700}
.opp-cover h2{font-family:"Noto Serif SC","Songti SC",serif;font-size:26px;line-height:1.3;
  margin:8px 0 6px;font-weight:600;color:#fffefa}
.opp-cover p{max-width:700px;margin:0;color:rgba(244,246,239,.78);font-size:12.5px;line-height:1.72}
.opp-meta{display:flex;flex-wrap:wrap;gap:7px;margin-top:14px}
.opp-meta span{font-size:11px;color:rgba(244,246,239,.72);border:1px solid rgba(226,239,228,.18);
  border-radius:999px;padding:3px 10px;background:rgba(255,255,255,.04)}
.opp-sec{margin:22px 0 10px;padding-bottom:8px;border-bottom:1px solid #dce5dd}
.opp-sec span{font-size:10px;font-weight:700;letter-spacing:.16em;color:#1e6749}
.opp-sec h3{font-family:"Noto Serif SC","Songti SC",serif;font-size:19px;color:#163b2e;margin:3px 0 2px}
.opp-sec p{margin:0;color:#7b8a7f;font-size:11.5px;line-height:1.6}
.opp-card{background:#fffefa;border:1px solid #dce5dd;border-radius:14px;padding:17px 19px 15px;
  margin:0 0 12px;box-shadow:0 4px 14px rgba(22,59,46,.04)}
.opp-card-top{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.opp-no{font-family:"Noto Serif SC",serif;font-size:13px;color:#a8b5aa;letter-spacing:.08em}
.opp-card-top h3{font-family:"Noto Serif SC","Songti SC",serif;font-size:20px;color:#163b2e;margin:0}
.opp-tag{font-size:10.5px;color:#1e6749;background:#e2efe4;border-radius:999px;padding:2px 9px;font-weight:700}
.opp-summary{margin:9px 0 0;color:#46564a;font-size:13px;line-height:1.72}
.opp-metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-top:12px}
.opp-metrics div{background:#f4f6ef;border-radius:9px;padding:8px 10px}
.opp-metrics span{display:block;font-size:10px;color:#7b8a7f;letter-spacing:.03em}
.opp-metrics b{display:block;font-size:16px;color:#163b2e;margin-top:3px;font-variant-numeric:tabular-nums}
.opp-metrics b.pos{color:#b23c2e}
.opp-metrics b.neg{color:#1e6749}
.opp-sub{font-size:10.5px;font-weight:700;letter-spacing:.12em;color:#7b8a7f;margin:13px 0 6px}
.opp-quote{margin:0 0 6px;padding:8px 11px;background:#fbfcf8;border-left:2px solid #b8cdbb;border-radius:0 8px 8px 0}
.opp-quote p{margin:0;color:#2f3b33;font-size:12px;line-height:1.65}
.opp-quote cite{display:block;margin-top:4px;color:#a5ada6;font-size:10px;font-style:normal}
.opp-play{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin-top:4px}
.opp-play div{background:#f7f9f3;border:1px solid #e4ebe3;border-radius:9px;padding:9px 11px}
.opp-play span{display:block;font-size:10px;font-weight:700;letter-spacing:.08em;color:#1e6749;margin-bottom:4px}
.opp-play p{margin:0;color:#46564a;font-size:11.5px;line-height:1.62}
.opp-foot{margin-top:11px;padding-top:9px;border-top:1px dashed #e2e9e2;color:#7b8a7f;font-size:11px;line-height:1.65}
.opp-foot b{color:#46564a}
.opp-peer{display:flex;flex-wrap:wrap;gap:5px;margin-top:3px}
.opp-peer span{font-size:10.5px;color:#2f4a38;background:#edf4ec;border:1px solid #dce5dd;border-radius:999px;padding:2px 8px}
.opp-map-legend{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-top:10px}
.opp-map-row{display:flex;align-items:baseline;gap:7px;background:#fffefa;border:1px solid #e2e9e2;border-radius:8px;padding:6px 9px}
.opp-map-row b{font-family:"Noto Serif SC",serif;font-size:10.5px;color:#1e6749}
.opp-map-row span{font-size:11.5px;font-weight:700;color:#163b2e;white-space:nowrap}
.opp-map-row em{margin-left:auto;font-style:normal;font-size:10.5px;color:#7b8a7f;white-space:nowrap}
.opp-map-row em.pos{color:#b23c2e}
.opp-map-row em.neg{color:#1e6749}
.opp-empty{background:#fffefa;border:1px solid #dce5dd;border-radius:14px;padding:20px 22px}
.opp-empty h3{font-family:"Noto Serif SC",serif;color:#163b2e;margin:0 0 5px;font-size:19px}
.opp-empty p{color:#7b8a7f;font-size:12.5px;line-height:1.7;margin:0}
/* 导出 HTML 的容器 */
.opp-doc{background:#f4f6ef;padding:34px 20px 50px}
.opp-doc .opp-wrap{max-width:960px;margin:0 auto}
.opp-doc .opp-cards{display:grid;grid-template-columns:1fr;gap:12px}
.opp-doc footer{margin-top:20px;color:#7b8a7f;font-size:11px;line-height:1.7;text-align:center}
</style>
"""


def _esc(value) -> str:
    return html.escape("" if value is None else str(value))


def _clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "未知"
    text = str(value).strip()
    return "未知" if text in ("", "nan", "None") else text


def _pp(value: float) -> tuple[str, str]:
    cls = "pos" if value >= 0 else "neg"
    return f"{value:+.1f} pp", cls


def _peer_chips(card: opportunity_miner.OpportunityCard) -> str:
    return "".join(
        f"<span>{_esc(b)} {s:.1%}</span>" for b, s in card.peer_share.items()
    )


def _evidence_html(card: opportunity_miner.OpportunityCard) -> str:
    if card.evidence is None or card.evidence.empty:
        return '<p class="opp-foot">当前主题没有可展示的原句。</p>'
    parts = []
    for ev in card.evidence.itertuples(index=False):
        day = pd.Timestamp(ev.date).strftime("%Y-%m-%d") if pd.notna(ev.date) else "日期未知"
        text = " ".join(str(ev.sentence).split())
        parts.append(
            f'<blockquote class="opp-quote"><p>{_esc(text)}</p>'
            f'<cite>{_esc(day)} · 赞 {int(ev.likes)} · {_esc(ev.doc_id)}</cite></blockquote>'
        )
    return "".join(parts)


def _playbook_html(card: opportunity_miner.OpportunityCard) -> str:
    blocks = []
    for label, items in (("产品", card.product), ("价格", card.price), ("沟通", card.comms)):
        if not items:
            continue
        text = "；".join(_esc(i) for i in items)
        blocks.append(f'<div><span>{label}</span><p>{text}</p></div>')
    return f'<div class="opp-play">{"".join(blocks)}</div>' if blocks else ""


def _card_html(card: opportunity_miner.OpportunityCard, index: int) -> str:
    pp_text, pp_cls = _pp(card.specificity_pp)
    number = card.rank or index
    aspect_rate = (
        f"<b>{card.aspect}方面负面率</b> {card.aspect_neg_rate:.1%} · "
        if card.aspect_neg_rate is not None else ""
    )
    return f"""
<article class="opp-card">
  <div class="opp-card-top">
    <span class="opp-no">{number:02d}</span>
    <h3>{_esc(card.title)}</h3>
    <span class="opp-tag">{_esc(card.aspect)}</span>
  </div>
  <p class="opp-summary">{_esc(card.summary)}</p>
  <div class="opp-metrics">
    <div><span>需求占比</span><b>{card.share:.1%}</b></div>
    <div><span>不满度</span><b>{card.dissatisfaction:.2f}</b></div>
    <div><span>同业差</span><b class="{pp_cls}">{pp_text}</b></div>
    <div><span>记录 / 文档</span><b>{card.records} / {card.docs}</b></div>
  </div>
  <div class="opp-sub">同业分布</div>
  <div class="opp-peer">{_peer_chips(card)}</div>
  <div class="opp-sub">原文证据</div>
  {_evidence_html(card)}
  <div class="opp-sub">建议方向</div>
  {_playbook_html(card)}
  <div class="opp-foot">
    {aspect_rate}<b>验证</b> {_esc(card.validation)}<br>
    <b>边界</b> {_esc(card.risk)}
  </div>
</article>
"""


def _cover_html(bundle: opportunity_miner.OpportunityBundle) -> str:
    return f"""
<div class="opp-cover">
  <div class="opp-kicker">OPPORTUNITY DECK · 新品机会包</div>
  <h2>{_esc(bundle.brand)} · 从差评里长出来的产品机会</h2>
  <p>把当前筛选下的需求句按主题归并，再叠加竞品分布和方面口碑，输出可以拿去立项讨论的机会卡。数据是静态的，不追实时，只回答“下一款做什么”。</p>
  <div class="opp-meta">
    <span>数据范围 {_esc(bundle.date_span)}</span>
    <span>需求记录 {bundle.total_records} 条</span>
    <span>覆盖 {bundle.total_docs} 篇文档</span>
    <span>机会卡 {len(bundle.cards)} 张</span>
  </div>
</div>
"""


def _map_figure(bundle: opportunity_miner.OpportunityBundle):
    df = bundle.map_df.copy()
    if df.empty:
        return None
    df = df.reset_index(drop=True)
    df["idx"] = [f"{i:02d}" for i in range(1, len(df) + 1)]
    fig = px.scatter(
        df,
        x="share_pct",
        y="dissatisfaction",
        size="records",
        color="specificity_pp",
        text="idx",
        hover_name="label",
        hover_data={"records": True, "specificity_pp": ":.1f", "share_pct": ":.1f", "idx": False},
        color_continuous_scale=[[0, "#1e6749"], [0.5, "#c9d6c9"], [1, "#b23c2e"]],
        color_continuous_midpoint=0,
        size_max=46,
    )
    fig.update_traces(textposition="middle center", textfont=dict(size=10, color="#fffefa"))
    x_mid = float(df["share_pct"].median())
    y_mid = 0.6
    fig.add_vline(x=x_mid, line_width=1, line_dash="dot", line_color="#b9c8bb")
    fig.add_hline(y=y_mid, line_width=1, line_dash="dot", line_color="#b9c8bb")
    fig.add_annotation(x=0.995, y=1.0, xref="paper", yref="paper", text="优先做", showarrow=False,
                       font=dict(size=10, color="#b23c2e"), xanchor="right", yanchor="bottom", yshift=6)
    fig.add_annotation(x=0.995, y=0.02, xref="paper", yref="paper", text="维持 / 规模化", showarrow=False,
                       font=dict(size=10, color="#7b8a7f"), xanchor="right", yanchor="bottom")
    fig.add_annotation(x=0.005, y=1.0, xref="paper", yref="paper", text="观察 / 补位", showarrow=False,
                       font=dict(size=10, color="#7b8a7f"), xanchor="left", yanchor="bottom", yshift=6)
    fig.add_annotation(x=0.005, y=0.02, xref="paper", yref="paper", text="低优先", showarrow=False,
                       font=dict(size=10, color="#a8b5aa"), xanchor="left", yanchor="bottom")
    fig.update_layout(
        height=360,
        margin=dict(l=8, r=18, t=26, b=8),
        paper_bgcolor="#fffefa",
        plot_bgcolor="#f4f6ef",
        font=dict(family="Noto Sans SC", color="#46564a", size=11),
        xaxis_title="本品牌需求占比 %",
        yaxis_title="不满程度",
        coloraxis_colorbar=dict(title="同业差 pp", thickness=10),
    )
    fig.update_xaxes(gridcolor="#dfe8df", zeroline=False, range=[0, max(df["share_pct"].max() * 1.18, 10)])
    fig.update_yaxes(gridcolor="#dfe8df", zeroline=False, range=[0, 1.05])
    return fig


def _map_svg(bundle: opportunity_miner.OpportunityBundle) -> str:
    df = bundle.map_df.copy()
    if df.empty:
        return ""
    df = df.reset_index(drop=True)
    df["idx"] = [f"{i:02d}" for i in range(1, len(df) + 1)]
    width, height = 880, 360
    left, right, top, bottom = 56, 24, 22, 44
    plot_w, plot_h = width - left - right, height - top - bottom
    x_max = max(float(df["share_pct"].max()) * 1.18, 10)
    x_mid = float(df["share_pct"].median())
    y_mid = 0.6

    def sx(value: float) -> float:
        return left + value / x_max * plot_w

    def sy(value: float) -> float:
        return top + (1.05 - value) / 1.05 * plot_h

    parts = [
        f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
        f'style="width:100%;height:auto;background:#f4f6ef;border-radius:12px">',
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" fill="#fbfcf8"/>',
    ]
    x_step = 5 if x_max <= 15 else 10 if x_max <= 35 else 20
    tick = 0.0
    while tick <= x_max:
        gx = sx(tick)
        parts.append(f'<line x1="{gx:.1f}" y1="{top}" x2="{gx:.1f}" y2="{top + plot_h}" '
                     f'stroke="#e8efe6" stroke-width="1"/>')
        parts.append(f'<text x="{gx:.1f}" y="{top + plot_h + 16}" text-anchor="middle" '
                     f'font-size="9" fill="#7b8a7f">{tick:g}</text>')
        tick += x_step
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        gy = sy(tick)
        parts.append(f'<line x1="{left}" y1="{gy:.1f}" x2="{left + plot_w}" y2="{gy:.1f}" '
                     f'stroke="#e8efe6" stroke-width="1"/>')
        parts.append(f'<text x="{left - 7}" y="{gy + 3:.1f}" text-anchor="end" '
                     f'font-size="9" fill="#7b8a7f">{tick:g}</text>')
    parts += [
        f'<line x1="{sx(x_mid):.1f}" y1="{top}" x2="{sx(x_mid):.1f}" y2="{top + plot_h}" '
        f'stroke="#b9c8bb" stroke-width="1" stroke-dasharray="4 4"/>',
        f'<line x1="{left}" y1="{sy(y_mid):.1f}" x2="{left + plot_w}" y2="{sy(y_mid):.1f}" '
        f'stroke="#b9c8bb" stroke-width="1" stroke-dasharray="4 4"/>',
        f'<text x="{left + plot_w - 2}" y="{top - 6}" text-anchor="end" font-size="10" fill="#b23c2e">优先做</text>',
        f'<text x="{left + plot_w - 2}" y="{top + plot_h - 8}" text-anchor="end" font-size="10" fill="#7b8a7f">维持 / 规模化</text>',
        f'<text x="{left + 2}" y="{top - 6}" font-size="10" fill="#7b8a7f">观察 / 补位</text>',
        f'<text x="{left + 6}" y="{top + plot_h - 8}" font-size="10" fill="#a8b5aa">低优先</text>',
        f'<text x="{left + plot_w / 2}" y="{height - 10}" text-anchor="middle" font-size="10" fill="#7b8a7f">本品牌需求占比 %</text>',
        f'<text x="14" y="{top + plot_h / 2}" text-anchor="middle" font-size="10" fill="#7b8a7f" '
        f'transform="rotate(-90 14 {top + plot_h / 2})">不满程度</text>',
    ]
    for row in df.sort_values("records", ascending=False).itertuples(index=False):
        x, y = sx(float(row.share_pct)), sy(float(row.dissatisfaction))
        r = 8 + math.sqrt(float(row.records)) * 3.6
        if row.specificity_pp >= 3:
            fill = "#b23c2e"
        elif row.specificity_pp <= -3:
            fill = "#1e6749"
        else:
            fill = "#8a9a8d"
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" fill-opacity=".82"/>')
        parts.append(
            f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" font-size="10" font-weight="700" '
            f'fill="#fffefa">{_esc(row.idx)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _map_legend_html(bundle: opportunity_miner.OpportunityBundle) -> str:
    if bundle.map_df.empty:
        return ""
    rows = []
    for i, row in enumerate(bundle.map_df.itertuples(index=False), start=1):
        if row.specificity_pp >= 3:
            cls = "pos"
        elif row.specificity_pp <= -3:
            cls = "neg"
        else:
            cls = ""
        rows.append(
            f'<div class="opp-map-row"><b>{i:02d}</b><span>{_esc(row.label)}</span>'
            f'<em class="{cls}">{row.share_pct:.1f}% · 不满 {row.dissatisfaction:.2f} · '
            f'同业差 {row.specificity_pp:+.1f} pp</em></div>'
        )
    return f'<div class="opp-map-legend">{"".join(rows)}</div>'


def render(bundle: opportunity_miner.OpportunityBundle) -> None:
    st.html(_CSS)
    st.html(_cover_html(bundle))

    if bundle.warning:
        st.caption(bundle.warning)

    if not bundle.cards:
        st.html("""
<div class="opp-empty">
  <h3>当前范围还不足以生成机会卡</h3>
  <p>机会包依赖 D 模块的需求主题表。可以放宽时间范围、换一个品牌，或等需求模块补充标注后再看。</p>
</div>
""")
        return

    markdown = opportunity_miner.to_markdown(bundle)
    d1, d2 = st.columns(2)
    with d1:
        st.download_button(
            "下载机会包 .md",
            data=markdown.encode("utf-8"),
            file_name=f"{bundle.brand}_新品机会包.md",
            mime="text/markdown",
            icon=":material/download:",
            width="stretch",
        )
    with d2:
        st.download_button(
            "下载机会包 .html",
            data=to_html(bundle).encode("utf-8"),
            file_name=f"{bundle.brand}_新品机会包.html",
            mime="text/html",
            icon=":material/download:",
            width="stretch",
        )

    st.markdown('<div class="opp-sec"><span>OPPORTUNITY MAP</span><h3>机会地图</h3>'
                '<p>横轴是本品牌提到该主题的比例，纵轴是不满程度；颜色越红表示越像本品牌特有问题。'
                '编号与机会卡一致，按机会分排序；气泡重叠时以编号表的数值为准。</p></div>',
                unsafe_allow_html=True)
    fig = _map_figure(bundle)
    if fig is not None:
        st.plotly_chart(fig, width="stretch", key="opp_map")
        st.html(_map_legend_html(bundle))

    st.markdown('<div class="opp-sec"><span>OPPORTUNITY CARDS</span><h3>机会卡</h3>'
                '<p>每张卡都可以直接拿去立项讨论；数字来自系统计算，原句保留 doc_id 可回查。</p></div>',
                unsafe_allow_html=True)
    for i, card in enumerate(bundle.cards, start=1):
        st.html(_card_html(card, i))

    st.caption(
        "口径：需求记录来自 D 模块的确认需求句；机会分 = 本品牌需求频次（品牌内归一）× 不满度；"
        "同业差 = 本品牌占比 − 其余品牌平均占比。这是方向性研究，不是销量预测。"
    )


def to_html(bundle: opportunity_miner.OpportunityBundle) -> str:
    cards = "".join(_card_html(c, i) for i, c in enumerate(bundle.cards, start=1))
    if not cards:
        cards = '<div class="opp-empty"><h3>当前范围没有机会卡</h3><p>请放宽筛选后再生成。</p></div>'
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(bundle.brand)} · 新品机会包</title>
{_CSS}
<style>
body{{margin:0;background:#f4f6ef;font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;color:#2f3b33}}
.opp-doc .opp-wrap{{max-width:960px;margin:0 auto}}
.opp-doc .opp-cards{{display:grid;grid-template-columns:1fr;gap:12px}}
.opp-doc footer{{margin-top:22px;color:#7b8a7f;font-size:11px;line-height:1.7;text-align:center}}
</style>
</head>
<body>
<main class="opp-doc">
  <div class="opp-wrap">
    {_cover_html(bundle)}
    <div class="opp-sec"><span>OPPORTUNITY MAP</span><h3>机会地图</h3>
      <p>横轴是本品牌提到该主题的比例，纵轴是不满程度；颜色越红表示越像本品牌特有问题。
      编号与机会卡一致，按机会分排序；气泡重叠时以编号表的数值为准。</p></div>
    {_map_svg(bundle)}
    {_map_legend_html(bundle)}
    <div class="opp-sec"><span>OPPORTUNITY CARDS</span><h3>机会卡</h3>
      <p>每张卡都可以直接拿去立项讨论；数字来自系统计算，原句保留 doc_id 可回查。</p></div>
    <div class="opp-cards">{cards}</div>
    <footer>
      口径：需求记录来自 D 模块的确认需求句；机会分 = 本品牌需求频次（品牌内归一）× 不满度；
      同业差 = 本品牌占比 − 其余品牌平均占比。本报告是方向性研究，不是销量预测。
    </footer>
  </div>
</main>
</body>
</html>
"""