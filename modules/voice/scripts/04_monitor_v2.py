"""口碑监测（契约 v1.1）：月度正负面比例、方面净好评率、月度变点 -> changepoints.csv + assets/
变点序列用“月度负面率”而不是声量（声量受爬虫采集方式影响，10–11 月暴涨不代表真实变化）。
用法：python 04_monitor_v2.py <out_dir> <deliver_dir>"""
import sys, os, json, numpy as np, pandas as pd, ruptures as rpt
from datetime import datetime
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager
sys.path.insert(0, os.path.dirname(__file__))
from lexicon_v2 import ASPECTS

OUT, DLV = sys.argv[1], sys.argv[2]; A = f"{DLV}/assets"; os.makedirs(A, exist_ok=True)
for f in font_manager.findSystemFonts():
    if "NotoSansCJK-Regular" in f: font_manager.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Noto Sans CJK SC", "axes.edgecolor": "#c2c2c2", "xtick.color": "#666666",
                     "ytick.color": "#666666", "axes.grid": True, "grid.color": "#e7e7e7", "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150, "font.size": 9,
                     "savefig.bbox": "tight"})
BRANDS = ["一点点", "蜜雪冰城", "喜茶", "霸王茶姬", "茉莉奶白"]
COLOR = dict(zip(BRANDS, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]))
POS, NEU, NEG, INK, INK2 = "#257de0", "#c2c2c2", "#ec4647", "#191919", "#666666"
START = {b: "2025-12" for b in BRANDS}; END = "2026-11"   # 所有品牌同一时间段，不再设最少文档数门槛
LOW_N = 100                                                # 只用于在图上标出样本少的月份，不过滤
bench = json.load(open(f"{DLV}/benchmark.json", encoding="utf-8"))
cv = pd.read_csv(f"{OUT}/cv_summary.csv", header=[0, 1], index_col=0)
DET = {a: float(cv.loc["词典 + 方面词", (f"检测F1_{a}", "mean")]) for a in ["口味", "价格", "健康", "包装", "服务", "门店", "其他"]}
RELIABLE = {a: DET.get(a, 0) >= 0.5 for a in ASPECTS}          # 营销/品牌无标注 -> 不可靠

d = pd.read_csv(f"{OUT}/doc_sentiment_joined.csv.gz", dtype={"aspects": str, "aspect_sentiments": str}, keep_default_na=False)
d = d[d.brand_primary.isin(BRANDS)]
d = d[d.apply(lambda r: START[r.brand_primary] <= r.month <= END, axis=1)]
print("窗口内文档", len(d))

# ---------- 月度正负面 ----------
mo = d.groupby(["brand_primary", "month"]).sentiment.value_counts().unstack(fill_value=0)
mo["n"] = mo.sum(axis=1)
for c in ("pos", "neu", "neg"): mo[f"{c}_rate"] = mo[c] / mo.n
mo = mo.reset_index(); mo.round(4).to_csv(f"{A}/monthly_sentiment.csv", index=False, encoding="utf-8-sig")
fig, axes = plt.subplots(1, 5, figsize=(13, 3.3), sharey=True)
for ax, b in zip(axes, BRANDS):
    s = mo[mo.brand_primary == b].reset_index(drop=True); x = np.arange(len(s)); bot = np.zeros(len(s))
    for col, c, lbl in (("neg_rate", NEG, "负面"), ("neu_rate", NEU, "中性"), ("pos_rate", POS, "正面")):
        ax.bar(x, s[col], bottom=bot, color=c, width=0.8, edgecolor="white", linewidth=1, label=lbl); bot += s[col].values
    ax.set_xticks(x[::2]); ax.set_xticklabels([m[2:] for m in s.month.iloc[::2]], rotation=45, fontsize=7)
    for xi, n in zip(x, s.n):
        if n < LOW_N: ax.text(xi, 1.01, str(n), ha="center", fontsize=6, color=INK2)
    ax.set_title(b, color=INK, fontsize=9, pad=10); ax.set_ylim(0, 1); ax.grid(axis="x", visible=False)
axes[0].set_ylabel("占文档比例")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h[::-1], l[::-1], frameon=False, fontsize=8, ncol=3, loc="upper right", bbox_to_anchor=(0.99, 1.07))
fig.suptitle(f"月度情感构成（柱顶数字=该月文档数，只标出不足 {LOW_N} 条的月份；neu 含提问和纯信息）", x=0.01, y=1.07, ha="left", color=INK, fontsize=10)
fig.savefig(f"{A}/01_月度情感构成.png"); plt.close(fig)

# ---------- 方面净好评率 ----------
rows = []
for b in BRANDS:
    g = d[d.brand_primary == b]
    pairs = [(a, s) for A_, S_ in zip(g.aspects, g.aspect_sentiments) if A_ for a, s in zip(A_.split("|"), S_.split("|"))]
    p = pd.DataFrame(pairs, columns=["aspect", "s"])
    for a in ASPECTS:
        v = p[p.aspect == a].s
        rows.append({"brand": b, "aspect": a, "mentions": len(v),
                     "net": ((v == "pos").sum() - (v == "neg").sum()) / len(v) if len(v) else np.nan})
at = pd.DataFrame(rows)
at["others_avg"] = at.apply(lambda r: at[(at.aspect == r.aspect) & (at.brand != r.brand)].net.mean(), axis=1)
at["reliable"] = at.aspect.map(RELIABLE); at.round(3).to_csv(f"{A}/aspect_net.csv", index=False, encoding="utf-8-sig")
ang = np.linspace(0, 2 * np.pi, len(ASPECTS), endpoint=False); angc = np.r_[ang, ang[:1]]
fig, axes = plt.subplots(1, 5, figsize=(17, 4), subplot_kw={"polar": True}); fig.subplots_adjust(wspace=0.75)
for ax, b in zip(axes, BRANDS):
    s = at[at.brand == b].set_index("aspect").loc[ASPECTS]
    ax.set_theta_offset(np.pi / 2); ax.set_theta_direction(-1)
    ax.plot(angc, np.r_[s.others_avg, s.others_avg.iloc[:1]], color=INK2, lw=1.2, ls="--", label="其余品牌平均")
    ax.plot(angc, np.r_[s.net, s.net.iloc[:1]], color=COLOR[b], lw=2, label=b)
    ok = s.reliable.to_numpy().astype(bool) & (s.mentions >= 30).to_numpy()
    ax.scatter(ang[ok], s.net[ok], s=18, color=COLOR[b], zorder=3)
    ax.scatter(ang[~ok], s.net[~ok], s=18, facecolor="white", edgecolor=COLOR[b], zorder=3)
    ax.set_xticks(ang); ax.set_xticklabels([a + ("" if RELIABLE[a] else "*") for a in ASPECTS], fontsize=7)
    for lbl, a in zip(ax.get_xticklabels(), ASPECTS): lbl.set_color(INK2 if RELIABLE[a] else "#b0b0b0")
    ax.set_ylim(-1, 1); ax.set_yticks([-1, 0, 1]); ax.set_yticklabels(["-1", "0", "1"], fontsize=6)
    ax.set_title(b, color=INK, fontsize=9, pad=14)
axes[0].legend(frameon=False, fontsize=7, loc="lower left", bbox_to_anchor=(-0.35, -0.3))
fig.suptitle("各方面净好评率（实线=该品牌，虚线=其余品牌平均；*=方面检测 F1<0.5 或无标注，勿解读）", x=0.01, ha="left", color=INK, fontsize=10)
fig.savefig(f"{A}/02_方面净好评率.png"); plt.close(fig)

# ---------- 月度变点（负面率） ----------
cps = []
fig, axes = plt.subplots(5, 1, figsize=(8, 9), sharex=True)
all_months = sorted(d.month.unique())
for ax, b in zip(axes, BRANDS):
    s = mo[mo.brand_primary == b].set_index("month").reindex(all_months).reset_index()
    s = s[s.n.notna()].reset_index(drop=True)
    ax.plot(s.month, s.neg_rate, color=COLOR[b], lw=2)
    big = s.n >= LOW_N
    ax.scatter(s.month[big], s.neg_rate[big], s=12, color=COLOR[b], zorder=3)
    ax.scatter(s.month[~big], s.neg_rate[~big], s=14, facecolor="white", edgecolor=COLOR[b], zorder=3)
    top = max(0.4, float(s.neg_rate.max()) + 0.08)
    ax.set_ylabel(b, rotation=0, ha="right", va="center", color=INK); ax.set_ylim(0, top)
    if len(s) < 5: continue
    z = s.neg_rate.to_numpy().reshape(-1, 1); z = (z - z.mean()) / (z.std() + 1e-9)
    bk = rpt.Pelt(model="l2", min_size=2).fit(z).predict(pen=round(2 * np.log(len(z)), 2))[:-1]
    for k in bk:
        before, after = s.neg_rate.iloc[max(0, k - 3):k].mean(), s.neg_rate.iloc[k:k + 3].mean()
        mth = s.month.iloc[k]; ax.axvline(mth, color=INK, lw=1)
        ax.annotate(f"{mth} {after - before:+.1%}", (mth, top * 0.9), xytext=(3, 0), textcoords="offset points", fontsize=7, color=INK)
        win = d[(d.brand_primary == b) & (d.month == mth) & (d.doc_type == "comment") &
                (d.sentiment == ("neg" if after > before else "pos"))].sort_values("likes", ascending=False).head(3)
        cps.append({"brand": b, "month": mth, "metric": "neg_rate", "score": round(after - before, 4),
                    "direction": "up" if after > before else "down",
                    "note": f"前3月 {before:.1%} → 后3月 {after:.1%}；代表评论：" + " ｜ ".join(t[:40] for t in win.text_clean)})
axes[0].set_title(f"各品牌月度负面率与变点（Pelt，惩罚 2·ln n；空心点=该月文档不足 {LOW_N} 条）", loc="left", color=INK, fontsize=10)
plt.setp(axes[-1].get_xticklabels(), rotation=45, fontsize=7)
fig.savefig(f"{A}/03_月度负面率变点.png"); plt.close(fig)
pd.DataFrame(cps, columns=["brand", "month", "metric", "score", "direction", "note"]).to_csv(
    f"{DLV}/changepoints.csv", index=False, encoding="utf-8-sig")
print(pd.DataFrame(cps)[["brand", "month", "score", "direction"]] if cps else "无变点")

# ---------- 敏感性：品牌归属口径 ----------
def net(g): o = g[g.sentiment != "neu"]; return ((o.sentiment == "pos").sum() - (o.sentiment == "neg").sum()) / max(len(o), 1)
sens = pd.DataFrame({
    "全部": d.groupby("brand_primary").apply(net),
    "去掉官方号": d[d.is_official.astype(str) != "1"].groupby("brand_primary").apply(net),
    "只用文本自己提到品牌的": d[d.brand_attribution.isin(["text", "legacy_single", "legacy_multi"])].groupby("brand_primary").apply(net),
}).loc[BRANDS].round(3)
sens.to_csv(f"{A}/sensitivity.csv", encoding="utf-8-sig"); print(sens)

# ---------- 方法对比图 ----------
order = ["SnowNLP（0.4/0.6）", "词典 + 方面词", "TF-IDF+LR（只用奶茶）", "TF-IDF+LR（ASAP + 奶茶）"]
fig, axes = plt.subplots(1, 2, figsize=(10, 2.8), sharey=True)
for ax, col, ttl in ((axes[0], "情感macroF1", "文档情感 macro-F1"), (axes[1], "方面检测F1(7类)", "方面检测 F1")):
    for i, mname in enumerate(order[::-1]):
        mu, sdv = cv.loc[mname, (col, "mean")], cv.loc[mname, (col, "std")]
        if np.isnan(mu): continue
        best = cv[(col, "mean")].max() == mu
        ax.barh(i, mu, height=0.5, color="#257de0" if best else "#c2c2c2")
        ax.plot([mu - sdv, mu + sdv], [i, i], color=INK, lw=1.2); ax.text(mu + sdv + 0.01, i, f"{mu:.2f}", va="center", fontsize=8)
    ax.set_xlim(0, 1); ax.set_title(ttl, loc="left", fontsize=9, color=INK); ax.grid(axis="y", visible=False)
axes[0].set_yticks(range(4)); axes[0].set_yticklabels(order[::-1], fontsize=8)
axes[0].axvline(0.271, color=INK2, ls=":", lw=1); axes[0].text(0.275, 3.4, "全猜 neu", fontsize=7, color=INK2)
fig.suptitle("5 折交叉验证（横线=±1 标准差；蓝=该指标最佳；临时标注）", x=0.01, y=1.06, ha="left", fontsize=10, color=INK)
fig.savefig(f"{A}/04_方法对比.png"); plt.close(fig)

json.dump({"module": "voice", "owner": "B", "updated_at": datetime.now().strftime("%Y-%m-%d"), "items": [
    {"title": "方法说明与临时结论", "type": "markdown", "file": "assets/findings.md"},
    {"title": "方法对比（5 折交叉验证）", "type": "image", "file": "assets/04_方法对比.png"},
    {"title": "月度情感构成", "type": "image", "file": "assets/01_月度情感构成.png"},
    {"title": "方面净好评率", "type": "image", "file": "assets/02_方面净好评率.png"},
    {"title": "月度负面率与变点", "type": "image", "file": "assets/03_月度负面率变点.png"},
    {"title": "品牌归属口径敏感性", "type": "table", "file": "assets/sensitivity.csv"},
    {"title": "方面净好评率明细", "type": "table", "file": "assets/aspect_net.csv"}]},
    open(f"{DLV}/artifacts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
