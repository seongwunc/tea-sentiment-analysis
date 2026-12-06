"""把 v1 的预标注（Claude，未经人工校对）映射到契约 v1.1 的标签体系 -> labels_v2.csv
  整体：1→pos，0→neu，-1→neg，-2（无观点）→neu（新规则：纯信息/提问/无倾向都是 neu）
  方面：按 V1_TO_V2 合并，合并后极性取已提及子方面的均值符号
只保留在 documents.csv 有效文档（is_low_info=0, is_dup_text=0）里的 doc_id，文本改用 text_clean。
注意：这是临时训练/评估数据；正式评估必须用组员在 sentiment_pool_1000.csv 上的人工标注。
用法：python 01_labels_v2.py <v1_labeled.csv> <docs_slim.csv.gz> <out_dir>"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from lexicon_v2 import V1_TO_V2, TRAINABLE

v1 = pd.read_csv(sys.argv[1]); docs = pd.read_csv(sys.argv[2], dtype=str, keep_default_na=False)
valid = docs[(docs.is_low_info == "0") & (docs.is_dup_text == "0")].set_index("doc_id")
v1 = v1[v1.unit_id.isin(valid.index)].copy()
out = pd.DataFrame({"doc_id": v1.unit_id.values})
out["text"] = valid.loc[v1.unit_id, "text_clean"].values
out["brand_primary"] = valid.loc[v1.unit_id, "brand_primary"].values
out["sentiment_gold"] = v1["整体"].map({1: "pos", 0: "neu", -1: "neg", -2: "neu"}).values
for a2 in TRAINABLE:
    subs = [a1 for a1, t in V1_TO_V2.items() if t == a2]
    m = v1[subs].replace(-2, np.nan).mean(axis=1)
    out[a2] = np.where(m.isna(), -2, np.sign(m)).astype(int)
out["label_source"] = "claude_prelabel_v1_mapped"
out.to_csv(f"{sys.argv[3]}/labels_v2.csv", index=False, encoding="utf-8-sig")
print("可用标注", len(out)); print(out.sentiment_gold.value_counts().to_dict())
print("各方面已提及数", {a: int((out[a] != -2).sum()) for a in TRAINABLE})
