"""Text encoders: optional sentence-transformers; fallback TF-IDF with persistent corpus."""

from __future__ import annotations

import pickle
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from healthcare_care_copilot.core.settings import get_settings

_st_model = None


def _load_sentence_transformer():
    global _st_model
    settings = get_settings()
    if not settings.enable_hf:
        return None
    if _st_model is not None:
        return _st_model
    try:
        from sentence_transformers import SentenceTransformer

        name = settings.load_yaml("models.yaml")["embeddings"]["provider_index"]
        _st_model = SentenceTransformer(name, cache_folder=str(settings.hf_home))
        return _st_model
    except Exception:
        return None


def encode_texts(texts: list[str]) -> np.ndarray:
    model = _load_sentence_transformer()
    if model is not None:
        vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)
    vec = TfidfVectorizer(max_features=2048, ngram_range=(1, 2))
    matrix = vec.fit_transform(texts).toarray().astype(np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms, vec


def encode_with_vectorizer(texts: list[str], vectorizer: TfidfVectorizer) -> np.ndarray:
    model = _load_sentence_transformer()
    if model is not None:
        return encode_texts(texts)  # type: ignore[return-value]
    matrix = vectorizer.transform(texts).toarray().astype(np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


def encode_query(query: str, vectorizer: TfidfVectorizer | None) -> np.ndarray:
    model = _load_sentence_transformer()
    if model is not None:
        return np.asarray(model.encode([query], normalize_embeddings=True)[0], dtype=np.float32)
    if vectorizer is None:
        return np.zeros((384,), dtype=np.float32)
    q = vectorizer.transform([query]).toarray().astype(np.float32)
    n = np.linalg.norm(q)
    return (q / n if n else q)[0]


def save_vectorizer(vec: TfidfVectorizer, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump(vec, f)


def load_vectorizer(path: Path) -> TfidfVectorizer | None:
    if not path.exists():
        return None
    with path.open("rb") as f:
        return pickle.load(f)