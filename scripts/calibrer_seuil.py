import json, os
from src.reranking.reranker import Reranker

RES = "docs/results/calibration_retrieval_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
OUT = "docs/results/reranking/calibration_v1_r2_PROVISOIRE"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire(QS)}
r = Reranker()
pts = []
for l in lire(RES):
    q = qs[l["question_id"]]
    top = r.rerank(q["question"], [dict(p) for p in l["results"]])[0]["score_rerank"]
    pts.append({"qid": q["qid"], "lang": q["language"], "refus": not q["answerable"], "score": top})
    print(q["qid"], "REFUS " if not q["answerable"] else "reponse", round(top, 4))

def courbe(sous):
    n_ref = sum(p["refus"] for p in sous)
    lignes = []
    for t in sorted({p["score"] for p in sous} | {1.01}):
        refuse = [p for p in sous if p["score"] < t]
        vp = sum(p["refus"] for p in refuse)
        prec = vp / len(refuse) if refuse else 1.0
        rap = vp / n_ref if n_ref else 0.0
        lignes.append({"seuil": t, "precision": prec, "rappel": rap})
    ok = [x for x in lignes if x["rappel"] >= 0.8]
    best = max(ok, key=lambda x: (x["precision"], -x["seuil"])) if ok else None
    return lignes, best

os.makedirs(OUT, exist_ok=True)
bilan = {"statut": "PROVISOIRE (approved_for_calibration=false)", "points": pts}
for nom in ["TOUT", "fr", "en", "ar"]:
    sous = pts if nom == "TOUT" else [p for p in pts if p["lang"] == nom]
    lignes, best = courbe(sous)
    bilan[nom] = {"courbe": lignes, "seuil_retenu": best}
    print(f"{nom:4} seuil={best['seuil']:.4f}  precision={best['precision']:.2f}  rappel={best['rappel']:.2f}")
json.dump(bilan, open(f"{OUT}/calibration.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
