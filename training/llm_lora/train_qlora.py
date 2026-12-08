"""Adaptation QLoRA du LLM de génération (membre 3, extension du cahier des charges).

Le modèle de base est chargé en 4 bits (NF4) ; seuls des adaptateurs LoRA sont
entraînés sur les exemples de training/llm_lora/build_examples.py. La perte n'est
calculée que sur la réponse attendue (JSON), pas sur le prompt.

Usage (GPU) :
    python -m training.llm_lora.build_examples
    python -m training.llm_lora.train_qlora --out models/qwen2.5-7b-qlora-m3

Sorties :
    <out>/                       adaptateur LoRA (non versionné, voir docs/models.md)
    docs/results/qlora/<nom>/    config.json et log de perte (train et validation)
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def encode(example: dict, tokenizer, max_length: int) -> dict:
    """Tokenise un exemple ; les jetons du prompt sont masqués (-100) dans les labels."""
    prompt = tokenizer.apply_chat_template(example["messages"][:-1], tokenize=False,
                                           add_generation_prompt=True)
    target = example["messages"][-1]["content"] + tokenizer.eos_token
    prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    target_ids = tokenizer(target, add_special_tokens=False)["input_ids"]
    prompt_ids = prompt_ids[-(max_length - len(target_ids)):]
    return {"input_ids": prompt_ids + target_ids,
            "labels": [-100] * len(prompt_ids) + target_ids}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--data", type=Path, default=Path("data/training/llm_lora"))
    parser.add_argument("--out", type=Path, default=Path("models/qwen2.5-7b-qlora-m3"))
    parser.add_argument("--results", type=Path, default=Path("docs/results/qlora"))
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--rank", type=int, default=16)
    parser.add_argument("--alpha", type=int, default=32)
    parser.add_argument("--dropout", type=float, default=0.05)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=3072)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    random.seed(args.seed)
    torch.manual_seed(args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True),
        torch_dtype=torch.float16,
        device_map="auto",
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model = get_peft_model(model, LoraConfig(
        r=args.rank, lora_alpha=args.alpha, lora_dropout=args.dropout,
        target_modules=TARGET_MODULES, task_type="CAUSAL_LM"))
    trainable, total = model.get_nb_trainable_parameters()

    train = [encode(e, tokenizer, args.max_length) for e in read_jsonl(args.data / "train.jsonl")]
    valid = [encode(e, tokenizer, args.max_length)
             for e in read_jsonl(args.data / "validation.jsonl")]

    def loss_on(item: dict):
        ids = torch.tensor([item["input_ids"]], device=model.device)
        labels = torch.tensor([item["labels"]], device=model.device)
        return model(input_ids=ids, labels=labels).loss

    def evaluate() -> float:
        model.eval()
        with torch.no_grad():
            value = sum(loss_on(item).item() for item in valid) / len(valid)
        model.train()
        return round(value, 4)

    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr)
    steps_total = args.epochs * len(train) // args.grad_accum
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: max(0.0, 1 - step / max(1, steps_total)))

    log = [{"epoch": 0, "val_loss": evaluate()}]
    print(log[-1])
    start = time.time()
    model.train()
    for epoch in range(1, args.epochs + 1):
        order = list(range(len(train)))
        random.shuffle(order)
        running = 0.0
        for i, index in enumerate(order, start=1):
            loss = loss_on(train[index]) / args.grad_accum
            loss.backward()
            running += loss.item()
            if i % args.grad_accum == 0 or i == len(order):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
        log.append({"epoch": epoch,
                    "train_loss": round(running * args.grad_accum / len(order), 4),
                    "val_loss": evaluate(),
                    "minutes": round((time.time() - start) / 60, 1)})
        print(log[-1])

    model.save_pretrained(args.out)
    tokenizer.save_pretrained(args.out)

    run_dir = args.results / args.out.name
    run_dir.mkdir(parents=True, exist_ok=True)
    config = {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()}
    config.update({"trainable_params": trainable, "total_params": total,
                   "n_train": len(train), "n_validation": len(valid),
                   "target_modules": TARGET_MODULES,
                   "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None})
    (run_dir / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    (run_dir / "loss.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print(f"adaptateur : {args.out} ; journal : {run_dir}")


if __name__ == "__main__":
    main()
