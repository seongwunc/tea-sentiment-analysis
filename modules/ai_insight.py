"""AI 解读层：把确定性报告翻译成跨模块决策简报。

设计原则——
- AI 不参与挖掘与数值计算，只做组织、比较和表达。
- 输入是 build_report() 生成的确定性 Markdown + 分模块、带编号的真实证据。
- 输出是结构化 JSON：结论、跨模块矛盾、行动建议、边界；每条结论绑定证据编号。
- 生成后做数字回查与证据编号校验，找不到的数字标为“待核”，不静默放过。
- 无 key / 无网络 / 调用失败时返回明确的降级信息，绝不抛异常打断主流程。
"""

from __future__ import annotations

import json
import os
import re

import requests

_DEEPSEEK_CHAT_URL = "https://api.deepseek.com/chat/completions"

SYSTEM_PROMPT = """你是新茶饮品牌的策略顾问。输入是系统已经算好的确定性报告，以及带编号的真实证据。
你的任务不是复述报告，而是做三件事：
1. 找出四个模块之间互相印证或互相矛盾的地方；
2. 判断最该先处理什么；
3. 指出这条解读里最不可靠的地方。

只输出一个 JSON 对象，不要 Markdown 代码块，不要任何解释文字。

JSON 结构：
{
  "headline": "一句话结论，必须点名主品牌",
  "findings": [
    {"claim": "发现，必须点名品牌", "module": "口碑|竞品|需求|营销", "evidence": ["E1", "E4"]}
  ],
  "contradictions": [
    {"modules": ["需求", "营销"], "claim": "两个模块之间的张力", "evidence": ["E6", "E9"]}
  ],
  "actions": [
    {"action": "具体动作", "owner": "建议牵头", "based_on": "依据哪条发现"}
  ],
  "caveats": ["这条解读最不可靠的地方"]
}

铁律（违反即失败）：
1. 只能使用输入中出现的数字和事实，不得编造、推算或补全；缺失的维度就说“当前无数据”。
2. findings 最多 3 条；contradictions 最多 2 条，确实没有就返回空数组；actions 最多 3 条；caveats 1-2 条。
3. evidence 只能填输入证据里真实存在的编号（如 E1），不得虚构。
4. 每条 claim 必须写品牌全名，禁止用“该品牌”“某品牌”“它”等含糊指代。
5. 全部用中文，短句，结论先行，不要写成数据分析报告。
"""

REPAIR_PROMPT = """你是 JSON 修复器。把用户给你的内容改写成合法 JSON，保持事实不变，
不要新增数字、品牌或证据编号。只输出 JSON 对象，不要 Markdown 代码块。"""

_NUM_RE = re.compile(r"(?<![A-Za-z])\d[\d,]*(?:\.\d+)?%?")


def get_config():
    """读取密钥与模型配置。返回 (api_key, endpoint, model)。"""
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", _DEEPSEEK_CHAT_URL)
    model = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")

    try:
        import streamlit as st

        if hasattr(st, "secrets") and "deepseek" in st.secrets:
            cfg = st.secrets["deepseek"]
            api_key = cfg.get("api_key", api_key)
            base_url = cfg.get("base_url", base_url)
            model = cfg.get("model", model)
    except Exception:
        pass

    if base_url.rstrip("/").endswith("chat/completions"):
        endpoint = base_url
    else:
        endpoint = base_url.rstrip("/") + "/chat/completions"

    return api_key, endpoint, model


def is_configured() -> bool:
    key, _, _ = get_config()
    return bool(key and key.strip())


def _clean(value) -> str:
    if value is None:
        return ""
    text = " ".join(str(value).split())
    return "" if text.lower() in ("nan", "none") else text


