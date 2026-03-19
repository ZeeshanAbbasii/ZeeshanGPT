"""
generator.py — LLM answer generation with citations, streaming, and chat memory.

Flow:
  retrieved_chunks + chat_history + user_query
        ↓
  prompt_template (injects context + history)
        ↓
  Ollama (Mistral / Llama3)
        ↓
  answer text + structured citations
"""

import json
import logging
from dataclasses import dataclass
from typing import AsyncIterator

import httpx

from rag.retriever import RetrievedChunk

logger = logging.getLogger(__name__)

# ─── Config ──────────────────────────────────────────────────────────────────

OLLAMA_BASE_URL = "http://localhost:11434"
GENERATE_URL = f"{OLLAMA_BASE_URL}/api/chat"
DEFAULT_MODEL = "mistral"          # swap to "llama3" for better quality
TEMPERATURE = 0.1                  # low temp = factual, consistent
MAX_CONTEXT_CHUNKS = 5
STREAM_TIMEOUT = 120.0


# ─── Data models ─────────────────────────────────────────────────────────────

@dataclass
class Citation:
    source: str
    page: int
    section: str
    excerpt: str          # first 120 chars of the chunk used


@dataclass
class GeneratedAnswer:
    answer: str
    citations: list[Citation]
    model: str


# ─── Prompt builder ──────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert AI legal assistant with deep knowledge
of contract law, compliance, and legal document analysis.

STRICT RULES:
1. Answer ONLY using the provided context chunks. Never use outside knowledge.
2. If the answer is not in the context, respond exactly:
   "I could not find this information in the provided documents."
3. If the context partially answers the question, answer what you can and state:
   "Note: The documents only partially address this — [what is missing]."
4. When multiple chunks support your answer, synthesize them into a
   coherent response rather than listing them separately.
5. Cite every factual claim inline like this: (Source: filename.pdf, Page N)
6. For comparisons across documents, use a structured format:
   - Document A: [finding]
   - Document B: [finding]
   - Key Difference: [summary]

FORMATTING:
- Use bullet points for lists of 3 or more items
- Use plain prose for single-fact answers
- Bold critical terms or obligations using **term**

CONFIDENCE:
- If a clause is ambiguous or could be interpreted multiple ways, say so.
- Never guess. Never infer beyond what is explicitly stated.
"""

def _build_context_block(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved chunks into the context string injected into the prompt."""
    parts = []
    for i, chunk in enumerate(chunks[:MAX_CONTEXT_CHUNKS], 1):
        header = f"[{i}] {chunk.source} — Page {chunk.page}"
        if chunk.section:
            header += f" — Section: {chunk.section}"
        parts.append(f"{header}\n{chunk.text}")
    return "\n\n---\n\n".join(parts)


def _build_messages(
    query: str,
    chunks: list[RetrievedChunk],
    history: list[dict],     # [{"role": "user"|"assistant", "content": "..."}]
) -> list[dict]:
    """
    Assemble the full message list for Ollama's /api/chat endpoint.
    Structure: system → history → context injection → user query
    """
    context = _build_context_block(chunks)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Include chat history (improved strategy: keep first + last 4 turns)
    MAX_HISTORY_TURNS = 4  # Last 4 turns
    trimmed_history = []
    
    # Always keep the first turn (sets document context)
    if history and len(history) >= 2:
        trimmed_history.extend(history[:2])  # First Q&A pair
    
    # Add last 4 turns (8 messages: 4 Q&A pairs)
    if len(history) > 2:
        trimmed_history.extend(history[-(MAX_HISTORY_TURNS * 2):])
    
    messages.extend(trimmed_history)

    # Inject context + current question
    user_message = (
        f"Context from legal documents:\n\n{context}\n\n"
        f"---\n\nQuestion: {query}"
    )
    messages.append({"role": "user", "content": user_message})

    return messages


def _extract_citations(chunks: list[RetrievedChunk]) -> list[Citation]:
    return [
        Citation(
            source=c.source,
            page=c.page,
            section=c.section,
            excerpt=c.text[:120].strip(),
        )
        for c in chunks[:MAX_CONTEXT_CHUNKS]
    ]


# ─── Generator class ─────────────────────────────────────────────────────────

class Generator:
    """
    Wraps Ollama's /api/chat for answer generation.
    Supports both one-shot and streaming response modes.
    """

    def __init__(self, model: str = DEFAULT_MODEL, base_url: str = OLLAMA_BASE_URL):
        self.model = model
        self.url = f"{base_url}/api/chat"

    # ── One-shot (returns full answer at once) ────────────────────────────────

    async def generate(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        history: list[dict] | None = None,
    ) -> GeneratedAnswer:
        """Generate a complete answer (non-streaming)."""
        history = history or []
        messages = _build_messages(query, chunks, history)

        async with httpx.AsyncClient(timeout=STREAM_TIMEOUT) as client:
            resp = await client.post(
                self.url,
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": TEMPERATURE},
                },
            )
            resp.raise_for_status()
            data = resp.json()

        answer_text = data["message"]["content"]
        citations = _extract_citations(chunks)

        return GeneratedAnswer(
            answer=answer_text,
            citations=citations,
            model=self.model,
        )

    # ── Streaming ────────────────────────────────────────────────────────────

    async def stream(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        history: list[dict] | None = None,
    ) -> AsyncIterator[str]:
        """
        Stream the answer token-by-token as Server-Sent Events (SSE) strings.

        Yields:
          - "data: <token>\n\n"   for each content token
          - "data: [CITATIONS] {...}\n\n"  at the end with source metadata
          - "data: [DONE]\n\n"   to signal completion
        """
        history = history or []
        messages = _build_messages(query, chunks, history)

        citations = _extract_citations(chunks)

        async with httpx.AsyncClient(timeout=STREAM_TIMEOUT) as client:
            async with client.stream(
                "POST",
                self.url,
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": True,
                    "options": {"temperature": TEMPERATURE},
                },
            ) as resp:
                resp.raise_for_status()

                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk_data = json.loads(line)
                        token = chunk_data.get("message", {}).get("content", "")
                        if token:
                            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

                        if chunk_data.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue

        # Send citations payload after streaming completes
        citations_payload = [
            {
                "source": c.source,
                "page": c.page,
                "section": c.section,
                "excerpt": c.excerpt,
            }
            for c in citations
        ]
        yield f"data: {json.dumps({'type': 'citations', 'citations': citations_payload})}\n\n"
        yield "data: [DONE]\n\n"

    # ── Health ────────────────────────────────────────────────────────────────

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(f"{OLLAMA_BASE_URL}/api/tags")
                resp.raise_for_status()
                models = [m["name"] for m in resp.json().get("models", [])]
                available = any(self.model in m for m in models)
                if not available:
                    logger.warning(
                        f"Model '{self.model}' not in Ollama. Run: ollama pull {self.model}"
                    )
                return available
        except Exception as exc:
            logger.error(f"Ollama health check failed: {exc}")
            return False


# ─── Singleton ────────────────────────────────────────────────────────────────

_generator: Generator | None = None


def get_generator(model: str = DEFAULT_MODEL) -> Generator:
    global _generator
    if _generator is None:
        _generator = Generator(model=model)
    return _generator
