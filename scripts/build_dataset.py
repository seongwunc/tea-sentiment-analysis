#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建奶茶舆情分析系统的统一数据底座。

读取项目根目录的 notes.csv / comments.csv，完成：
  1. 文本清洗（URL、话题标签、@、emoji、空白）
  2. 品牌识别（词典 + 别名 + “一点点”歧义上下文规则）
  3. 产品识别（SKU 词典）与品类识别（产品映射 + 关键词）
  4. 笔记 -> 评论的品牌/品类继承，并标记归因来源
  5. 统一分析表 documents.csv、统计表、300 条识别抽查样本、质量报告

只使用标准库。运行：
    python -I scripts/build_dataset.py

输出全部在 dataset/ 下，不修改原始 CSV。
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_NOTES = ROOT / "notes.csv"
RAW_COMMENTS = ROOT / "comments.csv"
DS = ROOT / "dataset"
DICT_DIR = DS / "dictionary"
PROC_DIR = DS / "processed"
STATS_DIR = DS / "stats"
EVAL_DIR = DS / "eval"

BUILD_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------

def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=fieldnames, extrasaction="ignore",
            restval="", lineterminator="\n",
        )
        w.writeheader()
        w.writerows(rows)


def split_pipe(value: str) -> list[str]:
    return [x.strip() for x in (value or "").split("|") if x.strip()]


def merge_unique(*lists) -> list[str]:
    out: list[str] = []
    for lst in lists:
        for x in lst:
            if x and x not in out:
                out.append(x)
    return out


def parse_count(value: str):
    """把 '7.5万' / '1.2w' / '3,522' 转成 int；无法解析返回 None。"""
    s = (value or "").strip().replace(",", "").replace("，", "")
    if not s:
        return None
    m = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*([万千wWkK]?)\s*\+?\s*$", s)
    if not m:
        return None
    num = float(m.group(1))
    unit = m.group(2)
    mult = {"万": 10000, "w": 10000, "W": 10000, "千": 1000, "k": 1000, "K": 1000}.get(unit, 1)
    return int(round(num * mult))


def parse_dt(value: str):
    s = (value or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


URL_RE = re.compile(r"https?://\S+|www\.\S+")
TOPIC_PAIR_RE = re.compile(r"#[^#\n]{1,40}#")
TOPIC_TOKEN_RE = re.compile(r"#[^\s#]{1,40}")
MENTION_RE = re.compile(r"@[\w一-鿿\-]+")
EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF"
    "\U00002190-\U000021FF"
    "\U00002B00-\U00002BFF"
    "️‍⃣"
    "]+"
)
WS_RE = re.compile(r"\s+")
NORM_RE = re.compile(r"[\s\W_]+", re.UNICODE)

STOP_TEXTS = {
    "蹲", "回", "1", "2", "3", "哈哈", "哈哈哈", "哈哈哈哈", "是的", "对啊", "对",
    "什么", "？？？", "！！！", "...", "来了", "打卡", "收藏", "马住", "码住",
    "求链接", "链接", "同问", "+1", "dd", "dddd", "ddddd", "111", "222",
}


def clean_text(raw: str) -> str:
    t = (raw or "").replace("​", "").replace("\xa0", " ")
    t = URL_RE.sub(" ", t)
    t = re.sub(r"<br\s*/?>", " ", t, flags=re.I)
    t = TOPIC_PAIR_RE.sub(" ", t)
    t = TOPIC_TOKEN_RE.sub(" ", t)
    t = MENTION_RE.sub(" ", t)
    t = EMOJI_RE.sub(" ", t)
    t = t.replace("#", " ")
    t = WS_RE.sub(" ", t)
    return t.strip()


def count_emoji(raw: str) -> int:
    return sum(len(m.group(0)) for m in EMOJI_RE.finditer(raw or ""))


def norm_for_dup(text: str) -> str:
    return NORM_RE.sub("", (text or "").lower())


# ---------------------------------------------------------------------------
# 词典与识别
# ---------------------------------------------------------------------------

def load_dictionaries():
    brands = read_csv(DICT_DIR / "brands.csv")
    products = read_csv(DICT_DIR / "products.csv")
    categories = read_csv(DICT_DIR / "categories.csv")

    brand_alias_map: dict[str, str] = {}
    brand_aliases: list[str] = []
    for row in brands:
        brand = row["brand"].strip()
        for alias in split_pipe(row["aliases"]) or [brand]:
            brand_alias_map[alias.lower()] = brand
            brand_aliases.append(alias)
    brand_aliases.sort(key=len, reverse=True)

    product_meta: dict[str, dict] = {}
    product_alias_map: dict[str, str] = {}
    product_aliases: list[str] = []
    for row in products:
        product = row["product"].strip()
        product_meta[product] = {
            "brand": row.get("brand", "").strip(),
            "brand_candidates": split_pipe(row.get("brand_candidates", "")),
            "category": row.get("category", "").strip(),
        }
        for alias in split_pipe(row.get("aliases", "")) or [product]:
            product_alias_map[alias.lower()] = product
            product_aliases.append(alias)
    product_aliases.sort(key=len, reverse=True)

    brand_re = re.compile("|".join(re.escape(a) for a in brand_aliases), re.I)
    product_re = re.compile("|".join(re.escape(a) for a in product_aliases), re.I)

    category_patterns: list[tuple[str, re.Pattern]] = []
    for row in categories:
        cat = row["category"].strip()
        parts = []
        for kw in split_pipe(row["keywords"]):
            if kw == "咖啡":
                parts.append("咖啡(?!因)")
            else:
                parts.append(re.escape(kw))
        category_patterns.append((cat, re.compile("|".join(parts), re.I)))

    return {
        "brand_alias_map": brand_alias_map,
        "brand_aliases": brand_aliases,
        "brand_re": brand_re,
        "product_meta": product_meta,
        "product_alias_map": product_alias_map,
        "product_re": product_re,
        "category_patterns": category_patterns,
    }


