import json
from collections import defaultdict
from src.reranking.reranker import Reranker

RES = "docs/results/dev_retrieval_m4_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/dev/questions_dev.jsonl"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire(QS)}
res = [l for l in lire(RES) if qs[l["question_id"]]["answerable"]]

def rang(q, passages):
    gold = {(g["doc_id"], int(g["page"])) for g in q["gold_pages"]}
    for i, p in enumerate(passages, 1):
        if (p["source_id"], int(p["page"])) in gold:
            return i
    return None

def evaluer(nom, fn):
    s = defaultdict(lambda: [0, 0, 0.0])
    for l in res:
        q = qs[l["question_id"]]
        r = rang(q, fn(q["question"], [dict(p) for p in l["results"]]))
        for lg in (q["language"], "TOUT"):
            s[lg][0] += 1
            s[lg][1] += (r == 1)
            s[lg][2] += 1 / r if r else 0
    for lg, (n, h, m) in sorted(s.items()):
        print(f"{nom:10} {lg:5} n={n:2}  Hit@1={h/n:.3f}  MRR={m/n:.3f}")

evaluer("sans", lambda q, p: p)
base = Reranker()
evaluer("base", base.rerank)
ft = Reranker("models/reranker_ft_pilote")
evaluer("affine", ft.rerank)
