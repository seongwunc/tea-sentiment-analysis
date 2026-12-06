"""生成 B/C/D 三个模块的标注候选池（A 统筹分发用）。

用法：
    python -I scripts/build_annotation_pools.py
输出：
    annotation/sentiment_pool_1000.csv   B 从中选 800 条做情感标注
    annotation/comparison_pool_500.csv   C 从中选 300 条做比较句标注
    annotation/need_pool_600.csv         D 从中选 400 条做需求句标注
    annotation/pools_manifest.json       抽样参数与分布

规则：只用有效文档（is_low_info=0, is_dup_text=0），按品牌分层、固定种子，
保证可复现；候选池大于标注量，留出替换歧义样本的余量。
"""

import csv
import json
import random
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "dataset" / "processed" / "documents.csv"
OUT_DIR = ROOT / "annotation"
SEED = 2026
BRANDS = ["喜茶", "蜜雪冰城", "霸王茶姬", "茉莉奶白", "一点点"]

COMPARISON_RE = re.compile(
    r"(?:不如|比不上|比不过|对比|对决|pk|vs|平替|替代|吊打|碾压|胜过|输给|"
    r"秒杀|完爆|差远|强多|转粉|脱粉|换回|换成|改喝|"
    r"更(?:好|差|香|贵|便宜|喜欢|推荐)|"
    r"没有.{0,8}(?:好喝|好吃|好)|比.{0,6}(?:好|差|强|贵|便宜|好喝|难喝|香))",
    re.I,
)

NEED_RE = re.compile(
    r"(?:希望|想要|想吃|想喝|能不能|可不可以|可以出|建议|求出|期待|"
    r"要是|如果能|如果出|缺点|可惜|遗憾|不够|少了|多点|多一些|增加|"
    r"改进|提升|难喝|太甜|太贵|等太久|服务差|分量少|料少|太腻|太淡|"
    r"没味道|回归|返场|下架|为什么没有|有没有|求推荐|避雷)"
)

SENTIMENT_FIELDS = [
    "candidate_id", "doc_id", "doc_type", "brand_primary", "month", "text",
    "note_title", "likes", "text_len", "sentiment_gold", "aspects_gold",
    "annotator", "notes",
]
COMPARISON_FIELDS = [
    "candidate_id", "doc_id", "doc_type", "brand_primary", "month", "text",
    "note_title", "likes", "text_len", "cue", "has_comparison",
    "comparison_sentence", "brand_a_gold", "brand_b_gold", "dimension_gold",
    "winner_gold", "annotator", "notes",
]
NEED_FIELDS = [
    "candidate_id", "doc_id", "doc_type", "brand_primary", "month", "text",
    "note_title", "likes", "text_len", "cue", "has_need", "need_sentence",
    "need_type_gold", "topic_label_gold", "annotator", "notes",
]