DICT = load_dictionaries()

AMBIGUOUS_YIDI = {"一点点", "一點點"}
# 这些写法不会与程度副词混淆，出现即可确认品牌
UNAMBIGUOUS_YIDI_ALIASES = ("1点点", "点门", "点门永存")

# “一点点”后接这些词时，几乎一定是品牌（品牌谓词/产品/运营动作）。
YIDI_STRONG_PREDICATES = (
    "这个", "这款", "这杯", "这次", "这家", "最近", "现在", "怎么", "为什么",
    "到底", "究竟", "大家", "姐妹", "宝子", "你", "我", "他", "她", "它",
    "这", "那", "好喝", "难喝", "涨价", "贵", "便宜", "新品", "联名", "门店",
    "店员", "点单", "外卖", "小程序", "菜单", "攻略", "测评", "隐藏菜单",
    "活动", "会员", "周边", "积木", "官号", "客服", "老板", "加盟", "开店",
    "奶茶", "奶绿", "奶青", "纯抹茶", "抹茶", "波霸", "四季春", "阿华田",
    "可可", "养乐多", "冰淇淋", "冰激凌", "纯茶", "果茶", "柠檬", "又", "新",
    "出", "最", "真", "太", "很", "挺", "优惠", "塌房", "道歉", "回应",
    "官宣", "上新",
)
YIDI_BRANDISH_SUFFIX = (
    "家", "店", "的奶", "的新品", "又", "涨", "联名", "出", "点单", "会员",
)
YIDI_CONTEXT_VERB_RE = re.compile(
    "(觉得|说|喝|买|点|去|爱|喜欢|讨厌|夸|骂|吐槽|推荐|避雷|支持|抵制|"
    "替代|平替|换|比|和|跟|与|像|成为|算是|属于)$"
)
OTHER_BRAND_RE = re.compile(
    "|".join(re.escape(a) for a in DICT["brand_aliases"] if a not in AMBIGUOUS_YIDI),
    re.I,
)


YIDI_TITLE_ADVERB = (
    "糖", "甜", "苦", "酸", "咸", "辣", "淡", "腻", "涩", "久", "慢", "快",
    "冷", "热", "糯米",
)


def _accept_yidiandian(text: str, start: int, end: int, relax: bool = False) -> bool:
    """“一点点”常作程度副词（甜了一点点 / 加一点点糖），仅在品牌语境中接受。

    relax=True 只用于笔记标题：标题是全文主题，句首/标题内的“一点点”大概率是品牌。
    """
    if start > 0 and text[start - 1] in "#@":
        return True

    tail = text[end: end + 6]
    if tail.startswith(YIDI_STRONG_PREDICATES):
        return True

    window = text[max(0, start - 12): min(len(text), end + 12)]
    if OTHER_BRAND_RE.search(window):
        return True

    if start <= 2 and tail.startswith(YIDI_BRANDISH_SUFFIX):
        return True

    prev = text[max(0, start - 8): start]
    if YIDI_CONTEXT_VERB_RE.search(prev) and tail.startswith(
        ("好", "差", "贵", "便宜", "真", "太", "很", "挺", "又", "新", "涨", "塌", "难")
    ):
        return True

    if relax and not tail.startswith(YIDI_TITLE_ADVERB):
        return True

    return False


def has_yidi_brand_context(text: str) -> bool:
    if any(a in (text or "") for a in UNAMBIGUOUS_YIDI_ALIASES):
        return True
    for m in re.finditer("一点点|一點點", text or ""):
        if _accept_yidiandian(text, m.start(), m.end(), relax=False):
            return True
    return False


def detect_brands(text: str, relax: bool = False) -> list[str]:
    """文本品牌识别；relax 仅用于笔记标题。"""
    found: list[str] = []
    for m in DICT["brand_re"].finditer(text or ""):
        alias = m.group(0)
        brand = DICT["brand_alias_map"].get(alias.lower())
        if not brand:
            continue
        if brand == "一点点" and alias in AMBIGUOUS_YIDI:
            if not _accept_yidiandian(text, m.start(), m.end(), relax=relax):
                continue
        if brand not in found:
            found.append(brand)
    return found


PRODUCT_BRAND_MAP = {
    p: meta["brand"]
    for p, meta in DICT["product_meta"].items()
    if meta.get("brand") and meta["brand"] != "通用"
}


def infer_brands_from_products(products: list[str]) -> list[str]:
    out: list[str] = []
    for p in products:
        b = PRODUCT_BRAND_MAP.get(p)
        if b and b not in out:
            out.append(b)
    return out


def clean_ambiguous_brands(brands: list[str], text: str, primary: str,
                           keep_yidi: bool = False) -> list[str]:
    """从品牌集合中移除仅由程度副词造成的“一点点”。

    keep_yidi=True 表示笔记标题里明确出现了一点点，不能因正文没有上下文而删掉。
    """
    has_unambiguous = any(a in (text or "") for a in UNAMBIGUOUS_YIDI_ALIASES)
    out: list[str] = []
    for b in brands:
        if b == "一点点":
            if (keep_yidi or primary == "一点点" or has_unambiguous
                    or has_yidi_brand_context(text)):
                out.append(b)
        else:
            out.append(b)
    return out


