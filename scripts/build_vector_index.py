#!/usr/bin/env python3
from healthcare_care_copilot.match.data_store import get_store

get_store.cache_clear()
from healthcare_care_copilot.vectorstore.faiss_store import build_index

if __name__ == "__main__":
    idx = build_index(force=True)
    print(f"Built index with {len(idx.metadata)} vectors")