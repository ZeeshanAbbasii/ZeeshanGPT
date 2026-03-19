"""
upload.py — API routes for PDF upload and document management.

Endpoints:
  POST /upload          → upload one or more PDFs, chunk + index them
  GET  /documents       → list all indexed documents
  DELETE /documents/{name} → remove a document from the index
"""

import shutil
import logging
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from rag.chunking import chunk_pdf
from rag.retriever import get_retriever

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["documents"])

RAW_DOCS_DIR = Path("./data/raw_docs")
RAW_DOCS_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_TYPES = {"application/pdf"}
MAX_FILE_SIZE_MB = 50


# ─── Response models ──────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    filename: str
    chunks_indexed: int
    message: str


class DocumentListResponse(BaseModel):
    documents: list[str]
    total: int


class DeleteResponse(BaseModel):
    filename: str
    message: str


# ─── Background indexing task ────────────────────────────────────────────────

def _index_document(file_path: Path) -> int:
    """Chunk and index a PDF. Returns number of chunks created."""
    chunks = chunk_pdf(file_path)
    if not chunks:
        logger.warning(f"No chunks extracted from {file_path.name}")
        return 0
    retriever = get_retriever()
    retriever.add_chunks(chunks)
    logger.info(f"Indexed {len(chunks)} chunks from '{file_path.name}'")
    return len(chunks)


# ─── Routes ──────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=list[UploadResponse])
async def upload_documents(
    files: list[UploadFile] = File(...),
):
    """
    Upload one or more PDF files.
    Each file is saved to disk and immediately chunked + indexed into ChromaDB.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    results: list[UploadResponse] = []

    for file in files:
        # ── Validate ──────────────────────────────────────────────────────────
        if file.content_type not in ALLOWED_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"'{file.filename}' is not a PDF. Only PDF files are supported.",
            )

        content = await file.read()

        size_mb = len(content) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            raise HTTPException(
                status_code=413,
                detail=f"'{file.filename}' exceeds {MAX_FILE_SIZE_MB} MB limit.",
            )

        # ── Save to disk ──────────────────────────────────────────────────────
        dest = RAW_DOCS_DIR / file.filename
        with open(dest, "wb") as f:
            f.write(content)
        logger.info(f"Saved '{file.filename}' ({size_mb:.1f} MB)")

        # ── Index ─────────────────────────────────────────────────────────────
        try:
            num_chunks = _index_document(dest)
        except Exception as exc:
            logger.error(f"Indexing failed for '{file.filename}': {exc}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to index '{file.filename}': {str(exc)}",
            )

        results.append(
            UploadResponse(
                filename=file.filename,
                chunks_indexed=num_chunks,
                message=f"Successfully indexed {num_chunks} sections.",
            )
        )

    return results


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents():
    """Return all documents currently indexed in the vector store."""
    retriever = get_retriever()
    docs = retriever.list_documents()
    return DocumentListResponse(documents=docs, total=len(docs))


@router.delete("/documents/{filename}", response_model=DeleteResponse)
async def delete_document(filename: str):
    """Remove a document from the vector index and disk."""
    retriever = get_retriever()

    # Remove from vector DB
    retriever.delete_document(filename)

    # Remove from disk
    doc_path = RAW_DOCS_DIR / filename
    if doc_path.exists():
        doc_path.unlink()
        logger.info(f"Deleted file: {doc_path}")

    return DeleteResponse(
        filename=filename,
        message=f"'{filename}' removed from index and storage.",
    )


@router.get("/documents/stats")
async def document_stats():
    """Return index statistics."""
    retriever = get_retriever()
    return retriever.stats()