def read_docs():
    rows = []
    with open(DOCS, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("is_low_info") != "0" or r.get("is_dup_text") != "0":
                continue
            if r.get("brand_primary") not in BRANDS:
                continue
            rows.append(r)
    return rows


def build_text(r):
    text = r.get("text_raw") or ""
    if r.get("doc_type") == "note" and r.get("tags"):
        text = text + "\n[标签] " + r["tags"]
    return text


def cue_of(text, pattern):
    m = pattern.search(text or "")
    return m.group(0) if m else ""


def stratified(rows, quotas, size, rng, extra_filter=None):
    """按品牌、笔记/评论配额抽样，不足时全局补齐。"""
    by_stratum = defaultdict(list)
    for r in rows:
        if extra_filter and not extra_filter(r):
            continue
        by_stratum[(r["brand_primary"], r["doc_type"])].append(r)

    chosen = []
    for brand in BRANDS:
        notes = by_stratum.get((brand, "note"), [])
        comments = by_stratum.get((brand, "comment"), [])
        rng.shuffle(notes)
        rng.shuffle(comments)
        want_notes, want_comments = quotas
        take_notes = notes[:want_notes]
        short = want_notes - len(take_notes)
        take_comments = comments[: want_comments + short]
        chosen.extend(take_notes)
        chosen.extend(take_comments)

    if len(chosen) > size:
        rng.shuffle(chosen)
        chosen = chosen[:size]
    elif len(chosen) < size:
        chosen_ids = {r["doc_id"] for r in chosen}
        rest = [r for r in rows if r["doc_id"] not in chosen_ids]
        if extra_filter:
            rest = [r for r in rest if extra_filter(r)]
        rng.shuffle(rest)
        chosen.extend(rest[: size - len(chosen)])
    return chosen


def make_rows(chosen, prefix, fields, cue_pattern=None):
    out = []
    for i, r in enumerate(chosen, 1):
        row = {
            "candidate_id": f"{prefix}{i:04d}",
            "doc_id": r["doc_id"],
            "doc_type": r["doc_type"],
            "brand_primary": r["brand_primary"],
            "month": r["month"],
            "text": build_text(r),
            "note_title": r["note_title"],
            "likes": r["likes"],
            "text_len": r["text_len"],
        }
        if cue_pattern:
            row["cue"] = cue_of(r.get("text_clean") or build_text(r), cue_pattern)
        for f in fields:
            row.setdefault(f, "")
        out.append({f: row.get(f, "") for f in fields})
    return out


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    docs = read_docs()
    rng = random.Random(SEED)

    # B：1000 = 每品牌 30 笔记 + 170 评论
    sentiment_chosen = stratified(docs, (30, 170), 1000, rng)
    sentiment_rows = make_rows(sentiment_chosen, "S", SENTIMENT_FIELDS)
    write_csv(OUT_DIR / "sentiment_pool_1000.csv", sentiment_rows, SENTIMENT_FIELDS)

    # C：500 = 每品牌 40 笔记 + 60 评论，优先含比较线索
    comparison_chosen = stratified(
        docs, (40, 60), 500, rng,
        extra_filter=lambda r: bool(COMPARISON_RE.search(r.get("text_clean") or ""))
    )
    comparison_rows = make_rows(comparison_chosen, "C", COMPARISON_FIELDS, COMPARISON_RE)
    write_csv(OUT_DIR / "comparison_pool_500.csv", comparison_rows, COMPARISON_FIELDS)

    # D：600 = 每品牌 30 笔记 + 90 评论，优先含需求线索
    need_chosen = stratified(
        docs, (30, 90), 600, rng,
        extra_filter=lambda r: bool(NEED_RE.search(r.get("text_clean") or ""))
    )
    need_rows = make_rows(need_chosen, "D", NEED_FIELDS, NEED_RE)
    write_csv(OUT_DIR / "need_pool_600.csv", need_rows, NEED_FIELDS)

    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED,
        "source": str(DOCS.relative_to(ROOT)),
        "filters": "is_low_info=0, is_dup_text=0, brand_primary in 品牌池",
        "pools": {},
    }
    for name, rows, target, note in (
        ("sentiment", sentiment_rows, 800, "B 从中选 800 条，标签见 annotation/标注说明.md"),
        ("comparison", comparison_rows, 300, "C 从中选 300 条比较句"),
        ("need", need_rows, 400, "D 从中选 400 条需求句"),
    ):
        manifest["pools"][name] = {
            "file": f"{name}_pool_{len(rows)}.csv",
            "candidates": len(rows),
            "annotation_target": target,
            "by_brand": dict(Counter(r["brand_primary"] for r in rows)),
            "by_type": dict(Counter(r["doc_type"] for r in rows)),
            "note": note,
        }
    (OUT_DIR / "pools_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    for name, info in manifest["pools"].items():
        print(f"{info['file']}: {info['candidates']} 条  {info['by_type']}")
    print(f"清单：{OUT_DIR / 'pools_manifest.json'}")


if __name__ == "__main__":
    main()