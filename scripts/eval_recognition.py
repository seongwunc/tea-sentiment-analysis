"""识别效果评估：品牌 / SKU / 品类。

读取 dataset/eval/recognition_sample_300.csv（人工填写 gold 列后运行），
输出 micro/macro P/R/F1、完全匹配率和主品牌准确率。

标注约定
--------
- 一行只要填写了 `annotator` 就算"已标注"；
- 已标注但 `*_gold` 留空 = 该字段确实没有（负样本），不是"未标"；
- 多值用 `|` 分隔（也兼容 ，、/ 空格）；
- 未标注的行自动跳过，可分批标注、多次运行。

用法
----
    python -I scripts/eval_recognition.py
    python -I scripts/eval_recognition.py --sample dataset/eval/recognition_sample_300.csv
"""

import argparse
import csv
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "dataset"
DEFAULT_SAMPLE = DS / "eval" / "recognition_sample_300.csv"
DICT_BRANDS = DS / "dictionary" / "brands.csv"
DICT_PRODUCTS = DS / "dictionary" / "products.csv"
OUT_DIR = DS / "eval"

SPLIT_RE = re.compile(r"[|｜,，、;；/\s]+")
CATEGORY_ALIASES = {
    "水果茶": "果茶",
    "鲜奶茶": "奶茶",
    "轻乳茶": "奶茶",
    "茶": "纯茶",
}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_product_vocab():
    if not DICT_PRODUCTS.exists():
        return set()
    return {(row.get("product") or "").strip() for row in read_csv(DICT_PRODUCTS)} - {""}


def load_brand_alias_map():
    mapping = {}
    if not DICT_BRANDS.exists():
        return mapping
    for row in read_csv(DICT_BRANDS):
        brand = (row.get("brand") or "").strip()
        for alias in (row.get("aliases") or "").split("|"):
            alias = alias.strip()
            if brand and alias:
                mapping[alias.lower()] = brand
        if brand:
            mapping[brand.lower()] = brand
    return mapping


def parse_labels(value, *, brands=False, categories=False, alias_map=None):
    out = []
    for token in SPLIT_RE.split(value or ""):
        token = token.strip()
        if not token:
            continue
        if brands and alias_map:
            token = alias_map.get(token.lower(), token)
        if categories:
            token = CATEGORY_ALIASES.get(token, token)
        if token not in out:
            out.append(token)
    return set(out)


def prf(pred_sets, gold_sets):
    tp = fp = fn = 0
    for pred, gold in zip(pred_sets, gold_sets):
        tp += len(pred & gold)
        fp += len(pred - gold)
        fn += len(gold - pred)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def exact_match(pred_sets, gold_sets):
    if not gold_sets:
        return 0.0
    hit = sum(1 for p, g in zip(pred_sets, gold_sets) if p == g)
    return round(hit / len(gold_sets), 4)


def macro_prf(pred_sets, gold_sets):
    labels = sorted({label for gold in gold_sets for label in gold})
    if not labels:
        return {"labels": 0, "precision": 0.0, "recall": 0.0, "f1": 0.0}
    rows = []
    for label in labels:
        tp = sum(1 for p, g in zip(pred_sets, gold_sets) if label in p and label in g)
        fp = sum(1 for p, g in zip(pred_sets, gold_sets) if label in p and label not in g)
        fn = sum(1 for p, g in zip(pred_sets, gold_sets) if label not in p and label in g)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows.append({
            "label": label,
            "support": tp + fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        })
    return {
        "labels": len(rows),
        "precision": round(sum(r["precision"] for r in rows) / len(rows), 4),
        "recall": round(sum(r["recall"] for r in rows) / len(rows), 4),
        "f1": round(sum(r["f1"] for r in rows) / len(rows), 4),
        "per_label": rows,
    }


def evaluate_field(rows, pred_col, gold_col, *, brands=False, categories=False, alias_map=None):
    pred_sets = [
        parse_labels(r.get(pred_col, ""), brands=brands, categories=categories, alias_map=alias_map)
        for r in rows
    ]
    gold_sets = [
        parse_labels(r.get(gold_col, ""), brands=brands, categories=categories, alias_map=alias_map)
        for r in rows
    ]
    result = prf(pred_sets, gold_sets)
    result["macro"] = macro_prf(pred_sets, gold_sets)
    result["exact_match"] = exact_match(pred_sets, gold_sets)
    result["docs"] = len(rows)
    result["gold_positive_docs"] = sum(1 for g in gold_sets if g)
    return result


