import json
from collections import defaultdict
from statistics import mean
from sentence_transformers import CrossEncoder
from src.evaluation.m4_eval import retrieval_metrics
from src.reranking.reranker import Reranker

RES = "docs/results/dev_retrieval_m4_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/dev/questions_dev.jsonl"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire(QS)}
res = [l for l in lire(RES) if qs[l["question_id"]]["answerable"]]

def evaluer(nom, fn):
    s = defaultdict(list)
    for l in res:
        q = qs[l["question_id"]]
        out = fn(q["question"], [dict(p) for p in l["results"]])
        items = [{"doc_id": p["source_id"], "page": int(p["page"])} for p in out]
        gold = [{"doc_id": g["doc_id"], "page": int(g["page"])} for g in q["gold_pages"]]
        m = retrieval_metrics(items, gold)
        s[q["language"]].append(m); s["TOUT"].append(m)
    for lg, ms in sorted(s.items()):
        print(f"{nom:9} {lg:5} nDCG@5={mean(x['ndcg@5'] for x in ms):.3f}  R@5={mean(x['recall@5'] for x in ms):.3f}  MRR={mean(x['mrr@10'] for x in ms):.3f}")

evaluer("sans", lambda q, p: p)
r = Reranker()
r.model = CrossEncoder("BAAI/bge-reranker-v2-m3", max_length=512)
evaluer("base512", r.rerank)
r.model = CrossEncoder("BAAI/bge-reranker-v2-m3", max_length=256)
evaluer("base256", r.rerank)
f512 = Reranker("models/reranker_ft_final")
f512.model = CrossEncoder("models/reranker_ft_final", max_length=512)
evaluer("affine512", f512.rerank)
f256 = Reranker("models/reranker_ft_final")
f256.model = CrossEncoder("models/reranker_ft_final", max_length=256)
evaluer("affine256", f256.rerank)