def detect_products(text: str) -> list[str]:
    found: list[str] = []
    for m in DICT["product_re"].finditer(text or ""):
        product = DICT["product_alias_map"].get(m.group(0).lower())
        if product and product not in found:
            found.append(product)
    return found


def detect_categories(text: str, products: list[str], legacy=(), note_categories=()):
    """品类识别优先级：SKU 产品映射 > 关键词 > 原始标注 > 笔记继承。

    这条优先级是为了避免“冰激凌红茶”同时被标成奶茶+纯茶（红茶关键词）的过度多标。
    """
    product_cats: list[str] = []
    for p in products:
        cat = DICT["product_meta"].get(p, {}).get("category")
        if cat and cat not in product_cats:
            product_cats.append(cat)
    if product_cats:
        return product_cats, "product"

    keyword_cats = [
        cat for cat, pattern in DICT["category_patterns"]
        if pattern.search(text or "")
    ]
    if keyword_cats:
        return keyword_cats, "keyword"

    if legacy:
        return list(legacy), "legacy"
    if note_categories:
        return list(note_categories), "note_inherited"
    return [], "none"


# ---------------------------------------------------------------------------
# 文档构建
# ---------------------------------------------------------------------------

DOC_FIELDS = [
    "doc_id", "doc_type", "platform", "source_id", "note_id", "parent_comment_id",
    "author", "author_id", "publish_time", "date", "month", "week", "time_source",
    "title", "text_raw", "text_clean", "text_len", "emoji_count", "tags",
    "likes", "likes_raw", "collects", "comment_count", "share_count",
    "brands_text", "brands_note", "brands_raw", "brands_all", "brand_primary",
    "brand_attribution", "brand_suspect",
    "products", "products_legacy", "categories", "categories_legacy", "category_source",
    "ip_region", "city", "is_official", "is_ad", "is_reply",
    "is_dup_text", "dup_group_size", "is_low_info",
    "note_title", "relevance", "note_type", "image_count",
]


def normalize_city(value: str) -> str:
    s = (value or "").strip()
    if s in ("中国香港", "香港特别行政区"):
        return "香港"
    if s in ("中国澳门", "澳门特别行政区"):
        return "澳门"
    if s in ("中国台湾", "台湾省"):
        return "台湾"
    return s


def build_notes(note_rows: list[dict]) -> tuple[list[dict], dict]:
    notes: list[dict] = []
    note_map: dict[str, dict] = {}

    for r in note_rows:
        note_id = (r.get("note_id") or "").strip()
        title = (r.get("title") or "").strip()
        desc = (r.get("desc") or "").strip()
        tags = (r.get("tags") or "").strip()
        ocr = (r.get("ocr_text") or "").strip()

        raw_text = "\n".join(x for x in (title, desc) if x)
        clean = clean_text(raw_text)
        detect_text = "\n".join(x for x in (title, desc, tags, ocr) if x)

        legacy_brands = split_pipe(r.get("brands"))
        title_brands = detect_brands(title, relax=True)
        body_brands = detect_brands("\n".join(x for x in (desc, tags, ocr) if x))
        text_brands = merge_unique(title_brands, body_brands)
        raw_brands = merge_unique(legacy_brands, text_brands)

        products_legacy = split_pipe(r.get("products"))
        products = merge_unique(products_legacy, detect_products(detect_text))
        inferred_brands = infer_brands_from_products(products)

        # 标题是笔记主题，优先用标题里的品牌做主品牌
        if title_brands:
            provisional = title_brands[0]
        elif legacy_brands:
            # 多品牌笔记里若“一点点”排在首位但全文没有品牌语境，先让位给其他品牌
            non_ambiguous = [b for b in legacy_brands if b != "一点点"]
            if legacy_brands[0] == "一点点" and non_ambiguous and not has_yidi_brand_context(detect_text):
                provisional = non_ambiguous[0]
            else:
                provisional = legacy_brands[0]
        elif text_brands:
            provisional = text_brands[0]
        elif inferred_brands:
            provisional = inferred_brands[0]
        else:
            provisional = ""

        keep_yidi = "一点点" in title_brands
        brands_all = clean_ambiguous_brands(
            raw_brands, detect_text, provisional, keep_yidi=keep_yidi
        )
        suspect = 1 if set(raw_brands) != set(brands_all) else 0

        if not brands_all and inferred_brands:
            brands_all = inferred_brands
            attribution = "product_inferred"
        elif legacy_brands:
            if len(legacy_brands) == 1:
                attribution = "legacy_single"
            elif set(brands_all) != set(legacy_brands):
                attribution = "legacy_cleaned"
            else:
                attribution = "legacy_multi"
        elif text_brands:
            attribution = "text"
        else:
            attribution = "none"

        if provisional in brands_all:
            primary = provisional
        elif brands_all:
            primary = brands_all[0]
        else:
            primary = ""

        categories_legacy = split_pipe(r.get("categories"))
        categories, cat_source = detect_categories(
            detect_text, products, categories_legacy
        )

        dt = parse_dt(r.get("publish_time"))
        month = (r.get("month") or "").strip()
        if dt:
            month = dt.strftime("%Y-%m")
        doc = {
            "doc_id": f"n_{note_id}",
            "doc_type": "note",
            "platform": (r.get("platform") or "xiaohongshu").strip(),
            "source_id": note_id,
            "note_id": note_id,
            "parent_comment_id": "",
            "author": (r.get("author") or "").strip(),
            "author_id": (r.get("author_id") or "").strip(),
            "publish_time": (r.get("publish_time") or "").strip(),
            "date": dt.strftime("%Y-%m-%d") if dt else "",
            "month": month,
            "week": f"{dt.isocalendar().year}-W{dt.isocalendar().week:02d}" if dt else "",
            "time_source": "own" if dt else "empty",
            "title": title,
            "text_raw": raw_text,
            "text_clean": clean,
            "text_len": len(clean),
            "emoji_count": count_emoji(raw_text),
            "tags": tags,
            "likes": parse_count(r.get("likes")),
            "likes_raw": (r.get("likes") or "").strip(),
            "collects": parse_count(r.get("collects")),
            "comment_count": parse_count(r.get("comment_count")),
            "share_count": parse_count(r.get("share_count")),
            "brands_text": "|".join(text_brands),
            "brands_note": "|".join(legacy_brands),
            "brands_raw": "|".join(raw_brands),
            "brands_all": "|".join(brands_all),
            "brand_primary": primary,
            "brand_attribution": attribution,
            "brand_suspect": suspect,
            "products": "|".join(products),
            "products_legacy": "|".join(products_legacy),
            "categories": "|".join(categories),
            "categories_legacy": "|".join(categories_legacy),
            "category_source": cat_source,
            "ip_region": (r.get("ip_region") or "").strip(),
            "city": normalize_city(r.get("ip_region")),
            "is_official": (r.get("is_official") or "").strip(),
            "is_ad": (r.get("is_ad") or "").strip(),
            "is_reply": "",
            "note_title": "",
            "relevance": (r.get("relevance") or "").strip(),
            "note_type": (r.get("note_type") or "").strip(),
            "image_count": (r.get("image_count") or "").strip(),
        }
        notes.append(doc)

        note_map[note_id] = {
            "brands_all": brands_all,
            "brand_primary": primary,
            "categories": categories,
            "title": title,
            "publish_time": doc["publish_time"],
            "month": month,
            "is_official": doc["is_official"],
            "is_ad": doc["is_ad"],
            "ip_region": doc["ip_region"],
        }

    return notes, note_map


