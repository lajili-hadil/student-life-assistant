"""Refus en arabe : comparer trois façons de présenter la question arabe au reranker (diagnostic DEV).

Constat de départ (mesure Kaggle du 9 décembre) : seules 2 questions arabes répondables sur 8 reçoivent une
réponse. Cause identifiée par M2 : la traduction opus-mt traduit mal le vocabulaire universitaire
(« مشروع ختم الدراسة » → « projet de scellé »), donc les bonnes questions arabes ont un score très bas.

Variantes de la question arabe, même recherche (bge-m3, corpus review, top-6 comme l'application) :
- brute : la question arabe telle quelle (reranker multilingue) ;
- opus : traduction opus-mt-ar-fr (option actuelle RERANK_TRANSLATE_LANGS=en,ar) ;
- llm : traduction par le LLM de l'application (Qwen2.5-7B-Instruct, 4 bits), avec une consigne générique.

Protocole (pas de réglage sur le test) :
- seuil choisi sur le lot de calibration approuvé v1_r2 (5 + 5 questions arabes), avec la même règle que M2 :
  meilleure précision du refus avec un rappel du refus ≥ 0,8 ;
- vérification sur les questions arabes DEV, qui n'ont pas servi au choix.
Aucune question du test final n'est lue.

    python -m scripts.refus_arabe            # GPU conseillé (LLM 7B en 4 bits)
    python -m scripts.refus_arabe --no-llm   # sans LLM
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus
from src.retrieval.embedders import load_embedder
from src.retrieval.retriever import DenseRetriever

CALIBRATION = Path("data/evaluation/calibration/v1_r2/calibration_annotations.jsonl")
DEV = Path("data/evaluation/dev/questions_dev.jsonl")
K_RETRIEVE = 6
LLM_PROMPT = (
    "Traduis en français la question d'un étudiant d'une école d'ingénieurs tunisienne. "
    "Utilise le vocabulaire universitaire tunisien en français (stage, projet de fin d'études (PFE), "
    "fiche d'accord, lettre d'affectation, examen, inscription…). Réponds uniquement par la question traduite."
)


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def arabic(rows: list[dict]) -> list[dict]:
    return [{"qid": r.get("qid") or r.get("id"), "question": r["question"], "answerable": bool(r["answerable"])}
            for r in rows if r.get("language") == "ar"]


class OpusTranslator:
    def __init__(self, device: str | None):
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        name = "Helsinki-NLP/opus-mt-ar-fr"
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(name)
        if device:
            self.model.to(device)

    def __call__(self, text: str) -> str:
        inputs = self.tok(text, return_tensors="pt").to(self.model.device)
        out = self.model.generate(**inputs, max_new_tokens=128)
        return html.unescape(self.tok.decode(out[0], skip_special_tokens=True))


class LLMTranslator:
    def __init__(self, model_id: str):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                   bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForCausalLM.from_pretrained(model_id, quantization_config=quant,
                                                          torch_dtype=torch.float16, device_map="auto")
        self.model.eval()

    def __call__(self, text: str) -> str:
        messages = [{"role": "system", "content": LLM_PROMPT}, {"role": "user", "content": text}]
        prompt = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tok(prompt, return_tensors="pt").to(self.model.device)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=80, do_sample=False,
                                      pad_token_id=self.tok.eos_token_id)
        return self.tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def best_threshold(points: list[dict]) -> dict | None:
    """Règle de M2 : meilleure précision du refus avec un rappel du refus ≥ 0,8 (refus si score < seuil)."""
    n_refus = sum(not p["answerable"] for p in points)
    best = None
    for t in sorted({p["score"] for p in points} | {1.01}):
        refused = [p for p in points if p["score"] < t]
        tp = sum(not p["answerable"] for p in refused)
        precision = tp / len(refused) if refused else 1.0
        recall = tp / n_refus if n_refus else 0.0
        if recall >= 0.8 and (best is None or precision > best["precision"]):
            best = {"seuil": t, "precision": precision, "rappel": recall}
    return best


def apply(points: list[dict], threshold: float) -> dict:
    answered_ok = sum(p["answerable"] and p["score"] >= threshold for p in points)
    refused_ok = sum(not p["answerable"] and p["score"] < threshold for p in points)
    return {"repondables_repondues": f"{answered_ok}/{sum(p['answerable'] for p in points)}",
            "sans_reponse_refusees": f"{refused_ok}/{sum(not p['answerable'] for p in points)}"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--snapshot", default="review")
    ap.add_argument("--llm", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--device", default=None)
    ap.add_argument("--out", type=Path, default=Path("docs/results/reranking/refus_arabe"))
    args = ap.parse_args()

    from sentence_transformers import CrossEncoder

    corpus = load_corpus(args.data, snapshot=args.snapshot)
    retriever = DenseRetriever(load_embedder("bge-m3", device=args.device), build_chunks(corpus.pages, 300, 50))
    reranker = CrossEncoder("BAAI/bge-reranker-v2-m3", max_length=256)  # configuration retenue par M2
    variants = {"brute": lambda q: q, "opus": OpusTranslator(args.device)}
    if not args.no_llm:
        variants["llm"] = LLMTranslator(args.llm)

    sets = {"calibration": arabic(read_jsonl(args.data / CALIBRATION.relative_to("data"))),
            "dev": arabic(read_jsonl(args.data / DEV.relative_to("data")))}
    rows = []
    for split, questions in sets.items():
        for q in questions:
            passages = retriever.retrieve(q["question"], "ar", K_RETRIEVE)  # la recherche reste en arabe
            texts = [f"{p.chunk.title or ''}\n{p.chunk.text}".strip() for p in passages]
            row = {"split": split, **q}
            for name, translate in variants.items():
                query = translate(q["question"])
                row[f"requete_{name}"] = query
                row[f"score_{name}"] = float(max(reranker.predict([(query, t) for t in texts])))
            rows.append(row)
            print(split, q["qid"], "réponse" if q["answerable"] else "REFUS ",
                  {n: round(row[f"score_{n}"], 4) for n in variants}, "|", row.get("requete_llm", ""))

    report = {"statut": "diagnostic DEV (calibration v1_r2 approuvée + DEV) ; aucune question du test",
              "config": {"snapshot": args.snapshot, "corpus_id": corpus.corpus_id, "k_retrieve": K_RETRIEVE,
                         "reranker": "BAAI/bge-reranker-v2-m3 (max_length 256)", "llm": None if args.no_llm else args.llm,
                         "llm_prompt": LLM_PROMPT},
              "variantes": {}, "questions": rows}
    header = ("| Variante | Seuil (calibration) | Précision / rappel du refus (calibration) "
              "| DEV : répondables répondues | DEV : sans réponse refusées |")
    lines = [header, "|---|---:|---|---:|---:|"]
    for name in variants:
        cal = [{"answerable": r["answerable"], "score": r[f"score_{name}"]} for r in rows if r["split"] == "calibration"]
        dev = [{"answerable": r["answerable"], "score": r[f"score_{name}"]} for r in rows if r["split"] == "dev"]
        best = best_threshold(cal)
        result = {"calibration": best, "dev": apply(dev, best["seuil"]) if best else None}
        report["variantes"][name] = result
        if best:
            lines.append(f"| {name} | {best['seuil']:.4f} | {best['precision']:.2f} / {best['rappel']:.2f} "
                         f"| {result['dev']['repondables_repondues']} | {result['dev']['sans_reponse_refusees']} |")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "refus_arabe.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    md = "\n".join(lines)
    (args.out / "refus_arabe.md").write_text(f"# Refus en arabe : variantes de la question\n\n{md}\n", encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
