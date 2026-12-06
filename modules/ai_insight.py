"""AI 解读层：把看板算好的确定性报告翻译成决策语言。

设计原则（重要）——
- AI 只做"最后一公里的表达"，不参与任何挖掘与数值计算。
- 输入是 build_report() 生成的确定性 Markdown + 少量真实原文证据；
  所有数字都是看板自己算的，模型仅做组织和翻译。
- 强约束提示词：只能引用给定数字、不得编造、每条结论标注依据。
- 无 key / 无网络 / 调用失败时返回明确的降级信息，绝不抛异常打断主流程。

密钥读取顺序：st.secrets.deepseek.api_key -> 环境变量 DEEPSEEK_API_KEY。
"""

from __future__ import annotations

import os
from pathlib import Path

import requests

_DEEPSEEK_CHAT_URL = "https://api.deepseek.com/chat/completions"

SYSTEM_PROMPT = """你是一位新茶饮品牌的策略顾问。你面前是一份由数据分析系统自动生成的舆情报告，\
以及若干条真实的用户原文证据。输入数据顶部会明确告诉你"主品牌"和"对比竞品"。

你的任务：把这些已经算好的数据翻译成给品牌经理看的决策简报。

铁律（违反即失败）：
1. 【必须点名】每条结论都要写清楚说的是哪个品牌，主语用报告顶部给出的"主品牌"全名，\
提到竞品时必须写出竞品全名。严禁用"该品牌""某品牌""它"等含糊指代。\
如果一句话里同时涉及主品牌和竞品，要把两者名字都写出来再比较。
2. 【只用给定数字】你只能使用"输入数据"里明确出现的数字和事实。严禁编造、推算或补充任何\
未出现的数值、百分比、品牌名或时间。某项数据缺失就说"该维度当前无数据"，不要猜。
3. 【每条带依据】每条结论后用括号标注依据，格式：（依据：章节名 / 原文证据N）。\
章节名用输入报告里实际出现的小节标题（如"口碑总览""竞品对比""需求洞察""营销分析"）。\
没有依据支撑的话不要说。
4. 写成给决策者看的简报：短句、结论先行、可执行，不要写成数据分析报告。

请严格按下面的结构输出，用 Markdown：

第一行必须先写一句话结论，格式固定为：
**一句话结论：** （主品牌全名）+ 当前口碑/竞争态势的一句话判断 + 最值得关注的一点。

然后三段：

### 一、关键发现
3 条以内。每条必须用主品牌或竞品全名开头，点明"是什么 + 说明什么"，句末标注依据。

### 二、风险信号
2 条以内。指出负面趋势或隐患，点名品牌并标注依据。若无风险，写"当前数据未见明显风险信号"。

### 三、行动建议
3 条以内。每条具体到"做什么"，必须点名要针对的品牌，并标注它依据的发现。

最后单独一行写：
> 说明：本解读由 AI 基于系统已计算的指标生成，数字均来自报告原文，未做二次计算。
"""


def get_config():
    """读取密钥与模型配置。返回 (api_key, base_url, model) 或 (None, ...)。"""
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
        # 非 Streamlit 环境（如命令行直跑）没有 secrets，用环境变量即可
        pass

    if base_url.rstrip("/").endswith("chat/completions"):
        endpoint = base_url
    else:
        endpoint = base_url.rstrip("/") + "/chat/completions"

    return api_key, endpoint, model


def is_configured() -> bool:
    key, _, _ = get_config()
    return bool(key and key.strip())


def build_evidence_block(docs_sel, main_brand: str, sent_df=None, max_rows: int = 8) -> str:
    """从筛选后的文档里抽取少量真实原文作为证据，控制体量。

    优先取：主品牌 + 有情感标签 + 文本长度适中 + 高互动。
    """
    import pandas as pd

    if docs_sel is None or docs_sel.empty:
        return "（无原文证据）"

    text_col = "text_clean" if "text_clean" in docs_sel.columns else "text_raw"
    if text_col not in docs_sel.columns:
        return "（无原文证据）"

    df = docs_sel[docs_sel["brand_primary"] == main_brand].copy()
    if df.empty:
        df = docs_sel.copy()

    # 附加情感列（如果外部已加载情感表），便于挑负面/正面代表
    if sent_df is not None and not sent_df.empty and "doc_id" in sent_df.columns:
        keep = ["doc_id", "sentiment"] + [c for c in ("sentiment_score",) if c in sent_df.columns]
        df = df.merge(sent_df[keep], on="doc_id", how="left")

    likes_col = "likes" if "likes" in df.columns else None
    if likes_col:
        df["_rank"] = pd.to_numeric(df[likes_col], errors="coerce").fillna(0)
    else:
        df["_rank"] = 0

    df["_len"] = df[text_col].astype(str).str.len()
    df = df[(df["_len"] >= 12) & (df["_len"] <= 220)]

    # 均衡取样：不同情感各取几条，避免全是正面
    picked = []
    if "sentiment" in df.columns:
        for label in ("neg", "pos", "neu"):
            sub = df[df["sentiment"] == label].sort_values("_rank", ascending=False)
            picked.append(sub.head(max_rows // 3))
    else:
        picked.append(df.sort_values("_rank", ascending=False).head(max_rows))

    sample = pd.concat(picked, ignore_index=True) if picked else df.head(0)
    sample = sample.drop_duplicates(subset=[text_col]).head(max_rows)

    lines = []
    for i, row in enumerate(sample.itertuples(index=False), start=1):
        text = " ".join(str(getattr(row, text_col)).split())
        label = getattr(row, "sentiment", "") if "sentiment" in sample.columns else ""
        tag = f"[{label}] " if isinstance(label, str) and label else ""
        lines.append(f"原文证据{i}（{main_brand}{tag}）：{text}")
    return "\n".join(lines) if lines else "（无可用原文证据）"


def generate_insight(report_md: str, evidence: str = "", main_brand: str = "",
                     competitors=None, timeout: int = 90) -> dict:
    """调用 DeepSeek 生成解读。

    返回 dict: {"ok": bool, "text": str, "error": str}
    —— 永不抛异常，调用方只需看 ok 决定怎么显示。
    """
    api_key, endpoint, model = get_config()
    if not api_key or not api_key.strip():
        return {
            "ok": False,
            "text": "",
            "error": "未配置 API Key。请在 `.streamlit/secrets.toml` 填入，或设置环境变量 DEEPSEEK_API_KEY。",
        }

    comps_text = "、".join(competitors) if competitors else "无"
    user_content = (
        "严格遵守系统提示中的铁律，尤其是「每条结论点名品牌」。\n\n"
        f"===== 解读对象 =====\n"
        f"主品牌：{main_brand or '（输入报告顶部标注的主品牌）'}\n"
        f"对比竞品：{comps_text}\n\n"
        "===== 输入数据：确定性报告（数字均由此而来） =====\n"
        f"{report_md}\n\n"
        "===== 输入数据：真实原文证据 =====\n"
        f"{evidence or '（无原文证据）'}\n"
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "thinking": {"type": "disabled"},  # 关闭思考：更快、更省 token
        "max_tokens": 1200,
        "stream": False,
    }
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
    except Exception as exc:  # 兜底：任何异常都不能打断看板
        return {"ok": False, "text": "", "error": f"解读生成失败：{type(exc).__name__}: {exc}"}
