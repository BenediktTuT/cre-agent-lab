"""Passage search: BM25, latent vectors from an SVD, and both fused. Abstains when the best passage is a poor match."""
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STOP = set("a an and are as at be by can do does for from how i in is it its many me much of on or s so t that the their "
           "there they this to was were what when which who why will with without you".split())
MIN_COVERAGE = 0.3   # picked on the dev questions, see evaluate.py


def words(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace(",", "")):
        if w in STOP:
            continue
        for end in ("ings", "ing", "ies", "ed", "es", "s"):   # crude stemming, enough to join sale and sales
            if w.endswith(end) and len(w) - len(end) >= 3:
                w = w[:-len(end)] + ("y" if end == "ies" else "")
                break
        out.append(w[:-1] if w.endswith("e") and len(w) > 3 else w)
    return out


class Index:
    def __init__(self, passages, dims=20, k1=1.2, b=0.75):
        self.passages = passages
        docs = [Counter(words(" ".join([p["title"], p["heading"], p["heading"], p["text"]]))) for p in passages]
        self.vocab = {w: i for i, w in enumerate(sorted(set().union(*docs)))}
        tf = np.zeros((len(docs), len(self.vocab)))
        for i, d in enumerate(docs):
            for w, n in d.items():
                tf[i, self.vocab[w]] = n
        df, size = (tf > 0).sum(0), tf.sum(1, keepdims=True)
        self.idf = np.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
        self.unseen = float(np.log(1 + (len(docs) + 0.5) / 0.5))
        self.has = tf > 0
        self.bm25 = self.idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * size / size.mean()))
        weighted = np.log1p(tf) * self.idf
        weighted /= np.linalg.norm(weighted, axis=1, keepdims=True)
        U, S, self.Vt = np.linalg.svd(weighted, full_matrices=False)
        self.Vt = self.Vt[:dims]
        self.latent = U[:, :dims] * S[:dims]
        self.latent /= np.linalg.norm(self.latent, axis=1, keepdims=True)

    def scores(self, question, method="fused"):
        q = np.zeros(len(self.vocab))
        for w in words(question):
            if w in self.vocab:
                q[self.vocab[w]] += 1
        if method == "bm25":
            return self.bm25 @ q
        if method == "latent":
            v = self.Vt @ (np.log1p(q) * self.idf)
            return self.latent @ v / (np.linalg.norm(v) + 1e-12)
        ranks = [np.argsort(np.argsort(-self.scores(question, m))) for m in ("bm25", "latent")]
        return sum(1 / (60 + r) for r in ranks)   # reciprocal rank fusion

    def coverage(self, question, i):
        """Share of the question's word weight found in passage i. Words no passage has weigh the most."""
        ws = set(words(question))
        weight = {w: self.idf[self.vocab[w]] if w in self.vocab else self.unseen for w in ws}
        found = sum(v for w, v in weight.items() if w in self.vocab and self.has[i, self.vocab[w]])
        return found / (sum(weight.values()) or 1)

    def search(self, question, k=3, method="bm25", min_coverage=MIN_COVERAGE):
        s = self.scores(question, method)
        top = [int(i) for i in np.argsort(-s, kind="stable")[:k]]
        best = max((self.coverage(question, i) for i in top), default=0)
        if best < min_coverage:
            return {"found": False, "reason": "nothing in the docs matches this well enough", "passages": []}
        return {"found": True, "passages": [{"id": self.passages[i]["id"], "text": self.passages[i]["text"]} for i in top]}


def load():
    return Index(json.loads((HERE / "passages.json").read_text(encoding="utf-8")))
