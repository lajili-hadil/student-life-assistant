"""Freeze a score-blind, paired 30-output human audit from two real HF generation runs."""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path("data/evaluation/audit/real_outputs_2026-12-10")
RUNS = ["gen_hf__Qwen_Qwen2.5-7B-Instruct__4bit__qlora", "gen_hf__Qwen_Qwen2.5-7B-Instruct__4bit__prompt_v2"]
LANGS = ["fr", "en", "ar"]


def readl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root=ROOT):
    folder = root / OUT
    folder.mkdir(parents=True, exist_ok=True)
    table = folder / "AUDIT_HUMAIN_30_A_COMPLETER.csv"
    if table.exists():
        with table.open(encoding="utf-8-sig", newline="") as f:
            if any(any(r.get(k) for k in ["human_verdict", "human_reviewer", "reviewed_on", "comment"]) for r in csv.DictReader(f)):
                raise ValueError("Human audit present: refusing overwrite")
    # Plan fixed before using output metrics: 3 answerable + 2 unanswerable in each run/language.
    dev = {q["qid"]: q for q in readl(root / "data/evaluation/dev/questions_dev.jsonl")}
    runs = {name: {r["question_id"]: r for r in readl(root / "docs/results/dev_generation" / name / "resultats_dev.jsonl")}
            for name in RUNS}
    context_path = root / "docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
    contexts = {r["question_id"]: r["results"][:5] for r in readl(context_path)}
    for name in RUNS:
        cfg = json.loads((root / "docs/results/dev_generation" / name / "config.json").read_text(encoding="utf-8"))
        if cfg.get("generator") != "hf" or cfg.get("k") != 5 or cfg.get("passages") != context_path.relative_to(root).as_posix():
            raise ValueError("Generation run/context provenance is not the declared real HF top5")
    selected = []
    for lang in LANGS:
        for name in RUNS:
            ids = []
            for label, count in [(True, 3), (False, 2)]:
                pool = sorted(qid for qid, q in dev.items() if q["language"] == lang and q["answerable"] == label
                              and qid in runs[name] and qid in contexts)
                if len(pool) < count:
                    raise ValueError("Insufficient real outputs for audit stratum")
                seed = int.from_bytes(hashlib.sha256(f"audit30-v1|42|{lang}|{name}|{label}".encode()).digest()[:8], "big")
                ids.extend(random.Random(seed).sample(pool, count))
            for qid in sorted(ids):
                q = dev[qid]
                row = runs[name][qid]
                if row["question"] != q["question"]:
                    raise ValueError("Question text mismatch")
                answer = row["answer"]
                passages = [{"marker": f"p{i}", "chunk_id": p["chunk_id"], "doc_id": p.get("source_id") or p.get("doc_id"),
                             "page": p["page"], "text": p["text"]} for i, p in enumerate(contexts[qid], 1)]
                cited_pages = {(s["doc_id"], s["page"]) for s in answer["sources"]}
                cited = [p for p in passages if (p["doc_id"], p["page"]) in cited_pages]
                missing = cited_pages - {(p["doc_id"], p["page"]) for p in passages}
                if missing:
                    raise ValueError("Cited source not found in actual precomputed top5")
                selected.append({"audit_id": f"AUD-{len(selected) + 1:03d}", "qid": qid, "language": lang,
                                 "configuration": name, "question": row["question"], "generated_answer": answer["answer"],
                                 "actual_refusal": answer["refused"], "original_dev_answerable": q["answerable"],
                                 "original_dev_label_status": q["human_review_status"],
                                 "sources": answer["sources"], "cited_context": cited, "provided_context": passages,
                                 "raw_output": row.get("raw_output"),
                                 "human_verdict": None, "human_reviewer": None, "judge_verdict": None,
                                 "status": "awaiting_human_and_independent_judge",
                                 "input_row_sha256": hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()})
    (folder / "sample_30_real_outputs.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in selected), encoding="utf-8", newline="\n")
    columns = ["audit_id", "qid", "language", "configuration", "question", "generated_answer", "sources", "cited_context", "actual_refusal",
               "claims_json", "supported_claims", "total_verifiable_claims", "correct_citations", "total_citations",
               "refusal_appropriate", "language_correct", "human_verdict", "human_reviewer", "reviewed_on", "comment"]
    with table.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows({k: json.dumps(r[k], ensure_ascii=False) if isinstance(r.get(k), (list, dict)) else r.get(k, "") for k in columns} for r in selected)
    for i in range(6):
        batch = selected[i * 5:(i + 1) * 5]
        md = [f"# Audit humain — lot {i + 1} / 6", "", "Réponses réelles, aucune décision humaine préremplie. Les [pN] désignent les marqueurs des passages du prompt.", ""]
        for r in batch:
            md += [f"## {r['audit_id']} — {r['qid']} ({r['language']})", "", "Question : " + r["question"], "", "Réponse générée : " + r["generated_answer"], "",
                   "Sources affichées : " + json.dumps(r["sources"], ensure_ascii=False), "", "Passages cités (texte complet du chunk) :", ""]
            for p in r["cited_context"]:
                md += [f"### [{p['marker']}] {p['doc_id']} p.{p['page']}", "", p["text"], ""]
            if not r["cited_context"]:
                md += ["Aucune source citée. Passages fournis au modèle pour apprécier le refus :", ""]
                for p in r["provided_context"]:
                    md += [f"### [{p['marker']}] {p['doc_id']} p.{p['page']}", "", p["text"], ""]
            md += ["Décision humaine : à renseigner. Vérifier soutien de chaque fait, citations, omissions, langue et refus séparément.", ""]
        (folder / f"LOT_{i + 1:02d}_A_RELIRE.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    write_json(folder / "manifest.json", {"selection_plan": "score-blind by original DEV answerability, 3 positive + 2 negative per language/run; seed salt audit30-v1|42",
               "n_real_outputs": 30, "n_distinct_qids": len({r["qid"] for r in selected}),
               "n_per_language": dict(Counter(r["language"] for r in selected)), "n_per_configuration": dict(Counter(r["configuration"] for r in selected)),
               "selected_qids": [{"audit_id": r["audit_id"], "qid": r["qid"], "run": r["configuration"]} for r in selected],
               "selection_uses_output_metrics": False, "human_audit_completed": False, "independent_judge_run": False,
               "context_provenance": "DEV contexts are the exact saved review top5 used by the generation provider; declared run snapshot core does not override precomputed DEV passages",
               "limitations": ["Two historical generation configurations, not 30 retained-model outputs or latest full API demo runs.",
                               "Paired/repeated DEV questions across configurations; not 30 independent questions.",
                               "Existing supported metric counts citation markers, not semantic faithfulness or LLM-judge decisions.",
                               "Refusal appropriateness needs full provided context; original DEV labels are provisional."],
               "inputs_sha256": {str(p.relative_to(root)): digest(p) for p in [context_path] + [root / "docs/results/dev_generation" / name / "resultats_dev.jsonl" for name in RUNS]}})
    return selected


if __name__ == "__main__":
    rows = build()
    print(json.dumps([{k: r[k] for k in ["audit_id", "qid", "question", "generated_answer", "actual_refusal"]} for r in rows[:5]], ensure_ascii=False))
