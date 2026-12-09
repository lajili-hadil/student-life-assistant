"""Adaptateur : reranker cross-encoder (Membre 2) vers le contrat Reranker de src/common/interfaces.py.

Option translate : une question EN/AR est traduite en français (opus-mt) avant le reranker,
car le cross-encoder donne des scores proches de 0 à une question EN/AR face au corpus FR.
"""

from __future__ import annotations

import html
import os
import re

from src.common.schemas import Passage

DEFAULT_THRESHOLD = 0.062  # seuil unique (précision 0,59) : préférer LANG_THRESHOLDS
# Seuils par langue recalibrés sur v1_r2 avec k=6 (scripts/calibrer_seuil_k6.py) :
# FR sans traduction, EN traduit en FR (opus-mt), AR sans traduction. Total : précision 0,81, rappel 0,87.
# Langues traduites en FR avant le rerank : RERANK_TRANSLATE_LANGS (ex. "en,ar"), défaut "en".
TRANSLATE_LANGS = tuple(x.strip() for x in (os.getenv("RERANK_TRANSLATE_LANGS") or "en").split(",") if x.strip())
# AR traduit (opus-mt) : seuil 0.0147, rappel 1 (scripts/calibrer_seuil_k6.py) ; sinon 0.0012.
LANG_THRESHOLDS = {"fr": 0.564, "en": 0.0663, "ar": 0.0147 if "ar" in TRANSLATE_LANGS else 0.0012}
# Surcharge possible par langue : RERANK_THRESHOLD_FR / _EN / _AR
for _lg in ("fr", "en", "ar"):
    if os.getenv(f"RERANK_THRESHOLD_{_lg.upper()}"):
        LANG_THRESHOLDS[_lg] = float(os.environ[f"RERANK_THRESHOLD_{_lg.upper()}"])

TRAD_MODELS = {"en": "Helsinki-NLP/opus-mt-en-fr", "ar": "Helsinki-NLP/opus-mt-ar-fr"}
_AR = re.compile(r"[؀-ۿ]")
_EN = {"the", "what", "how", "when", "where", "which", "who", "is", "are", "do", "does",
       "can", "should", "must", "my", "i", "of", "to", "for", "an", "internship"}
_FR = {"le", "la", "les", "de", "des", "du", "un", "une", "est", "que", "quoi", "quand",
       "comment", "quel", "quelle", "je", "dois", "pour", "au", "stage"}


def detect_lang(text: str) -> str:
    if _AR.search(text):
        return "ar"
    mots = re.findall(r"[a-zà-ÿ']+", text.lower())
    en = sum(m in _EN for m in mots)
    fr = sum(m in _FR for m in mots)
    return "en" if en > fr else "fr"


class CrossEncoderReranker:
    def __init__(self, model_name: str = "BAAI/bge-reranker-v2-m3",
                 threshold: float = DEFAULT_THRESHOLD, max_length: int = 256, model=None,
                 translate: bool = False, translator=None, thresholds: dict | None = None,
                 translate_langs: tuple = ("en", "ar")):
        if model is None:
            from sentence_transformers import CrossEncoder

            model = CrossEncoder(model_name, max_length=max_length)
        self.model = model
        self.threshold = threshold
        self.translate = translate
        self._translator = translator  # fonction (texte, langue) -> texte FR, pour les tests
        self._trad = {}
        self.thresholds = thresholds
        self.translate_langs = translate_langs
        self.last_lang = "fr"
        self._language: str | None = None  # langue envoyée par l'API ; None : détection sur le texte

    def set_language(self, language: str | None) -> None:
        """Langue de la question donnée par l'appelant (API, interface) ; elle prime sur detect_lang,
        qui se trompe sur les questions courtes sans mot-outil (« Library opening hours? » donne fr).
        None : retour à la détection sur le texte, utilisée aussi tant qu'aucune langue n'est fixée."""
        self._language = language

    def _lang(self, query: str) -> str:
        return self._language or detect_lang(query)

    def warmup(self) -> None:
        """Charge le cross-encoder et le traducteur au démarrage (sinon ~11 s à la 1re question EN)."""
        saved = self._language
        self._language = None
        try:
            q = self.vers_fr("What is the duration of the internship?")
            self.model.predict([(q, "stage")])
        finally:
            self._language = saved

    def vers_fr(self, query: str) -> str:
        lg = self._lang(query)
        if not self.translate or lg not in self.translate_langs:
            return query
        if self._translator is not None:
            return self._translator(query, lg)
        if lg not in self._trad:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

            nom = TRAD_MODELS[lg]
            self._trad[lg] = (AutoTokenizer.from_pretrained(nom),
                              AutoModelForSeq2SeqLM.from_pretrained(nom))
        tok, mod = self._trad[lg]
        out = mod.generate(**tok(query, return_tensors="pt"), max_new_tokens=128)
        return html.unescape(tok.decode(out[0], skip_special_tokens=True))

    def rerank(self, query: str, passages: list[Passage], k: int = 5) -> list[Passage]:
        if not passages:
            return []
        self.last_lang = self._lang(query)  # langue du seuil de refus (should_refuse)
        q = self.vers_fr(query)
        pairs = [(q, f"{p.chunk.title or ''}\n{p.chunk.text}".strip()) for p in passages]
        scores = self.model.predict(pairs)
        out = [
            p.model_copy(update={
                "score": float(s),
                "stage": "rerank",
                "dense_score": p.dense_score if p.dense_score is not None else p.score,
            })
            for p, s in zip(passages, scores)
        ]
        out.sort(key=lambda p: p.score, reverse=True)
        return out[:k]

    def should_refuse(self, passages: list[Passage]) -> bool:
        seuil = (self.thresholds or {}).get(self.last_lang, self.threshold)
        return not passages or passages[0].score < seuil
