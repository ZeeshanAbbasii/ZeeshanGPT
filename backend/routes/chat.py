"""
chat.py — Chat API routes with streaming, session memory, and citations.

Endpoints:
  POST /chat            → one-shot answer (JSON response)
  POST /chat/stream     → streaming answer (SSE)
  GET  /chat/sessions   → list active sessions
  DELETE /chat/sessions/{id} → clear session history
"""

import uuid
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag.retriever import get_retriever
from rag.generator import get_generator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])

# ─── In-memory session store ──────────────────────────────────────────────────
# In production, replace with Redis for multi-instance support.

_sessions: dict[str, list[dict]] = {}   # session_id → message history

MAX_SESSIONS = 100
MAX_HISTORY_PER_SESSION = 40            # messages (each turn = 2 messages)


def _get_or_create_session(session_id: Optional[str]) -> tuple[str, list[dict]]:
    if not session_id or session_id not in _sessions:
        session_id = str(uuid.uuid4())
        _sessions[session_id] = []
        # Evict oldest session if limit reached
        if len(_sessions) > MAX_SESSIONS:
            oldest = next(iter(_sessions))
            del _sessions[oldest]
    return session_id, _sessions[session_id]


def _append_to_history(session_id: str, role: str, content: str):
    history = _sessions.setdefault(session_id, [])
    history.append({"role": role, "content": content})
    # Trim to keep memory bounded
    if len(history) > MAX_HISTORY_PER_SESSION:
        _sessions[session_id] = history[-MAX_HISTORY_PER_SESSION:]


# ─── Request / Response models ────────────────────────────────────────────────

class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    source_filter: Optional[str] = None   # limit retrieval to one document
    use_hybrid: bool = True               # hybrid search on by default
    top_n: int = Field(default=5, ge=1, le=10)


class CitationOut(BaseModel):
    source: str
    page: int
    section: str
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    session_id: str
    model: str


class SessionInfo(BaseModel):
    session_id: str
    message_count: int


# ─── Routes ──────────────────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """
    One-shot chat: retrieve relevant chunks → generate answer → return JSON.
    Maintains conversation history via session_id.
    """
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    session_id, history = _get_or_create_session(req.session_id)
    retriever = get_retriever()
    generator = get_generator()

    # ── Retrieve ──────────────────────────────────────────────────────────────
    try:
        if req.use_hybrid:
            chunks = await retriever.hybrid_retrieve(
                query=req.query,
                top_n=req.top_n,
                source_filter=req.source_filter,
            )
        else:
            chunks = await retriever.search(
                query=req.query,
                top_n=req.top_n,
                source_filter=req.source_filter,
            )
    except Exception as exc:
        logger.error(f"Retrieval error: {exc}")
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {str(exc)}")

    if not chunks:
        return ChatResponse(
            answer="No relevant information found in the indexed documents. Please upload relevant legal documents first.",
            citations=[],
            session_id=session_id,
            model=generator.model,
        )

    # ── Generate ──────────────────────────────────────────────────────────────
    try:
        result = await generator.generate(
            query=req.query,
            chunks=chunks,
            history=history,
        )
    except Exception as exc:
        logger.error(f"Generation error: {exc}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(exc)}")

    # ── Update history ────────────────────────────────────────────────────────
    _append_to_history(session_id, "user", req.query)
    _append_to_history(session_id, "assistant", result.answer)

    return ChatResponse(
        answer=result.answer,
        citations=[
            CitationOut(
                source=c.source,
                page=c.page,
                section=c.section,
                excerpt=c.excerpt,
            )
            for c in result.citations
        ],
        session_id=session_id,
        model=result.model,
    )


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """
    Streaming chat via Server-Sent Events (SSE).

    The client receives:
      {"type": "token",     "content": "..."}   — one per token
      {"type": "citations", "citations": [...]}  — at the end
      [DONE]                                     — signals completion

    React should use EventSource or fetch with streaming to consume this.
    """
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    session_id, history = _get_or_create_session(req.session_id)
    retriever = get_retriever()
    generator = get_generator()

    # Retrieve chunks (sync before streaming starts)
    try:
        if req.use_hybrid:
            chunks = await retriever.hybrid_retrieve(
                query=req.query,
                top_n=req.top_n,
                source_filter=req.source_filter,
            )
        else:
            chunks = await retriever.search(
                query=req.query,
                top_n=req.top_n,
                source_filter=req.source_filter,
            )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {str(exc)}")

    if not chunks:
        async def empty_stream():
            import json
            yield f"data: {json.dumps({'type': 'token', 'content': 'No relevant documents found.'})}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(empty_stream(), media_type="text/event-stream")

    # Collect full answer in background to update history
    full_answer_parts: list[str] = []

    async def event_stream():
        import json
        async for event in generator.stream(req.query, chunks, history):
            # Intercept token events to collect the full answer
            if event.startswith("data: ") and "[DONE]" not in event:
                try:
                    payload = json.loads(event[6:])
                    if payload.get("type") == "token":
                        full_answer_parts.append(payload["content"])
                except Exception:
                    pass
            yield event

        # Update history after stream completes
        _append_to_history(session_id, "user", req.query)
        _append_to_history(session_id, "assistant", "".join(full_answer_parts))

        # Send session_id as final metadata event
        yield f"data: {json.dumps({'type': 'session', 'session_id': session_id})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",           # disable nginx buffering
        },
    )


# ─── Session management ───────────────────────────────────────────────────────

@router.get("/chat/sessions", response_model=list[SessionInfo])
async def list_sessions():
    """List all active chat sessions."""
    return [
        SessionInfo(session_id=sid, message_count=len(msgs))
        for sid, msgs in _sessions.items()
    ]


@router.delete("/chat/sessions/{session_id}")
async def clear_session(session_id: str):
    """Clear conversation history for a session."""
    if session_id not in _sessions:
        raise HTTPException(status_code=404, detail="Session not found.")
    del _sessions[session_id]
    return {"message": f"Session '{session_id}' cleared."}


@router.get("/chat/sessions/{session_id}/history")
async def get_session_history(session_id: str):
    """Return the full message history for a session."""
    if session_id not in _sessions:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "history": _sessions[session_id]}
