"""
chunking.py — Section-aware PDF text extraction and chunking.

Uses pdfplumber for robust PDF parsing.
"""

import logging
import re
from pathlib import Path
from typing import List
from dataclasses import dataclass

import pdfplumber

logger = logging.getLogger(__name__)

DEFAULT_CHUNK_SIZE = 1200
DEFAULT_CHUNK_OVERLAP = 150
MIN_CHUNK_SIZE = 100

@dataclass
class Chunk:
    text: str
    source: str          # original filename
    page: int            # 1-based page number
    section: str         # nearest detected heading (or "")
    chunk_id: str        # unique id for this chunk
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

def extract_text_from_pdf(pdf_path: Path) -> List[Chunk]:
    """
    Extract text from PDF while preserving section structure.
    Returns list of Chunk objects.
    """
    chunks = []
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            full_text = ""
            
            for page_num, page in enumerate(pdf.pages, 1):
                try:
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        full_text += f"\n\n--- Page {page_num} ---\n\n{page_text}"
                except Exception as e:
                    logger.warning(f"Error extracting page {page_num}: {e}")
                    continue
            
            # If no text extracted, return empty list
            if not full_text.strip():
                logger.warning(f"No text extracted from {pdf_path.name}")
                return []
            
            # Split into sections based on common legal patterns
            sections = split_into_sections(full_text)
            
            # Further split large sections into chunks
            chunk_idx = 0
            for section in sections:
                if len(section) <= DEFAULT_CHUNK_SIZE:
                    if len(section.strip()) >= MIN_CHUNK_SIZE:
                        chunks.append(Chunk(
                            text=section.strip(),
                            source=pdf_path.name,
                            page=1,  # We'll extract page info from text
                            section="",
                            chunk_id=f"{pdf_path.stem}_{chunk_idx}",
                            metadata={"source": pdf_path.name, "page": 1, "section": ""}
                        ))
                        chunk_idx += 1
                else:
                    # Split large section with overlap
                    section_chunks = split_large_text(section, DEFAULT_CHUNK_SIZE, DEFAULT_CHUNK_OVERLAP)
                    for chunk_text in section_chunks:
                        chunks.append(Chunk(
                            text=chunk_text,
                            source=pdf_path.name,
                            page=1,
                            section="",
                            chunk_id=f"{pdf_path.stem}_{chunk_idx}",
                            metadata={"source": pdf_path.name, "page": 1, "section": ""}
                        ))
                        chunk_idx += 1
                    
    except Exception as e:
        logger.error(f"Failed to extract PDF {pdf_path}: {e}")
        return []
    
    logger.info(f"Extracted {len(chunks)} chunks from {pdf_path.name}")
    return chunks

def chunk_pdf(pdf_path: Path) -> List[Chunk]:
    """
    Alias for extract_text_from_pdf for backward compatibility.
    """
    return extract_text_from_pdf(pdf_path)

def split_into_sections(text: str) -> List[str]:
    """
    Split text into sections based on legal document patterns.
    """
    # Common legal section patterns
    section_patterns = [
        r'\n\s*(?:ARTICLE|Article|Section|§)\s+\d+[A-Z]*\.?',
        r'\n\s*\d+\.\s+[A-Z][^.]*',  # Numbered sections
        r'\n\s*[A-Z]+\s*\n',  # All caps headings
        r'\n\s*\d+\.\s+[A-Z][^.]*\n',  # Numbered with title
    ]
    
    # Try to find section breaks
    for pattern in section_patterns:
        matches = list(re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE))
        if len(matches) >= 2:  # Found multiple sections
            sections = []
            start = 0
            
            for match in matches[1:]:  # Skip first match as start
                section_text = text[start:match.start()].strip()
                if section_text:
                    sections.append(section_text)
                start = match.start()
            
            # Add final section
            if start < len(text):
                final_section = text[start:].strip()
                if final_section:
                    sections.append(final_section)
            
            if sections:
                return sections
    
    # If no clear sections found, return as single section
    return [text.strip()] if text.strip() else []

def split_large_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    """
    Split large text into chunks with overlap.
    """
    if len(text) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        
        # Try to break at sentence boundary
        if end < len(text):
            # Look for sentence endings near chunk_size
            sentence_end = max(
                text.rfind('.', start, end),
                text.rfind('!', start, end),
                text.rfind('?', start, end)
            )
            
            if sentence_end > start + chunk_size // 2:
                end = sentence_end + 1
            else:
                # Try to break at word boundary
                word_end = text.rfind(' ', start, end)
                if word_end > start:
                    end = word_end
        
        chunk = text[start:end].strip()
        if chunk and len(chunk) >= MIN_CHUNK_SIZE:
            chunks.append(chunk)
        
        start = max(start + 1, end - overlap)
    
    return chunks
