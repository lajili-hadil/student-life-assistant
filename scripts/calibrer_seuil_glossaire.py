import json, os
from src.reranking.reranker import Reranker

RES = "docs/results/calibration_retrieval_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
SC = "docs/results/reranking/calibration_v1_r2_PROVISOIRE_nllb/scores.jsonl"
OUT = "docs/results/reranking/calibration_v1_r2_PROVISOIRE_nllb_glossaire"
GLOSS = [("projet de scellés", "projet de fin d'études"), ("projet de scellé", "projet de fin d'études"),
         ("apprentissage d'été", "stage d'été"), ("études d'été", "stage d'été"),
         ("certificat d'approbation du projet", "fiche d'accord du PFE"), ("au collège", "à l'école")]

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

def meilleur_seuil(pts):
    best = None
    nref = sum(p["refus"] for p in pts)
    for s in sorted({p["score"] for p in pts}):
        pred = [p["score"] <= s for p in pts]
        vp = sum(1 for p, r in zip(pts, pred) if r and p["refus"])
        if sum(pred) and nref and vp / nref >= 0.8:
            prec = vp / sum(pred)
            if best is None or prec > best[1]:
                best = (s, prec, vp / nref)
    return best

res = {l["question_id"]: l["results"] for l in lire(RES)}
r = Reranker()
pts = []
for p in lire(SC):
    q = p["question_fr"]
    if p["lang"] == "ar":
        for a, b in GLOSS:
            q = q.replace(a, b)
        p["score"] = r.rerank(q, [dict(x) for x in res[p["qid"]]])[0]["score_rerank"]
        p["question_fr"] = q
        print(p["qid"], "REFUS " if p["refus"] else "reponse", round(p["score"], 4), "|", q)
    pts.append(p)

os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/scores.jsonl", "w", encoding="utf-8") as f:
    for p in pts:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
out = {}
for nom, sous in [("TOUT", pts)] + [(lg, [p for p in pts if p["lang"] == lg]) for lg in ("fr", "en", "ar")]:
    b = meilleur_seuil(sous)
    if b:
        out[nom] = {"seuil": b[0], "precision": b[1], "rappel": b[2]}
        print(f"{nom:4} seuil={b[0]:.4f}  precision={b[1]:.2f}  rappel={b[2]:.2f}")
with open(f"{OUT}/seuils.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
