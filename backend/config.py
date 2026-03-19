from pydantic_settings import BaseSettings
from typing import List
import os

class Settings(BaseSettings):
    # Ollama Configuration
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"  # Upgraded to best available open model
    ollama_embedding_model: str = "nomic-embed-text"
    
    # ChromaDB Configuration
    chroma_db_path: str = "./data/vector_db"
    chroma_collection_name: str = "legal_documents"
    
    # FastAPI Configuration
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True
    
    # RAG Configuration
    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k_retrieval: int = 5
    rerank_top_k: int = 3
    
    # File Upload Configuration
    max_file_size: str = "50MB"
    allowed_extensions: List[str] = ["pdf"]
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

# Global settings instance
settings = Settings()

# Convert max_file_size to bytes
def get_max_file_size_bytes() -> int:
    size_str = settings.max_file_size.upper()
    if size_str.endswith('MB'):
        return int(size_str[:-2]) * 1024 * 1024
    elif size_str.endswith('KB'):
        return int(size_str[:-2]) * 1024
    elif size_str.endswith('GB'):
        return int(size_str[:-2]) * 1024 * 1024 * 1024
    else:
        return int(size_str)
