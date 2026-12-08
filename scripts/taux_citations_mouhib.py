import json, argparse, os, re
from collections import defaultdict
from src.reranking.fidelite import VerificateurFidelite

ap = argparse.ArgumentParser()
ap.add_argument("--reponses", required=True)
ap.add_argument("--passages", default="docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl")
ap.add_argument("--k", type=int, default=5)
ap.add_argument("--seuil", type=float, default=0.5)
ap.add_argument("--out", required=True)
a = ap.parse_args()

def lire(p):
    with open(p, encoding="utf-8-sig") as f:
        return [json.loads(l) for l in f if l.strip()]

MARQ = re.compile(r"\[[^\]]*p\d+[^\]]*\]")

def phrases_avec_citations(txt):
    morceaux = [m for m in re.split(r"(?<=[.!?؟])\s+", txt.strip()) if m]
    res = []
    for m in morceaux:
        debut = re.match(r"^((?:\s*\[[^\]]*p\d+[^\]]*\])+)\s*", m)
        if debut and res:
            res[-1][1].update(int(n) for n in re.findall(r"p(\d+)", debut.group(1)))
            m = m[debut.end():]
        cites = {int(n) for b in MARQ.findall(m) for n in re.findall(r"p(\d+)", b)}
        propre = MARQ.sub("", m).strip()
        if propre:
            res.append([propre, cites])
    return res

def soutenue(v, phrase, passages):
    if not passages:
        return False
    parts = v.verifier(phrase, passages)["phrases"]
    return bool(parts) and min(p["entailment"] for p in parts) >= a.seuil

rr = {l["question_id"]: l for l in lire(a.passages)}
v = VerificateurFidelite()
tot, s_cite, s_top = defaultdict(int), defaultdict(int), defaultdict(int)
nrep, refusees, ignorees = defaultdict(int), 0, []
for r in lire(a.reponses):
    if r.get("refused"):
        refusees += 1
        continue
    qid, lg = r["question_id"], r["language"]
    if qid not in rr or not r.get("answer"):
        ignorees.append(qid)
        continue
    top = [p["text"] for p in rr[qid]["results"][:a.k]]
    nrep[lg] += 1
    for phrase, cites in phrases_avec_citations(r["answer"]):
        tot[lg] += 1
        s_top[lg] += soutenue(v, phrase, top)
        s_cite[lg] += soutenue(v, phrase, [top[i - 1] for i in sorted(cites) if 1 <= i <= len(top)])

def taux(s):
    t = {lg: round(s[lg] / tot[lg], 3) for lg in tot}
    t["TOUT"] = round(sum(s.values()) / max(1, sum(tot.values())), 3)
    return t

res = {"taux_cite": taux(s_cite), "taux_top5": taux(s_top), "phrases": dict(tot),
       "reponses_gardees": dict(nrep), "refusees_exclues": refusees, "ignorees": ignorees,
       "source": a.reponses, "passages": a.passages, "k": a.k, "seuil": a.seuil}
print(json.dumps(res, ensure_ascii=False, indent=1))
os.makedirs(os.path.dirname(a.out), exist_ok=True)
with open(a.out, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
