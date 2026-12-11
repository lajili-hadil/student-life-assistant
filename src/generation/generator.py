"""Générateur LLM local quantifié, conforme à l'interface Generator."""

from __future__ import annotations

import os
from typing import Any

from src.common.schemas import Answer, Lang, Passage, Turn
from src.generation.prompts import build_messages
from src.generation.query_rewrite import rewrite_query
from src.generation.structured_output import parse_answer

DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"
QUANT_LEVELS = ("4bit", "8bit", "fp16")
DEFAULT_MAX_TIME = 20.0


TRANSLATE_PROMPT = (
    "Traduis en français la question d'un étudiant d'une école d'ingénieurs tunisienne. "
    "Utilise le vocabulaire universitaire tunisien en français (stage, projet de fin d'études (PFE), "
    "fiche d'accord, lettre d'affectation, examen, inscription…). Réponds uniquement par la question traduite."
)


class HFGenerator:
    """Charge un LLM open source en 4 bits et produit des réponses citées."""

    def __init__(
        self,
        model_id: str | None = None,
        device: str | None = None,
        load_in_4bit: bool = True,
        max_new_tokens: int = 512,
        rewrite: bool = True,
        quant: str | None = None,
        adapter: str | None = None,
        max_time: float | None = None,
    ) -> None:
        self.model_id = model_id or os.getenv("LLM_MODEL") or DEFAULT_MODEL
        self.device = device
        # quant : 4bit (NF4), 8bit ou fp16 ; load_in_4bit reste accepté pour compatibilité.
        self.quant = quant or ("4bit" if load_in_4bit else "fp16")
        if self.quant not in QUANT_LEVELS:
            raise ValueError(f"quantification inconnue : {self.quant} ({', '.join(QUANT_LEVELS)})")
        self.load_in_4bit = self.quant == "4bit"
        self.max_new_tokens = max_new_tokens
        # max_time : durée maximale de génération en secondes (LLM_MAX_TIME, défaut 20)
        self.max_time = (
            float(max_time) if max_time is not None
            else float(os.getenv("LLM_MAX_TIME") or DEFAULT_MAX_TIME)
        )
        self.rewrite = rewrite
        # adapter : dossier ou dépôt Hugging Face d'un adaptateur LoRA (extension QLoRA)
        self.adapter = adapter or os.getenv("LLM_ADAPTER") or None
        self.name = self.model_id + ("+lora" if self.adapter else "")
        self._model: Any = None
        self._tokenizer: Any = None
        self.last_raw: str | None = None

    def _load(self) -> None:
        """Charge le modèle une seule fois ; les dépendances lourdes sont locales."""
        if self._model is not None:
            return
        try:
            import torch
            from transformers import (
                AutoModelForCausalLM,
                AutoTokenizer,
                BitsAndBytesConfig,
            )
        except ImportError as exc:  # pragma: no cover - dépendance GPU absente en CI
            raise RuntimeError(
                "Installe requirements-ml.txt pour utiliser le générateur LLM."
            ) from exc

        quantization = None
        if self.quant == "4bit":
            quantization = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
            )
        elif self.quant == "8bit":
            quantization = BitsAndBytesConfig(load_in_8bit=True)

        self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        if self._tokenizer.pad_token_id is None:
            self._tokenizer.pad_token = self._tokenizer.eos_token

        options: dict[str, Any] = {"torch_dtype": torch.float16}
        if quantization is not None:
            options["quantization_config"] = quantization
        if self.device is None:
            options["device_map"] = "auto"

        self._model = AutoModelForCausalLM.from_pretrained(self.model_id, **options)
        if self.adapter:
            from peft import PeftModel

            self._model = PeftModel.from_pretrained(self._model, self.adapter)
        if self.device is not None:
            self._model.to(self.device)
        self._model.eval()

    def _render(self, messages: list[dict[str, str]]) -> str:
        """Applique le template de chat du tokenizer, avec un repli générique."""
        if hasattr(self._tokenizer, "apply_chat_template"):
            return self._tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        return "\n\n".join(
            f"{message['role']}: {message['content']}" for message in messages
        ) + "\nassistant:"

    def generate(
        self,
        query: str,
        language: Lang,
        passages: list[Passage],
        history: list[Turn] | None = None,
    ) -> Answer:
        """Génère une réponse citée dans la langue demandée."""
        self._load()
        import torch

        effective_query = rewrite_query(query, history) if self.rewrite else query
        messages = build_messages(query, language, passages, history, effective_query)
        prompt = self._render(messages)

        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._model.device)
        with torch.inference_mode():
            output = self._model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                max_time=self.max_time,
                do_sample=False,
                pad_token_id=self._tokenizer.eos_token_id,
            )

        start = inputs["input_ids"].shape[1]
        raw = self._tokenizer.decode(output[0][start:], skip_special_tokens=True)
        self.last_raw = raw
        return parse_answer(raw, language, passages)

    def translate_to_french(self, text: str) -> str:
        """Traduit une question en français avec le LLM déjà chargé (sans l'adaptateur LoRA, comme la mesure
        de scripts/refus_arabe.py). Sert au reranker : le vocabulaire universitaire (PFE, التربص…) est mieux
        traduit qu'avec opus-mt."""
        self._load()
        import contextlib

        import torch

        messages = [{"role": "system", "content": TRANSLATE_PROMPT}, {"role": "user", "content": text}]
        inputs = self._tokenizer(self._render(messages), return_tensors="pt").to(self._model.device)
        no_adapter = getattr(self._model, "disable_adapter", None)
        with torch.inference_mode(), (no_adapter() if no_adapter else contextlib.nullcontext()):
            output = self._model.generate(**inputs, max_new_tokens=80, do_sample=False,
                                          pad_token_id=self._tokenizer.eos_token_id)
        translated = self._tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        return translated or text


def load_generator(**kwargs: Any) -> HFGenerator:
    """Point d'entrée utilisé par l'API au démarrage du service."""
    return HFGenerator(**kwargs)
