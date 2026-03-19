"""
compare.py — API routes for cross-document comparison and role metadata.
"""

import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from rag.comparator import compare_across_documents
from rag.personas import get_all_roles

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["compare"])


class CompareRequest(BaseModel):
    topic: str = Field(..., min_length=3, max_length=500,
                       example="termination clause")


class ExcerptOut(BaseModel):
    source: str
    page: int
    section: str
    text: str


class CompareResponse(BaseModel):
    topic: str
    document_count: int
    excerpts: list[ExcerptOut]
    analysis: str
    model: str


@router.post("/compare", response_model=CompareResponse)
async def compare_documents(req: CompareRequest):
    """
    Compare how multiple indexed documents handle the same legal topic.

    Example topics:
    - "termination clause"
    - "liability cap"
    - "governing law"
    - "payment terms"
    - "intellectual property ownership"
    """
    try:
        result = await compare_across_documents(topic=req.topic)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error(f"Comparison error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Comparison failed: {str(exc)}")

    return CompareResponse(
        topic=result.topic,
        document_count=len(result.excerpts),
        excerpts=[
            ExcerptOut(
                source=ex.source,
                page=ex.page,
                section=ex.section,
                text=ex.text,
            )
            for ex in result.excerpts
        ],
        analysis=result.analysis,
        model=result.model,
    )


@router.get("/roles")
async def list_roles():
    """Return available answer persona roles for the frontend."""
    return {"roles": get_all_roles()}
