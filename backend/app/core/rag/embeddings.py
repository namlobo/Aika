from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod
from typing import Any

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class EmbeddingAdapter(ABC):
    """Abstract interface for local text embeddings."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimension."""

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into normalized float vectors."""


class HashingEmbedder(EmbeddingAdapter):
    """
    Lightweight, zero-dependency local embedder using character/word n-gram hashing.
    Provides fast CPU fallback when sentence-transformers is not installed.
    """

    def __init__(self, dim: int = 256) -> None:
        self._dim = dim

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self._dim
            tokens = _TOKEN_RE.findall(text.lower())
            features: list[str] = []
            for tok in tokens:
                features.append(tok)
                if len(tok) >= 3:
                    for i in range(len(tok) - 2):
                        features.append(tok[i : i + 3])
            for feat in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=4).digest()
                idx = int.from_bytes(digest, "little") % self._dim
                vec[idx] += 1.0
            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0:
                vec = [v / norm for v in vec]
            vectors.append(vec)
        return vectors


class SentenceTransformerEmbedder(EmbeddingAdapter):
    """Local multilingual sentence-transformers embedder (e.g., intfloat/multilingual-e5-small)."""

    def __init__(self, model_name: str = "intfloat/multilingual-e5-small") -> None:
        self.model_name = model_name
        self._model: Any = None
        self._dim: int = 384

    def _load(self) -> Any:
        if self._model is not None:
            return self._model
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(self.model_name, device="cpu")
        self._dim = int(self._model.get_sentence_embedding_dimension())
        return self._model

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        model = self._load()
        arr = model.encode(texts, normalize_embeddings=True)
        return [row.tolist() for row in arr]


def create_default_embedder() -> EmbeddingAdapter:
    """Use SentenceTransformerEmbedder if installed, otherwise HashingEmbedder."""
    try:
        import sentence_transformers  # noqa: F401

        return SentenceTransformerEmbedder()
    except ImportError:
        return HashingEmbedder()
