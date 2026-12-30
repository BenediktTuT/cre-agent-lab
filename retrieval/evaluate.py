"""Grade retrieval: is the right passage in the top 3, and does it keep quiet when the docs have no answer?"""
import json
from pathlib import Path

import numpy as np

from search import MIN_COVERAGE, load

HERE = Path(__file__).resolve().parent


def hits(index, qs, method, k):
    out = []
    for q in qs:
        top = np.argsort(-index.scores(q["question"], method), kind="stable")[:k]
        out.append(bool({index.passages[i]["id"] for i in top} & set(q["passages"])))
    return float(np.mean(out))


def graded(index, qs, method, cut):
    """Right = answerable and the passage came back, or unanswerable and nothing came back."""
    right = {"answerable": [], "no answer": []}
    for q in qs:
        r = index.search(q["question"], method=method, min_coverage=cut)
        got = {p["id"] for p in r["passages"]}
        if q["passages"]:
            right["answerable"].append(bool(got & set(q["passages"])))
        else:
            right["no answer"].append(not r["found"])
    return right


if __name__ == "__main__":
    index, qs = load(), json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    dev, test = ([q for q in qs if q["split"] == s] for s in ("dev", "test"))
    cuts = np.round(np.arange(0, 0.91, 0.02), 2)
    # both kinds of question count the same, or it would never pay to abstain
    value = lambda c: np.mean([np.mean(v) for v in graded(index, dev, "bm25", c).values()])
    vals = np.array([value(c) for c in cuts])
    best = cuts[vals >= vals.max() - 1e-9]
    print(f"dev picks a cut between {best.min()} and {best.max()}, in use: {MIN_COVERAGE}")
    res = {"passages": len(index.passages), "dev": len(dev), "test": len(test), "methods": {}}
    answerable = [q for q in test if q["passages"]]
    for m in ("bm25", "latent", "fused"):
        res["methods"][m] = {"top1": round(hits(index, answerable, m, 1), 3), "top3": round(hits(index, answerable, m, 3), 3)}
        print(f"{m:<8} right passage first {res['methods'][m]['top1']:.0%}, in top 3 {res['methods'][m]['top3']:.0%}")
    for name, cut in (("never abstains", 0.0), ("abstains", MIN_COVERAGE)):
        g = graded(index, test, "bm25", cut)
        res[name] = {k: f"{sum(v)}/{len(v)}" for k, v in g.items()}
        print(name, res[name])
    (HERE / "results.json").write_text(json.dumps(res, indent=2) + "\n")
