"""按 scripts/contract_schema.json 校验各模块输出。

用法：
    python -I scripts/validate_module_output.py
    python -I scripts/validate_module_output.py --module voice

检查：文件/列是否齐全、主键重复、doc_id 是否可回连、枚举与数值范围、
日期格式、跨表引用、summary/benchmark 元信息。报告写入
modules/_validation_report.md 与 .json。有 ERROR 时退出码为 1。
"""

import argparse
import csv
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "scripts" / "contract_schema.json").read_text(encoding="utf-8"))
MODULES_DIR = ROOT / "modules"
DOCS_PATH = ROOT / SCHEMA["documents"]
MANIFEST_PATH = ROOT / "dataset" / "MANIFEST.json"
BRANDS_PATH = ROOT / SCHEMA["brand_dictionary"]

MAX_MESSAGES_PER_KIND = 8

ARTIFACT_TYPES = {"image", "plotly", "html", "table", "markdown", "metric"}
ASSET_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".html", ".htm",
              ".csv", ".md", ".json"}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_documents():
    ids = set()
    valid_ids = set()
    with open(DOCS_PATH, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            ids.add(row["doc_id"])
            if row.get("is_low_info") == "0" and row.get("is_dup_text") == "0":
                valid_ids.add(row["doc_id"])
    return ids, valid_ids


def load_brands():
    with open(BRANDS_PATH, encoding="utf-8-sig", newline="") as f:
        return {(row.get("brand") or "").strip() for row in csv.DictReader(f) if row.get("brand")}


def split_pipe(value):
    return [x.strip() for x in (value or "").replace("｜", "|").split("|") if x.strip()]


def parse_iso(value):
    try:
        datetime.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


class Collector:
    def __init__(self):
        self.items = []
        self.hidden = {}

    def add(self, level, module, table, message):
        key = (level, module, table)
        count = self.hidden.get(key, 0)
        shown = sum(1 for i in self.items if (i["level"], i["module"], i["table"]) == key)
        if shown >= MAX_MESSAGES_PER_KIND:
            self.hidden[key] = count + 1
            return
        self.items.append({"level": level, "module": module, "table": table, "message": message})

    def errors(self):
        return [i for i in self.items if i["level"] == "ERROR"]

    def warnings(self):
        return [i for i in self.items if i["level"] == "WARNING"]

    def append_hidden_notes(self):
        for (level, module, table), n in self.hidden.items():
            self.items.append({
                "level": level,
                "module": module,
                "table": table,
                "message": f"另有 {n} 条同类问题未展开",
            })


def check_value(col, value, ctx):
    """返回错误信息或 None。ctx 提供 doc_ids / brands / enums。"""
    name = col["name"]
    ctype = col["type"]
    required = col.get("required", False)
    value = (value or "").strip()

    if not value:
        return "值为空" if required else None

    if ctype == "doc_id":
        if value not in ctx["doc_ids"]:
            return f"doc_id 不存在：{value}"
    elif ctype == "pipe_doc_id":
        for token in split_pipe(value):
            if token not in ctx["doc_ids"]:
                return f"证据 doc_id 不存在：{token}"
    elif ctype == "brand":
        allowed = ctx["brands"] | ({"其他"} if col.get("allow_other") else set())
        if value not in allowed:
            return f"品牌不在品牌池：{value}"
    elif ctype == "enum":
        values = ctx["enums"].get(col["enum"], [])
        if value not in values:
            return f"枚举越界：{value}（允许 {values}）"
    elif ctype == "pipe":
        if col.get("ref_enum"):
            allowed = ctx["enums"].get(col["ref_enum"], [])
            bad = [x for x in split_pipe(value) if x not in allowed]
            if bad:
                return f"多值枚举越界：{bad}"
    elif ctype == "int":
        try:
            number = int(value)
        except ValueError:
            return f"不是整数：{value}"
        if "min" in col and number < col["min"]:
            return f"小于最小值 {col['min']}：{value}"
        if "max" in col and number > col["max"]:
            return f"大于最大值 {col['max']}：{value}"
    elif ctype == "float":
        try:
            number = float(value)
        except ValueError:
            return f"不是数值：{value}"
        if "min" in col and number < col["min"]:
            return f"小于最小值 {col['min']}：{value}"
        if "max" in col and number > col["max"]:
            return f"大于最大值 {col['max']}：{value}"
    elif ctype == "date":
        if not parse_iso(value + "T00:00:00" if len(value) == 10 else value):
            return f"日期格式应为 YYYY-MM-DD：{value}"
    elif ctype == "month":
        if not re.fullmatch(r"\d{4}-\d{2}", value):
            return f"月份格式应为 YYYY-MM：{value}"
    elif ctype == "01":
        if value not in {"0", "1"}:
            return f"应为 0/1：{value}"
    return None


def validate_table(module, table_name, spec, out_dir, ctx, collector, strict_missing=True):
    path = out_dir / table_name
    if not path.exists():
        if spec.get("required") and strict_missing:
            collector.add("ERROR", module, table_name, "文件缺失（必需）")
        return None

    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            header = list(reader.fieldnames or [])
            rows = list(reader)
    except UnicodeDecodeError:
        collector.add("ERROR", module, table_name, "不是 UTF-8 编码")
        return None

    declared = [c["name"] for c in spec["columns"]]
    missing = [c for c in declared if c not in header]
    if missing:
        collector.add("ERROR", module, table_name, f"缺列：{missing}")
    extra = [c for c in header if c not in declared]
    if extra:
        collector.add("WARNING", module, table_name, f"契约外多列：{extra}")
    if missing:
        return {"rows": len(rows)}

    if not rows:
        if spec.get("required"):
            collector.add("WARNING", module, table_name, "只有表头，没有数据")
        return {"rows": 0, "unique_docs": 0}

    key_cols = spec.get("key", [])
    seen = set()
    duplicates = 0
    invalid = 0
    invalid_docs = 0
    enum_errors = 0
    for line_no, row in enumerate(rows, start=2):
        key = tuple((row.get(k) or "").strip() for k in key_cols)
        if key in seen:
            duplicates += 1
            if duplicates <= 3:
                collector.add("ERROR", module, table_name, f"主键重复：{key}")
        seen.add(key)
        for col in spec["columns"]:
            problem = check_value(col, row.get(col["name"], ""), ctx)
            if problem:
                invalid += 1
                if col["type"] == "doc_id" or col["type"] == "pipe_doc_id":
                    invalid_docs += 1
                if col["type"] == "enum":
                    enum_errors += 1
                if invalid <= MAX_MESSAGES_PER_KIND:
                    collector.add(
                        "ERROR", module, table_name,
                        f"第 {line_no} 行 {col['name']}：{problem}"
                    )
    if invalid > MAX_MESSAGES_PER_KIND:
        collector.add("ERROR", module, table_name, f"共 {invalid} 个字段值不合法")

    unique_docs = len({(r.get("doc_id") or "").strip() for r in rows if (r.get("doc_id") or "").strip()})
    if spec.get("expect_full_coverage") and rows:
        valid_docs = ctx["valid_count"]
        if unique_docs < valid_docs * 0.5:
            collector.add(
                "WARNING", module, table_name,
                f"文档覆盖偏低：{unique_docs}/{valid_docs}（{unique_docs / valid_docs:.1%}）"
            )
    return {"rows": len(rows), "unique_docs": unique_docs}


def validate_json(module, out_dir, filename, required_keys, collector, missing_level="ERROR"):
    path = out_dir / filename
    if not path.exists():
        if missing_level == "ERROR":
            collector.add(missing_level, module, filename, "文件缺失")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        collector.add("ERROR", module, filename, f"JSON 解析失败：{exc}")
        return None
    missing = [k for k in required_keys if k not in data]
    if missing:
        collector.add("ERROR", module, filename, f"缺字段：{missing}")
    if filename == "summary.json":
        if data.get("module") != module:
            collector.add("ERROR", module, filename, f"module 应为 {module}，实际 {data.get('module')!r}")
        if data.get("status") not in {"ready", "partial", "pending"}:
            collector.add("ERROR", module, filename, f"status 非法：{data.get('status')!r}")
        if data.get("updated_at") and not parse_iso(str(data["updated_at"])):
            collector.add("ERROR", module, filename, "updated_at 需为 ISO 时间")
    return data


def validate_artifacts(module, out_dir, collector):
    """校验 artifacts.json 与 assets/；返回可展示的成果文件数。"""
    shown = set()
    manifest = out_dir / "artifacts.json"
    if manifest.exists():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            collector.add("ERROR", module, "artifacts.json", f"JSON 解析失败：{exc}")
            data = {}

        if data:
            if data.get("module") and data.get("module") != module:
                collector.add("ERROR", module, "artifacts.json",
                              f"module 应为 {module}，实际 {data.get('module')!r}")
            items = data.get("items") or []
            if not isinstance(items, list):
                collector.add("ERROR", module, "artifacts.json", "items 必须是数组")
                items = []
            seen_files = set()
            for index, item in enumerate(items, start=1):
                if not isinstance(item, dict):
                    collector.add("ERROR", module, "artifacts.json", f"第 {index} 项不是对象")
                    continue
                file_rel = str(item.get("file") or "").strip()
                kind = str(item.get("type") or "").strip().lower()
                title = str(item.get("title") or "").strip()
                if not file_rel:
                    collector.add("ERROR", module, "artifacts.json", f"第 {index} 项缺 file")
                    continue
                if not title:
                    collector.add("WARNING", module, "artifacts.json", f"第 {index} 项缺 title")
                if kind and kind not in ARTIFACT_TYPES:
                    collector.add("ERROR", module, "artifacts.json",
                                  f"第 {index} 项类型不支持：{kind}")
                if file_rel in seen_files:
                    collector.add("WARNING", module, "artifacts.json",
                                  f"文件重复登记：{file_rel}")
                seen_files.add(file_rel)

                target = (out_dir / file_rel).resolve()
                try:
                    target.relative_to(out_dir.resolve())
                except ValueError:
                    collector.add("ERROR", module, "artifacts.json",
                                  f"第 {index} 项路径越界：{file_rel}")
                    continue
                if not target.exists():
                    collector.add("ERROR", module, "artifacts.json",
                                  f"第 {index} 项文件不存在：{file_rel}")
                else:
                    shown.add(target)

    assets = out_dir / "assets"
    if assets.exists():
        for path in assets.rglob("*"):
            if path.is_file() and path.suffix.lower() in ASSET_EXTS:
                shown.add(path.resolve())
    return len(shown)


def build_context():
    doc_ids, valid_ids = load_documents()
    return {
        "doc_ids": doc_ids,
        "valid_count": len(valid_ids),
        "brands": load_brands(),
        "enums": SCHEMA["enums"],
    }


def validate(module_filter=None):
    collector = Collector()
    ctx = build_context()
    module_status = {}

    for module, spec in SCHEMA["modules"].items():
        if module_filter and module != module_filter:
            continue
        out_dir = MODULES_DIR / module / "output"
        if not out_dir.exists():
            collector.add("WARNING", module, "output/", "尚未交付（目录不存在）")
            module_status[module] = {"status": "pending", "tables": {}, "artifacts": 0}
            continue

        artifact_count = validate_artifacts(module, out_dir, collector)
        strict_missing = artifact_count == 0
        json_level = "ERROR" if strict_missing else "WARNING"

        stats = {}
        for table_name, table_spec in spec["tables"].items():
            result = validate_table(module, table_name, table_spec, out_dir, ctx, collector,
                                    strict_missing=strict_missing)
            if result:
                stats[table_name] = result

        summary = validate_json(module, out_dir, spec["summary"],
                                SCHEMA["json_required"][spec["summary"]], collector,
                                missing_level=json_level)
        validate_json(module, out_dir, spec["benchmark"],
                      SCHEMA["json_required"][spec["benchmark"]], collector,
                      missing_level=json_level)

        if summary and summary.get("updated_at") and MANIFEST_PATH.exists():
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            try:
                if datetime.fromisoformat(str(summary["updated_at"])) < datetime.fromisoformat(manifest["generated_at"]):
                    collector.add(
                        "WARNING", module, spec["summary"],
                        f"updated_at 早于数据底座生成时间 {manifest['generated_at']}，可能未对齐最新 data_version"
                    )
            except ValueError:
                pass

        for ref in spec.get("refs", []):
            ref_table_path = out_dir / ref["ref_table"]
            src_path = out_dir / ref["table"]
            if not ref_table_path.exists() or not src_path.exists():
                continue
            ref_values = {
                (row.get(ref["ref_column"]) or "").strip()
                for row in read_csv(ref_table_path)
            }
            bad = 0
            for row in read_csv(src_path):
                raw = (row.get(ref["column"]) or "").strip()
                values = split_pipe(raw) if ref.get("pipe") else ([raw] if raw else [])
                if any(value not in ref_values for value in values):
                    bad += 1
            if bad:
                collector.add(
                    "ERROR", module, ref["table"],
                    f"{ref['column']} 有 {bad} 行指向不存在的 {ref['ref_table']}.{ref['ref_column']}"
                )

        module_status[module] = {"status": "ok", "tables": stats, "artifacts": artifact_count}

    collector.append_hidden_notes()
    return collector, module_status


def render_markdown(collector, module_status):
    lines = [
        "# 模块接口校验报告",
        "",
        f"- 生成时间：{datetime.now().isoformat(timespec='seconds')}",
        f"- 契约版本：{SCHEMA['version']}",
        f"- ERROR：{len(collector.errors())}　WARNING：{len(collector.warnings())}",
        "",
        "## 模块状态",
        "",
        "| 模块 | 负责人 | 状态 | 标准表 | 自由成果 |",
        "|---|---|---|---|---|",
    ]
    for module, spec in SCHEMA["modules"].items():
        status = module_status.get(module)
        if not status:
            continue
        if status["status"] == "pending":
            lines.append(f"| {module} | {spec['owner']} | 未交付 | - | - |")
            continue
        details = "; ".join(
            f"{name}: {v['rows']} 行" + (f" / {v.get('unique_docs', 0)} 文档" if v.get("unique_docs") is not None else "")
            for name, v in status["tables"].items()
        )
        lines.append(
            f"| {module} | {spec['owner']} | 已校验 | {details or '-'} | "
            f"{status.get('artifacts', 0)} 个文件 |"
        )

    lines += ["", "## 问题清单", ""]
    if not collector.items:
        lines.append("无问题。")
    else:
        lines += ["| 级别 | 模块 | 表 | 说明 |", "|---|---|---|---|"]
        for item in collector.items:
            lines.append(f"| {item['level']} | {item['module']} | {item['table']} | {item['message']} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="模块输出契约校验")
    parser.add_argument("--module", choices=list(SCHEMA["modules"].keys()), default=None)
    args = parser.parse_args()

    collector, module_status = validate(args.module)
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "contract_version": SCHEMA["version"],
        "modules": module_status,
        "errors": collector.errors(),
        "warnings": collector.warnings(),
        "items": collector.items,
    }
    MODULES_DIR.mkdir(parents=True, exist_ok=True)
    (MODULES_DIR / "_validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (MODULES_DIR / "_validation_report.md").write_text(
        render_markdown(collector, module_status), encoding="utf-8"
    )

    print(f"ERROR {len(collector.errors())} / WARNING {len(collector.warnings())}")
    for item in collector.items:
        print(f"[{item['level']}] {item['module']}/{item['table']}: {item['message']}")
    print(f"报告：{MODULES_DIR / '_validation_report.md'}")
    return 1 if collector.errors() else 0


if __name__ == "__main__":
    raise SystemExit(main())