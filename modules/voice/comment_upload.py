"""为 Express 的评论分析接口读取上传文件并执行口碑模型。"""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys

import pandas as pd

from . import comment_analysis as analysis
from .scripts.sentiment_model import train_main_model

LABELS = Path(__file__).resolve().parent / "experiment" / "labels_v2.csv"


def analyze_table(frame, column):
    labels_bytes = LABELS.read_bytes()
    labels = pd.read_csv(BytesIO(labels_bytes), dtype=str, keep_default_na=False)
    model = train_main_model(labels)
    rows = analysis.analyze_comments(analysis.prepare_comments(frame[column]), model)
    mentions = analysis.summarize_aspects(analysis.aspect_mentions(rows))
    row_details = rows.assign(原文=frame[column])
    return {
        "model": {
            "name": "TF-IDF + LR",
            "labelCount": len(labels),
            "labelSources": sorted(set(labels.get("label_source", [])) - {""}),
            "labelVersion": hashlib.sha256(labels_bytes).hexdigest()[:12],
            "reviewThreshold": analysis.REVIEW_THRESHOLD,
        },
        "reviewCount": int(rows[analysis.REVIEW].ne("").sum()),
        "total": len(rows),
        "statuses": rows[analysis.STATUS].value_counts().to_dict(),
        "sentiments": rows[analysis.SENTIMENT].value_counts()
            .reindex(analysis.SENTIMENT_LABELS.values(), fill_value=0).to_dict(),
        "aspects": mentions.reset_index().to_dict(orient="records"),
        "rows": json.loads(row_details.to_json(orient="records", force_ascii=False)),
        "csv": analysis.results_csv(frame, rows).decode("utf-8"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("inspect", "analyze"))
    parser.add_argument("suffix", choices=(".csv", ".xlsx"))
    parser.add_argument("--sheet")
    parser.add_argument("--column")
    args = parser.parse_args()
    data = sys.stdin.buffer.read(analysis.MAX_FILE_MB * 1024**2 + 1)
    try:
        if len(data) > analysis.MAX_FILE_MB * 1024**2:
            raise ValueError(f"单个文件最大支持 {analysis.MAX_FILE_MB} MB。")
        sheets = []
        if args.suffix == ".xlsx":
            with analysis.open_workbook(data) as workbook:
                sheets = workbook.sheet_names
        sheet = args.sheet if args.sheet is not None else (sheets[0] if sheets else None)
        if args.action == "inspect":
            try:
                frame = analysis.read_comment_table(data, args.suffix, sheet)
            except ValueError as error:
                if len(sheets) <= 1:
                    raise
                return emit({
                    "sheets": sheets, "sheet": sheet, "columns": [],
                    "suggestedColumn": None, "total": 0, "tableError": str(error),
                })
            response = {
                "sheets": sheets, "sheet": sheet, "columns": frame.columns.tolist(),
                "suggestedColumn": analysis.guess_text_column(frame.columns.tolist()),
                "total": len(frame),
            }
        else:
            frame = analysis.read_comment_table(data, args.suffix, sheet)
            if args.column not in frame:
                raise ValueError("请选择有效的评论文本列。")
            response = analyze_table(frame, args.column)
    except ValueError as error:
        response = {"error": str(error)}
    return emit(response)


def emit(response):
    sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))
    return 64 if "error" in response else 0


if __name__ == "__main__":
    sys.exit(main())
