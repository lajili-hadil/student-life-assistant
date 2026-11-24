"""Modèles d'embeddings multilingues candidats.

Chaque famille de modèles attend un format d'entrée différent :
- e5 : préfixes « query: » et « passage: » obligatoires ;
- bge-m3 : pas de préfixe ;
- multilingual-e5-*-instruct : instruction devant la question.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    name: str

    def encode_queries(self, texts: list[str]) -> np.ndarray: ...

    def encode_passages(self, texts: list[str]) -> np.ndarray: ...


@dataclass(frozen=True)
class ModelSpec:
    hf_id: str
    query_prefix: str = ""
    passage_prefix: str = ""
    max_seq_length: int = 512


CANDIDATES: dict[str, ModelSpec] = {
    "e5-small": ModelSpec("intfloat/multilingual-e5-small", "query: ", "passage: "),
    "e5-base": ModelSpec("intfloat/multilingual-e5-base", "query: ", "passage: "),
    "e5-large": ModelSpec("intfloat/multilingual-e5-large", "query: ", "passage: "),
    "bge-m3": ModelSpec("BAAI/bge-m3", max_seq_length=1024),
}


class SentenceTransformerEmbedder:
    """Enveloppe sentence-transformers. Vecteurs normalisés : produit scalaire = cosinus.

    `key_or_hf_id` fixe les préfixes (ex. « bge-m3 », « e5-base ») ; `model_path` permet de
    charger un modèle affiné localement en gardant les préfixes du modèle de base ;
    `model` permet de réutiliser un modèle déjà chargé (évaluation pendant l'entraînement).
    """

    def __init__(self, key_or_hf_id: str, device: str | None = None, batch_size: int = 16,
                 model_path: str | None = None, model=None):
        self.spec = CANDIDATES.get(key_or_hf_id, ModelSpec(key_or_hf_id))
        self.name = model_path or self.spec.hf_id
        self.batch_size = batch_size
        if model is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(model_path or self.spec.hf_id, device=device)
            model.max_seq_length = self.spec.max_seq_length
        self.model = model

    def _encode(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, batch_size=self.batch_size, normalize_embeddings=True,
                                 convert_to_numpy=True, show_progress_bar=False)

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return self._encode([self.spec.query_prefix + t for t in texts])

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([self.spec.passage_prefix + t for t in texts])


class HashingEmbedder:
    """Faux modèle déterministe (sacs de trigrammes de caractères) pour les tests,
    sans téléchargement. Ne pas l'utiliser pour des résultats."""

    name = "hashing-test"

    def __init__(self, dim: int = 512):
        self.dim = dim

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        t = f"  {text.lower()}  "
        for i in range(len(t) - 2):
            v[zlib.crc32(t[i:i + 3].encode()) % self.dim] += 1.0
        n = np.linalg.norm(v)
        return v / n if n else v

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts])

    encode_passages = encode_queries


def load_embedder(key: str, device: str | None = None, model_path: str | None = None) -> Embedder:
    if key == "hashing-test":
        return HashingEmbedder()
    return SentenceTransformerEmbedder(key, device=device, model_path=model_path)
