import json, argparse, os
from collections import defaultdict
from src.reranking.fidelite import VerificateurFidelite

ap = argparse.ArgumentParser()
ap.add_argument("--reponses", default=None, help="JSONL de Mouhib (question_id + texte de la réponse)")
ap.add_argument("--seuil", type=float, default=0.5)
ap.add_argument("--out", default="docs/results/reranking/taux_phrases_soutenues.json")
a = ap.parse_args()

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

qs = {q["qid"]: q for q in lire("data/evaluation/dev/questions_dev.jsonl")}
rr = {l["question_id"]: l for l in lire("docs/results/reranking/bge-reranker-v2-m3__cs300/resultats_rerank.jsonl")}
if a.reponses:
    reps = {}
    for r in lire(a.reponses):
        qid = r.get("question_id") or r.get("qid")
        reps[qid] = r.get("answer") or r.get("reponse") or r.get("generated_answer") or r.get("text")
else:
    print("TEST : réponses de référence (pas encore celles de Mouhib)")
    reps = {qid: q["reference_answer"] for qid, q in qs.items() if q["answerable"]}

v = VerificateurFidelite()
sout, tot = defaultdict(int), defaultdict(int)
for qid, rep in reps.items():
    if qid not in rr or not rep:
        continue
    lg = qs[qid]["language"]
    for ph in v.verifier(rep, [p["text"] for p in rr[qid]["results"][:3]])["phrases"]:
        tot[lg] += 1
        sout[lg] += ph["entailment"] >= a.seuil
res = {lg: round(sout[lg] / tot[lg], 3) for lg in tot}
res["TOUT"] = round(sum(sout.values()) / sum(tot.values()), 3)
for k, x in res.items():
    print(f"{k:4} taux de phrases soutenues = {x}")
os.makedirs(os.path.dirname(a.out), exist_ok=True)
with open(a.out, "w", encoding="utf-8") as f:
    json.dump({"source": a.reponses or "reference", "seuil": a.seuil, "taux": res}, f, ensure_ascii=False, indent=1)
