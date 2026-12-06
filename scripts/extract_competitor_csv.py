"""从竞品模块的交互报告 HTML 中提取结构化数据，落成接口契约 CSV。

背景：comparison_pairs.csv / substitution_edges.csv 是契约文件，但竞品模块
只产出了自包含 HTML（数据内嵌在 `const D = {...}`）。本脚本把其中的
brand_pairs / brand_opinions 提取出来，按 _templates/competitor 的契约落盘，
供报告与 AI 解读层使用。

用法：python scripts/extract_competitor_csv.py
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "modules/competitor/output/assets/competitor_report.html"
OUT = ROOT / "modules/competitor/output"

# 比较句胜负判定：在 evidence 里找 "A 比 B 好/贵/..." 的模式
# 返回 ("a" | "b" | "", dimension, confidence)
WIN_PATTERNS = [
    (r"{a}.{0,12}(?:比|胜过|强过|好过|优于).{0,8}{b}", "a"),
    (r"{b}.{0,12}(?:比|胜过|强过|好过|优于).{0,8}{a}", "b"),
    (r"{a}.{0,12}(?:不如|比不上|差过|逊于).{0,8}{b}", "b"),
    (r"{b}.{0,12}(?:不如|比不上|差过|逊于).{0,8}{a}", "a"),
]
DIMENSIONS = {
    "口味": ["好喝", "难喝", "味道", "口感", "好喝", "香", "料", "甜", "腻", "奶盖", "抹茶"],
    "价格": ["贵", "便宜", "价格", "性价比", "划算", "块钱", "优惠", "券"],
    "健康": ["健康", "植脂末", "奶精", "配料"],
    "服务": ["服务", "店员", "等太久"],
}
DIM_FALLBACK = "口味"


def load_embedded() -> dict:
    s = HTML.read_text(encoding="utf-8")
    i = s.find("const D=")
    if i < 0:
        raise RuntimeError("HTML 里找不到 const D=")
    d, _ = json.JSONDecoder().raw_decode(s[s.find("{", i):])
    return d


def judge_pair(brand_a: str, brand_b: str, evidence: str):
    a = re.escape(brand_a)
    b = re.escape(brand_b)
    text = evidence
    winner = ""
    for pat, w in WIN_PATTERNS:
        p = pat.replace("{a}", a).replace("{b}", b)
        if re.search(p, text):
            winner = w
            break
    conf = 0.8 if winner else 0.3
    dim = DIM_FALLBACK
    for d, kws in DIMENSIONS.items():
        if any(k in text for k in kws):
            dim = d
            break
    return winner, dim, conf


def build_comparison_pairs(d: dict) -> pd.DataFrame:
    rows = []
    for i, r in enumerate(d.get("brand_pairs", []), start=1):
        winner, dim, conf = judge_pair(r["brand_a"], r["brand_b"], r["evidence"])
        rows.append({
            "pair_id": f"P{i:03d}",
            "doc_id": r["doc_id"],
            "sentence": " ".join(str(r["evidence"]).split()),
            "brand_a": r["brand_a"],
            "brand_b": r["brand_b"],
            "dimension": dim,
            "winner": winner,
            "confidence": conf,
            "source": "competitor_html/brand_pairs",
        })
    return pd.DataFrame(rows, columns=[
        "pair_id", "doc_id", "sentence", "brand_a", "brand_b",
        "dimension", "winner", "confidence", "source",
    ])


def build_substitution_edges(d: dict) -> pd.DataFrame:
    rows = []
    for (src, tgt), n in Counter(
        (r["brand_a"], r["brand_b"]) for r in d.get("brand_pairs", [])
    ).most_common():
        rows.append({
            "source_brand": src,
            "target_brand": tgt,
            "weight": round(n / 19, 4),
            "doc_count": n,
            "evidence_doc_ids": "|".join(
                r["doc_id"] for r in d["brand_pairs"]
                if r["brand_a"] == src and r["brand_b"] == tgt
            ),
        })
    return pd.DataFrame(rows, columns=[
        "source_brand", "target_brand", "weight", "doc_count", "evidence_doc_ids",
    ])


def build_brand_opinions(d: dict) -> pd.DataFrame:
    rows = []
    for r in d.get("brand_opinions", []):
        rows.append({
            "doc_id": r.get("doc_id", ""),
            "brand": r.get("brand", ""),
            "dimension": r.get("dimension", ""),
            "sentiment": r.get("sentiment", ""),
            "evidence": " ".join(str(r.get("evidence", "")).split()),
            "doc_type": r.get("doc_type", ""),
            "date": r.get("date", ""),
        })
    return pd.DataFrame(rows, columns=[
        "doc_id", "brand", "dimension", "sentiment", "evidence", "doc_type", "date",
    ])


def main():
    d = load_embedded()
    pairs = build_comparison_pairs(d)
    edges = build_substitution_edges(d)
    opinions = build_brand_opinions(d)

    pairs.to_csv(OUT / "comparison_pairs.csv", index=False, encoding="utf-8-sig")
    edges.to_csv(OUT / "substitution_edges.csv", index=False, encoding="utf-8-sig")
    opinions.to_csv(OUT / "brand_opinions.csv", index=False, encoding="utf-8-sig")

    print(f"comparison_pairs.csv: {len(pairs)} 行（有胜负标注 {int((pairs['winner'] != '').sum())}）")
    print(f"substitution_edges.csv: {len(edges)} 行")
    print(f"brand_opinions.csv: {len(opinions)} 行")
    print("输出目录:", OUT)


if __name__ == "__main__":
    main()
