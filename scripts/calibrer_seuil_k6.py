"""Recalibre le seuil de refus sur v1_r2 avec la config de la démo : 6 passages, avec et sans traduction."""
import json
import os

from src.reranking.adapter import CrossEncoderReranker, detect_lang

RES = "docs/results/calibration_retrieval_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
OUT = "docs/results/reranking/calibration_v1_r2_k6"
K = 6


def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def meilleur(sous):
    n_ref = sum(p["refus"] for p in sous)
    best = None
    for t in sorted({p["score"] for p in sous} | {1.01}):
        refuse = [p for p in sous if p["score"] < t]
        vp = sum(p["refus"] for p in refuse)
        prec = vp / len(refuse) if refuse else 1.0
        rap = vp / n_ref if n_ref else 0.0
        if rap >= 0.8 and (best is None or prec > best["precision"]):
            best = {"seuil": round(t, 4), "precision": round(prec, 2), "rappel": round(rap, 2)}
    return best


qs = {q["qid"]: q for q in lire(QS)}
lignes = lire(RES)
r = CrossEncoderReranker()
bilan = {"k": K}
for traduction in (False, True):
    r.translate = traduction
    pts = []
    for ligne in lignes:
        q = qs[ligne["question_id"]]
        qfr = r.vers_fr(q["question"])
        pairs = [(qfr, f"{p.get('titre') or p.get('title') or ''}\n{p['text']}".strip())
                 for p in ligne["results"][:K]]
        top = float(max(r.model.predict(pairs)))
        pts.append({"qid": q["qid"], "lang": q["language"], "detecte": detect_lang(q["question"]),
                    "refus": not q["answerable"], "score": round(top, 4), "question_fr": qfr})
    nom = "avec_traduction" if traduction else "sans_traduction"
    bilan[nom] = {"points": pts}
    print(f"--- {nom} (k={K})")
    for lg in ["TOUT", "fr", "en", "ar"]:
        sous = pts if lg == "TOUT" else [p for p in pts if p["lang"] == lg]
        b = meilleur(sous)
        bilan[nom][lg] = b
        print(f"{lg:4} {b}")
    mauvais = [p["qid"] for p in pts if p["detecte"] != p["lang"]]
    print("langue mal détectée :", mauvais)
os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/calibration.json", "w", encoding="utf-8") as f:
    json.dump(bilan, f, ensure_ascii=False, indent=1)