def build_comments(comment_rows: list[dict], note_map: dict) -> list[dict]:
    comments: list[dict] = []

    for r in comment_rows:
        comment_id = (r.get("comment_id") or "").strip()
        note_id = (r.get("note_id") or "").strip()
        note = note_map.get(note_id, {})

        content = (r.get("content") or "").strip()
        if not content:
            content = (r.get("text") or "").strip()
        clean = clean_text(content)

        text_brands = detect_brands(content)
        note_brands = list(note.get("brands_all", []))
        raw_brands = merge_unique(text_brands, note_brands)

        products = detect_products(content)
        inferred_brands = infer_brands_from_products(products)

        # 文本识别已严格；这里再防一次从多品牌笔记继承来的“一点点”副词误判
        brands_all = clean_ambiguous_brands(
            raw_brands, content, note.get("brand_primary", "")
        )
        suspect = 1 if set(raw_brands) != set(brands_all) else 0

        if not brands_all and inferred_brands:
            brands_all = inferred_brands
            attribution = "product_inferred"
        elif text_brands:
            attribution = "text"
        elif len(note_brands) == 1:
            attribution = "note_single"
        elif note_brands:
            attribution = "note_multi_ambiguous"
        else:
            attribution = "none"

        if text_brands and text_brands[0] in brands_all:
            primary = text_brands[0]
        elif note.get("brand_primary") in brands_all:
            primary = note["brand_primary"]
        elif brands_all:
            primary = brands_all[0]
        else:
            primary = ""

        categories, cat_source = detect_categories(
            content, products, note_categories=note.get("categories", [])
        )

        dt = parse_dt(r.get("create_time"))
        time_source = "own"
        if not dt:
            dt = parse_dt(note.get("publish_time", ""))
            time_source = "note" if dt else "empty"
        month = (r.get("month") or "").strip()
        if dt:
            month = dt.strftime("%Y-%m")

        own_region = (r.get("ip_region") or "").strip()
        region = own_region or note.get("ip_region", "")

        doc = {
            "doc_id": f"c_{comment_id}",
            "doc_type": "comment",
            "platform": "xiaohongshu",
            "source_id": comment_id,
            "note_id": note_id,
            "parent_comment_id": (r.get("parent_comment_id") or "").strip(),
            "author": (r.get("user") or "").strip(),
            "author_id": (r.get("user_id") or "").strip(),
            "publish_time": (r.get("create_time") or "").strip(),
            "date": dt.strftime("%Y-%m-%d") if dt else "",
            "month": month,
            "week": f"{dt.isocalendar().year}-W{dt.isocalendar().week:02d}" if dt else "",
            "time_source": time_source,
            "title": "",
            "text_raw": content,
            "text_clean": clean,
            "text_len": len(clean),
            "emoji_count": count_emoji(content),
            "tags": "",
            "likes": parse_count(r.get("likes")),
            "likes_raw": (r.get("likes") or "").strip(),
            "collects": None,
            "comment_count": None,
            "share_count": None,
            "brands_text": "|".join(text_brands),
            "brands_note": "|".join(note_brands),
            "brands_raw": "|".join(raw_brands),
            "brands_all": "|".join(brands_all),
            "brand_primary": primary,
            "brand_attribution": attribution,
            "brand_suspect": suspect,
            "products": "|".join(products),
            "products_legacy": "",
            "categories": "|".join(categories),
            "categories_legacy": "",
            "category_source": cat_source,
            "ip_region": region,
            "city": normalize_city(region),
            "is_official": note.get("is_official", ""),
            "is_ad": note.get("is_ad", ""),
            "is_reply": (r.get("is_reply") or "").strip(),
            "note_title": note.get("title", ""),
            "relevance": "",
            "note_type": "",
            "image_count": "",
        }
        comments.append(doc)

    return comments