def primary_accuracy(rows, alias_map):
    """主品牌：pred 命中 gold 集合即算对（gold 可多值）。"""
    total = hit = 0
    single_total = single_hit = 0
    for r in rows:
        gold = parse_labels(r.get("brands_gold", ""), brands=True, alias_map=alias_map)
        pred = (r.get("brand_primary_pred") or "").strip()
        if not gold:
            continue
        total += 1
        if pred and pred in gold:
            hit += 1
        if len(gold) == 1:
            single_total += 1
            if pred and pred in gold:
                single_hit += 1
    return {
        "docs": total,
        "accuracy_in_gold_set": round(hit / total, 4) if total else 0.0,
        "single_brand_docs": single_total,
        "single_brand_accuracy": round(single_hit / single_total, 4) if single_total else 0.0,
    }


def subset(rows, doc_type=None):
    if doc_type is None:
        return rows
    return [r for r in rows if (r.get("doc_type") or "") == doc_type]


def build_report(sample_path):
    rows = read_csv(sample_path)
    alias_map = load_brand_alias_map()
    product_vocab = load_product_vocab()
    annotated = [r for r in rows if (r.get("annotator") or "").strip()]

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "sample": str(sample_path.relative_to(ROOT)) if sample_path.is_relative_to(ROOT) else str(sample_path),
        "rows_total": len(rows),
        "rows_annotated": len(annotated),
        "annotators": sorted({(r.get("annotator") or "").strip() for r in annotated} - {""}),
        "by_type": {
            "note": sum(1 for r in annotated if r.get("doc_type") == "note"),
            "comment": sum(1 for r in annotated if r.get("doc_type") == "comment"),
        },
        "fields": {},
        "primary": {},
        "notes": [],
    }

    if not annotated:
        report["notes"].append(
            "尚无已标注样本：请在 recognition_sample_300.csv 填写 annotator 与 "
            "brands_gold/products_gold/categories_gold 后重跑。"
        )
        return report

    field_specs = [
        ("brands", "brands_pred", "brands_gold", {"brands": True}),
        ("brands_text", "brands_pred_text", "brands_gold", {"brands": True}),
        ("products", "products_pred", "products_gold", {}),
        ("categories", "categories_pred", "categories_gold", {"categories": True}),
    ]
    for name, pred_col, gold_col, flags in field_specs:
        if pred_col not in rows[0]:
            continue
        per_split = {}
        for split_name, split_rows in (
            ("all", annotated),
            ("note", subset(annotated, "note")),
            ("comment", subset(annotated, "comment")),
        ):
            if not split_rows:
                continue
            per_split[split_name] = evaluate_field(
                split_rows, pred_col, gold_col, alias_map=alias_map, **flags
            )
        report["fields"][name] = per_split

    for split_name, split_rows in (
        ("all", annotated),
        ("note", subset(annotated, "note")),
        ("comment", subset(annotated, "comment")),
    ):
        if split_rows:
            report["primary"][split_name] = primary_accuracy(split_rows, alias_map)

    # 产品指标拆两层：整体（含词典外 SKU）与“词典内”子集。
    # 前者反映落地效果（漏新品），后者反映抽取能力本身。
    if product_vocab and "products_gold" in rows[0]:
        gold_all = [parse_labels(r.get("products_gold", "")) for r in annotated]
        gold_labels = {label for labels in gold_all for label in labels}
        in_vocab = gold_labels & product_vocab
        in_vocab_eval = {}
        for split_name, split_rows in (
            ("all", annotated),
            ("note", subset(annotated, "note")),
            ("comment", subset(annotated, "comment")),
        ):
            if not split_rows:
                continue
            pred_sets = [parse_labels(r.get("products_pred", "")) & product_vocab for r in split_rows]
            gold_sets = [parse_labels(r.get("products_gold", "")) & product_vocab for r in split_rows]
            data = prf(pred_sets, gold_sets)
            data["exact_match"] = exact_match(pred_sets, gold_sets)
            data["docs"] = len(split_rows)
            data["gold_positive_docs"] = sum(1 for g in gold_sets if g)
            in_vocab_eval[split_name] = data
        report["products_vocab"] = {
            "gold_labels": len(gold_labels),
            "in_dict_labels": len(in_vocab),
            "out_dict_labels": len(gold_labels - in_vocab),
            "label_coverage": round(len(in_vocab) / len(gold_labels), 4) if gold_labels else 0.0,
            "docs_with_out_dict": sum(1 for g in gold_all if g - product_vocab),
            "docs_with_gold": sum(1 for g in gold_all if g),
            "in_dict_eval": in_vocab_eval,
        }

    if report["fields"].get("brands_text", {}).get("comment"):
        report["notes"].append(
            "brands_text 是评论纯文本识别结果，不含笔记继承；brands 是下游实际使用"
            "的最终品牌集合，两者差值即笔记继承贡献。"
        )
    if any("AI" in name for name in report["annotators"]):
        report["notes"].append(
            "本次标注含 AI 预标注，尚未经人工复核；对外引用前建议按 10%–20% 抽检。"
        )
    return report


def fmt(value):
    return f"{value:.4f}" if isinstance(value, float) else str(value)


