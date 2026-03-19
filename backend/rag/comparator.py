"""
comparator.py — Cross-document comparison engine.

Given a topic (e.g. "termination clause"), retrieves the most relevant
chunk from EACH indexed document, then asks the LLM to compare them
systematically side-by-side.
"""

import logging
from dataclasses import dataclass

import httpx

from rag.retriever import Retriever, RetrievedChunk, get_retriever
from rag.embedder import get_embedder

logger = logging.getLogger(__name__)

OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "mistral"
TEMPERATURE = 0.1
TIMEOUT = 120.0

COMPARISON_SYSTEM_PROMPT = """You are an expert legal analyst.

You will be given the same topic extracted from multiple legal documents.
Your job is to compare them clearly and systematically.

Rules:
1. Use ONLY the provided excerpts — no outside knowledge.
2. Structure your answer as a comparison table or bullet breakdown per document.
3. Highlight key differences and similarities.
4. Note any missing clause (if a document doesn't address the topic, say so).
5. End with a brief "Key Takeaway" summarising the most important difference.
"""


@dataclass
class DocumentExcerpt:
    source: str
    page: int
    section: str
    text: str


@dataclass
class ComparisonResult:
    topic: str
    excerpts: list[DocumentExcerpt]
    analysis: str
    model: str


async def compare_across_documents(
    topic: str,
    model: str = DEFAULT_MODEL,
) -> ComparisonResult:
    """
    1. For each indexed document, retrieve the top-1 chunk most relevant to `topic`.
    2. Build a structured prompt with all excerpts labeled by source.
    3. Ask the LLM to compare them.
    """
    retriever = get_retriever()
    documents = retriever.list_documents()

    if len(documents) < 2:
        raise ValueError(
            "At least 2 documents must be indexed to perform a comparison."
        )

    # Retrieve best chunk per document
    excerpts: list[DocumentExcerpt] = []
    for doc_name in documents:
        chunks: list[RetrievedChunk] = await retriever.retrieve(
            query=topic,
            top_k=5,
            top_n=1,
            source_filter=doc_name,
        )
        if chunks:
            c = chunks[0]
            excerpts.append(
                DocumentExcerpt(
                    source=c.source,
                    page=c.page,
                    section=c.section,
                    text=c.text,
                )
            )

    if not excerpts:
        raise ValueError("No relevant content found across documents for this topic.")

    # Build comparison prompt
    context_parts = []
    for i, ex in enumerate(excerpts, 1):
        header = f"[Document {i}: {ex.source} — Page {ex.page}"
        if ex.section:
            header += f" — {ex.section}"
        header += "]"
        context_parts.append(f"{header}\n{ex.text}")

    context_block = "\n\n---\n\n".join(context_parts)
    user_message = (
        f"Topic to compare: **{topic}**\n\n"
        f"Excerpts from {len(excerpts)} documents:\n\n"
        f"{context_block}\n\n"
        f"Please compare how each document handles this topic."
    )

    # Call LLM
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": COMPARISON_SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                "stream": False,
                "options": {"temperature": TEMPERATURE},
            },
        )
        resp.raise_for_status()
        analysis = resp.json()["message"]["content"]

    return ComparisonResult(
        topic=topic,
        excerpts=excerpts,
        analysis=analysis,
        model=model,
    )
