import json, time, statistics
from sentence_transformers import CrossEncoder
from src.reranking.reranker import Reranker

RES = "docs/results/dev_retrieval_m4_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/dev/questions_dev.jsonl"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire(QS)}
res = lire(RES)

def rang(q, passages):
    gold = {(g["doc_id"], int(g["page"])) for g in q["gold_pages"]}
    for i, p in enumerate(passages, 1):
        if (p["source_id"], int(p["page"])) in gold:
            return i
    return None

r = Reranker()
for L in (512, 256):
    r.model = CrossEncoder("BAAI/bge-reranker-v2-m3", max_length=L)
    r.rerank("test", [dict(p) for p in res[0]["results"]])  # chauffe
    t, n, h, m = [], 0, 0, 0.0
    for l in res:
        q = qs[l["question_id"]]
        t0 = time.perf_counter()
        out = r.rerank(q["question"], [dict(p) for p in l["results"]])
        t.append((time.perf_counter() - t0) * 1000)
        if q["answerable"]:
            k = rang(q, out); n += 1; h += (k == 1); m += 1 / k if k else 0
    t.sort()
    print(f"max_length={L} : Hit@1={h/n:.3f}  MRR={m/n:.3f}  p50={statistics.median(t):.0f} ms  p95={t[int(0.95*len(t))-1]:.0f} ms")
