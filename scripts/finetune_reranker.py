import json, random
import numpy as np, torch
from datasets import Dataset
from sentence_transformers import CrossEncoder
from sentence_transformers.cross_encoder import CrossEncoderTrainer, CrossEncoderTrainingArguments
from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss

SEED = 42
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
D = "data/training/answer_terms_v1_2026-12-06"

def lire(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

chunks = {c["chunk_id"]: c for c in lire(f"{D}/chunks_snapshot.jsonl")}
train = lire(f"{D}/train_pairs_mapped_DRAFT.jsonl")
val = lire(f"{D}/validation_pairs_mapped_DRAFT.jsonl")

def texte(cid):
    c = chunks[cid]
    return f"{c.get('title', '')}\n{c['text']}"

TRAIN_DOCS = set(json.load(open("data/evaluation/split_manifest.json", encoding="utf-8"))["train"])

def neg_ok(c, pr):
    if chunks[c]["doc_id"] not in TRAIN_DOCS:
        return False
    termes = [pr.get("expected_term")] + list(pr.get("answer_aliases") or [])
    txt = texte(c).lower()
    return not any(t and str(t).lower() in txt for t in termes)

def exemples(lignes, n_alea=2):
    q, p, l = [], [], []
    for x in lignes:
        pr = x["pair"]; pos = pr["positive_chunk_id"]
        if pos not in chunks:
            continue
        negs = [n for n in pr["hard_negative_chunk_ids"] if n in chunks and neg_ok(n, pr)]
        autres = [c for c in chunks if c != pos and c not in negs and neg_ok(c, pr) and chunks[c]["doc_id"] != chunks[pos]["doc_id"]]
        negs += random.sample(autres, min(n_alea, len(autres)))
        q.append(pr["question"]); p.append(texte(pos)); l.append(1.0)
        for n in negs:
            q.append(pr["question"]); p.append(texte(n)); l.append(0.0)
    return Dataset.from_dict({"query": q, "passage": p, "label": l})

def evaluer(model, lignes):
    ids = list(chunks); hit = mrr = n = 0
    for x in lignes:
        pr = x["pair"]; pos = pr["positive_chunk_id"]
        if pos not in chunks:
            continue
        s = model.predict([(pr["question"], texte(c)) for c in ids])
        r = [ids[i] for i in np.argsort(-s)].index(pos) + 1
        hit += r == 1; mrr += 1 / r; n += 1
    return round(hit / n, 3), round(mrr / n, 3), n

train_ds = exemples(train)
print("exemples d'entrainement :", len(train_ds))
model = CrossEncoder("BAAI/bge-reranker-v2-m3", max_length=256, num_labels=1)
print("AVANT  (validation) Hit@1, MRR, n :", evaluer(model, val))

args = CrossEncoderTrainingArguments(
    output_dir="models/ckpt", num_train_epochs=1, per_device_train_batch_size=4,
    learning_rate=2e-5, warmup_ratio=0.1, seed=SEED, save_strategy="no",
    logging_steps=10, report_to="none")
CrossEncoderTrainer(model=model, args=args, train_dataset=train_ds,
                    loss=BinaryCrossEntropyLoss(model)).train()

print("APRES  (validation) Hit@1, MRR, n :", evaluer(model, val))
model.save_pretrained("models/reranker_ft_final")