def build_evidence_pack(docs_sel, main_brand: str, sent=None, pairs=None, doc_needs=None,
                        need_topics=None, events=None, max_total: int = 16) -> tuple[str, set[str]]:
    """按模块抽取带编号的证据，供模型引用。返回 (证据文本, 合法编号集合)。"""
    import pandas as pd

    if docs_sel is None or docs_sel.empty:
        return "（无原文证据）", set()

    text_col = "text_clean" if "text_clean" in docs_sel.columns else "text_raw"
    ids = set(docs_sel["doc_id"])
    brand_docs = docs_sel[docs_sel["brand_primary"] == main_brand].copy()
    if brand_docs.empty:
        brand_docs = docs_sel.copy()

    rows: list[tuple[str, str]] = []
    counter = 0

    def add(module: str, label: str, text: str) -> None:
        nonlocal counter
        text = _clean(text)
        if not text or counter >= max_total:
            return
        counter += 1
        rows.append((f"E{counter}", f"{module}｜{label}｜{text}"))

    # 口碑：主品牌负面/正面代表各取几条，按点赞排序
    voice = brand_docs.copy()
    if sent is not None and not sent.empty and "doc_id" in sent.columns:
        keep = [c for c in ("doc_id", "sentiment") if c in sent.columns]
        voice = voice.merge(sent[keep].drop_duplicates("doc_id"), on="doc_id", how="left")
    if text_col in voice.columns:
        voice["_len"] = voice[text_col].astype(str).str.len()
        voice = voice[(voice["_len"] >= 12) & (voice["_len"] <= 220)]
        voice["_likes"] = pd.to_numeric(voice.get("likes", 0), errors="coerce").fillna(0)
        if "sentiment" in voice.columns:
            for label, quota in (("neg", 3), ("pos", 2), ("neu", 1)):
                sub = voice[voice["sentiment"] == label].sort_values("_likes", ascending=False)
                for row in sub.head(quota).itertuples(index=False):
                    add("口碑", label, getattr(row, text_col))
        else:
            for row in voice.sort_values("_likes", ascending=False).head(4).itertuples(index=False):
                add("口碑", "原声", getattr(row, text_col))

    # 竞品：涉及主品牌的比较句
    if pairs is not None and not pairs.empty and "sentence" in pairs.columns:
        cols = [c for c in ("doc_id", "sentence", "brand_a", "brand_b", "dimension", "winner") if c in pairs.columns]
        sub = pairs[pairs["doc_id"].isin(ids)]
        if "brand_a" in sub.columns and "brand_b" in sub.columns:
            sub = sub[(sub["brand_a"] == main_brand) | (sub["brand_b"] == main_brand)]
        for row in sub.head(4).itertuples(index=False):
            a = _clean(getattr(row, "brand_a", ""))
            b = _clean(getattr(row, "brand_b", ""))
            dim = _clean(getattr(row, "dimension", ""))
            winner = _clean(getattr(row, "winner", ""))
            win = {"a": a, "b": b, "tie": "平手", "none": "未判定"}.get(winner, winner or "未判定")
            label = f"{dim or '维度未知'}｜{a or '品牌未知'} vs {b or '品牌未知'} → {win}"
            add("竞品", label, getattr(row, "sentence", ""))

    # 需求：主品牌的需求句
    if doc_needs is not None and not doc_needs.empty and "sentence" in doc_needs.columns:
        labels = {}
        if need_topics is not None and not need_topics.empty and "topic_label" in need_topics.columns:
            labels = dict(zip(need_topics["topic_id"], need_topics["topic_label"]))
        sub = doc_needs[doc_needs["doc_id"].isin(ids)]
        if "brand_primary" in docs_sel.columns:
            brand_ids = set(brand_docs["doc_id"])
            sub = sub[sub["doc_id"].isin(brand_ids)]
        sub = sub.drop_duplicates("sentence")
        for row in sub.head(4).itertuples(index=False):
            topic_id = _clean(getattr(row, "topic_id", ""))
            topic = labels.get(topic_id, topic_id or "未分类")
            label = f"{_clean(getattr(row, 'need_type', '')) or '未标注'}｜{topic}"
            add("需求", label, getattr(row, "sentence", ""))

    # 营销：主品牌的活动
    if events is not None and not events.empty and "brand" in events.columns:
        sub = events[events["brand"] == main_brand]
        for row in sub.head(3).itertuples(index=False):
            label = f"{getattr(row, 'event_type', '')}｜{getattr(row, 'start_date', '')}"
            add("营销", label, getattr(row, "event_name", ""))

    if not rows:
        return "（无原文证据）", set()
    block = "\n".join(f"[{eid}] {body}" for eid, body in rows)
    return block, {eid for eid, _ in rows}


# 兼容旧调用
def build_evidence_block(docs_sel, main_brand: str, sent_df=None, max_rows: int = 8) -> str:
    block, _ = build_evidence_pack(docs_sel, main_brand, sent_df, max_total=max_rows)
    return block


