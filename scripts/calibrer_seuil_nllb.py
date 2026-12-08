import json, os, html
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
from src.reranking.reranker import Reranker

RES = "docs/results/calibration_retrieval_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
QS = "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
OUT = "docs/results/reranking/calibration_v1_r2_PROVISOIRE_nllb"
M = "facebook/nllb-200-distilled-600M"
CODES = {"en": "eng_Latn", "ar": "arb_Arab"}

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

tok = AutoTokenizer.from_pretrained(M)
mod = AutoModelForSeq2SeqLM.from_pretrained(M).eval()
def vers_fr(texte, lg):
    if lg not in CODES:
        return texte
    tok.src_lang = CODES[lg]
    out = mod.generate(**tok(texte, return_tensors="pt"),
                       forced_bos_token_id=tok.convert_tokens_to_ids("fra_Latn"), max_new_tokens=128)
    return html.unescape(tok.decode(out[0], skip_special_tokens=True))

def meilleur_seuil(pts):
    best = None
    for s in sorted({p["score"] for p in pts}):
        pred = [p["score"] <= s for p in pts]
        vp = sum(1 for p, r in zip(pts, pred) if r and p["refus"])
        nr = sum(pred); nref = sum(p["refus"] for p in pts)
        if nr == 0 or nref == 0:
            continue
        prec, rap = vp / nr, vp / nref
        if rap >= 0.8 and (best is None or prec > best[1]):
            best = (s, prec, rap)
    return best

qs = {q["qid"]: q for q in lire(QS)}
r = Reranker()
pts = []
for l in lire(RES):
    q = qs[l["question_id"]]
    qfr = vers_fr(q["question"], q["language"])
    top = r.rerank(qfr, [dict(p) for p in l["results"]])[0]["score_rerank"]
    pts.append({"qid": q["qid"], "lang": q["language"], "refus": not q["answerable"], "score": top, "question_fr": qfr})
    print(q["qid"], "REFUS " if not q["answerable"] else "reponse", round(top, 4), "|", qfr)

os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/scores.jsonl", "w", encoding="utf-8") as f:
    for p in pts:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
res = {}
for nom, sous in [("TOUT", pts)] + [(lg, [p for p in pts if p["lang"] == lg]) for lg in ("fr", "en", "ar")]:
    b = meilleur_seuil(sous)
    if b:
        res[nom] = {"seuil": b[0], "precision": b[1], "rappel": b[2]}
        print(f"{nom:4} seuil={b[0]:.4f}  precision={b[1]:.2f}  rappel={b[2]:.2f}")
with open(f"{OUT}/seuils.json", "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2)
