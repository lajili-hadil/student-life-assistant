import json, os
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
from src.reranking.reranker import Reranker

RES = "docs/results/calibration_retrieval_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
OUT = "docs/results/reranking/calibration_v1_r2_PROVISOIRE_traduction"
TRAD = {"en": "Helsinki-NLP/opus-mt-en-fr", "ar": "Helsinki-NLP/opus-mt-ar-fr"}

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

mods = {lg: (AutoTokenizer.from_pretrained(m), AutoModelForSeq2SeqLM.from_pretrained(m)) for lg, m in TRAD.items()}
def vers_fr(texte, lg):
    if lg not in mods:
        return texte
    tok, mod = mods[lg]
    out = mod.generate(**tok(texte, return_tensors="pt"), max_new_tokens=128)
    return tok.decode(out[0], skip_special_tokens=True)

qs = {q["qid"]: q for q in lire(QS)}
r = Reranker()
pts = []
for l in lire(RES):
    q = qs[l["question_id"]]
    qfr = vers_fr(q["question"], q["language"])
    top = r.rerank(qfr, [dict(p) for p in l["results"]])[0]["score_rerank"]
    pts.append({"qid": q["qid"], "lang": q["language"], "refus": not q["answerable"], "score": top, "question_fr": qfr})
    print(q["qid"], "REFUS " if not q["answerable"] else "reponse", round(top, 4), "|", qfr)

def meilleur(sous):
    n_ref = sum(p["refus"] for p in sous)
    best = None
    for t in sorted({p["score"] for p in sous} | {1.01}):
        refuse = [p for p in sous if p["score"] < t]
        vp = sum(p["refus"] for p in refuse)
        prec = vp / len(refuse) if refuse else 1.0
        rap = vp / n_ref
        if rap >= 0.8 and (best is None or prec > best["precision"]):
            best = {"seuil": t, "precision": prec, "rappel": rap}
    return best

os.makedirs(OUT, exist_ok=True)
bilan = {"statut": "PROVISOIRE, questions EN/AR traduites en FR", "points": pts}
for nom in ["TOUT", "fr", "en", "ar"]:
    sous = pts if nom == "TOUT" else [p for p in pts if p["lang"] == nom]
    b = meilleur(sous); bilan[nom] = b
    print(f"{nom:4} seuil={b['seuil']:.4f}  precision={b['precision']:.2f}  rappel={b['rappel']:.2f}")
json.dump(bilan, open(f"{OUT}/calibration.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
