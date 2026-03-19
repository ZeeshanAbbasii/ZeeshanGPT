"""
retriever.py — Vector search with ChromaDB + cross-encoder reranking.

Pipeline:
  1. Embed the user query
  2. Search ChromaDB for top-K candidates (wider net)
  3. Rerank with a lightweight cross-encoder
  4. Return top-N final results with full metadata (source, page, section)

Why reranking?
  Embedding similarity is fast but imprecise.
  The cross-encoder reads (query + chunk) together and scores relevance
  much more accurately — crucial for legal precision.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import CrossEncoder

from rag.embedder import Embedder, get_embedder
from rag.chunking import Chunk

logger = logging.getLogger(__name__)

# ─── Query Preprocessing ───────────────────────────────────────────────────

def preprocess_query(query: str) -> str:
    """
    Clean and optimize user query for better vector search.
    Removes filler words and normalizes text.
    """
    # Remove common filler phrases
    filler_phrases = [
        "please tell me", "can you explain", "could you explain",
        "i want to know", "i need to know", "help me understand",
        "what is", "what are", "how does", "how do", "can you",
        "could you", "would you", "please", "thank you"
    ]
    
    # Lowercase and strip
    cleaned = query.lower().strip()
    
    # Remove filler phrases
    for phrase in filler_phrases:
        cleaned = cleaned.replace(phrase, "")
    
    # Remove extra whitespace and special characters
    cleaned = re.sub(r'\s+', ' ', cleaned)  # Multiple spaces to single
    cleaned = re.sub(r'[^\w\s\-\.,:;]', '', cleaned)  # Keep basic punctuation
    
    return cleaned.strip()

# ─── Config ──────────────────────────────────────────────────────────────────

CHROMA_PATH = "./data/vector_db"
COLLECTION_NAME = "legal_docs"
DEFAULT_TOP_K = 20        # candidates pulled from vector DB
DEFAULT_TOP_N = 5         # final results after reranking
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"   # fast + accurate


# ─── Result model ─────────────────────────────────────────────────────────────

@dataclass
class RetrievedChunk:
    text: str
    source: str
    page: int
    section: str
    score: float          # reranker score (higher = more relevant)
    chunk_id: str


# ─── Retriever ────────────────────────────────────────────────────────────────

class Retriever:
    """
    Manages the ChromaDB collection and handles retrieval + reranking.
    """

    def __init__(
        self,
        persist_dir: str = CHROMA_PATH,
        collection_name: str = COLLECTION_NAME,
        embedder: Embedder | None = None,
        top_k: int = DEFAULT_TOP_K,
        top_n: int = DEFAULT_TOP_N,
    ):
        self.top_k = top_k
        self.top_n = top_n
        self.embedder = embedder or get_embedder()

        # ChromaDB persistent client
        Path(persist_dir).mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},   # cosine similarity
        )

        # Cross-encoder reranker (loads once, stays in memory)
        logger.info(f"Loading reranker: {RERANK_MODEL}")
        self._reranker = CrossEncoder(RERANK_MODEL)
        logger.info(f"✅ Reranker '{RERANK_MODEL}' loaded successfully and ready for use.")

    # ── Indexing ──────────────────────────────────────────────────────────────

    def add_chunks(self, chunks: list[Chunk]) -> None:
        """
        Embed and store a list of Chunks in ChromaDB.
        Skips chunks that are already indexed (by chunk_id).
        """
        if not chunks:
            return

        # Filter out duplicates
        existing_ids = set(self._collection.get(ids=[c.chunk_id for c in chunks])["ids"])
        new_chunks = [c for c in chunks if c.chunk_id not in existing_ids]

        if not new_chunks:
            logger.info("All chunks already indexed — skipping.")
            return

        logger.info(f"Embedding {len(new_chunks)} new chunks…")
        texts = [c.text for c in new_chunks]
        vectors = self.embedder.embed_batch(texts)

        self._collection.add(
            ids=[c.chunk_id for c in new_chunks],
            embeddings=vectors,
            documents=texts,
            metadatas=[c.metadata for c in new_chunks],
        )
        logger.info(f"Indexed {len(new_chunks)} chunks.")

    def delete_document(self, source_name: str) -> None:
        """Remove all chunks belonging to a specific document."""
        results = self._collection.get(where={"source": source_name})
        ids = results.get("ids", [])
        if ids:
            self._collection.delete(ids=ids)
            logger.info(f"Deleted {len(ids)} chunks for '{source_name}'.")

    def list_documents(self) -> list[str]:
        """Return unique source filenames currently indexed."""
        results = self._collection.get(include=["metadatas"])
        sources = {m["source"] for m in results["metadatas"] if "source" in m}
        return sorted(sources)

    # ── Retrieval ─────────────────────────────────────────────────────────────

    async def search(
        self, 
        query: str, 
        top_k: int = None, 
        top_n: int = None,
        source_filter: str = None
    ) -> list[RetrievedChunk]:
        """
        Main retrieval method:
          1. Preprocess query for better search
          2. Embed query
          3. Vector search (top_k candidates)
          4. Rerank → return top_n
        """
        # Preprocess query for better vector search
        processed_query = preprocess_query(query)
        logger.info(f"Original query: '{query}'")
        logger.info(f"Processed query: '{processed_query}'")
        
        top_k = top_k or self.top_k
        top_n = top_n or self.top_n

        # 1. Embed query
        query_vector = await self.embedder.aembed(processed_query)

        # 2. Build optional where-filter for document scoping
        where = {"source": source_filter} if source_filter else None

        # 3. Vector search
        results = self._collection.query(
            query_embeddings=[query_vector],
            n_results=min(top_k, self._collection.count() or 1),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        candidates = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            candidates.append(
                {
                    "text": doc,
                    "source": meta.get("source", ""),
                    "page": meta.get("page", 0),
                    "section": meta.get("section", ""),
                    "chunk_id": meta.get("chunk_id", ""),
                    "cosine_dist": dist,
                }
            )

        if not candidates:
            return []

        # 4. Rerank (use original query for better context)
        pairs = [(query, c["text"]) for c in candidates]
        scores = self._reranker.predict(pairs).tolist()

        for c, score in zip(candidates, scores):
            c["rerank_score"] = score

        # Sort descending by reranker score, keep top_n
        candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        top = candidates[:top_n]

        return [
            RetrievedChunk(
                text=c["text"],
                source=c["source"],
                page=c["page"],
                section=c["section"],
                score=c["rerank_score"],
                chunk_id=c["chunk_id"],
            )
            for c in top
        ]

    # ── Hybrid search (keyword + vector) ──────────────────────────────────────

    async def hybrid_retrieve(
        self,
        query: str,
        top_n: int | None = None,
        source_filter: str | None = None,
    ) -> list[RetrievedChunk]:
        """
        Hybrid search: combine vector results with keyword-matched results,
        then rerank the merged pool.

        Keyword matching is done by fetching ALL chunks for the document
        and scoring by query-term overlap (BM25-lite).
        """
        top_n = top_n or self.top_n

        # Vector candidates
        vector_results = await self.search(
            query, top_k=self.top_k, top_n=self.top_k,  # wider pool before merge
            source_filter=source_filter,
        )

        # Keyword candidates (simple term overlap)
        keyword_results = self._keyword_search(query, source_filter, top_k=self.top_k)

        # Merge, deduplicate by chunk_id
        seen: set[str] = set()
        merged: list[RetrievedChunk] = []
        for chunk in vector_results + keyword_results:
            if chunk.chunk_id not in seen:
                seen.add(chunk.chunk_id)
                merged.append(chunk)

        if not merged:
            return []

        # Final rerank on merged pool
        pairs = [(query, c.text) for c in merged]
        scores = self._reranker.predict(pairs).tolist()
        for chunk, score in zip(merged, scores):
            chunk.score = score

        merged.sort(key=lambda x: x.score, reverse=True)
        return merged[:top_n]

    def _keyword_search(
        self,
        query: str,
        source_filter: str | None,
        top_k: int,
    ) -> list[RetrievedChunk]:
        """Very lightweight BM25-style keyword overlap scorer."""
        where = {"source": source_filter} if source_filter else None
        results = self._collection.get(where=where, include=["documents", "metadatas"])

        query_terms = set(query.lower().split())
        scored = []
        for doc, meta in zip(results["documents"], results["metadatas"]):
            doc_terms = set(doc.lower().split())
            overlap = len(query_terms & doc_terms)
            if overlap > 0:
                scored.append((overlap, doc, meta))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:top_k]

        return [
            RetrievedChunk(
                text=doc,
                source=meta.get("source", ""),
                page=meta.get("page", 0),
                section=meta.get("section", ""),
                score=float(overlap),
                chunk_id=meta.get("chunk_id", ""),
            )
            for overlap, doc, meta in top
        ]

    # ── Stats ─────────────────────────────────────────────────────────────────

    def stats(self) -> dict:
        count = self._collection.count()
        docs = self.list_documents()
        return {"total_chunks": count, "documents": docs, "document_count": len(docs)}


# ─── Singleton ────────────────────────────────────────────────────────────────

_retriever: Retriever | None = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever
