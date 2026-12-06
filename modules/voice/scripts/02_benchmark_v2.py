"""模块一 v2 方法对比（5 折交叉验证，按 sentiment 分层，种子 42）。
任务：文档级情感三分类（pos/neu/neg） + 方面检测（9 类，可训练的 7 类有标注） + 方面情感。
方法：SnowNLP / 词典 / TF-IDF+LR（只用奶茶）/ TF-IDF+LR（ASAP + 奶茶）。
BERT 版本见 06_bert_colab.py（需 GPU + HuggingFace）。
用法：python 02_benchmark_v2.py <data_dir> <out_dir>"""
import sys, os, re, json, numpy as np, pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, accuracy_score, precision_recall_fscore_support
from scipy.sparse import vstack
from snownlp import SnowNLP
sys.path.insert(0, os.path.dirname(__file__))
from lexicon_v2 import (ASPECTS, ASPECT_WORDS, TRAINABLE, POS_WORDS, NEG_WORDS, NEUTRAL_HINTS,
                        NEGATIONS, QUESTION_MARKS)

DATA, OUT = sys.argv[1], sys.argv[2]  # 被 03 导入时同样取前两个参数
S2I = {"pos": 1, "neu": 0, "neg": -1}; I2S = {v: k for k, v in S2I.items()}
ASAP_MAP = {"口味": ["Food#Taste"], "价格": ["Price#Level", "Price#Cost_effective", "Price#Discount"],
            "包装": ["Food#Appearance"], "服务": ["Service#Hospitality", "Service#Timely"],
            "门店": ["Service#Queue", "Location#Easy_to_find", "Location#Transportation",
                    "Ambience#Decoration", "Ambience#Noise", "Ambience#Space"],
            "其他": ["Ambience#Sanitary"]}

# ---------------- 词典法 ----------------
POS = sorted(POS_WORDS, key=len, reverse=True); NEG = sorted(NEG_WORDS, key=len, reverse=True)
def clause_score(c):
    score, hit, used = 0, False, [False] * len(c)
    for words, sgn in ((NEG, -1), (POS, 1)):
        for w in words:
            for m in re.finditer(re.escape(w), c, flags=re.I):
                if any(used[m.start():m.end()]): continue
                for k in range(m.start(), m.end()): used[k] = True
                s = sgn
                if any(n in c[max(0, m.start() - 3):m.start()] for n in NEGATIONS) and not w.startswith(("不", "没")): s = -s
                score += s; hit = True
    return score, hit
def lexicon_predict(text):
    t = str(text); asp = {a: -2 for a in ASPECTS}; total = 0
    is_q = any(q in t for q in QUESTION_MARKS) and not re.search(r"[!！]", t)
    for c in re.split(r"[,，。！!？?；;~～\s]+", t):
        if not c: continue
        s, hit = clause_score(c); total += s
        for a in ASPECTS:
            if any(w in c for w in ASPECT_WORDS[a]):
                lab = (1 if s > 0 else -1 if s < 0 else 0) if hit else 0
                if asp[a] == -2 or lab != 0: asp[a] = lab
    sent = 0 if is_q else (1 if total > 0 else -1 if total < 0 else 0)
    return sent, asp

# ---------------- TF-IDF + LR ----------------
def load_asap(n=6000, seed=42):
    a = pd.read_csv(f"{DATA}/asap_train.csv").sample(n, random_state=seed)
    out = pd.DataFrame({"text": a.review.str.slice(0, 300)})
    for ours, subs in ASAP_MAP.items():
        m = a[subs].replace(-2, np.nan).mean(axis=1)
        out[ours] = np.where(m.isna(), -2, np.sign(m)).astype(int)
    out["sent"] = np.select([a.star <= 2, a.star == 3], [-1, 0], 1)
    return out

class TfidfModel:
    def __init__(self, asap=None, w=5, C=2.0):
        self.asap, self.w, self.C = asap, w, C
    def fit(self, texts, sent, asp_df):
        corpus = list(texts) + (list(self.asap.text) if self.asap is not None else [])
        self.vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 3), min_df=2, max_features=100000, sublinear_tf=True).fit(corpus)
        X = self.vec.transform(texts); Xa = self.vec.transform(self.asap.text) if self.asap is not None else None
        def fit_one(y, asap_col):
            if Xa is not None and asap_col is not None:
                XX = vstack([Xa, X]); yy = np.r_[self.asap[asap_col].values, y]
                sw = np.r_[np.ones(Xa.shape[0]), np.full(X.shape[0], self.w)]
            else: XX, yy, sw = X, y, None
            if len(set(yy)) < 2: return ("const", yy[0])
            return LogisticRegression(C=self.C, max_iter=3000, class_weight="balanced").fit(XX, yy, sample_weight=sw)
        self.m_sent = fit_one(np.asarray(sent), "sent")
        self.m_asp = {a: fit_one(asp_df[a].values, a if a in ASAP_MAP else None) for a in TRAINABLE}
        return self
    @staticmethod
    def _pred(m, X):
        if isinstance(m, tuple): return np.full(X.shape[0], m[1]), np.ones(X.shape[0])
        return m.predict(X), m.predict_proba(X).max(axis=1)
    def predict(self, texts):
        X = self.vec.transform(texts)
        s, sconf = self._pred(self.m_sent, X)
        if not isinstance(self.m_sent, tuple):
            P = self.m_sent.predict_proba(X); cls = list(self.m_sent.classes_)
            score = P[:, cls.index(1)] - P[:, cls.index(-1)]
        else: score = s.astype(float)
        asp = {a: self._pred(self.m_asp[a], X)[0] for a in TRAINABLE}
        return s, score, sconf, asp

