"""新茶饮品牌舆情监测与竞品洞察看板。

运行：
    streamlit run app.py

数据来源：
    dataset/processed/documents.csv      统一分析单元（必需）
    dataset/stats/*.csv                  预聚合统计
    modules/<module>/output/*.csv        四个模块按契约交付的标准表（可选）
    modules/<module>/output/artifacts.json + assets/
                                         四个模块的自由成果（词云/图表/HTML，可选）

设计原则：看板只做"筛选 + 统一渲染"。模块未交付时显示待接入提示，不报错；
组员做什么分析、画什么图由他们决定，看板负责把成果放进对应分页。
"""

import base64
import html as html_lib
import json
import re
from collections import Counter
from datetime import timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from modules import ai_insight, issue_miner

ROOT = Path(__file__).resolve().parent
DOCS_PATH = ROOT / "dataset" / "processed" / "documents.csv"
QUALITY_PATH = ROOT / "dataset" / "processed" / "data_quality.json"
MANIFEST_PATH = ROOT / "dataset" / "MANIFEST.json"

BRANDS = ["喜茶", "蜜雪冰城", "霸王茶姬", "茉莉奶白", "一点点"]
CATEGORIES = ["奶茶", "果茶", "纯茶", "咖啡"]
SENTIMENT_LABELS = {"pos": "正面", "neu": "中性", "neg": "负面"}
SENTIMENT_COLORS = {"正面": "#2e8b57", "中性": "#9aa5b1", "负面": "#c0392b"}
ASPECT_ORDER = ["口味", "价格", "健康", "包装", "服务", "门店", "营销", "品牌", "其他"]

NEED_RE = re.compile(
    r"(?:希望|想要|想吃|想喝|能不能|可不可以|可以出|建议|求出|期待|"
    r"要是|如果能|如果出|缺点|可惜|遗憾|不够|少了|多点|多一些|增加|"
    r"改进|提升|难喝|太甜|太贵|等太久|服务差|分量少|料少|太腻|太淡|"
    r"没味道|回归|返场|下架|为什么没有|有没有|求推荐|避雷)"
)

MODULE_FILES = {
    "voice": ["doc_sentiment.csv", "aspect_lexicon.csv", "changepoints.csv"],
    "competitor": ["comparison_pairs.csv", "substitution_edges.csv"],
    "needs": ["doc_needs.csv", "need_topics.csv", "opportunity.csv", "new_product_ideas.csv"],
    "marketing": ["events.csv", "event_impact.csv", "event_cases.csv"],
}


