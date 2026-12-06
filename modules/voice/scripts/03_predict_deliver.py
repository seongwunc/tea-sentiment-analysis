"""按交叉验证结果选组合，预测全部有效文档，按契约 v1.1 写出 modules/voice/output/
  文档情感：TF-IDF+LR（只用奶茶）——CV 情感 macro-F1 最高
  方面 + 方面情感：词典法——CV 方面检测 F1、方面情感 macro-F1 最高；营销/品牌只能用词典
  方面只对 text_len >= 5 的文档输出（dataset/README 建议）
用法：python 03_predict_deliver.py <data_dir> <out_dir> <deliver_dir>"""
import sys, os, json, numpy as np, pandas as pd
from datetime import datetime
sys.path.insert(0, os.path.dirname(__file__))
from lexicon_v2 import ASPECTS, ASPECT_WORDS
import importlib.util
spec = importlib.util.spec_from_file_location("bm", os.path.join(os.path.dirname(__file__), "02_benchmark_v2.py"))
bm = importlib.util.module_from_spec(spec); sys.argv_backup = sys.argv; spec.loader.exec_module(bm)

DATA, OUT, DLV = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(f"{DLV}/assets", exist_ok=True)
docs = pd.read_csv(f"{DATA}/docs_slim.csv.gz", dtype=str, keep_default_na=False)
valid = docs[(docs.is_low_info == "0") & (docs.is_dup_text == "0")].copy()
lab = pd.read_csv(f"{OUT}/labels_v2.csv"); lab["text"] = lab.text.astype(str)

model = bm.TfidfModel().fit(lab.text, lab.sentiment_gold.map(bm.S2I), lab)
s, score, conf, _ = model.predict(valid.text_clean.astype(str))
valid["sentiment"] = pd.Series(s, index=valid.index).map(bm.I2S)
valid["sentiment_score"] = np.round(score, 3); valid["confidence"] = np.round(conf, 3)

asp_txt, asp_sent = [], []
for t, n in zip(valid.text_clean, valid.text_len.astype(int)):
    if n < 5: asp_txt.append(""); asp_sent.append(""); continue
    _, a = bm.lexicon_predict(t)
    hit = [k for k in ASPECTS if a[k] != -2]
    asp_txt.append("|".join(hit)); asp_sent.append("|".join(bm.I2S[a[k]] for k in hit))
valid["aspects"] = asp_txt; valid["aspect_sentiments"] = asp_sent; valid["is_analyzed"] = 1
cols = ["doc_id", "sentiment", "sentiment_score", "confidence", "aspects", "aspect_sentiments", "is_analyzed"]
valid[cols].to_csv(f"{DLV}/doc_sentiment.csv", index=False, encoding="utf-8-sig")
valid[cols + ["brand_primary", "month", "date", "doc_type", "is_official", "brand_attribution", "likes", "text_clean"]] \
    .to_csv(f"{OUT}/doc_sentiment_joined.csv.gz", index=False, compression="gzip")

lexdf = pd.DataFrame({"aspect": ASPECTS, "keywords": ["|".join(ASPECT_WORDS[a]) for a in ASPECTS],
                      "notes": ["词典法方面检测（子句级），CV 检测 F1 见 benchmark.json" if a not in ("营销", "品牌")
                                else "无标注，仅词典，未评估" for a in ASPECTS]})
lexdf.to_csv(f"{DLV}/aspect_lexicon.csv", index=False, encoding="utf-8-sig")

cv = pd.read_csv(f"{OUT}/cv_summary.csv", header=[0, 1], index_col=0)
def m(method, col): return round(float(cv.loc[method, (col, "mean")]), 3)
def sd(method, col): return round(float(cv.loc[method, (col, "std")]), 3)
TF, LX = "TF-IDF+LR（只用奶茶）", "词典 + 方面词"
dist = lab.sentiment_gold.value_counts().to_dict()
bench = {
    "task": "文档级情感三分类 + 方面检测（临时：Claude 预标注映射，未经人工校对）",
    "sample_size": int(len(lab)),
    "label_source": "claude_prelabel_v1_mapped（不是 sentiment_pool_1000 的人工标注）",
    "eval_protocol": "5 折分层交叉验证，种子 42，报告均值 ± 标准差",
    "label_distribution": {k: int(v) for k, v in dist.items()},
    "metrics": {"accuracy": m(TF, "情感准确率"), "macro_f1": m(TF, "情感macroF1"),
                "macro_f1_std": sd(TF, "情感macroF1"),
                "aspect_detection_f1": m(LX, "方面检测F1(7类)"), "aspect_sentiment_macro_f1": m(LX, "方面情感macroF1")},
    "baselines": [
        {"name": "多数类（全猜 neu）", "accuracy": round(dist.get("neu", 0) / len(lab), 3), "macro_f1": 0.271},
        {"name": "SnowNLP（0.4/0.6）", "accuracy": m("SnowNLP（0.4/0.6）", "情感准确率"), "macro_f1": m("SnowNLP（0.4/0.6）", "情感macroF1")},
        {"name": "词典 + 方面词", "accuracy": m(LX, "情感准确率"), "macro_f1": m(LX, "情感macroF1")},
        {"name": "TF-IDF+LR（ASAP + 奶茶）", "accuracy": m("TF-IDF+LR（ASAP + 奶茶）", "情感准确率"),
         "macro_f1": m("TF-IDF+LR（ASAP + 奶茶）", "情感macroF1")}],
    "notes": "金标准为临时预标注；正式结果待 sentiment_pool_1000 人工标注后重跑。BERT 需在 Colab/Kaggle 运行。"
}
json.dump(bench, open(f"{DLV}/benchmark.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
summary = {
    "module": "voice", "owner": "B", "status": "partial",
    "updated_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), "data_version": "1.0.0",
    "rows": int(len(valid)),
    "coverage": {"analyzed_docs": int(len(valid)), "valid_docs": 67640, "ratio": round(len(valid) / 67640, 4),
                 "skipped_docs": 0, "aspect_docs": int((valid.aspects != "").sum()),
                 "aspect_note": "方面只对 text_len>=5 的文档输出"},
    "metrics": {"macro_f1": bench["metrics"]["macro_f1"], "accuracy": bench["metrics"]["accuracy"]},
    "notes": "文档情感=TF-IDF+LR，方面=词典法（按 5 折 CV 选择）。标注为临时预标注，status=partial；人工标注完成后重跑并改为 ready。"
}
json.dump(summary, open(f"{DLV}/summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(valid.sentiment.value_counts(normalize=True).round(3).to_dict())
print("有方面的文档", (valid.aspects != "").mean().round(3))
