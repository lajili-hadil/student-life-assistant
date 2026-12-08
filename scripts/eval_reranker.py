import json, time, statistics, os
from collections import defaultdict
from src.reranking.reranker import Reranker

RES = "docs/results/dev_retrieval_m4_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/dev/questions_dev.jsonl"
OUT = "docs/results/reranking/bge-reranker-v2-m3__cs300"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

questions = {q["qid"]: q for q in lire(QS)}
resultats = lire(RES)

def rang(q, passages):
    gold = {(g["doc_id"], int(g["page"])) for g in q["gold_pages"]}
    for i, p in enumerate(passages, 1):
        if (p["source_id"], int(p["page"])) in gold:
            return i
    return None

r = Reranker()
stats = defaultdict(lambda: {"n": 0, "hit1_av": 0, "hit1_ap": 0, "mrr_av": 0.0, "mrr_ap": 0.0})
latences, sortie = [], []

for ligne in resultats:
    q = questions[ligne["question_id"]]
    t0 = time.perf_counter()
    reordonnes = r.rerank(q["question"], [dict(p) for p in ligne["results"]])
    latences.append((time.perf_counter() - t0) * 1000)
    sortie.append({"question_id": q["qid"], "answerable": q["answerable"],
                   "top_score_rerank": reordonnes[0]["score_rerank"], "results": reordonnes})
    if not q["answerable"]:
        continue
    av, ap = rang(q, ligne["results"]), rang(q, reordonnes)
    for cle in ("all", q["language"]):
        s = stats[cle]
        s["n"] += 1
        s["hit1_av"] += av == 1
        s["hit1_ap"] += ap == 1
        s["mrr_av"] += 1 / av if av else 0
        s["mrr_ap"] += 1 / ap if ap else 0

os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/resultats_rerank.jsonl", "w", encoding="utf-8") as f:
    for s in sortie:
        f.write(json.dumps(s, ensure_ascii=False) + "\n")

print("langue | n | Hit@1 avant -> après | MRR avant -> après")
for cle, s in stats.items():
    n = s["n"]
    print(f"{cle} | {n} | {s['hit1_av']/n:.3f} -> {s['hit1_ap']/n:.3f} | {s['mrr_av']/n:.3f} -> {s['mrr_ap']/n:.3f}")
lat = sorted(latences)
print(f"Latence par question : moyenne {statistics.mean(lat):.0f} ms, p95 {lat[int(0.95*len(lat))-1]:.0f} ms")