def metric_row(name, data):
    return (
        f"| {name} | {data['docs']} | {data['tp']} | {data['fp']} | {data['fn']} | "
        f"{fmt(data['precision'])} | {fmt(data['recall'])} | {fmt(data['f1'])} | "
        f"{fmt(data['exact_match'])} |"
    )


def render_markdown(report):
    lines = [
        "# 识别效果评估报告",
        "",
        f"- 生成时间：{report['generated_at']}",
        f"- 样本文件：`{report['sample']}`",
        f"- 总样本：{report['rows_total']} 行；已标注：{report['rows_annotated']} 行"
        f"（笔记 {report['by_type']['note']} / 评论 {report['by_type']['comment']}）",
        f"- 标注来源：{'、'.join(report.get('annotators') or []) or '未填写'}",
        "",
    ]
    if not report["rows_annotated"]:
        lines += ["> 尚未标注，暂无指标。", ""]
        lines += [f"> {n}" for n in report["notes"]]
        return "\n".join(lines) + "\n"

    lines += [
        "## 1. 多标签识别（micro）",
        "",
        "| 字段 | 切分 | 文档数 | TP | FP | FN | Precision | Recall | F1 | 完全匹配率 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for field, splits in report["fields"].items():
        for split_name, data in splits.items():
            lines.append(metric_row(f"{field} / {split_name}", data))

    vocab = report.get("products_vocab")
    if vocab:
        lines += [
            "",
            "### 1.1 产品指标拆解：词典覆盖 vs 抽取能力",
            "",
            f"- 标注中出现 {vocab['gold_labels']} 个不同 SKU，其中 {vocab['in_dict_labels']} 个在"
            f"`dictionary/products.csv` 内，{vocab['out_dict_labels']} 个为词典外新品；"
            f"**词典覆盖率 {vocab['label_coverage']:.1%}**。",
            f"- {vocab['docs_with_out_dict']} / {vocab['docs_with_gold']} 条有产品标注的文档"
            f"至少提到一个词典外 SKU，这部分预测不可能召回。",
            "- 下表把 gold 与 pred 都限定在词典内 SKU 后重算，反映“SKU 在词典里时能否抽对”；"
            "上表 products 则是含词典外新品的落地效果。",
            "",
            "| 词典内子集 | 文档数 | TP | FP | FN | Precision | Recall | F1 | 完全匹配率 |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for split_name, data in vocab["in_dict_eval"].items():
            lines.append(metric_row(f"products_in_dict / {split_name}", data))

    lines += [
        "",
        "## 2. 宏平均（按标签平均）",
        "",
        "| 字段 | 切分 | 标签数 | Precision | Recall | F1 |",
        "|---|---|---|---|---|---|",
    ]
    for field, splits in report["fields"].items():
        for split_name, data in splits.items():
            macro = data["macro"]
            lines.append(
                f"| {field} / {split_name} | {macro['labels']} | "
                f"{fmt(macro['precision'])} | {fmt(macro['recall'])} | {fmt(macro['f1'])} |"
            )
    lines += [
        "",
        "## 3. 主品牌准确率",
        "",
        "| 切分 | 文档数 | 命中 gold 集合 | 单品牌文档数 | 单品牌准确率 |",
        "|---|---|---|---|---|",
    ]
    for split_name, data in report["primary"].items():
        lines.append(
            f"| {split_name} | {data['docs']} | {fmt(data['accuracy_in_gold_set'])} | "
            f"{data['single_brand_docs']} | {fmt(data['single_brand_accuracy'])} |"
        )
    lines += ["", "## 4. 分标签明细（brands / all）", ""]
    brand_all = report["fields"].get("brands", {}).get("all", {})
    per_label = brand_all.get("macro", {}).get("per_label", [])
    if per_label:
        lines += [
            "| 品牌 | 支持数 | Precision | Recall | F1 |",
            "|---|---|---|---|---|",
        ]
        for row in per_label:
            lines.append(
                f"| {row['label']} | {row['support']} | {fmt(row['precision'])} | "
                f"{fmt(row['recall'])} | {fmt(row['f1'])} |"
            )
    if report["notes"]:
        lines += ["", "## 5. 说明", ""] + [f"- {n}" for n in report["notes"]]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="识别效果评估")
    parser.add_argument("--sample", default=str(DEFAULT_SAMPLE))
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()

    sample_path = Path(args.sample)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    report = build_report(sample_path)
    json_path = out_dir / "eval_report.json"
    md_path = out_dir / "eval_report.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")

    print(f"已标注 {report['rows_annotated']} / {report['rows_total']} 行")
    for field, splits in report["fields"].items():
        data = splits.get("all")
        if data:
            print(
                f"  {field:12s} P={data['precision']:.4f} "
                f"R={data['recall']:.4f} F1={data['f1']:.4f} "
                f"EM={data['exact_match']:.4f}"
            )
    print(f"报告：{md_path}")


if __name__ == "__main__":
    main()