def mark_duplicates_and_low_info(docs: list[dict]) -> None:
    groups = defaultdict(list)
    for d in docs:
        key = norm_for_dup(d["text_clean"])
        if key:
            groups[(d["doc_type"], key)].append(d)

    for group in groups.values():
        size = len(group)
        for d in group:
            d["dup_group_size"] = size
            d["is_dup_text"] = 1 if size > 1 else 0

    for d in docs:
        d.setdefault("dup_group_size", 0)
        d.setdefault("is_dup_text", 0)
        d["is_low_info"] = 1 if (d["text_len"] < 2 or d["text_clean"] in STOP_TEXTS) else 0


# ---------------------------------------------------------------------------
# 统计
# ---------------------------------------------------------------------------

def pct(n: int, total: int) -> float:
    return round(n / total * 100, 2) if total else 0.0


def build_stats(docs: list[dict], note_rows: list[dict], comment_rows: list[dict]) -> dict:
    brands = [r["brand"].strip() for r in read_csv(DICT_DIR / "brands.csv")]

    # 品牌总表
    by_brand = defaultdict(list)
    for d in docs:
        if d["brand_primary"] in brands:
            by_brand[d["brand_primary"]].append(d)

    brand_summary = []
    for b in brands:
        rows = by_brand[b]
        users = {(d["author_id"] or d["author"]) for d in rows if (d["author_id"] or d["author"])}
        likes = [d["likes"] for d in rows if isinstance(d["likes"], int)]
        likes_pos = [x for x in likes if x > 0]
        months = sorted({d["month"] for d in rows if d["month"]})
        brand_summary.append({
            "brand": b,
            "docs": len(rows),
            "notes": sum(1 for d in rows if d["doc_type"] == "note"),
            "comments": sum(1 for d in rows if d["doc_type"] == "comment"),
            "valid_docs": sum(1 for d in rows if not d["is_low_info"] and not d["is_dup_text"]),
            "users": len(users),
            "first_month": months[0] if months else "",
            "last_month": months[-1] if months else "",
            "likes_sum": sum(likes),
            "likes_median_nonzero": int(statistics.median(likes_pos)) if likes_pos else 0,
            "avg_text_len": round(sum(d["text_len"] for d in rows) / len(rows), 1) if rows else 0,
        })
    write_csv(STATS_DIR / "brand_summary.csv", brand_summary, list(brand_summary[0].keys()))

    # 品牌 × 月
    month_brand = defaultdict(lambda: {"notes": 0, "comments": 0, "valid": 0})
    for d in docs:
        b = d["brand_primary"] or "未归属"
        key = (d["month"] or "未知", b)
        month_brand[key]["notes" if d["doc_type"] == "note" else "comments"] += 1
        if not d["is_low_info"] and not d["is_dup_text"]:
            month_brand[key]["valid"] += 1
    mb_rows = [
        {"month": m, "brand": b, **v, "docs": v["notes"] + v["comments"]}
        for (m, b), v in sorted(month_brand.items())
    ]
    write_csv(STATS_DIR / "brand_month.csv", mb_rows,
              ["month", "brand", "notes", "comments", "docs", "valid"])

    # 品牌 × 品类
    bc = Counter()
    for d in docs:
        if d["brand_primary"] in brands:
            for c in split_pipe(d["categories"]):
                bc[(d["brand_primary"], c, d["doc_type"])] += 1
    bc_rows = [
        {"brand": b, "category": c, "doc_type": t, "docs": n}
        for (b, c, t), n in sorted(bc.items())
    ]
    write_csv(STATS_DIR / "brand_category.csv", bc_rows,
              ["brand", "category", "doc_type", "docs"])

    # 品牌 × 产品（SKU）
    bp = Counter()
    for d in docs:
        if d["brand_primary"] in brands:
            for p in split_pipe(d["products"]):
                bp[(d["brand_primary"], p, d["doc_type"])] += 1
    bp_rows = [
        {"brand": b, "product": p, "doc_type": t, "docs": n}
        for (b, p, t), n in sorted(bp.items(), key=lambda x: (-x[1], x[0]))
    ]
    write_csv(STATS_DIR / "brand_product.csv", bp_rows,
              ["brand", "product", "doc_type", "docs"])

    # 品牌被提及次数（笔记用 brands_all，评论用显式 brands_text；与主品牌计数区分）
    mention = defaultdict(lambda: {"notes": 0, "comments": 0, "notes_primary": 0, "comments_primary": 0})
    for d in docs:
        mentioned = split_pipe(d["brands_all"] if d["doc_type"] == "note" else d["brands_text"])
        for b in mentioned:
            if b in brands:
                mention[b]["notes" if d["doc_type"] == "note" else "comments"] += 1
        if d["brand_primary"] in brands:
            mention[d["brand_primary"]]["notes_primary" if d["doc_type"] == "note" else "comments_primary"] += 1
    mention_rows = [{
        "brand": b,
        "notes_mentioning": mention[b]["notes"],
        "comments_mentioning": mention[b]["comments"],
        "docs_mentioning": mention[b]["notes"] + mention[b]["comments"],
        "notes_primary": mention[b]["notes_primary"],
        "comments_primary": mention[b]["comments_primary"],
    } for b in brands]
    write_csv(STATS_DIR / "brand_mentions.csv", mention_rows,
              ["brand", "notes_mentioning", "comments_mentioning", "docs_mentioning",
               "notes_primary", "comments_primary"])

    # 产品汇总（产品自身品牌 + 被讨论时所在的文档主品牌）
    prod_stats = defaultdict(lambda: {"docs": 0, "notes": 0, "comments": 0, "brands": Counter()})
    for d in docs:
        for p in split_pipe(d["products"]):
            ps = prod_stats[p]
            ps["docs"] += 1
            ps["notes" if d["doc_type"] == "note" else "comments"] += 1
            ps["brands"][d["brand_primary"] or "未归属"] += 1
    product_rows = []
    for p, ps in sorted(prod_stats.items(), key=lambda x: -x[1]["docs"]):
        meta = DICT["product_meta"].get(p, {})
        top_brand, top_n = (ps["brands"].most_common(1) + [("", 0)])[0]
        product_rows.append({
            "product": p,
            "product_brand": meta.get("brand", ""),
            "category": meta.get("category", ""),
            "docs": ps["docs"],
            "notes": ps["notes"],
            "comments": ps["comments"],
            "doc_brand_top": top_brand,
            "doc_brand_top_n": top_n,
        })
    write_csv(STATS_DIR / "product_summary.csv", product_rows,
              ["product", "product_brand", "category", "docs", "notes", "comments",
               "doc_brand_top", "doc_brand_top_n"])

    # 月度覆盖
    month_cov = defaultdict(lambda: {"notes": 0, "comments": 0, "valid": 0, "days": set(), "brands": Counter()})
    for d in docs:
        m = d["month"] or "未知"
        mc = month_cov[m]
        mc["notes" if d["doc_type"] == "note" else "comments"] += 1
        if not d["is_low_info"] and not d["is_dup_text"]:
            mc["valid"] += 1
        if d["date"]:
            mc["days"].add(d["date"])
        mc["brands"][d["brand_primary"] or "未归属"] += 1
    total_docs = len(docs)
    cov_rows = []
    for m, v in sorted(month_cov.items()):
        top_brand, top_n = (v["brands"].most_common(1) + [("", 0)])[0]
        cov_rows.append({
            "month": m,
            "notes": v["notes"],
            "comments": v["comments"],
            "docs": v["notes"] + v["comments"],
            "valid_docs": v["valid"],
            "share_of_all_docs_pct": pct(v["notes"] + v["comments"], total_docs),
            "active_days": len(v["days"]),
            "top_brand": top_brand,
            "top_brand_share_pct": pct(top_n, v["notes"] + v["comments"]),
        })
    write_csv(STATS_DIR / "month_coverage.csv", cov_rows,
              ["month", "notes", "comments", "docs", "valid_docs",
               "share_of_all_docs_pct", "active_days", "top_brand", "top_brand_share_pct"])

    # 品牌共提（笔记用 brands_all，评论用 brands_text）
    pair_counts = defaultdict(lambda: {"note_docs": 0, "comment_docs": 0})
    for d in docs:
        field = "brands_all" if d["doc_type"] == "note" else "brands_text"
        mentioned = [b for b in split_pipe(d[field]) if b in brands]
        mentioned = list(dict.fromkeys(mentioned))
        for i in range(len(mentioned)):
            for j in range(i + 1, len(mentioned)):
                a, b = sorted([mentioned[i], mentioned[j]], key=brands.index)
                pair_counts[(a, b)]["note_docs" if d["doc_type"] == "note" else "comment_docs"] += 1
    com_rows = []
    for i in range(len(brands)):
        for j in range(i + 1, len(brands)):
            a, b = brands[i], brands[j]
            v = pair_counts[(a, b)]
            com_rows.append({
                "brand_a": a, "brand_b": b,
                "note_docs": v["note_docs"], "comment_docs": v["comment_docs"],
                "total_docs": v["note_docs"] + v["comment_docs"],
            })
    write_csv(STATS_DIR / "brand_comention.csv", com_rows,
              ["brand_a", "brand_b", "note_docs", "comment_docs", "total_docs"])

    return {
        "brands": brands,
        "brand_summary": brand_summary,
        "month_coverage": cov_rows,
        "comention": com_rows,
    }


