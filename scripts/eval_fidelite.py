import json
from collections import defaultdict
from src.reranking.fidelite import VerificateurFidelite

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire("data/evaluation/dev/questions_dev.jsonl")}
rr = lire("docs/results/reranking/bge-reranker-v2-m3__cs300/resultats_rerank.jsonl")
v = VerificateurFidelite()
par_langue = defaultdict(list)
for l in rr:
    q = qs[l["question_id"]]
    if not q["answerable"]:
        continue
    passages = [p["text"] for p in l["results"][:3]]
    c = v.verifier(q["reference_answer"], passages)["confiance"]
    par_langue[q["language"]].append(c)
    print(q["qid"], q["language"], round(c, 3))
for lg, cs in par_langue.items():
    print(lg, "confiance moyenne", round(sum(cs) / len(cs), 3))
