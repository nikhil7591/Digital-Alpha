"""
src/vectorstore/client.py
─────────────────────────
ChromaDB client wrapper with HuggingFace sentence-transformer embeddings.

The collection is persisted to VECTOR_DIR (default: ./data/chroma) so it
survives server restarts without re-seeding. The client is a module-level
singleton — ChromaDB is not thread-safe for parallel writers, but we only
ever read from nodes (writes happen once during seeding).
"""
from __future__ import annotations

import os
from functools import lru_cache

from src.schemas import VectorChunk, VectorResult
from src.utils.logging import get_logger

log = get_logger(__name__)

VECTOR_DIR        = os.getenv("VECTOR_DIR", "./data/chroma")
COLLECTION_NAME   = "cities"
EMBEDDING_MODEL   = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
)
SIMILARITY_THRESHOLD = float(os.getenv("VECTOR_SIMILARITY_THRESHOLD", "0.75"))


# ── Lazy singletons ───────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _get_chroma_collection():
    """Return (or create) the ChromaDB collection, cached for the process lifetime."""
    import chromadb
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    embed_fn = SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)

    client = chromadb.PersistentClient(path=VECTOR_DIR)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )
    log.info("vectorstore.ready", collection=COLLECTION_NAME, count=collection.count())
    return collection


# ── Public API ────────────────────────────────────────────────────────────────

def vector_retrieve(city: str, k: int = 3) -> VectorResult:
    """
    Retrieve the top-k most relevant chunks for `city`.

    Returns a VectorResult with `top_score` (0.0–1.0, higher = more similar)
    and `chunks`. Never raises — returns an empty result on any error.

    Note: ChromaDB cosine distance is returned as 1 − similarity, so we
    convert: similarity = 1 − distance.
    """
    try:
        collection = _get_chroma_collection()
        if collection.count() == 0:
            log.warning("vectorstore.empty")
            return VectorResult(top_score=0.0, chunks=[])

        results = collection.query(
            query_texts=[city],
            n_results=min(k, collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        docs      = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]   # cosine distance (0 = identical)

        chunks: list[VectorChunk] = [
            VectorChunk(text=doc, metadata=meta)
            for doc, meta in zip(docs, metadatas, strict=False)
        ]

        # Convert distance to similarity score
        top_similarity = 1.0 - distances[0] if distances else 0.0
        log.info(
            "vectorstore.query",
            city=city,
            top_score=round(top_similarity, 3),
            chunks=len(chunks),
        )

        return VectorResult(top_score=top_similarity, chunks=chunks)

    except Exception as exc:
        log.error("vectorstore.error", city=city, error=str(exc))
        return VectorResult(top_score=0.0, chunks=[])


def upsert_documents(
    texts: list[str],
    metadatas: list[dict],
    ids: list[str] | None = None,
) -> None:
    """
    Insert or update documents in the collection.
    Called by seed_data.py; not used at runtime.
    """
    collection = _get_chroma_collection()
    if ids is None:
        ids = [f"doc_{i}" for i in range(len(texts))]

    collection.upsert(documents=texts, metadatas=metadatas, ids=ids)
    log.info("vectorstore.upserted", count=len(texts))


def collection_count() -> int:
    """Return the number of documents currently in the collection."""
    try:
        return _get_chroma_collection().count()
    except Exception:
        return 0
