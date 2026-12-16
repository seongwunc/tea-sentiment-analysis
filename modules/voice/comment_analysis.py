"""读取评论表，调用口碑模块，并整理可追溯的逐行结果。"""
import csv
from io import BytesIO, StringIO
from zipfile import BadZipFile

import numpy as np
import pandas as pd

from .text_cleaning import STOP_TEXTS, clean_text
from .scripts.sentiment_model import I2S, predict_aspects

MAX_FILE_MB = 50
MAX_ROWS = 100_000
TEXT_HEADERS = (
    "评论内容", "评论原文", "评论文本", "评论正文", "评论",
    "comment_text", "content", "comment", "text_raw", "text",
    "原文", "正文", "文本", "内容", "text_clean",
)
SENTIMENT_LABELS = {"pos": "正面", "neu": "中性", "neg": "负面"}

ROW = "导入序号"
STATUS = "分析状态"
SENTIMENT = "整体情感"
SCORE = "情感分数"
CONFIDENCE = "模型置信度"
REVIEW = "复核提示"
REVIEW_THRESHOLD = 0.50
ASPECT = "提及方面"
ASPECT_SENTIMENT = "方面情感"
ANALYZED = "已分析"
ALL = "全部"
SKIPPED = "仅跳过"


def open_workbook(data):
    try:
        return pd.ExcelFile(BytesIO(data), engine="openpyxl")
    except BadZipFile as error:
        raise ValueError("这不是有效的 XLSX 文件，请用 Excel 重新另存。") from error


def _validate_headers(headers, file_type):
    if not headers or not all(name.strip() for name in headers):
        raise ValueError(f"请在 {file_type} 第一行填写每列的列名。")
    normalized = [name.strip().casefold() for name in headers]
    if len(normalized) != len(set(normalized)):
        raise ValueError(f"{file_type} 中存在重复列名，请先给这些列改名。")


def _read_csv(data):
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            decoded = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("无法识别 CSV 字符编码，请另存为 UTF-8 CSV。")

    reader = csv.reader(StringIO(decoded, newline=""), strict=True)
    try:
        headers = next(reader, [])
        _validate_headers(headers, "CSV")
        rows = []
        for row in reader:
            if len(row) > len(headers):
                raise ValueError(f"CSV 第 {reader.line_num} 行的字段数多于表头。")
            rows.append(row + [""] * (len(headers) - len(row)))
            if len(rows) > MAX_ROWS:
                break
    except csv.Error as error:
        raise ValueError(f"CSV 第 {reader.line_num} 行格式有误，请检查双引号与逗号。") from error
    return pd.DataFrame(rows, columns=headers)


def read_comment_table(data, suffix, sheet=None):
    if len(data) > MAX_FILE_MB * 1024**2:
        raise ValueError(f"单个文件最大支持 {MAX_FILE_MB} MB。")
    if suffix == ".xlsx":
        with open_workbook(data) as workbook:
            cells = workbook.parse(
                sheet if sheet is not None else 0, header=None, dtype=str,
                keep_default_na=False, nrows=MAX_ROWS + 2,
            )
        headers = cells.iloc[0].tolist() if len(cells) else []
        _validate_headers(headers, "XLSX 工作表")
        frame = cells.iloc[1:].reset_index(drop=True)
        frame.columns = headers
    elif suffix == ".csv":
        frame = _read_csv(data)
    else:
        raise ValueError("请选择 CSV 或 XLSX 文件。")
    if frame.empty:
        raise ValueError("表格中没有数据行。请在第一行填写列名，再从第二行开始填写评论。")
    if len(frame) > MAX_ROWS:
        raise ValueError(f"每次最多导入 {MAX_ROWS:,} 行，请拆成几个文件后分别上传。")
    return frame.fillna("")


def guess_text_column(columns):
    normalized = {str(name).strip().casefold(): name for name in columns}
    default = columns[0] if len(columns) == 1 else None
    return next((normalized[name] for name in TEXT_HEADERS if name in normalized), default)


def prepare_comments(comments):
    return comments.fillna("").astype(str).map(clean_text)