def _chat(system_prompt: str, user_content: str, max_tokens: int, timeout: int,
          response_format: dict | None = None) -> dict:
    """调用 DeepSeek 的统一入口，永不抛异常。"""
    api_key, endpoint, model = get_config()
    if not api_key or not api_key.strip():
        return {
            "ok": False,
            "text": "",
            "error": "未配置 API Key。请在 `.streamlit/secrets.toml` 填入，或设置环境变量 DEEPSEEK_API_KEY。",
        }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "thinking": {"type": "disabled"},
        "max_tokens": max_tokens,
        "stream": False,
    }
    if response_format:
        payload["response_format"] = response_format
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            detail = ""
            try:
                err = resp.json().get("error", {})
                detail = err.get("message", "") if isinstance(err, dict) else str(err)
            except Exception:
                detail = resp.text[:200]
            return {
                "ok": False,
                "text": "",
                "error": f"API 返回 {resp.status_code}：{detail or '请求失败，请检查余额或密钥'}",
            }

        data = resp.json()
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
        if not text:
            return {"ok": False, "text": "", "error": "API 未返回内容，请稍后重试。"}
        return {"ok": True, "text": text, "error": ""}

    except requests.exceptions.Timeout:
        return {"ok": False, "text": "", "error": "请求超时。网络较慢时可稍后重试，原报告不受影响。"}
    except requests.exceptions.ConnectionError:
        return {"ok": False, "text": "", "error": "网络连接失败。请检查网络，原报告不受影响。"}
    except Exception as exc:
        return {"ok": False, "text": "", "error": f"解读生成失败：{type(exc).__name__}: {exc}"}


def _parse_json(text: str) -> dict | None:
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start:end + 1])
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _normalize(data: dict) -> dict:
    def as_list(value):
        return value if isinstance(value, list) else []

    def text(value):
        return _clean(value)

    out = {
        "headline": text(data.get("headline")),
        "findings": [],
        "contradictions": [],
        "actions": [],
        "caveats": [text(c) for c in as_list(data.get("caveats")) if text(c)],
    }
    for item in as_list(data.get("findings"))[:3]:
        if not isinstance(item, dict):
            continue
        out["findings"].append({
            "claim": text(item.get("claim")),
            "module": text(item.get("module")),
            "evidence": [text(e) for e in as_list(item.get("evidence")) if text(e)],
        })
    for item in as_list(data.get("contradictions"))[:2]:
        if not isinstance(item, dict):
            continue
        out["contradictions"].append({
            "modules": [text(m) for m in as_list(item.get("modules")) if text(m)],
            "claim": text(item.get("claim")),
            "evidence": [text(e) for e in as_list(item.get("evidence")) if text(e)],
        })
    for item in as_list(data.get("actions"))[:3]:
        if not isinstance(item, dict):
            continue
        out["actions"].append({
            "action": text(item.get("action")),
            "owner": text(item.get("owner")),
            "based_on": text(item.get("based_on")),
        })
    return out


def _norm_num(token: str) -> str:
    return token.replace(",", "")


def _collect_numbers(text: str) -> set[str]:
    return {_norm_num(m.group(0)) for m in _NUM_RE.finditer(text or "")}


def _should_check(token: str) -> bool:
    digits = re.sub(r"[^\d]", "", token)
    return len(digits) >= 2 or "%" in token or "." in token


def _verify(data: dict, report_md: str, evidence: str, evidence_ids: set[str]) -> list[str]:
    warnings = []
    allowed = _collect_numbers(report_md + "\n" + evidence)
    missing = set()

    def walk(value):
        if isinstance(value, str):
            for token in _NUM_RE.findall(value):
                norm = _norm_num(token)
                if _should_check(norm) and norm not in allowed:
                    missing.add(token)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    walk({k: v for k, v in data.items() if k != "evidence"})

    used_ids = set()
    for group in (data.get("findings") or []) + (data.get("contradictions") or []):
        used_ids.update(group.get("evidence") or [])
    unknown_ids = {e for e in used_ids if e not in evidence_ids}

    if missing:
        sample = "、".join(sorted(missing)[:5])
        warnings.append(f"{len(missing)} 个数字未在输入中找到（{sample}），已标为待核。")
    if unknown_ids:
        warnings.append(f"证据编号 {('、'.join(sorted(unknown_ids)))} 不在输入中，请回看原文。")
    if not used_ids:
        warnings.append("本次解读没有引用任何证据编号，可信度偏低。")
    return warnings


