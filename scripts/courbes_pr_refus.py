import json, glob, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def courbe(pts):
    seuils = sorted({p["score"] for p in pts}) + [1.01]
    P, R = [], []
    nref = sum(p["refus"] for p in pts)
    for s in seuils:
        pred = [p for p in pts if p["score"] < s]
        vp = sum(p["refus"] for p in pred)
        if pred:
            P.append(vp / len(pred)); R.append(vp / nref)
    return R, P

for d in sorted(glob.glob("docs/results/reranking/calibration_v1_r2_PROVISOIRE*")):
    f = os.path.join(d, "calibration.json")
    if os.path.exists(f):
        pts = json.load(open(f, encoding="utf-8"))["points"]
    else:
        f = os.path.join(d, "scores.jsonl")
        pts = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
    nom = os.path.basename(os.path.dirname(f)).replace("calibration_v1_r2_PROVISOIRE", "base") or "base"
    plt.figure(figsize=(5, 4))
    for lg in ["TOUT", "fr", "en", "ar"]:
        sous = pts if lg == "TOUT" else [p for p in pts if p["lang"] == lg]
        R, P = courbe(sous)
        plt.plot(R, P, marker="o", ms=3, label=lg, lw=2.5 if lg == "TOUT" else 1.2)
    plt.xlabel("Rappel du refus"); plt.ylabel("Précision du refus")
    plt.title(f"Courbe P/R du refus ({nom}, 30 q)"); plt.ylim(0, 1.05); plt.xlim(0, 1.05)
    plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
    out = os.path.join(os.path.dirname(f), "courbe_pr_refus.png")
    plt.savefig(out, dpi=150); plt.close(); print("écrit :", out)