# ---------------------------------------------------------------------------
# 300 条识别抽查样本
# ---------------------------------------------------------------------------

def make_eval_sample(docs: list[dict], n_total: int = 300) -> list[dict]:
    rng = random.Random(42)
    strata = ["喜茶", "蜜雪冰城", "霸王茶姬", "茉莉奶白", "一点点", ""]
    per_stratum = n_total // len(strata)

    pools: dict[str, dict[str, list[dict]]] = {
        s: {"note": [], "comment": []} for s in strata
    }
    for d in docs:
        b = d["brand_primary"]
        if b in pools and d["text_len"] >= 2:
            pools[b][d["doc_type"]].append(d)

    chosen: list[dict] = []
    for s in strata:
        notes = pools[s]["note"]
        comments = pools[s]["comment"]
        rng.shuffle(notes)
        rng.shuffle(comments)
        take_notes = notes[: min(10, len(notes))]
        take_comments = comments[: max(0, per_stratum - len(take_notes))]
        if len(take_comments) < per_stratum - len(take_notes):
            take_comments = comments[: min(len(comments), per_stratum - len(take_notes))]
        chosen.extend(take_notes)
        chosen.extend(take_comments)

    # 不足 300 时从全量补足
    if len(chosen) < n_total:
        chosen_ids = {d["doc_id"] for d in chosen}
        rest = [d for d in docs if d["doc_id"] not in chosen_ids and d["text_len"] >= 2]
        rng.shuffle(rest)
        chosen.extend(rest[: n_total - len(chosen)])

    rows = []
    for i, d in enumerate(chosen[:n_total], 1):
        text = d["text_raw"]
        if d["doc_type"] == "note" and d["tags"]:
            text = text + "\n[标签] " + d["tags"]
        rows.append({
            "sample_id": f"S{i:03d}",
            "doc_type": d["doc_type"],
            "doc_id": d["doc_id"],
            "brand_primary_pred": d["brand_primary"],
            "brands_pred": d["brands_all"],
            "brands_pred_text": d["brands_text"],
            "products_pred": d["products"],
            "categories_pred": d["categories"],
            "month": d["month"],
            "text": text,
            "note_title": d["note_title"],
            "likes": d["likes"] if d["likes"] is not None else "",
            "brands_gold": "",
            "products_gold": "",
            "categories_gold": "",
            "annotator": "",
            "notes": "",
        })
    return rows