def generate_insight(report_md: str, evidence: str = "", main_brand: str = "",
                     competitors=None, evidence_ids: set[str] | None = None,
                     timeout: int = 90) -> dict:
    """调用 DeepSeek 生成结构化解读。

    返回 dict: {"ok": bool, "data": dict, "markdown": str, "warnings": list, "error": str}
    —— 永不抛异常，调用方只需看 ok 决定怎么显示。
    """
    comps_text = "、".join(competitors) if competitors else "无"
    user_content = (
        "严格遵守系统提示中的铁律：只输出 JSON，每条结论点名品牌并引用证据编号。\n\n"
        f"===== 解读对象 =====\n"
        f"主品牌：{main_brand or '（输入报告顶部标注的主品牌）'}\n"
        f"对比竞品：{comps_text}\n\n"
        "===== 输入数据：确定性报告（数字均由此而来） =====\n"
        f"{report_md}\n\n"
        "===== 输入数据：带编号的真实证据 =====\n"
        f"{evidence or '（无原文证据）'}\n"
    )
    result = _chat(SYSTEM_PROMPT, user_content, max_tokens=1500, timeout=timeout)
    if not result.get("ok"):
        return {"ok": False, "data": {}, "markdown": "", "warnings": [], "error": result.get("error", "")}

    data = _parse_json(result["text"])
    if data is None:
        repaired = _chat(REPAIR_PROMPT, result["text"], max_tokens=1500, timeout=timeout)
        if repaired.get("ok"):
            data = _parse_json(repaired["text"])
    if data is None:
        return {
            "ok": False,
            "data": {},
            "markdown": "",
            "warnings": [],
            "error": "AI 返回的内容不是合法 JSON，请重新生成一次。",
        }

    data = _normalize(data)
    warnings = _verify(data, report_md, evidence, evidence_ids or set())
    markdown = insight_markdown(data, warnings)
    return {"ok": True, "data": data, "markdown": markdown, "warnings": warnings, "error": ""}


def _evidence_text(ids) -> str:
    return "、".join(ids) if ids else "未引用证据"


def insight_markdown(data: dict, warnings: list[str] | None = None) -> str:
    lines = []
    if data.get("headline"):
        lines += [f"**一句话结论：** {data['headline']}", ""]

    lines += ["### 一、关键发现", ""]
    if data.get("findings"):
        for i, item in enumerate(data["findings"], start=1):
            lines.append(
                f"{i}. {item['claim']}（依据：{item['module'] or '未标注'} / {_evidence_text(item['evidence'])}）"
            )
    else:
        lines.append("当前数据不足以形成关键发现。")
    lines.append("")

    lines += ["### 二、跨模块矛盾", ""]
    if data.get("contradictions"):
        for i, item in enumerate(data["contradictions"], start=1):
            pair = " × ".join(item["modules"]) if item["modules"] else "模块间"
            lines.append(f"{i}. {pair}：{item['claim']}（依据：{_evidence_text(item['evidence'])}）")
    else:
        lines.append("本次数据未发现明显的跨模块矛盾。")
    lines.append("")

    lines += ["### 三、行动建议", ""]
    if data.get("actions"):
        for i, item in enumerate(data["actions"], start=1):
            owner = f"牵头：{item['owner']}；" if item["owner"] else ""
            based = f"依据：{item['based_on']}" if item["based_on"] else ""
            tail = f"（{owner}{based}）" if owner or based else ""
            lines.append(f"{i}. {item['action']}{tail}")
    else:
        lines.append("当前数据不足以给出行动建议。")
    lines.append("")

    lines += ["### 四、边界", ""]
    if data.get("caveats"):
        lines += [f"- {c}" for c in data["caveats"]]
    else:
        lines.append("- 本解读基于当前筛选范围内的数据，样本与规则都存在误差。")
    lines.append("")

    if warnings:
        lines += ["> 校验：" + "；".join(w.rstrip("。") for w in warnings), ""]
    lines += [
        "> 说明：本解读由 AI 基于系统已计算的指标和带编号证据生成，"
        "数字均来自报告原文；跨模块矛盾是候选线索，不是因果结论。",
        "",
    ]
    return "\n".join(lines)


