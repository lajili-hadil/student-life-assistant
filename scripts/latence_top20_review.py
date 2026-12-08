import json, time, statistics
from src.reranking.reranker import Reranker

RES = "docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
qs = {}
with open("data/evaluation/dev/questions_dev.jsonl", encoding="utf-8") as f:
    for l in f:
        if l.strip():
            q = json.loads(l); qs[q["qid"]] = q["question"]
with open(RES, encoding="utf-8") as f:
    lignes = [json.loads(l) for l in f if l.strip()]
r = Reranker()
l0 = lignes[0]
r.rerank(qs[l0["question_id"]], [dict(p) for p in l0["results"]])
temps = []
for l in lignes:
    t = time.perf_counter()
    r.rerank(qs[l["question_id"]], [dict(p) for p in l["results"][:20]])
    temps.append((time.perf_counter() - t) * 1000)
temps.sort()
p95 = temps[min(len(temps) - 1, int(0.95 * len(temps)))]
print(f"{len(temps)} questions, {len(l0['results'])} passages : p50={statistics.median(temps):.0f} ms  p95={p95:.0f} ms")