# ---------------------------------------------------------------------------
# 质量报告与清单
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_quality_report(docs, notes, comments, note_rows, comment_rows, stats) -> dict:
    brands = stats["brands"]
    n_docs = len(docs)
    n_notes = len(notes)
    n_comments = len(comments)

    attr = Counter((d["doc_type"], d["brand_attribution"]) for d in docs)
    multi_brand_notes = sum(1 for d in notes if len(split_pipe(d["brands_all"])) >= 2)
    multi_brand_comments_text = sum(1 for d in comments if len(split_pipe(d["brands_text"])) >= 2)
    suspect_notes = sum(1 for d in notes if d["brand_suspect"] == 1)
    suspect_comments = sum(1 for d in comments if d["brand_suspect"] == 1)
    product_inferred = sum(1 for d in docs if d["brand_attribution"] == "product_inferred")
    cat_sources = Counter(d["category_source"] for d in docs)

    def coverage(rows, field):
        return {
            "with_value": sum(1 for d in rows if split_pipe(d.get(field, ""))),
            "pct": pct(sum(1 for d in rows if split_pipe(d.get(field, ""))), len(rows)),
        }

    months = [m for m in stats["month_coverage"] if m["month"] != "未知"]
    top3_share = sum(m["share_of_all_docs_pct"] for m in sorted(
        months, key=lambda x: -x["docs"])[:3])

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "build_version": BUILD_VERSION,
        "raw": {
            "notes_rows": len(note_rows),
            "comments_rows": len(comment_rows),
            "notes_file_bytes": RAW_NOTES.stat().st_size,
            "comments_file_bytes": RAW_COMMENTS.stat().st_size,
        },
        "output": {
            "documents": n_docs,
            "notes": n_notes,
            "comments": n_comments,
            "low_info_docs": sum(1 for d in docs if d["is_low_info"]),
            "dup_text_docs": sum(1 for d in docs if d["is_dup_text"]),
        },
        "brand_attribution": {
            f"{t}:{a}": n for (t, a), n in sorted(attr.items())
        },
        "brand_attribution_pct": {
            f"{t}:{a}": pct(n, n_notes if t == "note" else n_comments)
            for (t, a), n in sorted(attr.items())
        },
        "multi_brand": {
            "notes_with_2plus_brands": multi_brand_notes,
            "notes_pct": pct(multi_brand_notes, n_notes),
            "comments_with_2plus_text_brands": multi_brand_comments_text,
            "comments_pct": pct(multi_brand_comments_text, n_comments),
        },
        "brand_suspect": {
            "notes_cleaned": suspect_notes,
            "notes_pct": pct(suspect_notes, n_notes),
            "comments_cleaned": suspect_comments,
            "comments_pct": pct(suspect_comments, n_comments),
            "product_inferred_docs": product_inferred,
            "rule": "仅移除无品牌语境、只作程度副词的“一点点”，原始值保留在 brands_note / brands_raw。",
        },
        "category_source": dict(cat_sources.most_common()),
        "coverage": {
            "notes_with_text_brand_pct": coverage(notes, "brands_text")["pct"],
            "comments_with_text_brand_pct": coverage(comments, "brands_text")["pct"],
            "notes_with_sku_pct": coverage(notes, "products")["pct"],
            "comments_with_sku_pct": coverage(comments, "products")["pct"],
            "notes_with_category_pct": coverage(notes, "categories")["pct"],
            "comments_with_category_pct": coverage(comments, "categories")["pct"],
            "comments_with_city_pct": pct(sum(1 for d in comments if d["ip_region"]), n_comments),
            "time_missing_pct": pct(sum(1 for d in docs if not d["month"]), n_docs),
        },
        "time": {
            "first_month": min((d["month"] for d in docs if d["month"]), default=""),
            "last_month": max((d["month"] for d in docs if d["month"]), default=""),
            "months": len(months),
            "top3_months_share_pct": round(top3_share, 2),
        },
        "dup_text": {
            "unique_texts_comments": len({norm_for_dup(d["text_clean"]) for d in comments if norm_for_dup(d["text_clean"])}),
            "docs_in_dup_groups": sum(1 for d in docs if d["is_dup_text"]),
        },
        "brand_summary": stats["brand_summary"],
        "month_coverage": stats["month_coverage"],
        "brand_comention": stats["comention"],
        "dictionary": {
            "brands": len(brands),
            "products": len(DICT["product_meta"]),
            "categories": len(DICT["category_patterns"]),
        },
        "caveats": [
            "时间覆盖高度偏斜：2026-10/11 占全部文档的很大比例，早期月份样本极少，跨年趋势和变点结论需谨慎。",
            "评论级品牌字段约九成为空，品牌主要来自“文本别名识别 + 笔记品牌继承”，继承来源已在 brand_attribution 标注。",
            "“一点点”存在程度副词用法；brand_suspect=1 的文档表示原始品牌标注里含有被规则移除的副词误判，brands_note/brands_raw 保留原值供审计。",
            "评论级产品（SKU）识别覆盖率低，产品级分析应以笔记为观察单位或结合 note_title。",
            "品类按“SKU 产品映射 > 关键词 > 原始标注 > 笔记继承”的优先级单选来源，避免同一产品被多标；categories_legacy 保留原始标注。",
            "“一点点”存在程度副词用法，已用上下文规则过滤，仍建议在标注评估中重点检查其精确率。",
            "likes 原值含“万/w”单位，已数值化；无法解析的保留为空。",
            "IP 属地是省级/地区级，不等于城市；city 字段仅作地域粗分。",
        ],
    }
    return report


