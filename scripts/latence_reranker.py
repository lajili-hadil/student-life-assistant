import json, time, statistics
from src.reranking.reranker import Reranker

RES = "docs/results/dev_retrieval_m4_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/dev/questions_dev.jsonl"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire(QS)}
res = lire(RES)
r = Reranker()
r.rerank("test", [dict(p) for p in res[0]["results"]])  # chauffe

for k in (6, 20):
    t = []
    for l in res:
        ps = l["results"]
        ps = (ps * (k // len(ps) + 1))[:k]
        for _ in range(3):
            t0 = time.perf_counter()
            r.rerank(qs[l["question_id"]]["question"], [dict(p) for p in ps])
            t.append((time.perf_counter() - t0) * 1000)
    t.sort()
    p95 = t[int(0.95 * len(t)) - 1]
    print(f"{k} passages : p50={statistics.median(t):.0f} ms  p95={p95:.0f} ms  (n={len(t)})")