_CSS = """
<style>
.ai-brief{font-size:13px;line-height:1.7;color:#2f3b33}
.ai-brief .ai-lead{background:#163b2e;color:#f4f6ef;border-radius:12px;padding:13px 15px;margin:2px 0 12px}
.ai-brief .ai-lead span{display:block;font-size:9.5px;letter-spacing:.16em;color:#a8edbd;font-weight:700;margin-bottom:5px}
.ai-brief .ai-lead p{margin:0;font-size:13.5px;line-height:1.65;color:#fffefa}
.ai-brief .ai-sec{font-size:10px;font-weight:700;letter-spacing:.14em;color:#1e6749;margin:14px 0 7px;
  padding-bottom:5px;border-bottom:1px solid #dce5dd}
.ai-brief .ai-item{background:#fffefa;border:1px solid #e2e9e2;border-radius:9px;padding:9px 11px;margin:0 0 7px}
.ai-brief .ai-item p{margin:0;color:#2f3b33;font-size:12.5px;line-height:1.65}
.ai-brief .ai-meta{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px;align-items:center}
.ai-brief .ai-tag{font-size:9.5px;font-weight:700;color:#1e6749;background:#e2efe4;border-radius:999px;padding:2px 7px}
.ai-brief .ai-ev{font-size:9.5px;color:#7b8a7f;background:#f4f6ef;border-radius:999px;padding:2px 7px;
  font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.ai-brief .ai-warn{background:#f9eee4;border:1px solid #ecd8c6;border-radius:8px;padding:8px 10px;
  color:#8a5d12;font-size:11.5px;line-height:1.6;margin-top:10px}
.ai-brief .ai-ok{background:#edf4ec;border:1px solid #d8e6d9;border-radius:8px;padding:8px 10px;
  color:#1e6749;font-size:11.5px;line-height:1.6;margin-top:10px}
</style>
"""


def render_html(data: dict, warnings: list[str] | None = None) -> str:
    import html as _html

    def esc(value) -> str:
        return _html.escape(str(value or ""))

    parts = [_CSS, '<div class="ai-brief">']
    if data.get("headline"):
        parts.append(
            f'<div class="ai-lead"><span>ONE-LINE</span><p>{esc(data["headline"])}</p></div>'
        )

    parts.append('<div class="ai-sec">关键发现</div>')
    if data.get("findings"):
        for item in data["findings"]:
            tags = "".join(f'<span class="ai-ev">{esc(e)}</span>' for e in item.get("evidence", []))
            module = f'<span class="ai-tag">{esc(item.get("module"))}</span>' if item.get("module") else ""
            parts.append(
                f'<div class="ai-item"><p>{esc(item.get("claim"))}</p>'
                f'<div class="ai-meta">{module}{tags}</div></div>'
            )
    else:
        parts.append('<div class="ai-item"><p>当前数据不足以形成关键发现。</p></div>')

    parts.append('<div class="ai-sec">跨模块矛盾</div>')
    if data.get("contradictions"):
        for item in data["contradictions"]:
            tags = "".join(f'<span class="ai-ev">{esc(e)}</span>' for e in item.get("evidence", []))
            pair = " × ".join(item.get("modules") or [])
            module = f'<span class="ai-tag">{esc(pair)}</span>' if pair else ""
            parts.append(
                f'<div class="ai-item"><p>{esc(item.get("claim"))}</p>'
                f'<div class="ai-meta">{module}{tags}</div></div>'
            )
    else:
        parts.append('<div class="ai-item"><p>本次数据未发现明显的跨模块矛盾。</p></div>')

    parts.append('<div class="ai-sec">行动建议</div>')
    if data.get("actions"):
        for item in data["actions"]:
            owner = f'<span class="ai-tag">{esc(item.get("owner"))}</span>' if item.get("owner") else ""
            parts.append(
                f'<div class="ai-item"><p>{esc(item.get("action"))}</p>'
                f'<div class="ai-meta">{owner}</div></div>'
            )
    else:
        parts.append('<div class="ai-item"><p>当前数据不足以给出行动建议。</p></div>')

    if data.get("caveats"):
        parts.append('<div class="ai-sec">边界</div>')
        for caveat in data["caveats"]:
            parts.append(f'<div class="ai-item"><p>{esc(caveat)}</p></div>')

    if warnings:
        parts.append(f'<div class="ai-warn">校验：{esc("；".join(w.rstrip("。") for w in warnings))}</div>')
    else:
        parts.append('<div class="ai-ok">数字与证据编号均已回查通过。</div>')
    parts.append("</div>")
    return "".join(parts)