def build_manifest(outputs: list[Path]) -> dict:
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "build_version": BUILD_VERSION,
        "script": str(Path(__file__).relative_to(ROOT)),
        "inputs": [
            {"path": p.name, "bytes": p.stat().st_size, "sha256": sha256_file(p)}
            for p in [RAW_NOTES, RAW_COMMENTS]
        ],
        "dictionaries": [
            {"path": str(p.relative_to(DS)), "bytes": p.stat().st_size}
            for p in sorted(DICT_DIR.glob("*.csv"))
        ],
        "outputs": [
            {"path": str(p.relative_to(DS)), "bytes": p.stat().st_size}
            for p in outputs if p.exists()
        ],
    }


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main() -> None:
    for d in (PROC_DIR, STATS_DIR, EVAL_DIR):
        d.mkdir(parents=True, exist_ok=True)

    print("[1/6] 读取原始数据 ...")
    note_rows = read_csv(RAW_NOTES)
    comment_rows = read_csv(RAW_COMMENTS)
    print(f"      notes={len(note_rows)}, comments={len(comment_rows)}")

    print("[2/6] 构建笔记与评论统一记录 ...")
    notes, note_map = build_notes(note_rows)
    comments = build_comments(comment_rows, note_map)
    docs = notes + comments
    mark_duplicates_and_low_info(docs)

    write_csv(PROC_DIR / "notes.csv", notes, DOC_FIELDS)
    write_csv(PROC_DIR / "comments.csv", comments, DOC_FIELDS)
    write_csv(PROC_DIR / "documents.csv", docs, DOC_FIELDS)

    print("[3/6] 生成统计表 ...")
    stats = build_stats(docs, note_rows, comment_rows)

    print("[4/6] 生成 300 条识别抽查样本 ...")
    sample = make_eval_sample(docs, 300)
    write_csv(EVAL_DIR / "recognition_sample_300.csv", sample, list(sample[0].keys()))

    print("[5/6] 生成质量报告 ...")
    quality = build_quality_report(docs, notes, comments, note_rows, comment_rows, stats)
    with open(PROC_DIR / "data_quality.json", "w", encoding="utf-8") as f:
        json.dump(quality, f, ensure_ascii=False, indent=2)

    print("[6/6] 生成 MANIFEST ...")
    outputs = [
        PROC_DIR / "notes.csv",
        PROC_DIR / "comments.csv",
        PROC_DIR / "documents.csv",
        PROC_DIR / "data_quality.json",
        STATS_DIR / "brand_summary.csv",
        STATS_DIR / "brand_month.csv",
        STATS_DIR / "brand_category.csv",
        STATS_DIR / "brand_product.csv",
        STATS_DIR / "brand_mentions.csv",
        STATS_DIR / "product_summary.csv",
        STATS_DIR / "month_coverage.csv",
        STATS_DIR / "brand_comention.csv",
        EVAL_DIR / "recognition_sample_300.csv",
    ]
    manifest = build_manifest(outputs)
    with open(DS / "MANIFEST.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("\n完成。核心输出：")
    print(f"  documents : {len(docs)} 行 -> dataset/processed/documents.csv")
    print(f"  笔记/评论  : {len(notes)} / {len(comments)}")
    print(f"  有效文档   : {sum(1 for d in docs if not d['is_low_info'] and not d['is_dup_text'])}")
    print(f"  品牌覆盖   : {sum(1 for d in docs if d['brand_primary'])}")
    print(f"  SKU 覆盖   : {sum(1 for d in docs if split_pipe(d['products']))}")
    print(f"  品类覆盖   : {sum(1 for d in docs if split_pipe(d['categories']))}")
    print(f"  报告       : dataset/processed/data_quality.json")


if __name__ == "__main__":
    main()