# ---------------- 评估 ----------------
def evaluate(gold, sent_pred, asp_pred):
    g = gold.sentiment_gold.map(S2I).values
    r = {"情感准确率": accuracy_score(g, sent_pred),
         "情感macroF1": f1_score(g, sent_pred, labels=[1, 0, -1], average="macro", zero_division=0)}
    gm = np.concatenate([(gold[a].values != -2) for a in TRAINABLE])
    pm = np.concatenate([(np.asarray(asp_pred[a]) != -2) for a in TRAINABLE])
    r["方面检测F1(7类)"] = f1_score(gm, pm, zero_division=0)
    ga = np.concatenate([gold[a].values for a in TRAINABLE]); pa = np.concatenate([np.asarray(asp_pred[a]) for a in TRAINABLE])
    r["方面情感macroF1"] = f1_score(ga[gm], pa[gm], labels=[1, 0, -1], average="macro", zero_division=0)
    for a in TRAINABLE:
        r[f"检测F1_{a}"] = f1_score(gold[a].values != -2, np.asarray(asp_pred[a]) != -2, zero_division=0)
    return r

if __name__ == "__main__" and len(sys.argv) == 3 and not sys.argv[0].endswith("03_predict_deliver.py"):
    lab = pd.read_csv(f"{OUT}/labels_v2.csv"); lab["text"] = lab.text.astype(str)
    lab["snow"] = lab.text.map(lambda t: SnowNLP(t).sentiments)
    lex = [lexicon_predict(t) for t in lab.text]
    lab["lex_sent"] = [x[0] for x in lex]
    for a in ASPECTS: lab[f"lex_{a}"] = [x[1][a] for x in lex]
    asap = load_asap()
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows, oof = [], {k: pd.Series(index=lab.index, dtype=float) for k in ["milk", "asap"]}
    for fold, (tr, te) in enumerate(skf.split(lab, lab.sentiment_gold)):
        T, E = lab.iloc[tr], lab.iloc[te]
        sn = np.where(E.snow < 0.4, -1, np.where(E.snow > 0.6, 1, 0))
        rows.append({"方法": "SnowNLP（0.4/0.6）", "fold": fold, **{k: v for k, v in evaluate(E, sn, {a: np.full(len(E), -2) for a in TRAINABLE}).items() if k.startswith("情感")}})
        rows.append({"方法": "词典 + 方面词", "fold": fold, **evaluate(E, E.lex_sent.values, {a: E[f"lex_{a}"].values for a in TRAINABLE})})
        for name, model in (("TF-IDF+LR（只用奶茶）", TfidfModel()), ("TF-IDF+LR（ASAP + 奶茶）", TfidfModel(asap=asap))):
            model.fit(T.text, T.sentiment_gold.map(S2I), T)
            s, score, conf, asp = model.predict(E.text)
            rows.append({"方法": name, "fold": fold, **evaluate(E, s, asp)})
        print("fold", fold, "done")
    cv = pd.DataFrame(rows); cv.to_csv(f"{OUT}/cv_folds.csv", index=False, encoding="utf-8-sig")
    order = ["SnowNLP（0.4/0.6）", "词典 + 方面词", "TF-IDF+LR（只用奶茶）", "TF-IDF+LR（ASAP + 奶茶）"]
    agg = cv.drop(columns="fold").groupby("方法").agg(["mean", "std"]).loc[order]
    agg.round(3).to_csv(f"{OUT}/cv_summary.csv", encoding="utf-8-sig")
    main_cols = ["情感准确率", "情感macroF1", "方面检测F1(7类)", "方面情感macroF1"]
    print(agg[main_cols].round(3).to_string())
    print(agg[[c for c in agg.columns.levels[0] if c.startswith("检测F1_")]].xs("mean", axis=1, level=1).round(2).to_string())
    # 多数类基线
    maj = (lab.sentiment_gold == "neu").mean()
    print("多数类（全猜 neu）准确率", round(maj, 3), " macroF1", round(f1_score(lab.sentiment_gold, ["neu"] * len(lab), average="macro"), 3))
