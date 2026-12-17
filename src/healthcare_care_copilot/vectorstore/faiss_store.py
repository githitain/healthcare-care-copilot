from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from healthcare_care_copilot.core.settings import get_settings
from healthcare_care_copilot.embeddings import encoder
from healthcare_care_copilot.embeddings.document_builder import facility_documents, provider_documents
from healthcare_care_copilot.match.data_store import get_store

INDEX_VERSION = "v1"


class VectorIndex:
    def __init__(self, metadata: pd.DataFrame, vectors: np.ndarray, vectorizer: TfidfVectorizer | None):
        self.metadata = metadata
        self.vectors = vectors
        self.vectorizer = vectorizer
        self._faiss_index = None
        self._build_faiss()

    def _build_faiss(self) -> None:
        try:
            import faiss

            dim = self.vectors.shape[1]
            index = faiss.IndexFlatIP(dim)
            index.add(self.vectors)
            self._faiss_index = index
        except ImportError:
            self._faiss_index = None

    def search(self, query: str, top_k: int = 20, entity_type: str | None = None) -> pd.DataFrame:
        q = encoder.encode_query(query, self.vectorizer).reshape(1, -1)
        if self._faiss_index is not None:
            k = min(top_k * 3, len(self.metadata))
            scores, idxs = self._faiss_index.search(q.astype(np.float32), k)
            rows = self.metadata.iloc[idxs[0]].copy()
            rows["semantic_score"] = scores[0]
        else:
            sims = (self.vectors @ q.T).flatten()
            idxs = np.argsort(-sims)[: min(top_k * 3, len(sims))]
            rows = self.metadata.iloc[idxs].copy()
            rows["semantic_score"] = sims[idxs]
        if entity_type:
            rows = rows[rows["entity_type"] == entity_type]
        return rows.head(top_k)


_index: VectorIndex | None = None


def index_dir() -> Path:
    settings = get_settings()
    base = settings.indices_dir / "faiss"
    base.mkdir(parents=True, exist_ok=True)
    return base


def index_paths() -> tuple[Path, Path, Path]:
    base = index_dir()
    return base / "metadata.json", base / "vectors.npy", base / "tfidf.pkl"


def build_index(force: bool = False) -> VectorIndex:
    global _index
    meta_path, vec_path, vecizer_path = index_paths()
    if not force and meta_path.exists() and vec_path.exists():
        meta = pd.read_json(meta_path)
        vectors = np.load(vec_path)
        vectorizer = encoder.load_vectorizer(vecizer_path)
        _index = VectorIndex(meta, vectors, vectorizer)
        return _index

    store = get_store()
    docs = provider_documents(store.providers) + facility_documents(store.facilities)
    texts = [d["text"] for d in docs]
    encoded = encoder.encode_texts(texts)
    if isinstance(encoded, tuple):
        vectors, vectorizer = encoded
        encoder.save_vectorizer(vectorizer, vecizer_path)
    else:
        vectors = encoded
        vectorizer = encoder.load_vectorizer(vecizer_path)
    meta = pd.DataFrame(docs)
    meta["vector_id"] = range(len(docs))
    meta.to_json(meta_path, orient="records", indent=2)
    np.save(vec_path, vectors)
    (meta_path.parent / "version.json").write_text(
        json.dumps({"version": INDEX_VERSION, "count": len(docs)}), encoding="utf-8"
    )
    _index = VectorIndex(meta, vectors, vectorizer)
    return _index


def get_index() -> VectorIndex:
    global _index
    if _index is None:
        meta_path, vec_path, vecizer_path = index_paths()
        if meta_path.exists() and vec_path.exists():
            _index = VectorIndex(
                pd.read_json(meta_path),
                np.load(vec_path),
                encoder.load_vectorizer(vecizer_path),
            )
        else:
            _index = build_index()
    return _index


def semantic_scores_for_providers(query: str, provider_ids: list[str]) -> dict[str, float]:
    idx = get_index()
    hits = idx.search(query, top_k=50, entity_type="provider")
    scores = {row["entity_id"]: float(row["semantic_score"]) for _, row in hits.iterrows()}
    out: dict[str, float] = {}
    for pid in provider_ids:
        raw = scores.get(pid, 0.0)
        out[pid] = float(max(0.0, min(1.0, (raw + 1) / 2)))
    return out