"""
main.py — FastAPI application entry point.
"""

from contextlib import asynccontextmanager
import logging
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from rag.embedder import get_embedder
from rag.retriever import get_retriever
from rag.generator import get_generator
from routes.upload import router as upload_router
from routes.chat import router as chat_router
from routes.compare import router as compare_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AI Legal Copilot...")
    get_embedder()
    get_retriever()
    get_generator()
    logger.info("RAG pipeline ready.")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="AI Legal Copilot",
    description="RAG-powered legal document assistant",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router)
app.include_router(chat_router)
app.include_router(compare_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.url}: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


@app.get("/health")
async def health():
    embedder_ok = get_embedder().health_check()
    generator_ok = get_generator().health_check()
    stats = get_retriever().stats()
    return {
        "status": "ok" if embedder_ok and generator_ok else "degraded",
        "embedder": embedder_ok,
        "generator": generator_ok,
        "indexed_documents": stats["document_count"],
        "total_chunks": stats["total_chunks"],
        "documents": stats["documents"],
    }


@app.get("/")
async def root():
    return {"message": "AI Legal Copilot API", "docs": "/docs", "health": "/health"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
