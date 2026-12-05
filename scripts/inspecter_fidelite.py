import json
from src.reranking.fidelite import VerificateurFidelite

FAIBLES = {"DEV006", "DEV009", "DEV010", "DEV014", "DEV017"}
OUT = "docs/results/reranking/fidelite_faibles.json"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire("data/evaluation/dev/questions_dev.jsonl")}
rr = lire("docs/results/reranking/bge-reranker-v2-m3__cs300/resultats_rerank.jsonl")
v = VerificateurFidelite()
sortie = []
for l in rr:
    if l["question_id"] not in FAIBLES:
        continue
    q = qs[l["question_id"]]
    passages = [p["text"] for p in l["results"][:3]]
    res = v.verifier(q["reference_answer"], passages)
    sortie.append({"qid": q["qid"], "langue": q["language"], "question": q["question"],
                   "reponse": q["reference_answer"], "resultat": res, "passages": passages})
    print("=" * 60)
    print(q["qid"], q["language"], "| Q :", q["question"])
    print("REPONSE :", q["reference_answer"])
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str)[:1500])
    print("PASSAGE 1 :", passages[0][:400])
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(sortie, f, ensure_ascii=False, indent=1, default=str)