# ---------------------------------------------------------------------------
# 数据加载
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="正在加载数据底座…")
def load_documents(path_str: str, mtime: float) -> pd.DataFrame:
    df = pd.read_csv(path_str, low_memory=False)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in ("is_low_info", "is_dup_text"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    df["likes"] = pd.to_numeric(df["likes"], errors="coerce").fillna(0).astype(int)
    return df


@st.cache_data(show_spinner=False)
def load_csv(path_str: str, mtime: float) -> pd.DataFrame:
    return pd.read_csv(path_str)


@st.cache_data(show_spinner=False)
def load_json(path_str: str, mtime: float) -> dict:
    return json.loads(Path(path_str).read_text(encoding="utf-8"))


def optional_csv(rel_path: str):
    path = ROOT / rel_path
    if not path.exists():
        return None
    try:
        return load_csv(str(path), path.stat().st_mtime)
    except Exception as exc:  # noqa: BLE001 - 看板需要容错
        st.error(f"读取 {rel_path} 失败：{exc}")
        return None


def optional_json(rel_path: str):
    path = ROOT / rel_path
    if not path.exists():
        return None
    try:
        return load_json(str(path), path.stat().st_mtime)
    except Exception:  # noqa: BLE001
        return None


def module_csv(module: str, name: str):
    return optional_csv(f"modules/{module}/output/{name}")


# ---------------------------------------------------------------------------
# 模块自由成果（artifacts）：词云、图表、HTML、任意表格
# ---------------------------------------------------------------------------

ARTIFACT_TYPES = {
    ".png": "image", ".jpg": "image", ".jpeg": "image",
    ".webp": "image", ".gif": "image",
    ".html": "html", ".htm": "html",
    ".csv": "table", ".md": "markdown",
}
ARTIFACT_EXTS = set(ARTIFACT_TYPES) | {".json"}


def module_output_dir(module: str) -> Path:
    return ROOT / "modules" / module / "output"


def _type_from_suffix(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".json":
        return "plotly"
    return ARTIFACT_TYPES.get(suffix, "unknown")


def _auto_artifacts(out_dir: Path):
    """没写 artifacts.json 时，扫描 assets/ 自动生成条目。"""
    base = out_dir / "assets"
    if not base.exists():
        return []
    items = []
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in ARTIFACT_EXTS:
            continue
        rel = path.relative_to(out_dir).as_posix()
        items.append({
            "title": path.stem.replace("_", " ").replace("-", " "),
            "type": _type_from_suffix(path.name),
            "file": rel,
            "caption": "",
            "height": None,
        })
    return items


def discover_artifacts(module: str):
    """读取 artifacts.json；缺失或为空时退回自动扫描 assets/。"""
    out_dir = module_output_dir(module)
    if not out_dir.exists():
        return []

    items = []
    manifest_path = out_dir / "artifacts.json"
    if manifest_path.exists():
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            raw_items = data.get("items") or []
            if not isinstance(raw_items, list):
                raw_items = []
            for index, item in enumerate(raw_items, start=1):
                if not isinstance(item, dict):
                    continue
                file_rel = str(item.get("file") or "").strip()
                if not file_rel:
                    continue
                items.append({
                    "title": str(item.get("title") or f"成果 {index}"),
                    "type": str(item.get("type") or "").strip().lower() or _type_from_suffix(file_rel),
                    "file": file_rel,
                    "caption": str(item.get("caption") or ""),
                    "height": item.get("height"),
                })
        except (json.JSONDecodeError, OSError):
            st.warning(f"`modules/{module}/output/artifacts.json` 解析失败，改为自动扫描 `assets/`。")

    if not items:
        items = _auto_artifacts(out_dir)
    return items


def _safe_artifact_path(out_dir: Path, rel: str):
    try:
        path = (out_dir / rel).resolve()
        path.relative_to(out_dir.resolve())
        return path
    except (ValueError, OSError):
        return None


def artifacts_exist(module: str) -> bool:
    out_dir = module_output_dir(module)
    for item in discover_artifacts(module):
        path = _safe_artifact_path(out_dir, item["file"])
        if path is not None and path.exists():
            return True
    return False


def _render_artifact(item: dict, path: Path):
    kind = item.get("type") or ""
    try:
        if kind == "image":
            st.image(str(path), caption=item.get("caption") or None)
        elif kind == "html":
            height = int(item.get("height") or 420)
            st.iframe(path.read_text(encoding="utf-8", errors="replace"), height=height)
        elif kind == "plotly":
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and "data" in payload:
                st.plotly_chart(go.Figure(payload), width="stretch")
            elif isinstance(payload, list):
                st.dataframe(pd.DataFrame(payload), hide_index=True, width="stretch")
            else:
                st.json(payload)
        elif kind in ("table", "csv"):
            st.dataframe(pd.read_csv(path), hide_index=True, width="stretch")
        elif kind in ("markdown", "md"):
            st.markdown(path.read_text(encoding="utf-8", errors="replace"))
        elif kind == "metric":
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and payload:
                cols = st.columns(min(4, len(payload)))
                for col, (name, value) in zip(cols, payload.items()):
                    col.metric(str(name), str(value))
            else:
                st.json(payload)
        else:
            st.warning(f"不认识的成果类型 `{kind}`，支持：image / html / plotly / table / markdown / metric")
    except Exception as exc:  # noqa: BLE001 - 单个成果失败不应拖垮看板
        st.error(f"渲染 `{item.get('file')}` 失败：{exc}")


_MK_ENHANCE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;500;600;700&family=Noto+Sans+SC:wght@300;400;500;600&display=swap');
/* 与模块一一致的编辑式视觉层：深绿标题、衬线标题、细线分区、薄荷绿强调 */
.mk-report{background:var(--page);color:var(--ink);font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif}
.mk-report header{background:linear-gradient(135deg,#163b2e 0%,#123127 62%,#1b4a38 100%);padding:50px 28px 34px}
.mk-report header .header-inner{position:relative;padding-right:320px;min-height:96px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start}
.mk-report .enh-kicker{display:inline-block;background:rgba(100,200,130,.16);color:#9de8b4;font-size:11px;letter-spacing:.2em;font-weight:500;padding:3px 12px;border-radius:20px}
.mk-report h1{font-family:"Noto Serif SC",serif;font-size:clamp(32px,4.4vw,50px);line-height:1.18;letter-spacing:-.02em;margin-top:14px}
.mk-report header p{margin-top:10px;font-size:14px;color:#a8c8b4}
.mk-report .enh-hero{position:absolute;right:0;top:50%;transform:translateY(-50%);text-align:right;font-size:12px;color:#a8c8b4;max-width:320px;line-height:1.7}
.mk-report .enh-hero-label{display:block;letter-spacing:.16em;font-size:10px;color:#7a9e88}
.mk-report .enh-hero strong{display:block;font-family:"Noto Serif SC",serif;font-size:24px;line-height:1.35;color:#9de8b4;margin-top:4px}
.mk-report .enh-hero span{display:block;margin-top:2px}
@media(max-width:900px){.mk-report header{padding-top:36px}.mk-report header .header-inner{padding-right:0;min-height:0}.mk-report .enh-hero{display:none}}
.mk-report .enh-nav{position:sticky;top:0;z-index:1000000;display:flex;gap:24px;align-items:center;flex-wrap:nowrap;width:100%;max-width:100%;padding:2px 0 0;margin:0;background:rgba(244,246,239,.96);backdrop-filter:blur(10px);border:0;border-bottom:1px solid var(--line);border-radius:0;box-shadow:none;overflow-x:auto}
.mk-report .enh-nav[hidden]{display:none}
.mk-report .enh-nav a{padding:14px 0 11px;border-radius:0;font-size:13px;font-weight:500;color:var(--muted);text-decoration:none;white-space:nowrap;flex:0 0 auto;position:relative}
.mk-report .enh-nav a:hover{background:transparent;color:var(--accent)}
.mk-report .enh-nav a.active{background:transparent;color:var(--accent);font-weight:600}
.mk-report .enh-nav a.active::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--accent);border-radius:2px 2px 0 0}
.mk-report #report .card{background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;box-shadow:none;padding:28px 0 8px;margin:0}
.mk-report #report .card h3{font-family:"Noto Serif SC",serif;font-size:20px;font-weight:600;color:var(--ink)}
.mk-report #report .card h3::before{content:none}
.mk-report #report .title-card{padding-top:30px}
.mk-report #report .title-card h2{font-family:"Noto Serif SC",serif;font-size:28px;font-weight:600;line-height:1.3;letter-spacing:-.01em}
.mk-report #report details.audit{border-top:1px solid var(--line);box-shadow:none;background:transparent;padding:24px 0}
.mk-report #report .hd{margin-bottom:10px}
.mk-report #report .cols{gap:44px;align-items:start}
.mk-report #report .cols .card,.mk-report #report .enh-row2 .card{padding:24px 0 6px;margin:0}
.mk-report .enh-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0;margin:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.mk-report .enh-kpi{display:flex;flex-direction:column;gap:2px;padding:16px 22px;background:transparent;border:0;border-left:1px solid var(--line);border-radius:0;box-shadow:none}
.mk-report .enh-kpi:first-child{border-left:0;padding-left:0}
.mk-report .enh-kpi span{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:#7b8b81}
.mk-report .enh-kpi strong{font-family:"Noto Serif SC",serif;font-size:30px;line-height:1.2;font-variant-numeric:tabular-nums;color:var(--accent);font-weight:600}
.mk-report .enh-kpi small{font-size:11.5px;color:#8a998f}
.mk-report #report .switch{border:1px solid var(--line);border-radius:999px;overflow:hidden;background:#fff}
.mk-report #report .switch button{border:0;background:transparent;color:var(--muted);padding:4px 12px;min-height:32px}
.mk-report #report .switch button[aria-pressed="true"]{background:var(--mint);color:var(--accent);font-weight:600}
.mk-report #report th{color:#7b8b81;font-weight:500;font-size:11px;letter-spacing:.05em;padding:9px 10px;border-bottom:1px solid var(--line)}
.mk-report #report td{padding:10px;border-bottom:1px solid #e6ece6}
.mk-report #report tbody tr:last-child td{border-bottom:0}
.mk-report #report .inspection{background:transparent;border-radius:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:14px 0}
.mk-report #report .chart-area{position:relative;margin:16px 0 2px;padding:14px 16px 8px;background:var(--surface);border:1px solid var(--line);border-radius:14px}
.mk-report #report .table-scroll{margin-top:16px;padding:12px 16px 6px;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-sizing:border-box}
.mk-report .mk-conclusions-table{margin-top:18px;padding:12px 16px 6px;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-sizing:border-box}
.mk-report #report .chart-area .dot{cursor:pointer;transition:stroke .15s,stroke-width .15s}
.mk-report #report .chart-area .dot:hover,.mk-report #report .chart-area .dot:focus,.mk-report #report .chart-area .dot.enh-active{stroke:#a85b0f;stroke-width:3.6px;outline:none}
.mk-report .enh-dot-hit{fill:transparent;pointer-events:all;cursor:pointer}
.enh-chart-tooltip{position:fixed;z-index:999999;pointer-events:none;background:#163b2e;color:#f4f6ef;padding:7px 11px;border-radius:8px;font-size:12px;line-height:1.5;font-weight:500;letter-spacing:.01em;white-space:nowrap;width:max-content;max-width:280px;box-shadow:0 8px 24px rgba(18,52,41,.22)}
.enh-chart-tooltip[hidden]{display:none}
.mk-report #brand-overview > section.card{background:transparent;border:0;border-bottom:1px solid var(--line);border-radius:0;box-shadow:none;padding:32px 0 26px;margin:0}
.mk-report #brand-overview h3{font-family:"Noto Serif SC",serif;font-size:24px;font-weight:600;color:var(--ink)}
.mk-report #brand-overview h3::before{content:"02 · 事件选择";display:block;font-family:"Noto Sans SC",sans-serif;font-size:10px;font-weight:500;letter-spacing:.3em;color:var(--accent);margin-bottom:8px}
.mk-report .event-list{grid-template-columns:1fr;gap:0;margin-top:16px}
.mk-report .event-button{grid-template-columns:minmax(0,1fr) auto;gap:3px 10px;padding:14px 0;border:0;border-bottom:1px solid var(--line);border-radius:0;background:transparent;transition:background .15s}
.mk-report .event-button:first-child{border-top:1px solid var(--line)}
.mk-report .event-button[aria-pressed="true"]{background:linear-gradient(90deg,var(--mint),transparent 72%);border-color:var(--line);box-shadow:inset 3px 0 0 var(--accent);padding-left:14px}
.mk-report .event-button:hover{border-color:var(--line);background:#f7faf5}
.mk-report .event-button time{grid-column:1;grid-row:1;font-size:12px;color:#7b8b81}
.mk-report .event-info{grid-column:1 / -1;grid-row:2}
.mk-report .event-info strong{font-size:15px;font-weight:600}
.mk-report .event-button .evidence{grid-column:2;grid-row:1;justify-self:end;font-size:11px;padding:3px 9px}
.mk-report #notice{display:flex;align-items:center;justify-content:space-between;gap:8px 16px;flex-wrap:wrap;padding:12px 0;margin:0;background:transparent;border-radius:0;border-bottom:1px solid var(--line);font-size:12px;color:var(--muted)}
.mk-report .enh-chips{display:flex;gap:16px;flex-wrap:wrap}
.mk-report .enh-chip{font-size:11.5px;padding:0;border:0;border-radius:0;background:transparent;color:var(--muted)}
.mk-report .enh-chip:first-child::before{display:none}
.mk-report .enh-chip::before{content:"";display:inline-block;width:3px;height:3px;border-radius:50%;background:#a9bfb0;margin-right:6px;vertical-align:3px}
.mk-report .enh-notice-meta{font-size:11.5px;color:#8a998f}
.mk-report .feedback li{padding:12px 0}
.mk-report .enh-heat{display:inline-block;width:110px;height:6px;border-radius:3px;background:#e6eee8;vertical-align:middle;overflow:hidden;margin-left:2px}
.mk-report .enh-heat i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,#9cc9ae,#1e6749)}
.mk-report .feedback .enh-more{margin-top:2px;border:0;background:none;color:var(--accent);font-size:12px;padding:2px 0;cursor:pointer}
.mk-report .feedback .enh-more:hover{text-decoration:underline}
.mk-report .feedback blockquote.enh-hidden{display:none}
.mk-report .feedback li.is-open blockquote.enh-hidden{display:block}
.mk-report .enh-up{color:#1e6749;font-weight:700}
.mk-report .enh-down{color:#b0433a;font-weight:700}
.mk-report .enh-flat{color:#5b6c62}
.mk-report .enh-float{position:fixed;right:22px;bottom:26px;z-index:999980;display:flex;flex-direction:column;gap:8px}
.mk-report .enh-fab{border:1px solid #cfe0d3;background:rgba(255,254,250,.96);backdrop-filter:blur(8px);color:var(--accent);border-radius:999px;padding:8px 14px;font-size:13px;box-shadow:0 4px 14px rgba(18,52,41,.10);cursor:pointer}
.mk-report .enh-fab:hover{background:var(--accent);color:#fff;border-color:var(--accent)}
.mk-report .enh-fab[hidden]{display:none}
.mk-report .enh-row2{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(0,1fr);gap:44px;align-items:start}
.mk-report .enh-row2 .enh-col{min-width:0}
.mk-report .enh-row2 .feedback{columns:1}
.mk-report .enh-row2 .enh-col:first-child table{width:100%;table-layout:fixed}
.mk-report .enh-row2 .enh-col:first-child th,.mk-report .enh-row2 .enh-col:first-child td{white-space:normal;padding:9px 8px;font-size:13px;overflow-wrap:anywhere}
.mk-report .enh-row2 .enh-col:first-child td small{font-size:11px}
@media(max-width:1380px){.mk-report .enh-row2{grid-template-columns:1fr;gap:0}.mk-report .enh-row2 .feedback{columns:2}}
@media(max-width:760px){.mk-report .enh-row2 .feedback{columns:1}}
.mk-report #report [id^="enh-sec-"]{scroll-margin-top:66px}
@media(max-width:760px){.mk-report .enh-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.mk-report .enh-kpi:nth-child(odd){border-left:0;padding-left:0}.mk-report .enh-nav{flex-wrap:nowrap;overflow-x:auto}.mk-report .enh-nav a{flex:0 0 auto}.mk-report #report .cols{grid-template-columns:1fr;gap:0}}

/* 营销结论层：服务端根据标准表确定性生成，不依赖大模型 */
.mk-report .mk-conclusions{margin:0;padding:36px 0 32px;background:transparent;border:0;border-bottom:1px solid var(--line);border-radius:0;box-shadow:none}
.mk-report .mk-conclusions::before{content:"01 · 营销结论";display:block;font-size:10px;font-weight:500;letter-spacing:.3em;color:var(--accent);margin-bottom:10px}
.mk-report .mk-conclusions-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:16px}
.mk-report .mk-conclusions-kicker{display:none}
.mk-report .mk-conclusions h2{margin:0;font-family:"Noto Serif SC",serif;font-size:32px;font-weight:600;line-height:1.25;color:var(--ink);letter-spacing:-.02em}
.mk-report .mk-conclusions-badge{font-size:11px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--muted);white-space:nowrap;margin-top:8px}
.mk-report .mk-conclusions-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:20px 0;margin-top:16px}
.mk-report .mk-conclusion{padding:0 26px;background:transparent;border:0;border-left:1px solid var(--line);border-radius:0}
.mk-report .mk-conclusion:first-child{padding-left:0;border-left:0}
.mk-report .mk-conclusion-tag{font-size:10px;font-weight:500;color:#7b8b81;letter-spacing:.12em;text-transform:uppercase}
.mk-report .mk-conclusion p{margin:8px 0 0;font-size:13px;line-height:1.75;color:var(--muted)}
.mk-report .mk-conclusions-table{margin-top:22px;overflow-x:auto}
.mk-report .mk-conclusions-table table{width:100%;border-collapse:collapse;font-size:12.5px}
.mk-report .mk-conclusions-table th{text-align:left;font-weight:500;color:#7b8b81;background:transparent;padding:9px 10px;border-bottom:1px solid var(--line);font-size:11px;letter-spacing:.06em;white-space:nowrap}
.mk-report .mk-conclusions-table td{padding:11px 10px;border-top:1px solid #e6ece6;color:var(--ink);vertical-align:top}
.mk-report .mk-conclusions-table td.num{white-space:nowrap;font-variant-numeric:tabular-nums}
.mk-report .mk-conclusions-table td small{display:block;margin-top:2px;font-size:11px;color:#8a998f;font-weight:400}
.mk-report .mk-verdict{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap}
.mk-report .mk-verdict.talk{background:var(--mint);color:var(--accent)}
.mk-report .mk-verdict.expo{background:#fbf0da;color:#8a641f}
.mk-report .mk-verdict.none{background:#eef1ec;color:#6f7d74}
.mk-report .mk-conclusions-note{margin:12px 0 0;font-size:11.5px;line-height:1.7;color:#8a998f}
.mk-report .mk-conclusions-empty{margin:0;padding:14px 0;background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;font-size:13px;line-height:1.7;color:var(--muted)}
@media(max-width:900px){.mk-report .mk-conclusions{padding:30px 0 26px}.mk-report .mk-conclusions-grid{grid-template-columns:1fr;padding:4px 0}.mk-report .mk-conclusion{padding:14px 0;border-left:0;border-top:1px solid var(--line)}.mk-report .mk-conclusion:first-child{padding-top:4px;border-top:0}}
"""

# 这段脚本由 st.html 的 DOMPurify 清洗，正文不能出现 "<"，比较请用 ">" 等价写法。
_MK_ENHANCE_JS = r"""
(function(){
  var wraps=document.querySelectorAll('.mk-report');
  var WRAP=wraps[wraps.length-1];
  if(!WRAP)return;
  if(window.__mkEnhCleanup){try{window.__mkEnhCleanup()}catch(e){}}
  var q=function(sel){return WRAP.querySelector(sel)};
  var report=q('#report');
  var main=q('main.wrap');
  var headerInner=q('header .header-inner');
  if(!report)return;
  var data=null,dataNode=q('#report-data');
  if(dataNode){try{data=JSON.parse(dataNode.textContent)}catch(e){}}
  var events=new Map();
  if(data&&data.events)data.events.forEach(function(ev){events.set(ev.id,ev)});
  var fmt=new Intl.NumberFormat('zh-CN');
  var pct=new Intl.NumberFormat('zh-CN',{style:'percent',maximumFractionDigits:1});
  var timer=null;
  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  var hero=null;
  if(headerInner){
    if(!headerInner.querySelector('.enh-kicker')){
      headerInner.insertBefore(el('span','enh-kicker','Module 4 · 营销分析'),headerInner.firstChild);
    }
    hero=el('div','enh-hero');headerInner.appendChild(hero);
  }
  function activeEvent(){
    var btn=q('.event-button[aria-pressed="true"]');
    if(!btn)return null;
    return events.get(btn.dataset.eventId)||null;
  }
  function updateHero(){
    if(!hero)return;
    var pick=q('#brand');
    var name=pick?pick.value:'';
    var rep=data&&data.brand_reports?data.brand_reports[name]:null;
    var range=data&&data.audit&&data.audit.notes?data.audit.notes.date_range:null;
    var parts=[];
    if(rep)parts.push(rep.event_count+' 个事件',rep.sample_event_count+' 个有样本');
    if(range&&range.length)parts.push(range[0]+' 至 '+range[range.length-1]);
    hero.replaceChildren();
    hero.append(el('span','enh-hero-label','当前品牌'),el('strong',null,name||'—'),el('span',null,parts.join(' · ')));
  }
  function buildKpis(){
    var old=q('#report > .enh-kpis');
    if(old)old.remove();
    var ev=activeEvent();
    if(!ev||ev.evidence!=='sample'||!ev.counts)return;
    var c=ev.counts,sh=ev.note_share_7d,cells=[];
    var peak=ev.peak&&ev.peak.notes;
    cells.push({label:'样本笔记',value:fmt.format(c.notes||0),sub:peak?'峰值 '+peak.date+' · '+fmt.format(peak.count)+' 篇':'事件期样本',tone:'green'});
    cells.push({label:'关联评论',value:fmt.format(c.comments||0),sub:'含正文 '+fmt.format(c.comment_texts||0)+' 条',tone:'blue'});
    var de=ev.comment_evidence;
    cells.push({label:'直接提及评论',value:fmt.format(c.direct_comments||0),sub:de?'活动笔记内 '+fmt.format(de.direct_in_linked||0)+' 条':'正文命中活动词',tone:'purple'});
    if(sh&&sh.difference_pp!=null){
      var d=sh.difference_pp;
      cells.push({label:'讨论份额变化',value:(d>0?'+':'')+d.toFixed(1)+' pp',sub:pct.format(sh.before.share)+' → '+pct.format(sh.after.share),tone:d>=0?'green':'red'});
    }
    var kpi=el('div','enh-kpis');
    cells.forEach(function(cell){
      var box=el('div','enh-kpi '+cell.tone);
      box.append(el('span',null,cell.label),el('strong',null,cell.value),el('small',null,cell.sub));
      kpi.append(box);
    });
    var title=q('#report > .title-card');
    if(title)title.after(kpi);else report.prepend(kpi);
  }
  var NAV=[
    ['conclusion','结论',function(){return q('.mk-conclusions')}],
    ['overview','概览',function(){return q('#report > .title-card')}],
    ['trend','走势',function(){return findCard('活动讨论走势')}],
    ['nodes','节点',function(){return findCard('活动节点')}],
    ['share','份额',function(){return findCard('活动在品牌讨论中的份额')}],
    ['periods','前后 7 天',function(){return findCard('上线前后 7 天')}],
    ['feedback','反馈',function(){return findCard(data&&data.audit&&data.audit.scope==='消费者'?'消费者反馈':'评论反馈')}],
    ['brand','品牌走势',function(){return findCard('品牌同期走势')}],
    ['ai','单事件结论',function(){return findAiCard()}],
    ['audit','口径',function(){return q('#report > details.audit')}]
  ];
  var nav=null,sections=[];
  if(main){nav=el('nav','enh-nav');main.insertBefore(nav,main.firstChild);}
  var floats=el('div','enh-float');
  var topBtn=el('button','enh-fab','↑ 顶部');
  var nextBtn=el('button','enh-fab','下一个事件 →');
  topBtn.type='button';nextBtn.type='button';
  topBtn.addEventListener('click',function(){
    var sc=document.querySelector('main.stMain')||document.querySelector('main')||document.scrollingElement;
    if(sc)sc.scrollTo({top:0,behavior:'smooth'});
  });
  nextBtn.addEventListener('click',function(){
    var btns=Array.from(WRAP.querySelectorAll('.event-button'));
    if(!btns.length)return;
    var idx=-1;
    btns.forEach(function(b,i){if(b.getAttribute('aria-pressed')==='true')idx=i;});
    var target=btns[(idx+1)%btns.length];
    if(target)target.click();
  });
  floats.append(topBtn,nextBtn);
  WRAP.append(floats);
  function findCard(label){
    for(var card of report.querySelectorAll('section.card')){
      var h=card.querySelector('h3');
      if(h&&h.textContent.indexOf(label)>=0)return card;
    }
    return null;
  }
  function buildNav(){
    if(!nav)return;
    sections=[];
    NAV.forEach(function(item){
      var node=item[2]();
      if(!node)return;
      if(!node.id)node.id='enh-sec-'+item[0];
      sections.push({key:item[0],label:item[1],node:node});
    });
    nav.replaceChildren();
    sections.forEach(function(s){
      var a=el('a',null,s.label);
      a.href='#'+s.node.id;
      a.dataset.key=s.key;
      a.addEventListener('click',function(e){e.preventDefault();s.node.scrollIntoView({behavior:'smooth',block:'start'});});
      nav.append(a);
    });
    nav.hidden=3>sections.length;
    updateActive();
  }
  function updateActive(){
    if(!nav||!sections.length)return;
    var current=sections[0];
    sections.forEach(function(s){if(220>=s.node.getBoundingClientRect().top)current=s;});
    nav.querySelectorAll('a').forEach(function(a){a.classList.toggle('active',a.dataset.key===current.key);});
  }
  var obs=new MutationObserver(function(muts){
    var relevant=false;
    for(var m of muts){
      if(m.type!=='childList')continue;
      var nodes=Array.from(m.addedNodes).concat(Array.from(m.removedNodes));
      for(var n of nodes){
        if(n.nodeType===1&&!n.classList.contains('enh-kpis')){relevant=true;break;}
      }
      if(relevant)break;
    }
    if(relevant)schedule();
  });
  obs.observe(report,{childList:true});
  function schedule(){
    if(timer)return;
    timer=setTimeout(function(){timer=null;enhance();},40);
  }
  function buildNotice(){
    var notice=q('#notice');
    if(!notice)return;
    var text=notice.textContent.trim();
    if(text&&notice.dataset.enhChips!=='1'){
      notice.dataset.enhChips='1';
      notice.replaceChildren();
      var chips=el('span','enh-chips');
      text.split(' · ').forEach(function(part){if(part.trim())chips.append(el('span','enh-chip',part.trim()));});
      notice.append(chips,el('span','enh-notice-meta'));
    }
    var meta=notice.querySelector('.enh-notice-meta');
    if(!meta)return;
    var ev=activeEvent();
    var parts=[];
    if(ev){
      if(ev.evidence==='sample'&&ev.counts&&ev.counts.comments!=null)parts.push('关联评论 '+fmt.format(ev.counts.comments)+' 条');
      if(ev.date)parts.push('事件日 '+ev.date);
    }
    meta.textContent=parts.join(' · ');
  }
  function buildFeedback(){
    var list=q('#report .feedback');
    if(!list)return;
    var items=Array.from(list.children);
    var counts=items.map(function(li){
      var s=li.querySelector('strong');
      var m=s?s.textContent.match(/([0-9,]+)\s*条/):null;
      return m?parseInt(m[1].replace(/,/g,''),10):0;
    });
    var max=Math.max.apply(null,counts.concat([1]));
    items.forEach(function(li,i){
      if(li.dataset.enhFeedback==='1')return;
      li.dataset.enhFeedback='1';
      var strong=li.querySelector('strong');
      if(strong&&counts[i]){
        var bar=el('span','enh-heat'),fill=el('i');
        fill.style.width=Math.max(4,Math.round(counts[i]/max*100))+'%';
        bar.append(fill);
        strong.after(bar);
      }
      var quotes=Array.from(li.querySelectorAll('blockquote'));
      if(2>quotes.length)return;
      quotes.slice(1).forEach(function(q){q.classList.add('enh-hidden');});
      var btn=el('button','enh-more','展开 '+(quotes.length-1)+' 条原声');
      btn.type='button';
      btn.addEventListener('click',function(){
        var open=li.classList.toggle('is-open');
        btn.textContent=open?'收起原声':'展开 '+(quotes.length-1)+' 条原声';
      });
      li.append(btn);
    });
  }
  function buildDiffs(){
    var card=findCard('上线前后 7 天');
    if(!card)return;
    card.querySelectorAll('tbody td:last-child').forEach(function(td){
      if(td.dataset.enhDiff==='1')return;
      var txt=td.textContent.trim();
      var m=txt.match(/^([+−-]?)([0-9,]+)$/);
      if(!m)return;
      td.dataset.enhDiff='1';
      var num=parseInt(m[2].replace(/,/g,''),10);
      var neg=(m[1]==='-')||(m[1]==='−');
      td.classList.add(neg?'enh-down':(0===num?'enh-flat':'enh-up'));
      td.textContent=(neg?'↓ −':(0===num?'':'↑ +'))+m[2];
    });
  }
  function buildChartBand(){
    var card=findCard('活动讨论走势');
    var ev=activeEvent();
    if(!card||!ev||!ev.series||2>ev.series.length)return;
    var svg=card.querySelector('svg');
    if(!svg||svg.dataset.enhBand==='1')return;
    var idx=-1;
    ev.series.forEach(function(row,i){if(row.date===ev.date)idx=i;});
    if(0>idx)return;
    var n=ev.series.length,step=574/(n-1),x=48+idx*step;
    var x1=Math.max(48,x-7*step),x2=Math.min(622,x+7*step);
    var band=document.createElementNS('http://www.w3.org/2000/svg','rect');
    band.setAttribute('x',x1.toFixed(1));
    band.setAttribute('y','34');
    band.setAttribute('width',Math.max(0,x2-x1).toFixed(1));
    band.setAttribute('height','147');
    band.setAttribute('fill','rgba(30,103,73,0.06)');
    svg.insertBefore(band,svg.firstChild);
    svg.dataset.enhBand='1';
  }
  var chartTip=null;
  function hideChartTip(){if(chartTip)chartTip.hidden=true;}
  function showChartTip(label,x,y){
    if(!label)return;
    if(!chartTip){
      chartTip=document.createElement('div');
      chartTip.className='enh-chart-tooltip';
      chartTip.setAttribute('role','tooltip');
      document.body.appendChild(chartTip);
    }
    chartTip.textContent=label;
    chartTip.hidden=false;
    var box=chartTip.getBoundingClientRect();
    var left=Math.min(Math.max(12,x-box.width/2),window.innerWidth-box.width-12);
    var top=y-box.height-10;
    if(8>top)top=y+18;
    chartTip.style.left=left+'px';
    chartTip.style.top=top+'px';
  }
  function bindChartDot(dot,label){
    function showDot(){
      var r=dot.getBoundingClientRect();
      dot.classList.add('enh-active');
      showChartTip(label,r.left+r.width/2,r.top);
    }
    function clearDot(){
      dot.classList.remove('enh-active');
      hideChartTip();
    }
    dot.setAttribute('tabindex','0');
    dot.setAttribute('role','img');
    dot.setAttribute('aria-label',label);
    dot.addEventListener('mouseenter',showDot);
    dot.addEventListener('focus',showDot);
    dot.addEventListener('mouseleave',clearDot);
    dot.addEventListener('blur',clearDot);
    var hit=document.createElementNS('http://www.w3.org/2000/svg','circle');
    hit.setAttribute('cx',dot.getAttribute('cx'));
    hit.setAttribute('cy',dot.getAttribute('cy'));
    hit.setAttribute('r','12');
    hit.setAttribute('fill','transparent');
    hit.setAttribute('pointer-events','all');
    hit.setAttribute('class','enh-dot-hit');
    hit.addEventListener('mouseenter',showDot);
    hit.addEventListener('mouseleave',clearDot);
    dot.parentNode.insertBefore(hit,dot.nextSibling);
  }
  function enhanceCharts(){
    var areas=WRAP.querySelectorAll('.chart-area');
    for(var ai=0;areas.length>ai;ai++){
      var dots=areas[ai].querySelectorAll('circle.dot');
      for(var di=0;dots.length>di;di++){
        var dot=dots[di];
        if(dot.dataset.enhTip==='1')continue;
        dot.dataset.enhTip='1';
        var title=dot.querySelector('title');
        var label=title?title.textContent:(dot.getAttribute('aria-label')||'');
        if(title)title.remove();
        if(label)bindChartDot(dot,label);
      }
    }
  }
  function findAiCard(){
    var ai=q('#report > .card.ai');
    if(ai)return ai;
    // E 的报告模板把结论卡渲染成普通 section.card，标题为“DeepSeek 样本摘要”；
    // 这里按标题兜底识别并补上 ai 类，保证重命名、配色和目录项都能生效。
    for(var node of report.querySelectorAll('#report > section.card')){
      var h=node.querySelector('h3');
      if(h&&h.textContent.indexOf('样本摘要')>=0){node.classList.add('ai');return node;}
    }
    return null;
  }
  function buildAiCard(){
    var ai=findAiCard();
    if(!ai)return;
    var h=ai.querySelector('h3');
    if(h)h.textContent='单事件结论';
    var anchor=q('#report > .enh-kpis')||q('#report > .title-card');
    if(anchor&&ai.previousElementSibling!==anchor)anchor.after(ai);
  }
  var b64Decoder=new TextDecoder();
  function decodeB64(value){
    return b64Decoder.decode(Uint8Array.from(atob(value),function(c){return c.charCodeAt(0)}));
  }
  function applyBrandConclusions(){
    if(!data||!data.mk_conclusions)return;
    var pick=q('#brand');
    var node=q('.mk-conclusions');
    if(!pick||!node)return;
    if(node.getAttribute('data-brand')===pick.value)return;
    var encoded=data.mk_conclusions[pick.value];
    if(!encoded)return;
    var holder=document.createElement('div');
    holder.innerHTML=decodeB64(encoded);
    var fresh=holder.querySelector('.mk-conclusions');
    if(!fresh)return;
    node.replaceWith(fresh);
    buildNav();
    updateActive();
  }
  function bindBrandPicker(){
    var pick=q('#brand');
    if(!pick||pick.dataset.mkBound==='1')return;
    pick.dataset.mkBound='1';
    pick.addEventListener('change',function(){applyBrandConclusions();});
  }
  function buildLayout(){
    var stack=q('#report > .stack');
    if(!stack)return;
    var attention=findCard('活动在品牌讨论中的份额');
    var metrics=findCard('上线前后 7 天');
    var feedback=findCard(data&&data.audit&&data.audit.scope==='消费者'?'消费者反馈':'评论反馈');
    if(!attention||!metrics||!feedback)return;
    var row=el('div','enh-row2');
    var left=el('div','enh-col');
    var right=el('div','enh-col');
    left.append(attention,metrics);
    right.append(feedback);
    row.append(left,right);
    report.insertBefore(row,stack);
    stack.remove();
  }
  function buildFloats(){
    nextBtn.hidden=2>WRAP.querySelectorAll('.event-button').length;
  }
  function orderTop(){
    var concl=q('.mk-conclusions'),notice=q('#notice'),bar=q('.toolbar');
    if(!concl||!notice||!bar||!main)return;
    if(concl.compareDocumentPosition(notice)&Node.DOCUMENT_POSITION_FOLLOWING){
      main.insertBefore(notice,concl);
      main.insertBefore(bar,concl);
    }
  }
  function enhance(){
    if(!document.body.contains(report))return;
    buildKpis();
    buildAiCard();
    bindBrandPicker();
    applyBrandConclusions();
    buildNav();
    orderTop();
    updateHero();
    buildNotice();
    buildFeedback();
    buildDiffs();
    buildChartBand();
    enhanceCharts();
    buildLayout();
    buildFloats();
  }
  function onScroll(){updateActive();}
  document.addEventListener('scroll',onScroll,true);
  window.__mkEnhCleanup=function(){
    obs.disconnect();
    document.removeEventListener('scroll',onScroll,true);
    if(timer){clearTimeout(timer);timer=null;}
    if(nav)nav.remove();
    if(hero)hero.remove();
    if(floats)floats.remove();
    if(chartTip){chartTip.remove();chartTip=null;}
  };
  enhance();
  setTimeout(enhance,150);
})();
"""


_MK_EVENT_TYPES = {
    "跨界联名": "联名",
    "IP 联名": "联名",
    "联名": "联名",
    "品牌周年活动": "周年/促销",
    "促销": "促销",
    "季节限定回归": "新品",
    "新品": "新品",
}


def _mk_num(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _mk_lift(before, after):
    if before is None or after is None or before <= 0:
        return None
    return (after / before - 1) * 100


def _mk_pct(value, digits=1, signed=False):
    if value is None:
        return "—"
    return f"{value:+.{digits}f}%" if signed else f"{value:.{digits}f}%"


def _mk_pp(value):
    if value is None:
        return "—"
    return f"{value:+.1f}pp"


def _mk_event_metric(ev: dict) -> dict:
    counts = ev.get("counts") or {}
    periods = ev.get("periods") or {}
    share7 = ev.get("note_share_7d") or {}
    before = share7.get("before") or {}
    after = share7.get("after") or {}

    def avg(block, edge):
        node = periods.get(block) or {}
        return _mk_num(node.get(f"average_{edge}"))

    notes_b, notes_a = avg("notes", "before"), avg("notes", "after")
    comments_b, comments_a = avg("comments", "before"), avg("comments", "after")
    direct_b, direct_a = avg("direct_comments", "before"), avg("direct_comments", "after")
    notes_lift = _mk_lift(notes_b, notes_a)
    comments_lift = _mk_lift(comments_b, comments_a)
    direct_lift = _mk_lift(direct_b, direct_a)

    direct_comments = _mk_num(counts.get("direct_comments")) or 0.0
    comments = _mk_num(counts.get("comments")) or 0.0
    direct_rate = (direct_comments / comments * 100) if comments else None

    brand_before = _mk_num(before.get("brand_notes")) or 0.0
    brand_after = _mk_num(after.get("brand_notes")) or 0.0
    event_before = _mk_num(before.get("event_notes")) or 0.0
    event_after = _mk_num(after.get("event_notes")) or 0.0
    share_diff = _mk_num(share7.get("difference_pp"))

    incomparable = event_before <= 0
    low_sample = (min(brand_before, brand_after) < 20) or (comments < 300)

    if incomparable:
        verdict, tone = "不可比", "none"
    elif direct_rate is not None and direct_rate >= 4 and direct_lift is not None and direct_lift > 0:
        verdict, tone = "讨论型", "talk"
    elif (direct_lift is not None and direct_lift <= 0) or (direct_rate is not None and direct_rate < 2):
        verdict, tone = "曝光型", "expo"
    else:
        verdict, tone = "混合型", "none"
    if low_sample and not incomparable:
        verdict += "（样本小）"

    feedback = ev.get("feedback") or []
    outcome = ev.get("outcome") or {}
    return {
        "id": ev.get("id"),
        "brand": ev.get("brand") or "—",
        "title": ev.get("title") or "",
        "type": ev.get("type") or "",
        "date": ev.get("date") or "",
        "counts": counts,
        "direct_rate": direct_rate,
        "notes_b": notes_b,
        "notes_a": notes_a,
        "comments_b": comments_b,
        "comments_a": comments_a,
        "direct_b": direct_b,
        "direct_a": direct_a,
        "notes_lift": notes_lift,
        "comments_lift": comments_lift,
        "direct_lift": direct_lift,
        "share_diff": share_diff,
        "event_before": event_before,
        "event_after": event_after,
        "brand_before": brand_before,
        "brand_after": brand_after,
        "top_theme": feedback[0] if feedback else None,
        "feedback": feedback,
        "outcome_text": (outcome.get("text") if isinstance(outcome, dict) else "") or "",
        "verdict": verdict,
        "tone": tone,
        "incomparable": incomparable,
        "low_sample": low_sample,
    }


def _mk_event_points(m: dict) -> dict:
    counts = m["counts"]
    notes = int(round(_mk_num(counts.get("notes")) or 0))
    comments = int(round(_mk_num(counts.get("comments")) or 0))
    direct = int(round(_mk_num(counts.get("direct_comments")) or 0))

    s1 = (
        f"{notes:,} 篇活动笔记、{comments:,} 条关联评论；"
        f"直接提及 {direct:,} 条，提及率 {_mk_pct(m['direct_rate'])}。"
    )
    if m["low_sample"] and not m["incomparable"]:
        s1 += " 样本量偏小。"

    if m["incomparable"]:
        s2 = (
            f"前 7 天活动笔记 0 篇（0/{int(m['brand_before'])}），"
            f"后 7 天 {int(m['event_after'])} 篇（{int(m['event_after'])}/{int(m['brand_after'])}）；"
            "零基线导致 lift 与份额变化不可比。"
        )
    else:
        def pair(before, after):
            if before is None or after is None:
                return "—→—"
            return f"{before:.2f}→{after:.2f}"

        s2 = (
            f"活动笔记日均 {pair(m['notes_b'], m['notes_a'])}（{_mk_pct(m['notes_lift'], signed=True)}），"
            f"关联评论 {pair(m['comments_b'], m['comments_a'])}（{_mk_pct(m['comments_lift'], signed=True)}），"
            f"直接提及 {pair(m['direct_b'], m['direct_a'])}（{_mk_pct(m['direct_lift'], signed=True)}）。"
        )
        if m["low_sample"]:
            s2 += " 绝对量较小，变化不宜过度解读。"

    theme_bits = []
    for theme in m["feedback"][:2]:
        label = theme.get("label")
        if not label:
            continue
        count = int(round(_mk_num(theme.get("count")) or 0))
        theme_bits.append(f"{label} {count:,} 条")
    s3 = (
        "关联评论关键词计数：" + ("、".join(theme_bits) if theme_bits else "暂无主题样本")
        + "；该计数覆盖全部关联评论，不是活动专属评论。"
    )
    if "下架" in m["outcome_text"]:
        s3 += " 同期公开报道显示联名周边已下架，但关键词主题没有质量/破损类，存在漏检。"
    elif "售罄" in m["outcome_text"]:
        s3 += " 公开报道提到部分套餐售罄，供给信号需要与声量同屏解读。"

    if m["incomparable"]:
        verdict_text = "判定：不可比。前 7 天没有活动笔记，份额变化与 lift 不能当活动效果。"
    elif "讨论型" in m["verdict"]:
        verdict_text = "判定：讨论型。声量与直接提及同步上升，活动机制值得复用；供给/履约抱怨需同步管理。"
    elif "曝光型" in m["verdict"]:
        verdict_text = "判定：曝光型。声量主要来自活动笔记，直接提及没有同步上升；若目标是引发讨论，应把活动信息做成评论钩子。"
    else:
        verdict_text = "判定：混合型。声量有提升，但活动讨论的持续性还需更多窗口观察。"
    if m["low_sample"] and not m["incomparable"]:
        verdict_text += " 样本量小，结论仅作方向性参考。"

    return {
        "points": [
            {"text": s1, "evidence": ["S1"]},
            {"text": s2, "evidence": ["S2"]},
            {"text": s3, "evidence": ["S3"]},
            {"text": verdict_text, "evidence": ["S1", "S2", "S3"]},
        ]
    }


def _conclusion_section(metrics: list[dict], brand: str, public_events: int = 0) -> str:
    """生成单个品牌的结论区 HTML；metrics 只包含该品牌的样本内事件。"""
    brand_label = html_lib.escape(brand)
    head = (
        '<div class="mk-conclusions-head"><div>'
        f'<span class="mk-conclusions-kicker">结论摘要 · {brand_label}</span>'
        "<h2>先看结论，再看数据</h2></div>"
        '<span class="mk-conclusions-badge">描述性 · 无对照组</span></div>'
    )
    open_tag = (
        '<section class="mk-conclusions" id="mk-conclusions" '
        f'data-brand="{brand_label}">'
    )

    if not metrics:
        msg = f"{brand}暂无样本内营销事件"
        if public_events:
            msg += f"，只有 {public_events} 个公开案例"
        msg += "，缺少前后 7 天本地样本，无法生成对比结论。可展开下方事件卡片查看公开资料。"
        return (
            open_tag
            + head
            + f'<p class="mk-conclusions-empty">{html_lib.escape(msg)}</p>'
            + "</section>"
        )

    order = {"讨论型": 0, "曝光型": 1, "混合型": 2, "不可比": 3}
    metrics = sorted(
        metrics,
        key=lambda m: (order.get(m["verdict"].split("（")[0], 9), -(m["direct_rate"] or 0)),
    )
    n = len(metrics)
    discussion = [m for m in metrics if m["verdict"].startswith("讨论型")]

    def lift_text(value):
        return _mk_pct(value, signed=True) if value is not None else "—"

    if n == 1:
        m = metrics[0]
        if m["incomparable"]:
            total = (
                f"{brand}这场活动前 7 天没有活动笔记（0/{int(m['brand_before'])}），"
                "份额变化与 lift 是零基线结果，不能当活动效果；"
                f"直接提及率 {_mk_pct(m['direct_rate'])}。"
            )
        else:
            change = (
                f"笔记日均 {lift_text(m['notes_lift'])}、"
                f"直接提及 {lift_text(m['direct_lift'])}、"
                f"活动笔记份额 {_mk_pp(m['share_diff'])}；"
                f"直接提及率 {_mk_pct(m['direct_rate'])}。"
            )
            if discussion:
                total = f"{brand}这场有样本活动实现了声量与直接讨论双升：" + change
            else:
                total = f"{brand}这场活动" + change
            if m["low_sample"]:
                total += " 样本量小，结论仅作方向性参考。"
        total += "活动声量不等于活动讨论。"
    else:
        if len(discussion) == 1:
            best = discussion[0]
            total = (
                f"{brand} {n} 场有样本活动中，只有一场实现声量与直接讨论双升："
                f"笔记日均 {lift_text(best['notes_lift'])}、"
                f"直接提及 {lift_text(best['direct_lift'])}、"
                f"活动笔记份额 {_mk_pp(best['share_diff'])}；"
                f"直接提及率 {_mk_pct(best['direct_rate'])}。"
            )
        elif len(discussion) > 1:
            total = (
                f"{brand} {n} 场有样本活动中，"
                f"有 {len(discussion)} 场实现了声量与直接讨论双升。"
            )
        else:
            total = f"{brand} {n} 场有样本活动中，没有一场实现声量与直接提及同步上升。"
        others = []
        for m in metrics:
            if m in discussion:
                continue
            if m["incomparable"]:
                others.append("一场因前 7 天零基线不可比")
            elif m["direct_lift"] is not None:
                others.append(f"一场直接提及 {lift_text(m['direct_lift'])}")
        if others:
            total += "其余：" + "；".join(others) + "。"
        total += "活动声量不等于活动讨论。"

    theme_bits = []
    for m in metrics:
        theme = m["top_theme"]
        if not theme or not theme.get("label"):
            continue
        count = int(round(_mk_num(theme.get("count")) or 0))
        prefix = "" if n == 1 else m["brand"]
        theme_bits.append(f"{prefix}「{theme['label']}」{count:,} 条")
    if theme_bits:
        lead = f"{brand}这场活动的主题结构：" if n == 1 else f"{brand} {n} 场的主题结构不同："
        structure = lead + "；".join(theme_bits) + "。"
    else:
        structure = f"{brand}的样本活动暂无主题样本。"
    structure += "主题计数覆盖全部关联评论，不能直接当作活动专属讨论。"

    risk_bits = []
    for m in metrics:
        if m["incomparable"]:
            risk_bits.append(
                f"{m['brand']}前 7 天活动笔记为 0（0/{int(m['brand_before'])}），"
                f"{_mk_pp(m['share_diff'])} 是零基线结果，不能当活动效果"
            )
        elif m["low_sample"]:
            risk_bits.append(
                f"{m['brand']}份额样本仅 {int(m['brand_before'])}→{int(m['brand_after'])} 篇，"
                "结论只作方向性参考"
            )
        if "下架" in m["outcome_text"]:
            risk_bits.append(
                f"{m['brand']}联名期间出现周边下架的公开报道，"
                "但反馈主题没有质量/破损类，存在漏检"
            )
        elif "售罄" in m["outcome_text"]:
            risk_bits.append(
                f"{m['brand']}公开报道提到部分套餐售罄，供给信号需与声量同屏解读"
            )
    if risk_bits:
        risk = "；".join(risk_bits)
    else:
        risk = f"{brand}暂无明显风险信号，但仍需注意小样本与关键词口径"
    risk = risk.rstrip("。；") + "。以上均为描述性判断，不构成因果结论。"

    cards = [("总判断", total), ("主题结构", structure), ("风险与不可比", risk)]
    cards_html = "".join(
        f'<article class="mk-conclusion"><span class="mk-conclusion-tag">{html_lib.escape(tag)}</span>'
        f"<p>{html_lib.escape(text)}</p></article>"
        for tag, text in cards
    )

    rows = []
    for m in metrics:
        type_label = _MK_EVENT_TYPES.get(m["type"], m["type"] or "—")
        notes_lift = "—（零基线）" if m["incomparable"] else _mk_pct(m["notes_lift"], digits=0, signed=True)
        direct_lift = "—" if m["direct_lift"] is None else _mk_pct(m["direct_lift"], digits=0, signed=True)
        share = "不可比" if m["incomparable"] else _mk_pp(m["share_diff"])
        theme = m["top_theme"]
        theme_text = (
            f"{theme['label']} {int(round(_mk_num(theme.get('count')) or 0)):,}"
            if theme and theme.get("label")
            else "—"
        )
        display_title = m["title"]
        if display_title.startswith(m["brand"]):
            display_title = display_title[len(m["brand"]):].lstrip(" ×")
        rows.append(
            "<tr>"
            f"<td><strong>{html_lib.escape(m['brand'])}</strong>"
            f"<small>{html_lib.escape(display_title)}</small></td>"
            f"<td>{html_lib.escape(type_label)}</td>"
            f'<td class="num">{html_lib.escape(notes_lift)}</td>'
            f'<td class="num">{html_lib.escape(direct_lift)}</td>'
            f'<td class="num">{_mk_pct(m["direct_rate"])}</td>'
            f'<td class="num">{html_lib.escape(share)}</td>'
            f"<td>{html_lib.escape(theme_text)}</td>"
            f'<td><span class="mk-verdict {m["tone"]}">{html_lib.escape(m["verdict"])}</span></td>'
            "</tr>"
        )

    sample_bits = [
        f"{m['brand']} {int(m['brand_before'])}→{int(m['brand_after'])} 篇"
        for m in metrics
    ]
    note = (
        "份额样本：" + "，".join(sample_bits)
        + "；无对照组、无显著性检验，以上为描述性判断。"
        "反馈主题为全部关联评论的关键词计数，非活动专属。"
    )
    if public_events:
        note += f"另有 {public_events} 个公开案例（无本地样本）未纳入前后对比。"

    return (
        open_tag
        + head
        + f'<div class="mk-conclusions-grid">{cards_html}</div>'
        + '<div class="mk-conclusions-table"><table><thead><tr>'
        + "<th>事件</th><th>类型</th><th>笔记日均</th><th>直接提及日均</th>"
        + "<th>直接提及率</th><th>份额变化</th><th>主导主题</th><th>判定</th>"
        + f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
        + f'<p class="mk-conclusions-note">{html_lib.escape(note)}</p>'
        + "</section>"
    )


def build_marketing_conclusions(marketing_data) -> tuple[str, dict, dict]:
    """按现有标准表生成确定性的营销结论层，并返回注入报告的数据。

    - 不调用大模型，所有数字来自 marketing_data.json；
    - 返回 (preamble_html, ai_map, brand_html)：preamble_html 是报告初始品牌的
      结论区，brand_html 是各品牌结论区的 base64 编码（切换品牌时由页面脚本替换），
      ai_map 注入 #report-data 的 event.ai，驱动单事件结论卡。
    """
    if not marketing_data:
        return "", {}, {}

    events = marketing_data.get("events") or []
    metrics = []
    public_counts = {}
    brands = []
    for ev in events:
        brand = ev.get("brand") or "—"
        if brand not in brands:
            brands.append(brand)
        if ev.get("evidence") == "public":
            public_counts[brand] = public_counts.get(brand, 0) + 1
        if ev.get("evidence") != "sample" or not ev.get("counts") or not ev.get("periods"):
            continue
        try:
            metrics.append(_mk_event_metric(ev))
        except Exception:  # noqa: BLE001 - 单条数据异常不影响整页
            continue
    if not metrics:
        return "", {}, {}

    ai_map = {m["id"]: _mk_event_points(m) for m in metrics if m["id"]}

    by_brand = {}
    for m in metrics:
        by_brand.setdefault(m["brand"], []).append(m)
    variants = {
        brand: _conclusion_section(by_brand.get(brand, []), brand, public_counts.get(brand, 0))
        for brand in brands
    }
    default_brand = events[0].get("brand") if events else brands[0]
    preamble = variants.get(default_brand) or variants[brands[0]]
    encoded = {
        brand: base64.b64encode(section.encode("utf-8")).decode("ascii")
        for brand, section in variants.items()
    }
    return preamble, ai_map, encoded


def _inject_marketing_ai(text: str, ai_map: dict, brand_conclusions: dict | None = None) -> str:
    """把单事件结论和按品牌结论写进报告内嵌的 #report-data。"""
    if not ai_map and not brand_conclusions:
        return text
    match = re.search(r'(<script[^>]*id="report-data"[^>]*>)(.*?)(</script>)', text, re.S)
    if not match:
        return text
    try:
        data = json.loads(match.group(2))
    except Exception:  # noqa: BLE001
        return text
    for event in data.get("events") or []:
        ai = ai_map.get(event.get("id"))
        if ai:
            event["ai"] = ai
    if brand_conclusions:
        data["mk_conclusions"] = brand_conclusions
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return text[:match.start(2)] + payload + text[match.end(2):]


def _render_inline_html_report(
    path: Path,
    ai_map: dict | None = None,
    preamble: str = "",
    brand_conclusions: dict | None = None,
) -> bool:
    """把完整 HTML 报告内联进页面（不用 iframe），失败时返回 False 交由调用方兜底。

    - 报告自带的 <style> 用 @scope 限制在 .mk-report 内，避免污染宿主页面；
    - DOMPurify 会整段删除正文含 "<" 的 <script>，因此脚本转 base64 后用无 "<" 的装载器注入。
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        if ai_map or brand_conclusions:
            text = _inject_marketing_ai(text, ai_map or {}, brand_conclusions)
        style_match = re.search(r"<style[^>]*>(.*?)</style>", text, re.S)
        body_match = re.search(r"<body[^>]*>(.*)</body>", text, re.S)
        if not style_match or not body_match:
            return False

        css = style_match.group(1).replace(":root{", ":scope{", 1).replace("body{", ":scope{", 1)
        body = body_match.group(1)
        if preamble:
            marker = '<main class="wrap">'
            if marker in body:
                body = body.replace(marker, marker + preamble, 1)
            else:
                body = preamble + body

        start = body.find("<script>\n'use strict';")
        if start < 0:
            start = body.rfind("<script>")
        close = body.find("</script>", start)
        if start < 0 or close <= start:
            return False
        js = body[start + len("<script>"):close]
        encoded = base64.b64encode(js.encode("utf-8")).decode("ascii")
        loader = (
            "<script>(()=>{const s=document.createElement('script');"
            "s.textContent=new TextDecoder().decode(Uint8Array.from(atob('"
            + encoded
            + "'),c=>c.charCodeAt(0)));document.body.appendChild(s);s.remove();})();</script>"
        )
        body = body[:start] + loader + body[close + len("</script>"):]

        # Streamlit 全局给 ul/ol/dl 加了 padding-left，这里还原报告自己的缩进
        padding = (
            "<style>.mk-report ul,.mk-report ol,.mk-report dl{padding-left:0}"
            ".mk-report .nodes{padding-left:15px}"
            ".mk-report .inspection ul{padding-left:18px}"
            ".mk-report ol.ai{padding-left:20px}</style>"
        )
        st.html(
            f'<div class="mk-report">{body}</div>{padding}'
            f"<style>@scope (.mk-report) {{\n{css}\n}}</style>"
            f"<style>{_MK_ENHANCE_CSS}</style>"
            f"<script>{_MK_ENHANCE_JS}</script>",
            unsafe_allow_javascript=True,
        )
        return True
    except Exception:  # noqa: BLE001 - 内联失败时退回 iframe
        return False


def render_artifacts(module: str, owner: str) -> bool:
    """在分页底部渲染该模块的自由成果；没有成果时返回 False。"""
    items = discover_artifacts(module)
    if not items:
        return False

    out_dir = module_output_dir(module)
    st.divider()
    st.markdown(f"### 📦 {owner} 的补充成果")
    st.caption("组员自由交付的可视化 / 分析结果，内容与顶部筛选无关。")
    for index, item in enumerate(items):
        with st.expander(item["title"], expanded=(index == 0)):
            if item.get("caption"):
                st.caption(item["caption"])
            path = _safe_artifact_path(out_dir, item["file"])
            if path is None or not path.exists():
                st.warning(f"文件缺失或路径越界：`{item['file']}`")
                continue
            _render_artifact(item, path)
    return True


# 竞品单页增强层：参考营销页的标题区、KPI 条、分页吸顶条与分区色标。
_COMP_ENHANCE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;500;600;700&family=Noto+Sans+SC:wght@300;400;500;600&display=swap');
:root{--enh-green:#1e6749;--enh-line:#dce5dd;--enh-surface:#fffefa;--enh-page:#f4f6ef;--enh-mint:#e2efe4;--enh-ink:#232e28;--enh-muted:#5b6c62;--enh-gold:#a07828}
html{scroll-behavior:smooth}
body{background:var(--enh-page);color:var(--enh-ink);font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;font-size:14px;line-height:1.75}
header{position:relative;background:linear-gradient(135deg,#163b2e 0%,#123127 62%,#1b4a38 100%);padding:54px max(5%,calc((100vw - 1120px)/2)) 30px;overflow:hidden}
header::after{content:"";position:absolute;inset:0;background:linear-gradient(135deg,rgba(100,200,120,.07) 0%,transparent 60%);pointer-events:none}
header>*{position:relative;z-index:1}
header h1{font-family:"Noto Serif SC",serif;font-size:clamp(34px,4.6vw,54px);line-height:1.18;letter-spacing:-.02em;margin:14px 0 0;color:#fff}
header .enh-kicker{display:inline-block;background:rgba(100,200,130,.16);color:#9de8b4;font-size:11px;letter-spacing:.2em;font-weight:500;padding:3px 12px;border-radius:20px}
header .enh-sub{margin:12px 0 0;font-size:14px;color:#a8c8b4;max-width:640px}
header .enh-hero{position:absolute;right:max(5%,calc((100vw - 1120px)/2));top:50%;transform:translateY(-50%);text-align:right;font-size:12px;color:#a8c8b4;max-width:320px;line-height:1.7;z-index:2}
header .enh-hero-label{display:block;letter-spacing:.16em;font-size:10px;color:#7a9e88}
header .enh-hero strong{display:block;font-family:"Noto Serif SC",serif;font-size:24px;line-height:1.35;color:#9de8b4;margin-top:4px}
header .enh-hero span{display:block;margin-top:2px}
header nav{display:none!important}
@media(max-width:900px){header{padding-top:36px}header .enh-hero{display:none}}
.enh-nav{display:flex;gap:28px;width:100%;max-width:100%;padding:0;margin:0;background:transparent;border:0;border-bottom:1px solid var(--enh-line);border-radius:0;box-shadow:none}
.enh-nav a{padding:15px 0 12px;border-radius:0;font-size:13px;font-weight:500;color:var(--enh-muted);text-decoration:none;white-space:nowrap;position:relative}
.enh-nav a:hover{background:transparent;color:var(--enh-green)}
.enh-nav a.active{background:transparent;color:var(--enh-green);font-weight:600}
.enh-nav a.active::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--enh-green);border-radius:2px 2px 0 0}
#period{padding:16px 0 0;margin:0;background:transparent;border:0;border-radius:0;color:#7b8b81;font-size:12px;line-height:1.6}
.enh-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0;margin:14px 0 6px;border-top:1px solid var(--enh-line);border-bottom:1px solid var(--enh-line)}
.enh-kpi{display:flex;flex-direction:column;gap:2px;padding:16px 22px;background:transparent;border:0;border-left:1px solid var(--enh-line);border-radius:0;box-shadow:none}
.enh-kpi:first-child{border-left:0;padding-left:0}
.enh-kpi span{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:#7b8b81}
.enh-kpi strong{font-family:"Noto Serif SC",serif;font-size:30px;line-height:1.2;font-variant-numeric:tabular-nums;color:var(--enh-green);font-weight:600}
.enh-kpi small{font-size:11.5px;color:#8a998f}
main{max-width:1120px;margin:auto;padding:0 20px 64px;background:transparent}
main > section{position:relative;background:transparent;border:0;border-radius:0;box-shadow:none;padding:36px 0 10px}
main > section:first-of-type{background:transparent;border:0;border-bottom:1px solid var(--enh-line);display:flex;flex-wrap:wrap;align-items:flex-end;gap:8px 16px;padding:26px 0 24px}
main > section:first-of-type > h2{flex-basis:100%;margin:0 0 2px}
main > section:first-of-type label{margin:0;flex:1 1 150px;min-width:140px}
main > section:first-of-type label:has(input[type=checkbox]){flex:0 0 auto;min-width:0;align-self:center}
main section > h2{font-family:"Noto Serif SC",serif;font-size:28px;font-weight:600;letter-spacing:-.01em;color:var(--enh-ink);margin:0 0 14px}
main section > h2::before{display:block;font-family:"Noto Sans SC",sans-serif;font-size:10px;font-weight:500;letter-spacing:.3em;text-transform:uppercase;color:var(--enh-green);margin-bottom:8px}
main > section:first-of-type > h2::before{content:"02 · 筛选口径"}
main > section#single > h2::before{content:"03 · 商品竞品分析"}
main > section#overview > h2::before{content:"04 · 品牌总体仪表盘"}
main article{position:relative;background:transparent;border:0;border-top:1px solid var(--enh-line);border-radius:0;box-shadow:none;padding:28px 0 6px;margin:0;transition:none}
main article:hover{box-shadow:none}
main .enh-chart-surface{background:var(--enh-surface);border:1px solid var(--enh-line);border-radius:14px;padding:14px 16px 8px;margin:10px 0 4px;box-sizing:border-box;overflow:hidden}
main .enh-chart-surface .js-plotly-plot{width:100%!important}
main .enh-chart-surface:hover{border-color:#c6dccd}
main .scroll{margin-top:10px;padding:12px 16px 6px;background:var(--enh-surface);border:1px solid var(--enh-line);border-radius:14px;box-sizing:border-box}
.comp-conclusions-table{margin-top:18px;padding:12px 16px 6px;background:var(--enh-surface);border:1px solid var(--enh-line);border-radius:14px;box-sizing:border-box}
main article h3{font-family:"Noto Serif SC",serif;font-size:20px;font-weight:600;color:var(--enh-ink);margin:0 0 8px}
main article h3::before{content:none}
main table{font-size:13px}
main th{background:transparent;color:#7b8b81;font-weight:500;font-size:11px;letter-spacing:.06em;border-bottom:1px solid var(--enh-line);padding:9px 10px}
main td,main th{border-bottom:1px solid #e6ece6;padding:10px;text-align:left}
main tbody tr:nth-child(even){background:transparent}
main tbody tr:hover{background:#fafcf8}
main details{margin-top:10px}
main summary{display:inline-flex;align-items:center;gap:6px;padding:0;border:0;border-radius:0;background:transparent;color:var(--enh-green);font-size:12.5px;font-weight:600;list-style:none;cursor:pointer;margin-top:8px}
main summary::-webkit-details-marker{display:none}
main summary::before{content:"▸";font-size:10px;transition:transform .15s;color:var(--enh-green)}
main details[open] summary::before{transform:rotate(90deg)}
main summary:hover{background:transparent;text-decoration:underline;text-underline-offset:3px}
main blockquote{border-left:2px solid #b9d4c2;background:#f7faf5;border-radius:0 8px 8px 0;padding:12px 16px}
.quote-brand-card,.evidence-brand-card{background:#fff;border:1px solid var(--enh-line);border-radius:12px;box-shadow:none;padding:18px}
.compare-strip .spec-card{border-radius:12px;box-shadow:none;background:#fff}
.compare-strip .spec-card:first-child{background:#f2f8f3}
.comp-conclusions{margin:0;padding:38px 0 34px;background:transparent;border:0;border-bottom:1px solid var(--enh-line);border-radius:0;box-shadow:none}
.comp-conclusions::before{content:"01 · 竞品结论";display:block;font-size:10px;font-weight:500;letter-spacing:.3em;color:var(--enh-green);margin-bottom:10px}
.comp-conclusions-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:16px}
.comp-kicker{display:none}
.comp-conclusions h2{margin:0;font-family:"Noto Serif SC",serif;font-size:32px;font-weight:600;line-height:1.25;color:var(--enh-ink);letter-spacing:-.02em}
.comp-badge{font-size:11px;padding:4px 10px;border-radius:999px;border:1px solid var(--enh-line);background:transparent;color:var(--enh-muted);white-space:nowrap;margin-top:8px}
.comp-conclusion-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;border-top:1px solid var(--enh-line);border-bottom:1px solid var(--enh-line);padding:20px 0;margin-top:16px}
.comp-conclusion{padding:0 26px;background:transparent;border:0;border-left:1px solid var(--enh-line);border-radius:0}
.comp-conclusion:first-child{padding-left:0;border-left:0}
.comp-conclusion-tag{font-size:10px;font-weight:500;color:#7b8b81;letter-spacing:.12em;text-transform:uppercase}
.comp-conclusion strong{display:block;margin-top:6px;font-family:"Noto Serif SC",serif;font-size:32px;font-weight:600;line-height:1.2;color:var(--enh-green);font-variant-numeric:tabular-nums}
.comp-conclusion p{margin:8px 0 0;font-size:12.5px;line-height:1.7;color:var(--enh-muted)}
.comp-conclusions-table{margin-top:22px;overflow-x:auto}
.comp-conclusions-table table{width:100%;border-collapse:collapse;font-size:12.5px}
.comp-conclusions-table th{text-align:left;font-weight:500;color:#7b8b81;background:transparent;padding:9px 10px;border-bottom:1px solid var(--enh-line);font-size:11px;letter-spacing:.06em;white-space:nowrap}
.comp-conclusions-table td{padding:11px 10px;border-top:1px solid #e6ece6;color:var(--enh-ink);vertical-align:top}
.comp-conclusions-table td.num{white-space:nowrap;font-variant-numeric:tabular-nums}
.comp-conclusions-table tr.comp-current td{background:transparent;font-weight:600}
.comp-conclusions-table td.comp-best{color:var(--enh-green);font-weight:700;background:var(--enh-mint)}
.comp-note{margin:12px 0 0;font-size:11.5px;line-height:1.7;color:#8a998f}
.comp-brandbar{display:flex;flex-wrap:wrap;align-items:center;gap:7px;margin:0 0 20px}
.comp-brandbar-label{font-size:11px;color:#7b8b81;letter-spacing:.08em;margin-right:2px}
.comp-brandbar button{font:inherit;font-size:12px;line-height:1.2;padding:4px 13px;border:1.5px solid #c9d6cd;border-radius:999px;background:transparent;color:var(--enh-muted);cursor:pointer;opacity:.78;transition:all .18s}
.comp-brandbar button:hover{opacity:1;border-color:var(--enh-green)}
.comp-brandbar button.active{background:var(--enh-green);border-color:var(--enh-green);color:#fff;opacity:1;font-weight:500}
.comp-subnav{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 10px}
.comp-subnav button{font:inherit;font-size:12.5px;font-weight:500;padding:6px 14px;border:1px solid var(--enh-line);border-radius:999px;background:#fff;color:var(--enh-muted);cursor:pointer;transition:all .15s}
.comp-subnav button:hover{background:var(--enh-mint);color:var(--enh-green);border-color:#c6dccd}
.comp-subnav button.active{background:var(--enh-mint);border-color:#b7d3c1;color:var(--enh-green);font-weight:600}
#product.view-sum{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 52px;align-items:start}
#product.view-sum > article{margin:0;min-width:0;padding:26px 0 4px}
#product.view-sum .comp-sec-profile{order:1}
#product.view-sum .comp-sec-aspect{order:2}
#product.view-sum .comp-sec-similar{grid-column:1/-1;order:3}
@media(max-width:900px){.comp-conclusions{padding:30px 0 26px}.comp-conclusion-grid{grid-template-columns:1fr;padding:4px 0}.comp-conclusion{padding:14px 0;border-left:0;border-top:1px solid var(--enh-line)}.comp-conclusion:first-child{padding-top:4px;border-top:0}#product.view-sum{grid-template-columns:1fr;gap:0}#product.view-sum > article{grid-column:1/-1}}
@media(max-width:760px){.enh-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.enh-kpi:nth-child(odd){border-left:0;padding-left:0}.enh-nav{width:100%;overflow-x:auto;flex-wrap:nowrap}main > section:first-of-type label{flex:1 1 100%}}
"""

_COMP_ENHANCE_JS = r"""
(function(){
  if(window.__compEnhanced)return;
  window.__compEnhanced=true;
  var header=document.querySelector('header');
  var main=document.querySelector('main');
  if(!header||!main)return;

  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}

  var h1=header.querySelector('h1');
  if(h1&&!header.querySelector('.enh-kicker')){
    h1.parentNode.insertBefore(el('span','enh-kicker','Module 2 · 竞品分析'),h1);
    h1.insertAdjacentElement('afterend',el('p','enh-sub','商品级证据链 × 品牌总体仪表盘 · 可回查原文与比较证据'));
  }
  var hero=el('div','enh-hero');
  hero.append(
    el('span','enh-hero-label','文本覆盖'),
    el('strong',null,'—'),
    el('span',null,'商品级对比 · 品牌仪表盘')
  );
  hero.querySelector('strong').id='enh-range';
  hero.querySelectorAll('span')[1].id='enh-note';
  header.appendChild(hero);

  var oldNav=header.querySelector('nav');
  var nav=el('nav','enh-nav');
  nav.setAttribute('aria-label','竞品分析分页');
  var tabs=[['single','商品竞品分析'],['overview','品牌总体仪表盘']];
  tabs.forEach(function(t){
    var a=el('a',null,t[1]);
    a.href='#'+t[0];
    a.dataset.key=t[0];
    a.addEventListener('click',function(e){
      e.preventDefault();
      var orig=oldNav?oldNav.querySelector('a[href="#'+t[0]+'"]'):null;
      if(orig){orig.click();}
      setActive(t[0]);
      setTimeout(fitHeight,80);
      setTimeout(fitHeight,500);
      setTimeout(function(){wrapCharts();resizeCharts();},160);
      setTimeout(resizeCharts,620);
    });
    nav.appendChild(a);
  });
  if(oldNav)oldNav.style.display='none';
  main.insertBefore(nav,main.firstChild);
  function setActive(key){
    nav.querySelectorAll('a').forEach(function(a){a.classList.toggle('active',a.dataset.key===key);});
  }
  var current=oldNav?oldNav.querySelector('a[aria-current="page"]'):null;
  setActive(current?current.getAttribute('href').slice(1):'single');
  window.addEventListener('hashchange',function(){
    var k=(location.hash||'#single').slice(1);
    if(k==='single'||k==='overview')setActive(k);
    setTimeout(function(){wrapCharts();resizeCharts();},160);
    setTimeout(resizeCharts,620);
  });

  // 初始化「观察品牌」选项并绑定 overview()。
  var focus=document.getElementById('focus');
  if(focus){
    if(!focus.options.length){
      var brandSel=document.getElementById('brand');
      var brandVals=brandSel?Array.from(brandSel.options).map(function(o){return o.value;}):[];
      brandVals.forEach(function(v){focus.add(new Option(v,v));});
    }
    if(window.__compBrand){
      var wanted=String(window.__compBrand);
      for(var oi=0;oi<focus.options.length;oi++){
        if(focus.options[oi].value===wanted){focus.value=wanted;break;}
      }
      // 顶部「主品牌」同时驱动商品分析，避免结论与下方商品筛选各说各话。
      var brandSel0=document.getElementById('brand');
      if(brandSel0){
        for(var bi=0;bi<brandSel0.options.length;bi++){
          if(brandSel0.options[bi].value===wanted){brandSel0.value=wanted;break;}
        }
        if(window.updateBrand)window.updateBrand();
      }
    }
    focus.onchange=function(){if(window.overview)window.overview();paintConclusions();setTimeout(fitHeight,120);};
  }
  var brandFilter=document.getElementById('brand');
  if(brandFilter){
    brandFilter.addEventListener('change',function(){
      if(focus)focus.value=brandFilter.value;
      if(window.overview)window.overview();
      paintConclusions();
      setTimeout(fitHeight,120);
    });
  }
  ['start','end','kind','valid','topic','cycle'].forEach(function(id){
    var node=document.getElementById(id);
    if(node)node.addEventListener('change',function(){setTimeout(paintConclusions,80);});
  });
  if(window.overview)window.overview();

  var SECTION_MAP={
    '商品档案与覆盖':'comp-sec-profile',
    '提及原文':'comp-sec-quotes',
    '最相似的五款商品':'comp-sec-similar',
    '分维度口碑':'comp-sec-aspect',
    '勾选对比商品':'comp-sec-compare'
  };
  var currentView='sum';
  function tagProductSections(){
    var product=document.getElementById('product');
    if(!product)return null;
    Array.from(product.children).forEach(function(a){
      if(a.tagName!=='ARTICLE')return;
      var h=a.querySelector('h3');
      var t=h?h.textContent.trim():'';
      var cls=SECTION_MAP[t];
      if(cls)a.classList.add(cls);
    });
    return product;
  }
  function applyProductView(){
    var product=document.getElementById('product');
    if(!product)return;
    var arts=Array.from(product.children).filter(function(n){return n.tagName==='ARTICLE';});
    if(!arts.length)return;
    product.classList.remove('view-sum','view-evidence','view-compare');
    product.classList.add('view-'+currentView);
    arts.forEach(function(a){
      var visible=currentView==='sum'
        ? !a.classList.contains('comp-sec-quotes')&&!a.classList.contains('comp-sec-compare')
        : currentView==='evidence'
          ? a.classList.contains('comp-sec-quotes')
          : a.classList.contains('comp-sec-compare');
      a.style.display=visible?'':'none';
    });
    var dl=document.getElementById('download');
    if(dl)dl.style.display=currentView==='compare'?'':'none';
    var sub=document.getElementById('comp-subnav');
    if(sub)Array.from(sub.children).forEach(function(b){b.classList.toggle('active',b.dataset.view===currentView);});
    setTimeout(fitHeight,60);
  }
  function setupWorkspace(){
    var product=tagProductSections();
    if(!product)return false;
    if(document.getElementById('comp-subnav'))return true;
    var single=document.getElementById('single');
    var sub=el('div','comp-subnav');
    sub.id='comp-subnav';
    [['sum','概览'],['evidence','原文证据'],['compare','逐项对比']].forEach(function(v){
      var b=el('button',null,v[1]);
      b.type='button';
      b.dataset.view=v[0];
      b.onclick=function(){currentView=v[0];applyProductView();};
      sub.append(b);
    });
    var h2=single?single.querySelector('h2'):null;
    if(h2)h2.insertAdjacentElement('afterend',sub);
    else product.parentElement.insertBefore(sub,product);
    applyProductView();
    new MutationObserver(function(){setTimeout(function(){tagProductSections();applyProductView();},0);}).observe(product,{childList:true});
    return true;
  }
  if(!setupWorkspace()){
    var wsTries=0;
    var wsIv=setInterval(function(){if(setupWorkspace()||++wsTries>80)clearInterval(wsIv);},150);
  }

  function fmt(n){return new Intl.NumberFormat('zh-CN').format(n||0);}
  function pct(x){return (x*100).toFixed(1)+'%';}
  var DIM_DEFS=[['口味','口味'],['价格','价格'],['健康','健康']];
  function compStats(){
    var total=D.volume.reduce(function(s,r){return s+r.n;},0);
    var order=[];
    D.volume.forEach(function(r){if(order.indexOf(r.brand_primary)<0)order.push(r.brand_primary);});
    var rows=order.map(function(br){
      var vol=D.volume.filter(function(r){return r.brand_primary===br;}).reduce(function(s,r){return s+r.n;},0);
      var dims={};
      DIM_DEFS.forEach(function(d){
        var rs=D.brand_opinions.filter(function(r){return r.brand===br&&r.dimension===d[0];});
        var pos=0,neg=0,neu=0;
        rs.forEach(function(r){if(r.sentiment==='pos')pos++;else if(r.sentiment==='neg')neg++;else neu++;});
        var n=rs.length;
        dims[d[0]]={n:n,pos:pos,neg:neg,neu:neu,rate:n?pos/n:0};
      });
      return {brand:br,vol:vol,share:total?vol/total:0,dims:dims};
    });
    DIM_DEFS.forEach(function(d){
      var key=d[0];
      var sorted=rows.filter(function(r){return r.dims[key].n>0;}).sort(function(a,b){return b.dims[key].rate-a.dims[key].rate;});
      sorted.forEach(function(r,i){r.dims[key].rank=i+1;});
    });
    return {total:total,rows:rows};
  }
  var concl=null;
  function paintConclusions(){
    if(!D||!D.volume||!D.brand_opinions)return;
    var st=compStats();
    if(!concl){
      concl=el('div','comp-conclusions');
      concl.id='comp-conclusions';
      var head=el('div','comp-conclusions-head');
      var left=el('div');
      left.append(el('span','comp-kicker','结论摘要 · 竞品分析'),el('h2',null,'竞品对比结论'));
      head.append(left,el('span','comp-badge'));
      var bar=el('div','comp-brandbar');
      bar.id='comp-brandbar';
      var grid=el('div','comp-conclusion-grid');
      grid.id='comp-conclusion-grid';
      var tw=el('div','comp-conclusions-table');
      tw.id='comp-conclusions-table';
      concl.append(head,bar,grid,tw,el('p','comp-note',''));
      nav.insertAdjacentElement('afterend',concl);
    }
    var focusEl=document.getElementById('focus');
    var focusBrand=focusEl?focusEl.value:'';
    var cur=st.rows.filter(function(r){return r.brand===focusBrand;})[0]||st.rows[0];
    if(!cur)return;
    concl.querySelector('.comp-badge').textContent=cur.brand+' · 对比 '+(st.rows.length-1)+' 品牌 · '+fmt(st.total)+' 篇文档';
    var bar=concl.querySelector('#comp-brandbar');
    bar.replaceChildren(el('span','comp-brandbar-label','观察品牌'));
    st.rows.slice().sort(function(a,b){return b.vol-a.vol;}).forEach(function(r){
      var btn=el('button',r.brand===cur.brand?'active':null,r.brand);
      btn.type='button';
      btn.onclick=function(){
        var f=document.getElementById('focus');
        if(f)f.value=r.brand;
        var b=document.getElementById('brand');
        if(b){b.value=r.brand;if(b.onchange)b.onchange();}
        if(window.overview)window.overview();
        paintConclusions();
        setTimeout(fitHeight,80);
      };
      bar.append(btn);
    });
    var grid=concl.querySelector('#comp-conclusion-grid');
    grid.replaceChildren();
    function card(tag,strong,text){
      var box=el('div','comp-conclusion');
      box.append(el('span','comp-conclusion-tag',tag),el('strong',null,strong),el('p',null,text));
      return box;
    }
    function dimCard(dim){
      var s=cur.dims[dim];
      var sorted=st.rows.filter(function(r){return r.dims[dim].n>0;}).sort(function(a,b){return b.dims[dim].rate-a.dims[dim].rate;});
      var best=sorted[0],second=sorted[1],worst=sorted[sorted.length-1];
      var tag=dim+' · 第 '+(s.rank||'—')+'/'+sorted.length;
      var text;
      if(dim==='健康'){
        text='五品牌健康口碑均以负面为主，正面率仅 '+pct(worst.dims[dim].rate)+'–'+pct(best.dims[dim].rate)+'，'+
          (s.rank===1?cur.brand+'最高，领先次高的'+second.brand+' '+((s.rate-second.dims[dim].rate)*100).toFixed(1)+'pp。'
                     :cur.brand+'排第 '+s.rank+'，与最高的'+best.brand+'相差 '+((best.dims[dim].rate-s.rate)*100).toFixed(1)+'pp。');
      }else if(s.rank===1){
        text=cur.brand+'以 '+pct(s.rate)+' 居首，领先次高的'+second.brand+' '+((s.rate-second.dims[dim].rate)*100).toFixed(1)+'pp；'+worst.brand+' '+pct(worst.dims[dim].rate)+' 垫底。';
      }else if(cur.brand===worst.brand){
        text=best.brand+'以 '+pct(best.dims[dim].rate)+' 居首，'+cur.brand+'以 '+pct(s.rate)+' 垫底，相差 '+((best.dims[dim].rate-s.rate)*100).toFixed(1)+'pp。';
      }else{
        text=best.brand+'以 '+pct(best.dims[dim].rate)+' 居首，'+cur.brand+'低 '+((best.dims[dim].rate-s.rate)*100).toFixed(1)+'pp；'+worst.brand+' '+pct(worst.dims[dim].rate)+' 垫底。';
      }
      return card(tag,pct(s.rate),text);
    }
    grid.append(dimCard('口味'),dimCard('价格'),dimCard('健康'));
    var tw=concl.querySelector('#comp-conclusions-table');
    var table=el('table'),thead=el('thead'),htr=el('tr');
    ['品牌','声量（份额）','口味正面率','价格正面率','健康正面率'].forEach(function(h){htr.append(el('th',null,h));});
    thead.append(htr);
    var tbody=el('tbody');
    var bestRate={};
    DIM_DEFS.forEach(function(d){
      var k=d[0];
      bestRate[k]=Math.max.apply(null,st.rows.map(function(r){return r.dims[k].n?r.dims[k].rate:-1;}));
    });
    st.rows.slice().sort(function(a,b){return b.vol-a.vol;}).forEach(function(r){
      var tr=el('tr');
      if(r.brand===cur.brand)tr.className='comp-current';
      tr.append(el('td',null,r.brand));
      tr.append(el('td','num',fmt(r.vol)+'（'+pct(r.share)+'）'));
      DIM_DEFS.forEach(function(d){
        var k=d[0],v=r.dims[k];
        var td=el('td','num',v.n?(pct(v.rate)+'（'+fmt(v.n)+'）'):'—');
        if(v.n&&v.rate===bestRate[k])td.className='num comp-best';
        tr.append(td);
      });
      tbody.append(tr);
    });
    table.append(thead,tbody);
    tw.replaceChildren(table);
    concl.querySelector('.comp-note').textContent='正面率 = 正面评价 / 全部方面评价，括号内为样本量；品牌级比较句 '+fmt(D.brand_pairs.length)+' 条、商品级直接比较 '+fmt(D.product_comparisons.length)+' 条，直接胜负证据有限，故以方面口碑做跨品牌对比。按当前筛选实时计算。';
    setTimeout(fitHeight,50);
  }
  paintConclusions();

  function readPeriod(){
    var p=document.getElementById('period');
    if(!p)return null;
    var t=p.textContent||'';
    if(t.indexOf('商品版本')<0)return null;
    function num(re){var m=t.match(re);return m?parseInt(m[1],10):null;}
    var range=t.match(/文本覆盖\s*([0-9-]+)\s*至\s*([0-9-]+)/);
    return {
      range:range?[range[1],range[2]]:null,
      ver:num(/(\d+)\s*条商品版本记录/),
      base:num(/(\d+)\s*个基础商品/),
      aspects:num(/(\d+)\s*条方面评价/),
      direct:num(/(\d+)\s*条直接比较/),
      sub:num(/(\d+)\s*条替代意向/)
    };
  }
  var kpiWrap=null;
  function paint(){
    var p=readPeriod();
    if(!p)return false;
    var range=document.getElementById('enh-range');
    var note=document.getElementById('enh-note');
    if(range&&p.range)range.textContent=p.range[0]+' → '+p.range[1];
    if(note&&p.ver!=null&&p.aspects!=null)note.textContent=p.ver+' 条商品版本 · '+p.aspects+' 条方面评价';
    if(!kpiWrap){
      kpiWrap=el('div','enh-kpis');
      [['ver','商品版本记录','green'],['aspects','方面评价','blue'],['direct','直接比较','purple'],['sub','替代意向','gold']].forEach(function(c){
        var box=el('div','enh-kpi '+c[2]);
        box.dataset.k=c[0];
        box.append(el('span',null,c[1]),el('strong',null,'—'),el('small',null,''));
        kpiWrap.appendChild(box);
      });
      var period=document.getElementById('period');
      period.insertAdjacentElement('afterend',kpiWrap);
    }
    function val(k){return p[k]==null?'—':String(p[k]);}
    function set(k,v,sub){
      var box=kpiWrap.querySelector('[data-k="'+k+'"]');
      if(!box)return;
      box.querySelector('strong').textContent=v;
      box.querySelector('small').textContent=sub;
    }
    set('ver',val('ver'),p.base!=null?'基础商品 '+p.base+' 个':'按销售版本计');
    set('aspects',val('aspects'),'口味 / 价格 / 健康等维度');
    set('direct',val('direct'),'仅计明确胜负');
    set('sub',val('sub'),'仅计方向明确的选择');
    paintConclusions();
    setTimeout(fitHeight,50);
    return true;
  }
  function observe(){
    var period=document.getElementById('period');
    if(!period)return false;
    paint();
    var timer=null;
    new MutationObserver(function(){clearTimeout(timer);timer=setTimeout(paint,120);}).observe(period,{childList:true,characterData:true,subtree:true});
    return true;
  }
  var lastH=0;
  var chartNodes=[];
  function resizeCharts(){
    for(var i=0;chartNodes.length>i;i++){
      var p=chartNodes[i];
      if(!document.body.contains(p))continue;
      try{if(window.Plotly&&window.Plotly.Plots)window.Plotly.Plots.resize(p);}catch(e){}
    }
  }
  function wrapCharts(){
    var plots=document.querySelectorAll('main .js-plotly-plot');
    for(var i=0;plots.length>i;i++){
      (function(p){
        if(p.parentElement&&p.parentElement.classList.contains('enh-chart-surface'))return;
        var wrap=el('div','enh-chart-surface');
        wrap.setAttribute('title','可交互图表：悬停查看数值，拖拽框选缩放');
        p.parentNode.insertBefore(wrap,p);
        wrap.appendChild(p);
        chartNodes.push(p);
      })(plots[i]);
    }
    setTimeout(resizeCharts,80);
    setTimeout(resizeCharts,420);
  }
  function scheduleCharts(){setTimeout(function(){wrapCharts();resizeCharts();},100);}
  wrapCharts();
  var origOverview=window.overview;
  if(typeof origOverview==='function'&&!origOverview.__enhCharts){
    window.overview=function(){var out=origOverview.apply(this,arguments);scheduleCharts();return out;};
    window.overview.__enhCharts=true;
  }
  function fitHeight(){
    try{
      var h=document.body?document.body.scrollHeight:document.documentElement.scrollHeight;
      if(Math.abs(h-lastH)<4)return;
      lastH=h;
      var fe=window.frameElement;
      if(!fe)return;
      fe.style.height=h+'px';
      if(fe.parentElement)fe.parentElement.style.height=h+'px';
    }catch(e){}
  }
  window.addEventListener('load',function(){setTimeout(fitHeight,60);});
  if(window.ResizeObserver)new ResizeObserver(function(){requestAnimationFrame(fitHeight);}).observe(document.body||document.documentElement);
  if(!observe()){
    var tries=0;
    var iv=setInterval(function(){if(observe()||++tries>80)clearInterval(iv);},150);
  }
  setTimeout(fitHeight,300);
})();
"""


def _enhance_competitor_html(text: str, brand: str | None = None) -> str:
    """渲染竞品页时附加增强样式与脚本。"""
    if 'data-comp-enhance="1"' in text:
        return text
    brand_js = ""
    if brand:
        brand_json = json.dumps(brand, ensure_ascii=False).replace("</", "<\\/")
        brand_js = (
            '<script data-comp-brand="1">window.__compBrand='
            + brand_json
            + ";</script>"
        )
    block = (
        '<style data-comp-enhance="1">' + _COMP_ENHANCE_CSS + "</style>"
        + brand_js
        + '<script data-comp-enhance="1">' + _COMP_ENHANCE_JS + "</script>"
    )
    idx = text.rfind("</html>")
    if idx >= 0:
        return text[:idx] + block + text[idx:]
    return text + block


_VOICE_NAV_CSS = """
.voice-nav-shell{position:relative;height:48px;margin:0;z-index:1000000}
.voice-enh-nav{position:absolute;left:0;right:0;top:0;z-index:1000000;display:flex;gap:24px;align-items:center;flex-wrap:nowrap;width:100%;max-width:100%;padding:2px 0 0;background:rgba(244,246,239,.96);backdrop-filter:blur(10px);border:0;border-bottom:1px solid var(--line);border-radius:0;box-shadow:none;overflow-x:auto;box-sizing:border-box}
.voice-enh-nav a{padding:14px 0 11px;border-radius:0;font-size:13px;font-weight:500;color:var(--muted);text-decoration:none;white-space:nowrap;flex:0 0 auto;position:relative;font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif}
.voice-enh-nav a:hover{background:transparent;color:var(--accent)}
.voice-enh-nav a.active{background:transparent;color:var(--accent);font-weight:600}
.voice-enh-nav a.active::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--accent);border-radius:2px 2px 0 0}
"""

_VOICE_NAV_JS = """
(function(){
  if(window.__voiceNavReady)return;
  window.__voiceNavReady=true;
  var main=document.querySelector('main.wrap');
  if(!main)return;
  var header=document.getElementById('hero');
  var items=[['hero','概览'],['s1','方法对比'],['s2','声量趋势'],['s3','健康指数'],['s4','情感构成'],['s5','词云'],['s6','方面口碑'],['s7','变点'],['s8','口径敏感性']];
  var shell=document.createElement('div');
  shell.className='voice-nav-shell';
  shell.id='voice-nav-shell';
  var nav=document.createElement('nav');
  nav.className='voice-enh-nav';
  nav.setAttribute('aria-label','口碑分页');
  shell.appendChild(nav);
  main.insertBefore(shell,main.firstChild);
  var links=[],sections=[],parentSc=null;
  items.forEach(function(it){
    var node=it[0]==='hero'?header:document.getElementById(it[0]);
    if(!node)return;
    var a=document.createElement('a');
    a.textContent=it[1];
    a.href='#'+it[0];
    a.addEventListener('click',function(e){
      e.preventDefault();
      jump(node);
    });
    nav.appendChild(a);
    links.push(a);
    sections.push({a:a,node:node});
  });
  function frameInfo(){
    try{
      var fe=window.frameElement;
      var sc=window.parent.document.querySelector('main.stMain');
      if(!fe||!sc)return null;
      return {fe:fe,sc:sc,scRect:sc.getBoundingClientRect(),feRect:fe.getBoundingClientRect()};
    }catch(e){return null;}
  }
  function headerH(){
    try{
      var h=window.parent.document.querySelector('header[data-testid="stHeader"]');
      if(!h)return 0;
      var r=h.getBoundingClientRect();
      return r.height>0?r.height:0;
    }catch(e){return 0;}
  }
  function jump(node){
    var info=frameInfo();
    if(!info){node.scrollIntoView({behavior:'smooth',block:'start'});return;}
    if(node===header){
      try{info.sc.scrollTo({top:0,behavior:'smooth'});}catch(e){info.sc.scrollTop=0;}
      return;
    }
    var navH=nav.offsetHeight||48;
    var target=info.sc.scrollTop+(info.feRect.top+node.getBoundingClientRect().top)
      -(info.scRect.top+headerH()+navH+12);
    try{info.sc.scrollTo({top:target,behavior:'smooth'});}catch(e){info.sc.scrollTop=target;}
  }
  function navTop(){
    var info=frameInfo();
    if(!info)return 0;
    var shellTop=shell.getBoundingClientRect().top;
    var viewTop=info.scRect.top-info.feRect.top;
    var navH=nav.offsetHeight||48;
    var maxTop=document.documentElement.scrollHeight-shellTop-navH;
    return Math.max(0,Math.min(maxTop,viewTop+headerH()-shellTop));
  }
  function paint(){
    var info=frameInfo();
    if(!info)return;
    var top=navTop();
    nav.style.top=top+'px';
    var line=(info.scRect.top-info.feRect.top)+headerH()+(nav.offsetHeight||48)+16;
    var current=sections[0];
    sections.forEach(function(s){
      if(s.node.getBoundingClientRect().top<=line)current=s;
    });
    if(info.sc.scrollTop+info.sc.clientHeight>=info.sc.scrollHeight-8)current=sections[sections.length-1];
    links.forEach(function(a){a.classList.toggle('active',a===current.a);});
  }
  function schedule(){
    if(window.__voiceNavFrame)return;
    window.__voiceNavFrame=window.requestAnimationFrame(function(){
      window.__voiceNavFrame=null;
      paint();
    });
  }
  function bind(){
    var info=frameInfo();
    if(!info)return;
    if(parentSc!==info.sc){
      if(parentSc)parentSc.removeEventListener('scroll',schedule);
      parentSc=info.sc;
      parentSc.addEventListener('scroll',schedule,{passive:true});
    }
    try{window.parent.addEventListener('resize',schedule);}catch(e){}
  }
  bind();
  paint();
  schedule();
  setTimeout(function(){bind();paint();},300);
  setTimeout(function(){bind();paint();},1200);
})();
"""


def _enhance_voice_html(text: str) -> str:
    """渲染口碑页时附加吸顶分节导航。"""
    if 'data-voice-enhance="1"' in text:
        return text
    payload = (
        f'<style data-voice-enhance="1">{_VOICE_NAV_CSS}</style>'
        f"<script>{_VOICE_NAV_JS}</script>"
    )
    if "</body>" in text:
        return text.replace("</body>", payload + "</body>", 1)
    return text + payload


def render_module_html(
    module: str, owner: str, title: str, height: int = 1200, brand: str | None = None
) -> bool:
    """分页以模块交付的 HTML 报告为主视图（参考营销分页），不再渲染内置图表。"""
    out_dir = module_output_dir(module)
    shown = 0
    for item in discover_artifacts(module):
        if item.get("type") != "html":
            continue
        path = _safe_artifact_path(out_dir, item["file"])
        if path is None or not path.exists():
            st.warning(f"文件缺失或路径越界：`{item['file']}`")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if module == "competitor":
            text = _enhance_competitor_html(text, brand=brand)
        elif module == "voice":
            text = _enhance_voice_html(text)
        st.iframe(text, height=height)
        shown += 1
    if shown == 0:
        empty_module(module, owner, title)
    return shown > 0


# ---------------------------------------------------------------------------
# 通用小工具
# ---------------------------------------------------------------------------

def pct(n, d):
    return (n / d * 100) if d else 0.0


def fmt_pct(value):
    return f"{value:.1f}%"


def explode_pipe(df: pd.DataFrame, column: str) -> pd.DataFrame:
    if df is None or df.empty or column not in df.columns:
        return pd.DataFrame(columns=["doc_id", "brand_primary", "month", column])
    tmp = df.copy()
    tmp[column] = tmp[column].fillna("").astype(str).str.split("|")
    tmp = tmp.explode(column)
    return tmp[tmp[column].astype(str).str.strip().ne("")]


def monthly_counts(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["month", "note", "comment", "docs"])
    g = df.groupby(["month", "doc_type"]).size().unstack(fill_value=0)
    for col in ("note", "comment"):
        if col not in g.columns:
            g[col] = 0
    g = g.reset_index()
    g = g[g["month"].astype(str).str.match(r"^\d{4}-\d{2}$")]
    g["docs"] = g["note"] + g["comment"]
    return g.sort_values("month")


def md_table(headers, rows, max_rows=10):
    lines = [
        "| " + " | ".join(str(h) for h in headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in list(rows)[:max_rows]:
        cells = [str(x).replace("|", "/").replace("\n", " ")[:80] for x in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def empty_module(module: str, owner: str, title: str):
    if artifacts_exist(module):
        st.info(
            f"标准数据表尚未交付，但已检测到 {owner} 的自由成果"
            "（词云 / 图表 / HTML），见本页底部「补充成果」。"
        )
        return
    st.info(
        f"模块{title}（{owner}）尚未交付。可以交标准表 `{MODULE_FILES[module][0]}`，"
        f"也可以把词云/图表放进 `modules/{module}/output/assets/`，本页会自动显示。"
    )
    with st.expander("查看两种交付方式"):
        st.markdown(
            f"- 自由成果：`modules/{module}/output/assets/` + 可选 `artifacts.json`\n"
            f"- 标准表：`docs/接口规范.md`\n"
            f"- 模板：`modules/_templates/{module}/output/`\n"
            f"- 校验：`python -I scripts/validate_module_output.py --module {module}`"
        )


# ---------------------------------------------------------------------------
# 筛选
# ---------------------------------------------------------------------------

def filter_docs(docs, date_range, categories, valid_only, doc_type):
    df = docs
    if valid_only:
        df = df[(df["is_low_info"] == 0) & (df["is_dup_text"] == 0)]
    if doc_type != "全部":
        type_code = {"笔记": "note", "评论": "comment"}.get(doc_type, doc_type)
        df = df[df["doc_type"] == type_code]
    if date_range and len(date_range) == 2:
        start, end = date_range
        df = df[df["date"].notna()]
        df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] < pd.Timestamp(end) + timedelta(days=1))]
    if categories:
        df = df[df["categories"].fillna("").map(lambda s: any(c in str(s).split("|") for c in categories))]
    return df


# ---------------------------------------------------------------------------
# 图表
# ---------------------------------------------------------------------------

def volume_chart(df: pd.DataFrame):
    g = monthly_counts(df)
    if g.empty:
        return None
    fig = go.Figure()
    fig.add_bar(x=g["month"], y=g["note"], name="笔记", marker_color="#8fb8d0")
    fig.add_bar(x=g["month"], y=g["comment"], name="评论", marker_color="#d6e4ef")
    fig.add_trace(go.Scatter(
        x=g["month"], y=g["docs"], name="合计", mode="lines+markers",
        line=dict(color="#1f4e6b", width=2.5), marker=dict(size=5),
    ))
    fig.update_layout(
        barmode="stack", template="plotly_white", height=340,
        margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.1),
        yaxis_title="文档数", xaxis_title="",
    )
    return fig


def sentiment_frame(sent: pd.DataFrame, doc_ids) -> pd.DataFrame:
    if sent is None or sent.empty:
        return pd.DataFrame()
    return sent[sent["doc_id"].isin(doc_ids)]


def sentiment_donut(sent_sub: pd.DataFrame):
    if sent_sub.empty:
        return None
    counts = sent_sub["sentiment"].value_counts().reindex(["pos", "neu", "neg"]).fillna(0)
    labels = [SENTIMENT_LABELS[k] for k in counts.index]
    fig = go.Figure(go.Pie(
        labels=labels, values=counts.values, hole=0.55,
        marker_colors=[SENTIMENT_COLORS[x] for x in labels],
        textinfo="label+percent",
    ))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
    return fig


def aspect_frame(sent_sub: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for aspects, sentiments in zip(
        sent_sub.get("aspects", pd.Series(dtype=str)).fillna(""),
        sent_sub.get("aspect_sentiments", pd.Series(dtype=str)).fillna(""),
    ):
        a_list = [x for x in str(aspects).split("|") if x]
        s_list = [x for x in str(sentiments).split("|") if x]
        for aspect, sentiment in zip(a_list, s_list):
            rows.append({"aspect": aspect, "sentiment": sentiment})
    return pd.DataFrame(rows, columns=["aspect", "sentiment"])


def aspect_radar(sent_sub: pd.DataFrame):
    af = aspect_frame(sent_sub)
    if af.empty:
        return None
    g = af.groupby(["aspect", "sentiment"]).size().unstack(fill_value=0)
    for col in ("pos", "neu", "neg"):
        if col not in g.columns:
            g[col] = 0
    g["total"] = g.sum(axis=1)
    g = g[g["total"] >= 5]
    if g.empty:
        return None
    g["pos_rate"] = g["pos"] / g["total"] * 100
    g["neg_rate"] = g["neg"] / g["total"] * 100
    order = [a for a in ASPECT_ORDER if a in g.index] + [a for a in g.index if a not in ASPECT_ORDER]
    g = g.loc[order]
    theta = list(g.index) + [g.index[0]]
    pos = list(g["pos_rate"]) + [g["pos_rate"].iloc[0]]
    neg = list(g["neg_rate"]) + [g["neg_rate"].iloc[0]]
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=pos, theta=theta, fill="toself", name="正面率", line_color="#2e8b57"))
    fig.add_trace(go.Scatterpolar(r=neg, theta=theta, name="负面率", line_color="#c0392b"))
    fig.update_layout(
        template="plotly_white", height=330, margin=dict(l=30, r=30, t=40, b=20),
        polar=dict(radialaxis=dict(range=[0, 100], ticksuffix="%")),
        legend=dict(orientation="h", y=1.12),
    )
    return fig


def category_radar(df: pd.DataFrame):
    cat = explode_pipe(df, "categories")
    if cat.empty:
        return None
    share = cat["categories"].value_counts(normalize=True) * 100
    share = share.reindex(CATEGORIES).dropna()
    if share.empty:
        return None
    theta = list(share.index) + [share.index[0]]
    values = list(share.values) + [share.values[0]]
    fig = go.Figure(go.Scatterpolar(r=values, theta=theta, fill="toself", line_color="#3b7ea1"))
    fig.update_layout(
        template="plotly_white", height=330, margin=dict(l=30, r=30, t=40, b=20),
        polar=dict(radialaxis=dict(range=[0, 100], ticksuffix="%")),
        showlegend=False, title=dict(text="品类结构（情感模块未接入时的替代视图）", font=dict(size=13)),
    )
    return fig


def brand_aspect_radar(sent: pd.DataFrame, comp_scoped: pd.DataFrame, brands):
    """竞品页雷达：各品牌在方面上的正面率。"""
    if sent is None or sent.empty:
        return None
    sub = sent[sent["doc_id"].isin(comp_scoped["doc_id"])].merge(
        comp_scoped[["doc_id", "brand_primary"]], on="doc_id", how="left"
    )
    rows = []
    for brand, aspects, sentiments in zip(
        sub["brand_primary"], sub["aspects"].fillna(""), sub["aspect_sentiments"].fillna("")
    ):
        a_list = [x for x in str(aspects).split("|") if x]
        s_list = [x for x in str(sentiments).split("|") if x]
        for aspect, sentiment in zip(a_list, s_list):
            rows.append({"brand": brand, "aspect": aspect, "sentiment": sentiment})
    af = pd.DataFrame(rows)
    if af.empty:
        return None
    agg = af.groupby(["aspect", "sentiment"]).size().unstack(fill_value=0)
    for col in ("pos", "neu", "neg"):
        if col not in agg:
            agg[col] = 0
    agg["total"] = agg.sum(axis=1)
    valid_aspects = agg[agg["total"] >= 5].index.tolist()
    if not valid_aspects:
        return None
    valid_aspects = [a for a in ASPECT_ORDER if a in valid_aspects] + [
        a for a in valid_aspects if a not in ASPECT_ORDER
    ]
    fig = go.Figure()
    for brand in brands:
        one = af[af["brand"] == brand]
        if one.empty:
            continue
        g = one.groupby(["aspect", "sentiment"]).size().unstack(fill_value=0)
        for col in ("pos", "neg"):
            if col not in g:
                g[col] = 0
        g["total"] = g["pos"] + g["neu"] + g["neg"] if "neu" in g else g["pos"] + g["neg"]
        g = g.reindex(valid_aspects).fillna(0)
        rates = (g["pos"] / g["total"].replace(0, pd.NA) * 100).fillna(0).tolist()
        theta = valid_aspects + [valid_aspects[0]]
        fig.add_trace(go.Scatterpolar(r=rates + [rates[0]], theta=theta, name=brand))
    fig.update_layout(
        template="plotly_white", height=380, margin=dict(l=30, r=30, t=40, b=20),
        polar=dict(radialaxis=dict(range=[0, 100], ticksuffix="%")),
        legend=dict(orientation="h", y=1.12), title=dict(text="方面正面率（品牌雷达）", font=dict(size=13)),
    )
    return fig


def competitor_network(edges: pd.DataFrame, brands):
    if edges is None or edges.empty:
        return None
    edges = edges[
        edges["source_brand"].isin(brands) & edges["target_brand"].isin(brands)
        & (edges["source_brand"] != edges["target_brand"])
    ]
    if edges.empty:
        return None
    import math

    nodes = list(dict.fromkeys(list(edges["source_brand"]) + list(edges["target_brand"])))
    pos = {
        node: (math.cos(2 * math.pi * i / len(nodes)), math.sin(2 * math.pi * i / len(nodes)))
        for i, node in enumerate(nodes)
    }
    max_w = max(float(edges["weight"].max()), 1e-9)
    fig = go.Figure()
    for row in edges.itertuples():
        x0, y0 = pos[row.source_brand]
        x1, y1 = pos[row.target_brand]
        width = 1 + 5 * float(row.weight) / max_w
        fig.add_trace(go.Scatter(
            x=[x0, x1], y=[y0, y1], mode="lines",
            line=dict(width=width, color="rgba(90,120,150,0.55)"),
            hoverinfo="text", text=f"{row.source_brand} → {row.target_brand}<br>权重 {row.weight}",
            showlegend=False,
        ))
        fig.add_annotation(
            x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y",
            showarrow=True, arrowhead=2, arrowsize=1.1, arrowwidth=1,
            arrowcolor="rgba(90,120,150,0.55)", text="",
        )
    fig.add_trace(go.Scatter(
        x=[pos[n][0] for n in nodes], y=[pos[n][1] for n in nodes],
        mode="markers+text", text=nodes, textposition="top center",
        marker=dict(size=22, color="#3b7ea1"), showlegend=False, hoverinfo="text",
    ))
    fig.update_layout(
        template="plotly_white", height=400, margin=dict(l=10, r=10, t=30, b=10),
        xaxis=dict(visible=False, range=[-1.35, 1.35]),
        yaxis=dict(visible=False, range=[-1.35, 1.35]),
    )
    return fig


# ---------------------------------------------------------------------------
# 竞品推荐
# ---------------------------------------------------------------------------

def recommend_competitors(main: str, pairs, comention, brand_summary):
    scores = Counter()
    basis = ""
    if pairs is not None and not pairs.empty:
        for row in pairs.itertuples():
            if row.brand_a == main and row.brand_b in BRANDS and row.brand_b != main:
                scores[row.brand_b] += 1
            elif row.brand_b == main and row.brand_a in BRANDS and row.brand_a != main:
                scores[row.brand_a] += 1
        if scores:
            basis = "C 比较句"
    if not scores and comention is not None and not comention.empty:
        for row in comention.itertuples():
            if row.brand_a == main:
                scores[row.brand_b] += int(row.total_docs)
            elif row.brand_b == main:
                scores[row.brand_a] += int(row.total_docs)
        if scores:
            basis = "品牌共现"
    if not scores and brand_summary is not None and not brand_summary.empty:
        for row in brand_summary.itertuples():
            if row.brand != main:
                scores[row.brand] = int(row.docs)
        basis = "品牌声量"
    ranked = [b for b, _ in scores.most_common() if b in BRANDS and b != main]
    if not ranked:
        ranked = [b for b in BRANDS if b != main]
    return ranked, basis


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------

def build_report(ctx, docs_sel, main, comps, date_range, categories, sent, pairs, needs_bundle, events_bundle, quality, benchmarks, insight_md=None,
                 aspect_net=None, brand_opinions=None, issue_bundle=None):
    main_df = docs_sel[docs_sel["brand_primary"] == main]
    g = monthly_counts(main_df)

    window_txt = (
        f"{date_range[0]} 至 {date_range[1]}"
        if date_range and len(date_range) == 2
        else "全部时间"
    )
    n_sel = len(docs_sel)

    sent_counts = None
    if sent is not None and not sent.empty:
        _sent_sub = sent[sent["doc_id"].isin(main_df["doc_id"])]
        if not _sent_sub.empty:
            sent_counts = _sent_sub["sentiment"].value_counts()

    top_issue = None
    if issue_bundle is not None and issue_bundle.issues is not None and not issue_bundle.issues.empty:
        top_issue = issue_bundle.issues.iloc[0]

    pair_wins = pair_losses = 0
    sel_pairs_n = 0
    if pairs is not None and not pairs.empty:
        _scope_pairs = pairs[
            pairs["brand_a"].isin([main] + comps) & pairs["brand_b"].isin([main] + comps)
        ]
        sel_pairs_n = len(_scope_pairs)
        for r in _scope_pairs[_scope_pairs["winner"].isin(["a", "b"])].itertuples():
            winner = getattr(r, "winner", "")
            win_brand = getattr(r, "brand_a") if winner == "a" else getattr(r, "brand_b")
            if win_brand == main:
                pair_wins += 1
            else:
                pair_losses += 1

    lines = [
        f"# {main}舆情决策简报",
        "",
        f"- 生成时间：{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}",
        f"- 分析对象：{main}（主品牌）",
        f"- 对比竞品：{'、'.join(comps) if comps else '无'}",
        f"- 时间范围：{window_txt}",
        f"- 品类：{'、'.join(categories) if categories else '全部'}",
        f"- 有效文档口径：{'是' if ctx['valid_only'] else '否'}；文档类型：{ctx['doc_type']}",
        "",
        "## 结论先行",
        "",
    ]

    volume_txt = f"本期筛选范围共 {len(main_df):,} 条{main}相关文档"
    if not g.empty:
        peak = g.loc[g["docs"].idxmax()]
        volume_txt += f"，峰值在 {peak['month']}（{int(peak['docs'])} 条）"
    if sent_counts is not None:
        sent_total = int(sent_counts.sum())
        pos_share = sent_counts.get("pos", 0) / sent_total
        neg_share = sent_counts.get("neg", 0) / sent_total
        volume_txt += (
            f"；情感分析覆盖 {sent_total:,} 条，正面 {pos_share:.1%}、负面 {neg_share:.1%}"
        )
        sent_src = f"B 情感模块｜n={sent_total:,} 条已分析"
    else:
        volume_txt += "；情感模块尚未交付，暂无正负面比例"
        sent_src = f"看板筛选｜n={n_sel:,} 条文档"
    lines.append(f"1. **态势**：{volume_txt}。〔来源：{sent_src}｜{window_txt}〕")

    if top_issue is not None:
        sev = "高" if top_issue["severity"] >= 3 else "中" if top_issue["severity"] == 2 else "低"
        lines.append(
            f"2. **首要问题**：{top_issue['label']}（{top_issue['aspect']}，{sev}严重度），"
            f"占负面文档 {top_issue['share']:.1%}，相对竞品 {top_issue['vs_peer']:+.1f} pp。"
            f"〔来源：差评归因｜n={issue_bundle.negative_docs:,} 条负面文档｜{window_txt}〕"
        )
    else:
        lines.append("2. **首要问题**：本次筛选未形成可归因的负面问题。")

    if not comps:
        lines.append("3. **竞品位置**：未选择竞品，本章仅保留主品牌声量。")
    elif sel_pairs_n:
        lines.append(
            f"3. **竞品位置**：当前品牌范围 {sel_pairs_n} 条比较句中，{main}占优 {pair_wins} 条、"
            f"落后 {pair_losses} 条。〔来源：C 比较句模块｜n={sel_pairs_n} 条｜{window_txt}〕"
        )
    else:
        lines.append("3. **竞品位置**：当前范围无比较句，竞品位置暂以声量对比为准。")

    lines += ["", "---", ""]

    if insight_md:
        lines += [
            "## 决策摘要（AI 生成，已校验）",
            "",
            insight_md.strip(),
            "",
            "---",
            "",
            "以下为支撑上述结论的确定性数据，由本系统计算，未经 AI 改写。",
            "",
        ]

    lines += ["## 一、态势", ""]
    if not g.empty:
        peak = g.loc[g["docs"].idxmax()]
        lines += [
            f"- 主品牌声量：{len(main_df):,} 条；峰值月份 {peak['month']}（{int(peak['docs'])} 条）。",
            f"- 月度声量序列：{', '.join(f'{r.month}:{int(r.docs)}' for r in g.tail(6).itertuples())}",
        ]
    main_sub = None
    if sent is not None and not sent.empty:
        sub = sent[sent["doc_id"].isin(main_df["doc_id"])]
        if not sub.empty:
            main_sub = sub
            counts = sub["sentiment"].value_counts()
            total = len(sub)
            lines.append(
                f"- 情感：正面 {pct(counts.get('pos', 0), total):.1f}%，"
                f"中性 {pct(counts.get('neu', 0), total):.1f}%，"
                f"负面 {pct(counts.get('neg', 0), total):.1f}%（{total:,} 条已分析）。"
            )
            af = aspect_frame(sub)
            if not af.empty:
                agg = af.groupby(["aspect", "sentiment"]).size().unstack(fill_value=0)
                for col in ("pos", "neg"):
                    if col not in agg:
                        agg[col] = 0
                agg["total"] = agg.sum(axis=1)
                agg = agg[agg["total"] >= 5].sort_values("total", ascending=False).head(5)
                lines.append(
                    "- 主要方面（提及数 / 负面率）：" + "；".join(
                        f"{a} {int(r.total)}/{r.neg / r.total * 100:.1f}%"
                        for a, r in agg.iterrows()
                    )
                )
    else:
        lines.append("- 情感模块尚未交付，暂无正负面比例与方面雷达。")

    # 跨品牌方面净情感：主品牌 vs 同行均值（来自词典法 aspect_net，取可靠行）
    if aspect_net is not None and not aspect_net.empty:
        an = aspect_net[aspect_net["brand"].isin([main] + comps)].copy()
        an = an[an["aspect"].isin(ASPECT_ORDER)]
        if not an.empty:
            lines.append("")
            lines.append("- 方面净情感（正面占比−负面占比，越高越好；括号为同行均值，★=样本可靠）：")
            focus = an[an["brand"] == main].sort_values("mentions", ascending=False).head(5)
            for r in focus.itertuples():
                rel = "★" if bool(r.reliable) else ""
                lines.append(
                    f"    - {main}·{r.aspect}：净 {r.net:+.3f}（同行 {r.others_avg:+.3f}，"
                    f"提及 {int(r.mentions)}) {rel}"
                )

    # 真实原文证据：从 brand_opinions 取主品牌有代表性的正/负原文（按维度去重）
    if brand_opinions is not None and not brand_opinions.empty:
        bo = brand_opinions[brand_opinions["brand"] == main].copy()
        if not bo.empty:
            lines.append("")
            lines.append("- 口碑原文证据（去重、短句）：")
            seen = set()
            picked = 0
            for label in ("neg", "pos"):
                part = bo[bo["sentiment"] == label]
                for r in part.itertuples():
                    text = " ".join(str(r.evidence).split())
                    key = text[:40]
                    if key in seen or len(text) < 12 or len(text) > 90:
                        continue
                    seen.add(key)
                    lines.append(f"    - [{label}｜{r.dimension}] {text}")
                    picked += 1
                    if picked >= 4:
                        break
                if picked >= 4:
                    break
    lines.append("")

    lines += ["## 二、问题诊断", ""]
    if issue_bundle is not None and issue_bundle.issues is not None and not issue_bundle.issues.empty:
        lines.append(
            f"- 负面文档：{issue_bundle.negative_docs:,} 条；"
            f"可归因问题句：{issue_bundle.sentence_count:,} 条；"
            f"问题类型：{len(issue_bundle.issues)} 类。"
        )
        lines.append("- 排序口径：问题句数 × 严重度权重；一句可命中多个问题。")
        lines.append("- 竞品差 pp = 主品牌该问题占负面比例 − 竞品均值；正值表示该问题相对更突出。")
        lines.append(f"- 〔来源：差评归因｜n={issue_bundle.negative_docs:,} 条负面文档｜{window_txt}〕")
        lines += [
            "",
            "| 严重度 | 问题 | 方面 | 问题句 | 涉及文档 | 占负面 | 竞品差 pp | 建议牵头 |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
        ]
        for row in issue_bundle.issues.head(8).itertuples(index=False):
            sev = "高" if row.severity >= 3 else "中" if row.severity == 2 else "低"
            lines.append(
                f"| {sev} | {row.label} | {row.aspect} | {row.mentions} | {row.docs} | {row.share:.1%} | {row.vs_peer:+.1f} | {row.owner} |"
            )
        top_key = issue_bundle.issues.iloc[0]["key"]
        detail = issue_bundle.details.get(top_key)
        if detail and not detail["examples"].empty:
            lines += ["", f"**最突出的问题：{issue_bundle.issues.iloc[0]['label']}**", ""]
            for i, ev in enumerate(detail["examples"].head(3).itertuples(index=False), start=1):
                day = pd.Timestamp(ev.date).strftime("%Y-%m-%d") if pd.notna(ev.date) else "日期未知"
                lines.append(f"{i}. {ev.text}（{day}，赞 {int(ev.likes)}）")
        if issue_bundle.warning:
            lines += ["", f"> 注意：{issue_bundle.warning}"]
    else:
        lines.append("- 当前筛选未产生可归因的负面问题（负面样本不足或情感模块未交付）。")
    lines += ["", "---", ""]

    lines += ["## 三、竞品位置", ""]
    comp_df = docs_sel[docs_sel["brand_primary"].isin([main] + comps)]
    vol = comp_df.groupby("brand_primary").size().sort_values(ascending=False)
    if not vol.empty:
        lines.append("- 声量排序：" + "；".join(f"{b} {int(n)}" for b, n in vol.items()))
    if pairs is not None and not pairs.empty:
        sel_pairs = pairs[pairs["brand_a"].isin([main] + comps) & pairs["brand_b"].isin([main] + comps)]
        lines.append(f"- 比较句：{len(sel_pairs)} 条（当前品牌范围）。")
        if not sel_pairs.empty:
            winners = Counter()
            for row in sel_pairs.itertuples():
                w = getattr(row, "winner", "")
                if w == "a":
                    winners[row.brand_a] += 1
                elif w == "b":
                    winners[row.brand_b] += 1
            if winners:
                lines.append("- 明确胜负中占优：" + "；".join(f"{b} {n} 胜" for b, n in winners.most_common(5)))
            # 逐条列出带胜负的比较句原文（给 AI 当证据）
            judged = sel_pairs[sel_pairs["winner"].isin(["a", "b"])]
            if not judged.empty:
                lines.append("- 比较句证据（winner 为占优方）：")
                for r in judged.head(6).itertuples():
                    win = r.brand_a if r.winner == "a" else r.brand_b
                    sent_text = " ".join(str(getattr(r, "sentence", "")).split())[:100]
                    lines.append(f"    - {r.brand_a} vs {r.brand_b}（{win} 占优，{r.dimension}）：{sent_text}")
    else:
        lines.append("- 竞品模块尚未交付，暂无比较句与替代网络。")
    lines.append("")

    lines += ["## 四、用户需求", ""]
    doc_needs, topics, opportunity, ideas = needs_bundle
    if doc_needs is not None and topics is not None and not doc_needs.empty:
        dn = doc_needs[doc_needs["doc_id"].isin(main_df["doc_id"])]
        merged = dn.merge(topics[["topic_id", "topic_label"]], on="topic_id", how="left")
        agg = (
            merged.groupby("topic_label").agg(mentions=("doc_id", "size"), docs=("doc_id", "nunique"))
            .sort_values("docs", ascending=False).head(5)
        )
        lines.append(f"- 需求句：{len(dn)} 条，覆盖 {dn['doc_id'].nunique()} 篇文档。")
        if not agg.empty:
            lines.append("- 高频主题：" + "；".join(f"{t}（{int(r.docs)} 篇）" for t, r in agg.iterrows()))
        if opportunity is not None and not opportunity.empty:
            op = opportunity.merge(topics[["topic_id", "topic_label"]], on="topic_id", how="left")
            top = op.sort_values("opportunity_score", ascending=False).head(5)
            lines.append("- 机会主题（机会分 = 频次×不满度）：" + "；".join(
                f"{r.topic_label} {r.opportunity_score:.2f}" for r in top.itertuples()
            ))
        # 每个高频主题配一条真实需求句原文
        if not agg.empty and "sentence" in merged.columns:
            lines.append("- 需求原文（按主题各取一条）：")
            for topic in agg.head(4).index:
                sub_t = merged[merged["topic_label"] == topic]
                tids = topics[topics["topic_label"] == topic]["topic_id"].tolist()
                sub_t = merged[merged["topic_id"].isin(tids)]
                if sub_t.empty:
                    continue
                s = " ".join(str(sub_t.iloc[0]["sentence"]).split())[:90]
                lines.append(f"    - [{topic}] {s}")
        # 新品创意（系统已生成的落地建议）
        if ideas is not None and not ideas.empty:
            lines.append("- 系统生成的新品创意：")
            for r in ideas.head(3).itertuples():
                idea = " ".join(str(getattr(r, "idea", "")).split())[:80]
                rationale = " ".join(str(getattr(r, "rationale", "")).split())[:70]
                lines.append(f"    - {idea}（依据：{rationale}）")
    else:
        lines.append("- 需求模块尚未交付，暂无主题与机会图。")
    lines.append("")

    lines += ["## 五、营销效果", ""]
    events, impact, cases = events_bundle
    if events is not None and not events.empty:
        ev = events[events["brand"].isin([main] + comps)]
        lines.append(f"- 营销事件：{len(ev)} 个（当前品牌范围）。")
        # 事件明细（名称/类型/时间）
        for r in ev.head(6).itertuples():
            name = str(getattr(r, "event_name", ""))
            lines.append(
                f"    - {r.brand}｜{name}（{getattr(r, 'event_type', '-')}，"
                f"起始 {getattr(r, 'start_date', '-')}）"
            )
        if impact is not None and not impact.empty:
            imp = impact[impact["event_id"].isin(ev["event_id"])].copy()
            if not imp.empty:
                best = imp.reindex(imp["lift_pct"].abs().sort_values(ascending=False).index).head(5)
                lines.append("- 前后变化（lift% 与结论）：")
                for r in best.itertuples():
                    concl = " ".join(str(getattr(r, "conclusion", "")).split())[:70]
                    lines.append(
                        f"    - {r.event_id}/{r.metric}：{r.pre_value:.2f} → {r.post_value:.2f}"
                        f"（{r.lift_pct:+.1f}%）{('；' + concl) if concl else ''}"
                    )
        # 典型案例原文
        if cases is not None and not cases.empty:
            case_ids = set(ev["event_id"])
            cs = cases[cases["event_id"].isin(case_ids)]
            if not cs.empty:
                lines.append("- 事件关联案例（doc_id，供回溯）：" + "、".join(
                    str(x) for x in cs["doc_id"].head(5).tolist()
                ))
    else:
        lines.append("- 营销模块尚未交付，暂无事件时间线与前后对比。")
    lines.append("")

    lines += ["## 六、行动建议", ""]
    if issue_bundle is not None and issue_bundle.issues is not None and not issue_bundle.issues.empty:
        lines += [
            "| # | 动作 | 牵头 | 验证指标（当前值） | 依据 |",
            "| --- | --- | --- | --- | --- |",
        ]
        for i, row in enumerate(issue_bundle.issues.head(4).itertuples(index=False), start=1):
            priority = "优先" if row.severity >= 3 else "跟进"
            action = f"{priority}处理「{row.label}」"
            metric = (
                f"该问题占负面文档比例（当前 {row.share:.1%}）、"
                f"与竞品差（当前 {row.vs_peer:+.1f} pp）"
            )
            basis = f"问题诊断｜{row.mentions} 句 / {row.docs} 篇文档"
            lines.append(f"| {i} | {action} | {row.owner} | {metric} | {basis} |")
        lines += [
            "",
            f"> 指标为观察口径，不设无依据的目标值；数据来源：差评归因"
            f"（n={issue_bundle.negative_docs:,} 条负面文档｜{window_txt}）。",
        ]
    else:
        lines.append("- 本次筛选未形成可归因问题，暂无行动项。")
    lines += ["", "---", ""]

    lines += [
        "## 附录 A｜数据覆盖与口径",
        "",
        f"- 筛选后文档：{len(docs_sel):,} 条（笔记 {(docs_sel['doc_type'] == 'note').sum():,}，评论 {(docs_sel['doc_type'] == 'comment').sum():,}）",
        f"- 覆盖月份：{docs_sel['month'].min()} 至 {docs_sel['month'].max()}",
        f"- 主品牌文档：{(docs_sel['brand_primary'] == main).sum():,} 条",
        "",
    ]
    if quality:
        top = quality.get("time", {}).get("top3_months_share_pct")
        if top:
            lines += [
                f"> 注意：原始数据时间高度偏斜，最近三个月占 {top}%，趋势解读需按月归一。",
                "",
            ]

    lines += ["## 附录 B｜模型评测", ""]
    for name, data in benchmarks.items():
        if not data:
            continue
        metrics = data.get("metrics") or {}
        if metrics:
            desc = "，".join(f"{k} {v}" for k, v in metrics.items())
            lines.append(f"- {name}：{desc}（样本 {data.get('sample_size', '-')}）")
    if not any(benchmarks.values()):
        lines.append("- 各模块 benchmark 尚未提交。")
    lines.append("")

    lines += [
        "## 附录 C｜数据限制",
        "",
        "1. 原始数据时间偏斜，最近三个月占比高，趋势与环比需谨慎。",
        "2. 评论仅约 6.65% 显式提及品牌，多数品牌归属来自所属笔记继承。",
        "3. SKU 覆盖：笔记约 40.9%、评论约 4.5%，产品级结论不宜外推全量。",
        "4. 地域仅到省级（IP 属地），不能做城市级分析。",
        "5. 品类与品牌识别为词典/规则结果，存在边界误差，详见 `dataset/README.md`。",
        "",
        "---",
        "",
        "本报告由看板一键生成，数值随顶部筛选条件变化；跨报告比较前请确认数据版本一致。",
    ]
    return "\n".join(lines)


def build_brief(docs_sel, main, comps, date_range, sent, pairs, issue_bundle=None, insight=None):
    """一页版简报：一句话结论 + 三个数字 + 三个问题 + 三个动作。

    结构化数字始终由系统计算；若已生成 AI 解读，则用其 headline / findings /
    actions 组织文字（数字已回查），否则回退到差评归因的确定性结论。
    """
    insight = insight or {}
    headline = (insight.get("headline") or "").strip()
    ai_findings = [f for f in (insight.get("findings") or []) if f.get("claim")]
    ai_actions = [a for a in (insight.get("actions") or []) if a.get("action")]
    ai_caveats = [c for c in (insight.get("caveats") or []) if c]

    main_df = docs_sel[docs_sel["brand_primary"] == main]
    window_txt = (
        f"{date_range[0]} 至 {date_range[1]}"
        if date_range and len(date_range) == 2
        else "全部时间"
    )
    n_sel = len(docs_sel)

    neg_share = None
    sent_total = None
    if sent is not None and not sent.empty:
        sub = sent[sent["doc_id"].isin(main_df["doc_id"])]
        if not sub.empty:
            counts = sub["sentiment"].value_counts()
            sent_total = int(counts.sum())
            neg_share = counts.get("neg", 0) / sent_total

    issues = None
    if issue_bundle is not None and issue_bundle.issues is not None and not issue_bundle.issues.empty:
        issues = issue_bundle.issues
    top = issues.iloc[0] if issues is not None else None

    pair_wins = pair_losses = sel_pairs_n = 0
    if pairs is not None and not pairs.empty:
        scope = pairs[pairs["brand_a"].isin([main] + comps) & pairs["brand_b"].isin([main] + comps)]
        sel_pairs_n = len(scope)
        for r in scope[scope["winner"].isin(["a", "b"])].itertuples():
            win_brand = r.brand_a if r.winner == "a" else r.brand_b
            if win_brand == main:
                pair_wins += 1
            else:
                pair_losses += 1

    one_head = f"{main}本期 {len(main_df):,} 条相关文档"
    one_parts = []
    if neg_share is not None:
        one_parts.append(f"负面占 {neg_share:.1%}")
    if top is not None:
        one_parts.append(
            f"首要问题是「{top['label']}」（占负面 {top['share']:.1%}，"
            f"与竞品差 {top['vs_peer']:+.1f} pp）"
        )
    elif neg_share is None:
        one_parts.append("情感与差评模块未交付，本简报仅含声量")
    if sel_pairs_n:
        one_parts.append(f"比较句中占优 {pair_wins} 条、落后 {pair_losses} 条")

    if headline:
        one_line = f"{headline}（AI 解读，数字已回查）"
    else:
        one_line = one_head + ("，" + "；".join(one_parts) if one_parts else "") + "。"

    lines = [
        f"# {main} 舆情简报",
        "",
        f"> {window_txt}｜文档 {n_sel:,} 条｜主品牌 {len(main_df):,} 条｜"
        f"竞品 {'、'.join(comps) if comps else '未选'}",
        "",
        f"**一句话结论**：{one_line}",
        "",
        "## 三个数字",
        "",
        "| 指标 | 当前值 | 口径 |",
        "| --- | --- | --- |",
        f"| 主品牌声量 | {len(main_df):,} 条 | 筛选内 `brand_primary == {main}` |",
        (
            f"| 负面占比 | {neg_share:.1%} | B 情感模块已分析 {sent_total:,} 条 |"
            if neg_share is not None
            else "| 负面占比 | 待接入 | B 情感模块未交付 |"
        ),
    ]
    if top is not None:
        lines.append(
            f"| 首要问题占负面 | {top['share']:.1%} | 差评归因，"
            f"{issue_bundle.negative_docs:,} 条负面文档 |"
        )
    elif sel_pairs_n:
        lines.append(f"| 比较句占优 | {pair_wins} / {sel_pairs_n} 条 | C 比较句模块 |")
    else:
        lines.append("| 首要问题占负面 | 待接入 | 差评归因未形成问题清单 |")

    lines += [
        "",
        "> 竞品差 pp = 该问题占负面文档比例 − 竞品均值，正值表示该问题相对更突出。",
        "",
        "## 三个问题" + ("（AI 跨模块解读）" if ai_findings else ""),
        "",
    ]
    if ai_findings:
        for i, f in enumerate(ai_findings[:3], start=1):
            evidence = "、".join(f.get("evidence") or [])
            module = f.get("module") or "-"
            tag = f"{module}{'｜' + evidence if evidence else ''}"
            lines.append(f"{i}. {f['claim']}（{tag}）")
    elif issues is not None:
        lines += [
            "| # | 问题 | 方面 | 占负面 | 竞品差 pp |",
            "| --- | --- | --- | ---: | ---: |",
        ]
        for i, row in enumerate(issues.head(3).itertuples(index=False), start=1):
            lines.append(
                f"| {i} | {row.label} | {row.aspect} | {row.share:.1%} | {row.vs_peer:+.1f} |"
            )
    else:
        lines.append("- 当前筛选未形成可归因问题清单。")

    lines += ["", "## 三个动作" + ("（AI 解读）" if ai_actions else ""), ""]
    if ai_actions:
        lines += ["| # | 动作 | 牵头 | 依据 |", "| --- | --- | --- | --- |"]
        for i, a in enumerate(ai_actions[:3], start=1):
            lines.append(
                f"| {i} | {a['action']} | {a.get('owner') or '-'} | {a.get('based_on') or '-'} |"
            )
    elif issues is not None:
        lines += [
            "| # | 动作 | 牵头 | 验证指标（当前值） |",
            "| --- | --- | --- | --- |",
        ]
        for i, row in enumerate(issues.head(3).itertuples(index=False), start=1):
            priority = "优先" if row.severity >= 3 else "跟进"
            metric = f"占负面文档比例（当前 {row.share:.1%}）、与竞品差（当前 {row.vs_peer:+.1f} pp）"
            lines.append(f"| {i} | {priority}处理「{row.label}」 | {row.owner} | {metric} |")
    else:
        lines.append("- 暂无行动项。")

    if ai_caveats:
        lines += ["", "**边界说明**：" + "；".join(ai_caveats[:2])]

    lines += [
        "",
        "---",
        "",
        f"完整分析见《{main}舆情决策简报》；本文所有指标与报告口径一致，"
        "数值随顶部筛选条件变化。",
    ]
    return "\n".join(lines)

st.set_page_config(page_title="新茶饮舆情看板", page_icon="🧋", layout="wide")

st.html(
    """
    <style>
    /* 主导航：分段式胶囊，替代默认下划线 tab */
    [data-testid="stTabs"] [role="tablist"]{
        display:flex;align-items:center;gap:4px;
        width:fit-content;max-width:100%;
        padding:5px;margin:2px 0 18px;
        background:#f4f1ec;border:1px solid #e7e1d8;border-radius:14px;
        box-shadow:0 1px 2px rgba(45,35,25,.05);
    }
    [data-testid="stTabs"] [role="tablist"]::after{content:none}
    [data-testid="stTab"]{
        display:flex;align-items:center;justify-content:center;
        height:auto;padding:9px 20px;border-radius:10px;color:#6d645b;
        transition:background .15s ease,color .15s ease,box-shadow .15s ease;
        white-space:nowrap;
    }
    [data-testid="stTab"] p{margin:0;font-size:15px;font-weight:600;line-height:1.3}
    [data-testid="stTab"] span.material-symbols-rounded{font-size:19px;vertical-align:-4px}
    [data-testid="stTab"]:hover{color:#312c27;background:rgba(255,255,255,.65)}
    [data-testid="stTab"][aria-selected="true"]{
        background:#fff;color:#b23a46;
        box-shadow:0 1px 2px rgba(45,35,25,.10),0 3px 10px rgba(45,35,25,.07);
    }
    [data-testid="stTab"][aria-selected="true"] p{font-weight:700}
    [data-testid="stTab"] .react-aria-SelectionIndicator{display:none}

    /* 报告生成后的紧凑状态 */
    [data-testid="stTooltipContent"]{pointer-events:none}

    /* 报告预览弹层 */
    div[data-testid="stPopoverBody"]{width:min(680px,86vw) !important;max-height:min(64vh,760px) !important;overflow:auto}
    div[data-testid="stPopoverBody"] h1{font-size:22px;margin:4px 0 12px}
    div[data-testid="stPopoverBody"] h2{font-size:17px;margin:18px 0 8px;padding-bottom:4px;border-bottom:1px solid #eee}
    div[data-testid="stPopoverBody"] p,div[data-testid="stPopoverBody"] li{font-size:13.5px;line-height:1.65}

    @media (max-width:900px){
        [data-testid="stTabs"] [role="tablist"]{gap:2px}
        [data-testid="stTab"]{padding:8px 12px}
        [data-testid="stTab"] p{font-size:14px}
    }
    </style>
    """
)

if not DOCS_PATH.exists():
    st.error("找不到 `dataset/processed/documents.csv`，请先运行 `python -I scripts/build_dataset.py`。")
    st.stop()

mtime = DOCS_PATH.stat().st_mtime
docs = load_documents(str(DOCS_PATH), mtime)
quality = optional_json("dataset/processed/data_quality.json")
manifest = optional_json("dataset/MANIFEST.json")
brand_summary = optional_csv("dataset/stats/brand_summary.csv")
comention = optional_csv("dataset/stats/brand_comention.csv")
pairs = module_csv("competitor", "comparison_pairs.csv")
sent = module_csv("voice", "doc_sentiment.csv")
changepoints = module_csv("voice", "changepoints.csv")
edges = module_csv("competitor", "substitution_edges.csv")
aspect_net = optional_csv("modules/voice/output/assets/aspect_net.csv")
brand_opinions = optional_csv("modules/competitor/output/brand_opinions.csv")
doc_needs = module_csv("needs", "doc_needs.csv")
need_topics = module_csv("needs", "need_topics.csv")
opportunity = module_csv("needs", "opportunity.csv")
ideas = module_csv("needs", "new_product_ideas.csv")
events = module_csv("marketing", "events.csv")
impact = module_csv("marketing", "event_impact.csv")
cases = module_csv("marketing", "event_cases.csv")
marketing_data = optional_json("modules/marketing/output/marketing_data.json")

st.title("🧋 新茶饮品牌舆情监测与竞品洞察")
caption_bits = []
if manifest:
    caption_bits.append(f"数据版本 {manifest.get('build_version', '-')}")
caption_bits.append(f"文档 {len(docs):,} 条")
caption_bits.append("数据源：小红书")
st.caption("　·　".join(caption_bits))

# 顶部控制列
brands_in_data = [b for b in BRANDS if b in set(docs["brand_primary"].dropna())]
if not brands_in_data:
    st.error("数据中没有品牌池内的文档。")
    st.stop()

if "main_brand" not in st.session_state or st.session_state["main_brand"] not in brands_in_data:
    st.session_state["main_brand"] = brands_in_data[0]

c1, c2, c3, c4 = st.columns([1.0, 1.7, 1.5, 1.2], vertical_alignment="bottom")
with c1:
    main_brand = st.selectbox("主品牌", brands_in_data, key="main_brand")

ranked, rec_basis = recommend_competitors(main_brand, pairs, comention, brand_summary)
if st.session_state.get("_last_main") != main_brand:
    st.session_state["competitors"] = ranked[:2]
    st.session_state["_last_main"] = main_brand

with c2:
    competitors = st.multiselect(
        "竞品（可多选）",
        [b for b in brands_in_data if b != main_brand],
        key="competitors",
        help=f"默认按{rec_basis or '声量'}推荐：{'、'.join(ranked[:2])}",
    )

today = docs["date"].max()
first = docs["date"].min()
if pd.isna(today) or pd.isna(first):
    st.error("文档没有可用日期，无法按时间筛选。请检查 `date` 字段。")
    st.stop()
default_start = max(first, today - timedelta(days=180))
with c3:
    date_range = st.date_input(
        "时间范围",
        value=(default_start.date(), today.date()) if default_start is not None else (),
        min_value=first.date() if pd.notna(first) else None,
        max_value=today.date() if pd.notna(today) else None,
    )
with c4:
    categories = st.multiselect("品类", CATEGORIES, default=[], placeholder="全部品类")

with st.sidebar:
    st.header("筛选与说明")
    valid_only = st.checkbox("仅看有效文档（去低信息/重复）", value=True)
    doc_type = st.radio("文档类型", ["全部", "笔记", "评论"], horizontal=False)
    st.divider()
    st.caption(f"推荐竞品依据：{rec_basis or '声量'}")
    if quality:
        st.caption(f"原始笔记 {quality['raw']['notes_rows']:,}｜评论 {quality['raw']['comments_rows']:,}")
    st.caption("模块未接入时对应分页会显示待接入提示。")
    if st.button("清除缓存并刷新"):
        st.cache_data.clear()
        st.rerun()

if not (isinstance(date_range, (tuple, list)) and len(date_range) == 2):
    st.warning("请选择完整的时间起止日期；当前使用全部时间。")
    date_range = (first.date(), today.date())

docs_sel = filter_docs(docs, date_range, categories, valid_only, doc_type)
main_docs = docs_sel[docs_sel["brand_primary"] == main_brand]
comp_docs = docs_sel[docs_sel["brand_primary"].isin([main_brand] + competitors)]

# 导出操作条：左边筛选摘要，右边生成/下载入口
report_scope = (
    main_brand,
    tuple(competitors),
    date_range[0],
    date_range[1],
    tuple(categories),
    bool(valid_only),
    doc_type,
)
if st.session_state.get("_report_scope") != report_scope:
    st.session_state.pop("report_md", None)
    st.session_state.pop("report_final_md", None)
    st.session_state.pop("brief_md", None)
    st.session_state.pop("_ai_insight_md", None)
    st.session_state.pop("_ai_insight_data", None)
    st.session_state.pop("_ai_insight_warnings", None)
    st.session_state.pop("_ai_insight_error", None)
    st.session_state["_report_scope"] = report_scope


def _report_from_current_filters(insight_md=None) -> str:
    benchmarks = {}
    for module, label in (("voice", "情感"), ("competitor", "比较句"), ("needs", "需求"), ("marketing", "营销")):
        benchmarks[label] = optional_json(f"modules/{module}/output/benchmark.json")
    issue_bundle = issue_miner.analyze(docs_sel, sent, main_brand, competitors)
    st.session_state["brief_md"] = build_brief(
        docs_sel, main_brand, competitors, date_range, sent, pairs,
        issue_bundle=issue_bundle,
        insight=st.session_state.get("_ai_insight_data"),
    )
    return build_report(
        {"valid_only": valid_only, "doc_type": doc_type},
        docs_sel, main_brand, competitors, date_range, categories,
        sent, pairs, (doc_needs, need_topics, opportunity, ideas),
        (events, impact, cases), quality, benchmarks, insight_md=insight_md,
        aspect_net=aspect_net, brand_opinions=brand_opinions, issue_bundle=issue_bundle,
    )


# ---- AI 解读层（只做表达，不参与挖掘）------------------------------------
# 缓存键用报告正文的哈希：筛选变了 -> 报告变 -> 解读自动失效，不重复扣钱。
def _ai_insight_for(report_md: str) -> dict:
    import hashlib

    cache = st.session_state.setdefault("_ai_insight_cache", {})
    key = hashlib.md5(report_md.encode("utf-8")).hexdigest()
    if key in cache:
        return cache[key]
    evidence, evidence_ids = ai_insight.build_evidence_pack(
        docs_sel, main_brand, sent, pairs, doc_needs, need_topics, events,
    )
    result = ai_insight.generate_insight(
        report_md, evidence, main_brand, competitors, evidence_ids=evidence_ids,
    )
    if result.get("ok"):
        cache[key] = result
        # 只保留最近 5 条，避免无限增长
        if len(cache) > 5:
            for old in list(cache)[:-5]:
                cache.pop(old, None)
    return result


flash = st.session_state.pop("_report_flash", None)
if flash:
    st.toast(flash, icon=":material/check_circle:")

bar_left, bar_right = st.columns([2.7, 2.3], vertical_alignment="center")
with bar_left:
    st.caption(
        f"当前筛选：{docs_sel['doc_type'].count():,} 条文档｜主品牌 {len(main_docs):,} 条"
        f"｜{date_range[0]} 至 {date_range[1]}"
    )
with bar_right:
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        report_md = st.session_state.get("report_md")
        final_md = st.session_state.get("report_final_md") or report_md
        if report_md:
            brief_md = st.session_state.get("brief_md")
            if brief_md:
                st.download_button(
                    "下载简报",
                    data=brief_md.encode("utf-8"),
                    file_name=f"{main_brand}舆情简报_{date_range[1]}.md",
                    mime="text/markdown",
                    type="secondary",
                    icon=":material/notes:",
                    help="一页版：一句话结论 + 三个数字 + 三个问题 + 三个动作",
                )
            st.download_button(
                "下载 .md",
                data=final_md.encode("utf-8"),
                file_name=f"{main_brand}舆情决策简报_{date_range[1]}.md",
                mime="text/markdown",
                type="primary",
                icon=":material/download:",
                help="下载报告（含 AI 决策摘要，如已生成）",
            )
            with st.popover("预览", icon=":material/visibility:"):
                st.markdown(final_md)
            if brief_md:
                with st.popover("简报", icon=":material/notes:"):
                    st.markdown(brief_md)
            with st.popover("AI 解读", icon=":material/auto_awesome:"):
                st.caption(
                    "挖掘由本系统完成，AI 只做跨模块比较和表达：找矛盾、排优先级、绑定证据；"
                    "数字与证据编号会回查，找不到的标为待核。"
                )
                if ai_insight.is_configured():
                    if st.button(
                        "生成解读" if not st.session_state.get("_ai_insight_md") else "重新解读",
                        icon=":material/auto_awesome:",
                        type="tertiary",
                        width="stretch",
                        key="gen_ai_insight",
                        help="调用 DeepSeek 生成决策简报（约一分钱）",
                    ):
                        st.session_state.pop("_ai_insight_error", None)
                        with st.spinner("正在生成决策解读…"):
                            result = _ai_insight_for(report_md)
                        if result.get("ok"):
                            st.session_state["_ai_insight_data"] = result["data"]
                            st.session_state["_ai_insight_md"] = result["markdown"]
                            st.session_state["_ai_insight_warnings"] = result.get("warnings", [])
                            st.session_state["report_final_md"] = _report_from_current_filters(
                                insight_md=result["markdown"]
                            )
                        else:
                            st.session_state["_ai_insight_error"] = result.get("error", "未知错误")
                else:
                    st.info("未配置 API Key，AI 解读不可用；报告功能不受影响。")

                ai_data = st.session_state.get("_ai_insight_data")
                ai_md = st.session_state.get("_ai_insight_md")
                if ai_data:
                    st.divider()
                    st.caption("已作为「决策摘要」置顶写入报告，点上方「预览」或「下载 .md」查看完整版。")
                    st.html(ai_insight.render_html(
                        ai_data, st.session_state.get("_ai_insight_warnings", [])
                    ))
                elif ai_md:
                    st.markdown(ai_md)
                elif st.session_state.get("_ai_insight_error"):
                    st.warning(st.session_state["_ai_insight_error"])
            if st.button(
                "重新生成",
                type="tertiary",
                icon=":material/refresh:",
                key="regen_report",
                help="按当前筛选重新生成报告",
            ):
                for key in ("report_final_md", "_ai_insight_md", "_ai_insight_data",
                            "_ai_insight_warnings", "_ai_insight_error"):
                    st.session_state.pop(key, None)
                st.session_state["report_md"] = _report_from_current_filters()
                st.session_state["_report_flash"] = "报告已重新生成，请重新生成决策摘要"
                st.rerun()
        elif st.button(
            "生成报告",
            type="primary",
            icon=":material/description:",
            key="gen_report",
            help="按当前筛选范围生成 Markdown 报告",
        ):
            st.session_state["report_md"] = _report_from_current_filters()
            for key in ("report_final_md", "_ai_insight_md", "_ai_insight_data",
                        "_ai_insight_warnings", "_ai_insight_error"):
                st.session_state.pop(key, None)
            st.session_state["_report_flash"] = "报告已生成"
            st.rerun()

tab_voice, tab_comp, tab_needs, tab_marketing = st.tabs(
    [
        ":material/forum: 口碑总览",
        ":material/compare_arrows: 竞品对比",
        ":material/lightbulb: 需求洞察",
        ":material/campaign: 营销分析",
    ]
)

# ---------------------------------------------------------------------------
# 口碑总览
# ---------------------------------------------------------------------------
with tab_voice:
    render_module_html("voice", "B", "口碑总览", height=8200)

# ---------------------------------------------------------------------------
# 竞品对比
# ---------------------------------------------------------------------------
with tab_comp:
    render_module_html("competitor", "C", "竞品对比", height=4000, brand=main_brand)

# ---------------------------------------------------------------------------
# 需求洞察
# ---------------------------------------------------------------------------
def render_needs_tables():
    st.subheader(f"{main_brand} · 需求洞察")
    main_ids = set(main_docs["doc_id"])
    if doc_needs is None or need_topics is None:
        st.info("需求模块（D）尚未交付。以下为基于关键词的临时视图，不能替代正式主题聚类。")
        hits = main_docs[main_docs["text_clean"].fillna("").str.contains(NEED_RE)]
        k1, k2, k3 = st.columns(3)
        k1.metric("含需求线索文档", f"{len(hits):,}")
        k2.metric("占主品牌文档", fmt_pct(pct(len(hits), len(main_docs))))
        k3.metric("高频线索", "—")
        cues = Counter()
        for text in hits["text_clean"].fillna(""):
            cues.update(NEED_RE.findall(text))
        if cues:
            cue_df = pd.DataFrame(cues.most_common(12), columns=["线索", "次数"])
            st.markdown("**高频需求线索**")
            st.dataframe(cue_df, hide_index=True, width="stretch")
        st.markdown("**代表性文档**")
        st.dataframe(
            hits.sort_values("likes", ascending=False)[["month", "text_clean", "likes"]].head(15),
            hide_index=True, width="stretch",
        )
        empty_module("needs", "D", "需求洞察")
    else:
        dn = doc_needs[doc_needs["doc_id"].isin(main_ids)].copy()
        topics = need_topics.copy()
        merged = dn.merge(topics[["topic_id", "topic_label", "keywords"]], on="topic_id", how="left")
        k1, k2, k3 = st.columns(3)
        k1.metric("需求记录", f"{len(dn):,}")
        st.caption("同一文档相同主题与类型的多句在标准表合并；完整原句见标注文件。")
        k2.metric("覆盖文档", f"{dn['doc_id'].nunique():,}")
        k3.metric("主题数", f"{merged['topic_id'].nunique():,}")

        if merged.empty:
            st.info("当前筛选下没有需求句。")
        else:
            agg = (
                merged.groupby(["topic_id", "topic_label"])
                .agg(mentions=("doc_id", "size"), docs=("doc_id", "nunique"))
                .reset_index().sort_values("docs", ascending=False)
            )
            top = agg.head(12).sort_values("docs")
            fig = px.bar(top, x="docs", y="topic_label", orientation="h", text="docs",
                         color="docs", color_continuous_scale=["#42795a", "#a8edbd"])
            fig.update_layout(template="plotly_dark", height=380, showlegend=False,
                              coloraxis_showscale=False, margin=dict(l=10, r=10, t=30, b=10),
                              xaxis_title="文档数", yaxis_title="")
            st.markdown("**高频需求主题**")
            fig.update_layout(paper_bgcolor="#1b4231", plot_bgcolor="#1b4231",
                              font=dict(family="Noto Sans SC", color="#f2f4e9"))
            st.plotly_chart(fig, width="stretch")

        left, right = st.columns(2)
        with left:
            st.markdown("**机会图（频次 × 不满强度）**")
            if opportunity is not None and not opportunity.empty:
                op = opportunity.merge(topics[["topic_id", "topic_label"]], on="topic_id", how="left")
                op["doc_count"] = op["topic_id"].map(
                    merged.groupby("topic_id")["doc_id"].nunique()
                ).fillna(0)
                fig = px.scatter(op, x="frequency", y="dissatisfaction", size="doc_count",
                                 color="opportunity_score", hover_name="topic_label",
                                 size_max=45, color_continuous_scale=["#4aa374", "#d4a84a", "#a8edbd"])
                fig.update_layout(template="plotly_dark", height=360,
                                  margin=dict(l=10, r=10, t=30, b=10))
                fig.update_layout(paper_bgcolor="#1b4231", plot_bgcolor="#1b4231",
                                  font=dict(family="Noto Sans SC", color="#f2f4e9"))
                st.plotly_chart(fig, width="stretch")
            else:
                st.info("`opportunity.csv` 待接入。")
        with right:
            st.markdown("**主题趋势（Top 5）**")
            if not merged.empty:
                dn2 = merged.merge(docs[["doc_id", "month"]], on="doc_id", how="left", suffixes=("", "_doc"))
                top_ids = agg.head(5)["topic_id"].tolist()
                trend = dn2[dn2["topic_id"].isin(top_ids)].groupby(
                    ["month", "topic_label"], dropna=False
                ).size().reset_index(name="mentions")
                trend = trend[trend["month"].astype(str).str.match(r"^\d{4}-\d{2}$")]
                if not trend.empty:
                    fig = px.line(trend, x="month", y="mentions", color="topic_label", markers=True,
                                  color_discrete_sequence=["#a8edbd", "#d4a84a", "#92bff0", "#f1a7a3", "#c9b9e9"])
                    fig.update_layout(template="plotly_dark", height=360,
                                      margin=dict(l=10, r=10, t=30, b=10),
                                      legend_title="", xaxis_title="", yaxis_title="提及数")
                    fig.update_layout(paper_bgcolor="#1b4231", plot_bgcolor="#1b4231",
                                      font=dict(family="Noto Sans SC", color="#f2f4e9"))
                    st.plotly_chart(fig, width="stretch")
                else:
                    st.info("暂无月度数据。")
            else:
                st.info("暂无主题趋势。")

        if ideas is not None and not ideas.empty:
            st.markdown("**新品 / 改款建议**")
            st.dataframe(ideas, hide_index=True, width="stretch")

        st.markdown("**需求句示例**")
        sample = merged.sort_values("intensity", ascending=False).head(20) if "intensity" in merged else merged.head(20)
        cols = [c for c in ["doc_id", "topic_label", "need_type", "sentence", "intensity"] if c in sample.columns]
        st.dataframe(sample[cols], hide_index=True, width="stretch")


with tab_needs:
    # The report uses the same full-page presentation as the other modules.
    # Keep the linked tables available for comparisons with the global filters.
    html_ready = render_module_html("needs", "D", "需求洞察", height=4000, brand=main_brand)
    if html_ready:
        # The supporting panels share the needs report's colors and typography.
        support_css = (module_output_dir("needs") / "assets" / "needs_support_style.css").read_text(encoding="utf-8")
        st.html(f"<style>{support_css}</style>")
        with st.container(key="needs-support"):
            st.html("""
            <div class="needs-support-intro">
                <span>EXPLORE · 需求洞察</span>
                <h2>进一步查看</h2>
                <p>按看板条件细看需求变化，或查阅数据口径与计算方法。</p>
            </div>
            """)
            with st.expander("按顶部筛选查看联动图表"):
                render_needs_tables()
            method_file = module_output_dir("needs") / "assets" / "数据口径与结果.md"
            if method_file.exists():
                with st.expander("查看数据口径与计算方法"):
                    st.markdown(method_file.read_text(encoding="utf-8"))
    else:
        render_needs_tables()
        render_artifacts("needs", "D")

# ---------------------------------------------------------------------------
# 营销分析
# ---------------------------------------------------------------------------
with tab_marketing:
    if events is None:
        st.info("营销模块（E）尚未交付：活动日期、事件影响与案例暂不可用。")
        tpl = ROOT / "modules" / "_templates" / "marketing" / "output" / "events.csv"
        if tpl.exists():
            st.download_button(
                "下载活动日期模板（events.csv）",
                data=tpl.read_bytes(),
                file_name="events.csv",
                mime="text/csv",
            )
        empty_module("marketing", "E", "营销分析")

    # 营销页以 E 的完整复盘 HTML 为主视图，标准表只供一键报告使用
    out_dir = module_output_dir("marketing")
    conclusion_preamble, ai_map, brand_conclusions = build_marketing_conclusions(marketing_data)
    shown = 0
    for item in discover_artifacts("marketing"):
        path = _safe_artifact_path(out_dir, item["file"])
        if path is None or not path.exists():
            st.warning(f"文件缺失或路径越界：`{item['file']}`")
            continue
        if item.get("type") == "html" and _render_inline_html_report(
            path,
            ai_map=ai_map,
            preamble=conclusion_preamble,
            brand_conclusions=brand_conclusions,
        ):
            pass
        else:
            _render_artifact(item, path)
        shown += 1
    if events is not None and shown == 0:
        st.info("营销标准表已接入，但暂无 E 的完整复盘 HTML；一键报告仍可使用标准表。")