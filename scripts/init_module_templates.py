"""按接口契约生成各模块的空模板。

用法：
    python -I scripts/init_module_templates.py
输出：
    modules/_templates/<module>/output/<table>.csv   仅表头
    modules/_templates/<module>/output/summary.json  字段占位
    modules/_templates/<module>/output/benchmark.json
    modules/_templates/<module>/output/artifacts.json  自由成果清单（空）
    modules/_templates/<module>/output/assets/         词云/图表/HTML 放这里
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "scripts" / "contract_schema.json").read_text(encoding="utf-8"))
TPL = ROOT / "modules" / "_templates"

TASKS = {
    "voice": "文档级情感三分类（800 条标注）",
    "competitor": "比较句抽取与胜负判定（300 条标注）",
    "needs": "需求句识别与主题聚类（400 条标注）",
    "marketing": "营销事件前后效果评估",
}

ASSETS_README = """把词云、图表、交互页放在这个目录，看板会自动显示。

支持格式：
  .png .jpg .jpeg .webp .gif     图片（词云、matplotlib/seaborn 图）
  .html                          交互页（pyecharts、plotly 导出）
  .json                          plotly figure（fig.to_json()）
  .csv                           表格
  .md                            Markdown 结论

不想写 artifacts.json 也行：文件放进来就会按文件名显示。
想控制标题/说明/顺序，就在上一级 output/artifacts.json 里登记，例如：

{
  "module": "voice",
  "owner": "B",
  "updated_at": "2026-11-28",
  "items": [
    {"title": "整体词云", "type": "image", "file": "assets/wordcloud.png",
     "caption": "全部有效笔记"},
    {"title": "主题网络", "type": "html", "file": "assets/network.html",
     "height": 520},
    {"title": "情感趋势", "type": "plotly", "file": "assets/trend.json"},
    {"title": "主题表", "type": "table", "file": "assets/topics.csv"}
  ]
}
"""


def main():
    for module, spec in SCHEMA["modules"].items():
        out = TPL / module / "output"
        out.mkdir(parents=True, exist_ok=True)
        for table_name, table in spec["tables"].items():
            columns = [c["name"] for c in table["columns"]]
            with open(out / table_name, "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f, lineterminator="\n").writerow(columns)

        summary = {
            "module": module,
            "owner": spec["owner"],
            "status": "pending",
            "updated_at": "",
            "data_version": "1.0.0",
            "rows": 0,
            "coverage": {"analyzed_docs": 0, "skipped_docs": 0},
            "metrics": {},
            "notes": "",
        }
        benchmark = {
            "task": TASKS[module],
            "sample_size": 0,
            "metrics": {},
            "notes": "",
        }
        (out / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (out / "benchmark.json").write_text(
            json.dumps(benchmark, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

        artifacts = {
            "module": module,
            "owner": spec["owner"],
            "updated_at": "",
            "items": [],
        }
        (out / "artifacts.json").write_text(
            json.dumps(artifacts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        assets = out / "assets"
        assets.mkdir(exist_ok=True)
        (assets / "README.txt").write_text(ASSETS_README, encoding="utf-8")
        print(f"{spec['owner']} {spec['title']}: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()