def analyze_comments(cleaned, model, on_progress=None):
    has_text = cleaned.ne("")
    valid = has_text & cleaned.str.len().ge(2) & ~cleaned.isin(STOP_TEXTS)
    result = pd.DataFrame({
        ROW: range(1, len(cleaned) + 1),
        STATUS: np.where(valid, ANALYZED, np.where(has_text, "低信息", "空白或清洗后为空")),
        SENTIMENT: "",
        SCORE: np.nan,
        CONFIDENCE: np.nan,
        REVIEW: "",
        ASPECT: "",
        ASPECT_SENTIMENT: "",
    })
    valid_texts = cleaned[valid].reset_index(drop=True)
    valid_rows = np.flatnonzero(valid.to_numpy())
    if on_progress is not None:
        on_progress(0, len(valid_rows))
    for start in range(0, len(valid_texts), 2048):
        batch = valid_texts.iloc[start:start + 2048]
        indices = valid_rows[start:start + len(batch)]
        predictions, scores, confidence = model.predict_sentiment(batch)
        result.loc[indices, SENTIMENT] = [SENTIMENT_LABELS[I2S[value]] for value in predictions]
        result.loc[indices, SCORE] = np.round(scores, 4)
        rounded_confidence = np.round(confidence, 4)
        result.loc[indices, CONFIDENCE] = rounded_confidence
        result.loc[indices, REVIEW] = np.where(rounded_confidence < REVIEW_THRESHOLD, "建议复核", "")
        aspects = batch.map(predict_aspects)
        result.loc[indices, ASPECT] = aspects.map(lambda values: " | ".join(values)).to_numpy()
        result.loc[indices, ASPECT_SENTIMENT] = aspects.map(
            lambda values: " | ".join(SENTIMENT_LABELS[value] for value in values.values())
        ).to_numpy()
        if on_progress is not None:
            on_progress(start + len(batch), len(valid_rows))
    return result


def aspect_mentions(rows):
    """保留原评论的行索引，将方面和对应情感展开成行。"""
    mentions = rows.loc[rows[ASPECT].ne(""), [ASPECT, ASPECT_SENTIMENT]]
    return mentions.apply(lambda column: column.str.split(" | ", regex=False)).explode(list(mentions.columns))


def summarize_aspects(mentions):
    # mentions 保留了原评论行索引（一条评论多个方面时索引重复），
    # pandas 3 的 crosstab 遇到重复索引会报 "cannot reindex on an axis with duplicate labels"，
    # 计数不需要索引，这里丢掉再交叉统计。
    flat = mentions.reset_index(drop=True)
    counts = pd.crosstab(flat[ASPECT], flat[ASPECT_SENTIMENT])
    counts = counts.reindex(columns=SENTIMENT_LABELS.values(), fill_value=0)
    counts.insert(0, "提及数", counts.sum(axis=1))
    counts["负面占比"] = counts["负面"] / counts["提及数"]
    return counts.sort_values(["负面", "提及数"], ascending=False)


def filter_comments(rows, original_text, mentions, *, keyword, sentiment, aspect,
                    aspect_sentiment, sort_column):
    if sentiment == SKIPPED:
        rows = rows[rows[STATUS].ne(ANALYZED)]
    elif sentiment != ALL:
        rows = rows[rows[SENTIMENT].eq(sentiment)]
    if aspect != ALL:
        mentions = mentions[mentions[ASPECT].eq(aspect)]
    if aspect_sentiment != ALL:
        mentions = mentions[mentions[ASPECT_SENTIMENT].eq(aspect_sentiment)]
    if aspect != ALL or aspect_sentiment != ALL:
        rows = rows[rows.index.isin(mentions.index)]
    if keyword:
        matches = original_text.loc[rows.index].str.contains(keyword, case=False, regex=False, na=False)
        rows = rows[matches]
    if sort_column is not None:
        rows = rows.sort_values(sort_column, kind="stable", na_position="last")
    return rows


def _spreadsheet_text(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def results_csv(original, results):
    original = original.rename(columns=_spreadsheet_text)
    result_names = {}
    used_names = set(original.columns)
    for name in results.columns:
        export_name = f"分析_{name}"
        while export_name in used_names:
            export_name = f"分析_{export_name}"
        used_names.add(export_name)
        result_names[name] = export_name
    safe_original = original.apply(lambda column: column.map(_spreadsheet_text))
    exported = pd.concat([
        safe_original.reset_index(drop=True),
        results.rename(columns=result_names).reset_index(drop=True),
    ], axis=1)
    return exported.to_csv(index=False).encode("utf-8-sig")
