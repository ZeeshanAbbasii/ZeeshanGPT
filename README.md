# ⚖️ ZeeshanGPT — AI Legal Document Assistant

> Upload legal contracts and policies. Ask questions in plain English.
> Get precise answers with citations, page numbers, and cross-document comparison.

![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_DB-orange?style=flat)
![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-black?style=flat)
![Python](https://img.shields.io/badge/Python-3.11-blue?style=flat&logo=python)

## 🏗️ Architecture Overview

```mermaid
graph TD
    A[User Upload PDF] --> B[PDF Processing]
    B --> C[pdfplumber Extraction]
    C --> D[Smart Chunking<br/>1200 chars + 150 overlap]
    D --> E[Metadata Extraction<br/>Page + Section Headers]
    
    E --> F[Embedding Generation<br/>nomic-embed-text]
    F --> G[ChromaDB Storage<br/>Cosine Similarity]
    
    H[User Query] --> I[Query Preprocessing<br/>Remove filler words]
    I --> J[Vector Search<br/>Top-K candidates]
    J --> K[Cross-Encoder Reranking<br/>ms-marco-MiniLM-L-6-v2]
    K --> L[Hybrid Search<br/>Semantic + Keyword]
    
    L --> M[Context Assembly<br/>Retrieved chunks + History]
    M --> N[LLM Generation<br/>llama3.1:8b]
    N --> O[Streaming Response<br/>SSE + Citations]
    
    O --> P[React Frontend<br/>Real-time UI Updates]
    
    style A fill:#e1f5fe
    style B fill:#f3e5f5
    style C fill:#e8f5e8
    style D fill:#fff3e0
    style E fill:#fce4ec
    style F fill:#f3e5f5
    style G fill:#e8eaf6
    style H fill:#e1f5fe
    style I fill:#f3e5f5
    style J fill:#e8f5e8
    style K fill:#fff3e0
    style L fill:#fce4ec
    style M fill:#f3e5f5
    style N fill:#e8eaf6
    style O fill:#e1f5fe
    style P fill:#f3e5f5
```

## 💡 Why I Built This

Most RAG demos are toy projects — one PDF, basic similarity search, no citations.  
I wanted to build something that solves a real problem: legal documents are dense, expensive to analyze, and most people can't afford a lawyer for every question.

ZeeshanGPT makes legal documents accessible to anyone with:
- **Precise citations** so you can verify information
- **Cross-document comparison** for contract analysis  
- **Professional UI** that's actually usable
- **Local processing** so your documents stay private

This isn't just another RAG demo — it's a practical tool for real legal document analysis.

## 🛠️ Technical Stack

### **Backend**
- **Framework:** FastAPI with async support
- **Vector DB:** ChromaDB with cosine similarity
- **Embeddings:** `nomic-embed-text` via Ollama
- **Reranker:** `cross-encoder/ms-marco-MiniLM-L-6-v2` for precision
- **PDF Processing:** pdfplumber library
- **LLM:** `llama3.1:8b` via Ollama
- **HTTP Client:** httpx for async requests

### **Frontend**
- **Framework:** React with modern hooks
- **Styling:** Custom CSS with light blue theme
- **UI Components:** Modular JSX architecture
- **API Integration:** Streaming responses with SSE
- **File Upload:** react-dropzone with validation

## 🚀 Features

### **Core Functionality**
- ✅ **Document Upload:** PDF validation and indexing
- ✅ **Semantic Search:** Vector similarity with reranking
- ✅ **Streaming Chat:** Real-time AI responses
- ✅ **Source Citations:** Precise document references
- ✅ **Cross-Document Comparison:** Structured analysis
- ✅ **Session Memory:** Smart history management
- ✅ **Query Preprocessing:** Optimized search accuracy
- ✅ **Hybrid Search:** Semantic + keyword matching

### **User Interface**
- ✅ **Clean Design:** Minimal, professional interface
- ✅ **Responsive Layout:** Sidebar + chat area
- ✅ **Light Blue Theme:** Consistent color scheme
- ✅ **Progress Indicators:** Upload and processing status
- ✅ **Error Handling:** User-friendly notifications

## 📊 Performance

- **Embedding:** Batch processed for efficiency
- **Storage:** Persistent ChromaDB with deduplication
- **Memory:** Smart session management
- **Accuracy:** Reranker improves retrieval quality significantly

## 🛠️ Configuration

### **Key Settings**
```python
# Backend (config.py)
OLLAMA_MODEL = "llama3.1:8b"
EMBEDDING_MODEL = "nomic-embed-text"
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 150
TOP_K_CANDIDATES = 20
TOP_N_RESULTS = 5
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
```

### **Environment**
```bash
# Requirements
Python 3.8+
Node.js 16+
Ollama (local)
```

## 🚀 Quick Start

1. **Start Backend:**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   python main.py
   ```

2. **Start Frontend:**
   ```bash
   cd frontend
   npm install
   npm start
   ```

3. **Upload Documents:**
   - Access http://localhost:3000
   - Drag PDF files to sidebar
   - Wait for indexing completion
   - Start asking questions

## 📁 Project Structure

```
ZeeshanGPT/
├── backend/
│   ├── main.py              # FastAPI entry point
│   ├── config.py            # Configuration settings
│   ├── rag/
│   │   ├── chunking.py     # PDF processing
│   │   ├── embedder.py     # Text embeddings
│   │   ├── retriever.py     # Vector search + reranking
│   │   ├── generator.py     # LLM generation
│   │   └── comparator.py    # Document comparison
│   └── routes/
│       ├── chat.py         # Chat API
│       ├── upload.py       # Upload API
│       └── compare.py      # Comparison API
└── frontend/
    ├── src/
    │   ├── App.jsx          # Main component
    │   ├── components/
    │   │   ├── ChatArea.jsx
    │   │   ├── Sidebar.jsx
    │   │   └── ComparePanel.jsx
    │   ├── utils/
    │   │   └── api.js
    │   └── index.css        # Styling
    ├── public/
    │   └── index.html
    └── package.json
```

## 🎯 Production Features

- **Scalable Architecture:** Modular design for easy extension
- **Error Recovery:** Robust error handling throughout
- **Performance Optimized:** Batch processing and caching
- **Secure:** Input validation and safe file handling
- **Maintainable:** Clean code structure with clear separation
- **User-Friendly:** Professional UI with helpful feedback
- **Privacy-First:** All processing happens locally

---

**ZeeshanGPT** - Enterprise-grade legal document analysis with modern RAG architecture.
