# RAG Document Intelligence System

A multi-tenant, production-oriented **Retrieval-Augmented Generation (RAG)** platform for PDF document intelligence, featuring hybrid retrieval (Pinecone dense vectors + BM25 sparse search + Reciprocal Rank Fusion), cross-encoder reranking, OCR fallback, evidence-attributed grounding, and a React + FastAPI full-stack architecture.

---

## Table of Contents

- [Technical Design & Architecture (TDA)](#technical-design--architecture-tda)
  - [System Architecture](#system-architecture)
  - [Core Design Decisions](#core-design-decisions)
  - [Retrieval Modes](#retrieval-modes)
  - [Multi-Tenancy & Security Seam](#multi-tenancy--security-seam)
- [Tech Stack](#tech-stack)
- [Repository Structure](#repository-structure)
- [API Reference](#api-reference)
- [Local Development Setup](#local-development-setup)
- [Environment Variables](#environment-variables)
- [Docker & Production Deployment](#docker--production-deployment)
- [Testing & Benchmarking](#testing--benchmarking)
- [Known Limitations & Roadmap](#known-limitations--roadmap)

---

## Technical Design & Architecture (TDA)

### System Architecture

```mermaid
flowchart TB
    User["User / Browser (React 19 + Vite SPA)"]

    subgraph API["FastAPI Service (backend/api/main.py)"]
        Auth["Identity Seam (X-User-ID header -> get_current_user_id)"]
        Health["GET /health"]
        DocRouter["/api/documents (list, upload, delete)"]
        ChatRouter["POST /api/chat"]
        Static["StaticFiles (/ -> frontend/dist when SERVE_FRONTEND=true)"]
    end

    subgraph Ingestion["Ingestion Pipeline (backend/ingestion.py)"]
        PDF["PyMuPDF Text Extraction + Tesseract OCR Fallback"]
        Enrich["Table/Diagram Enrichment + File-Locked Cache"]
        Chunk["SentenceSplitter / MarkdownElementNodeParser"]
        Embed["BAAI/bge-small-en-v1.5 (384-dim)"]
    end

    subgraph Retrieval["Retrieval & Generation Pipeline"]
        Vec["PineconeVectorStore (namespace=user_id)"]
        BM25["BM25Retriever (bm25s, per-user cache)"]
        RRF["Reciprocal Rank Fusion / QueryFusionRetriever"]
        Rerank["SentenceTransformerRerank (BAAI/bge-reranker-base)"]
        Gen["Groq Cloud LLM (OpenAILike) + Grounding & Citation Check"]
    end

    User -->|"HTTP/JSON + X-User-ID"| API
    DocRouter --> Ingestion
    Ingestion -->|"Upsert {document_id}#i"| Vec
    ChatRouter --> Retrieval
    Vec --> RRF
    BM25 --> RRF
    RRF --> Rerank
    Rerank --> Gen
    Gen -->|"ChatResponse (answer, evidence, sources, latency)"| User
```

### Core Design Decisions

1. **Decoupled API & RAG Core (`backend/api/` vs `backend/*.py`)**
   - `backend/api/routes/` acts strictly as an orchestration, validation (Pydantic `schemas.py`), and threadpool-offloading layer (`run_in_threadpool` for blocking I/O and model inference).
   - All RAG domain logic—ingestion, vector storage abstraction (`VectorStore` interface in `backend/vectorstore.py`), hybrid retrieval, and grounding—lives independently in `backend/`.

2. **Hybrid Retrieval + Cross-Encoder Reranking (`backend/retrieval.py`)**
   - Combines dense semantic similarity (`BAAI/bge-small-en-v1.5`, 384 dimensions) via Pinecone with sparse lexical matching (`bm25s` via `llama-index-retrievers-bm25`) to capture both conceptual intent and exact identifiers/numbers.
   - Reranks top candidates using `BAAI/bge-reranker-base` (`TOP_K = 10`, `RERANK_TOP_N = 8`) before passing context to the LLM.

3. **Document Intelligence Ingestion (`backend/ingestion.py`)**
   - Extracts text per page with PyMuPDF (`fitz`) and falls back to `pytesseract` (Tesseract OCR) for image-heavy or scanned pages.
   - Detects structured tables and diagrams, enriches them for retrieval, and caches enrichment results with `filelock` (`enrichment_cache.json`) to prevent concurrent write corruption.

4. **Strict Grounding & Evidence Attribution (`backend/generation.py`)**
   - Enforces `[filename, Page X]` inline citations, numerical exactness, and question-type-aware prompt templates (`enumeration`, `explanation`, `numeric`, `comparative`).
   - Returns structured `evidence`, `sources`, `grounded` boolean, `grounding_status`, and per-stage `latency` (`retrieval`, `generation`, `total`).

5. **Single-Origin Container Packaging (`Dockerfile`)**
   - Multi-stage build: Stage 1 (`node:22-slim`) compiles the React/TypeScript frontend into `frontend/dist`; Stage 2 (`python:3.11-slim`) installs Tesseract OCR, Python dependencies, and runs `uvicorn backend.api.main:app` with `SERVE_FRONTEND=true` to serve both API routes and static SPA assets from a single origin.

### Retrieval Modes

| Mode | Behavior | Best For |
| :--- | :--- | :--- |
| `User` | Fast hybrid retrieval with lightweight reranking and evidence attribution | Everyday Q&A and low-latency demos |
| `Research` | Deeper retrieval with MMR / HyDE query expansion | Multi-document synthesis and complex queries |
| `Debug` | Full fusion retriever with expanded diagnostic metadata | Evaluating retrieval quality and chunk scores |

### Multi-Tenancy & Security Seam

- **Current (Dev Seam):** `get_current_user_id()` in `backend/api/dependencies.py` requires an explicit `X-User-ID` header (no default fallback; returns `401` if missing or blank).
- **Storage Isolation:** `PineconeVectorStore` (`backend/pinecone_store.py`) isolates every tenant using `namespace=user_id` and deterministic vector IDs (`{document_id}#{chunk_index}`), ensuring zero cross-tenant leakage on search or deletion.
- **Production Auth Path:** Designed so `get_current_user_id()` can be swapped to verify JWT/session claims without modifying `ingestion.py`, `retrieval.py`, or `pinecone_store.py`.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 19, TypeScript, Vite 8, Custom CSS Design Tokens |
| **API Layer** | FastAPI, Uvicorn, Pydantic v2 |
| **RAG Orchestration** | LlamaIndex (`0.14.15`), `llama-index-retrievers-bm25` (`bm25s`) |
| **Embeddings & Reranking** | `BAAI/bge-small-en-v1.5`, `BAAI/bge-reranker-base` (`sentence-transformers`) |
| **Vector Database** | Pinecone Serverless (`pinecone>=5.0.0`, cosine, 384-dim); legacy ChromaDB adapter retained |
| **LLM Inference** | Groq Cloud via OpenAI-compatible `OpenAILike` client |
| **PDF & OCR** | PyMuPDF (`fitz`), `pytesseract`, Pillow, `tesseract-ocr` |
| **Containerization** | Multi-stage Docker (`node:22-slim` + `python:3.11-slim`) |

---

## Repository Structure

```text
.
├── backend/
│   ├── api/
│   │   ├── main.py              # FastAPI app factory, CORS, startup checks, static serving
│   │   ├── dependencies.py      # X-User-ID identity extraction seam
│   │   ├── schemas.py           # Pydantic request/response contracts
│   │   └── routes/
│   │       ├── health.py        # GET /health liveness probe
│   │       ├── documents.py     # GET/POST/DELETE /api/documents
│   │       └── chat.py          # POST /api/chat
│   ├── config.py                # Env loading and startup config validation
│   ├── embedding.py             # BGE-small singleton loader
│   ├── llm.py                   # Groq OpenAILike singleton & startup connectivity check
│   ├── vectorstore.py           # Abstract VectorStore interface
│   ├── pinecone_store.py        # Multi-tenant Pinecone implementation
│   ├── chroma_store.py          # Legacy local ChromaDB implementation
│   ├── ingestion.py             # PDF extraction, OCR, enrichment, chunking, indexing
│   ├── retrieval.py             # Hybrid vector + BM25 + RRF + reranking
│   └── generation.py            # Prompting, LLM generation, grounding & sanitization
├── frontend/
│   ├── src/
│   │   ├── components/          # AppLayout, DocumentPanel, ChatPanel, MessageBubble
│   │   ├── hooks/               # useDocuments, useChat
│   │   └── lib/                 # API client (client.ts), types, identity helper
│   ├── vite.config.ts
│   └── package.json
├── tests/                       # Tenancy isolation, cache concurrency, table heuristic scripts
├── backend_quality_gate.py      # End-to-end backend verification gate
├── user_mode_benchmark.py       # 15-query grounding & latency benchmark
├── app.py                       # Legacy Streamlit demo UI
├── Dockerfile                   # Multi-stage production build
├── requirements.txt
└── .env.example
```

---

## API Reference

All `/api/*` endpoints require the `X-User-ID` request header.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Lightweight liveness probe returning `{"status": "ok"}` |
| `GET` | `/api/documents` | List indexed documents for the current `X-User-ID` |
| `POST` | `/api/documents/upload` | Upload & index a PDF (`multipart/form-data`, max `50 MB`) |
| `DELETE` | `/api/documents/{document_id}` | Delete a document's vectors from the user's namespace |
| `POST` | `/api/chat` | Run hybrid retrieval + grounded generation (`query`, `mode`, `chat_history`) |

Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/redoc` when the backend is running.

---

## Local Development Setup

### Prerequisites

- Python 3.11+
- Node.js 20+ (22 recommended)
- Tesseract OCR (`brew install tesseract` on macOS, `apt-get install tesseract-ocr` on Linux)
- A [Pinecone](https://www.pinecone.io/) API key and a [Groq](https://console.groq.com/) API key

### 1. Configure Environment

```bash
cp .env.example .env
# Edit .env with your PINECONE_API_KEY and GROQ_API_KEY
```

### 2. Start the Backend API

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

uvicorn backend.api.main:app --reload --port 8000
```

### 3. Start the Frontend (Separate Terminal)

```bash
cd frontend
npm ci
npm run dev
```

The Vite dev server runs at `http://localhost:5173` (ensure `VITE_API_BASE_URL=http://localhost:8000` in `frontend/.env.development`).

---

## Environment Variables

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `PINECONE_API_KEY` | Yes | — | Pinecone API key for vector storage |
| `PINECONE_INDEX_NAME` | No | `rag-index` | Target Pinecone index name (384-dim, cosine) |
| `GROQ_API_KEY` | Yes | — | Groq Cloud API key for LLM generation |
| `GROQ_BASE_URL` | No | `https://api.groq.com/openai/v1` | OpenAI-compatible inference base URL |
| `GROQ_MODEL` | No | `openai/gpt-oss-120b` | LLM model identifier |
| `FRONTEND_ORIGIN` | No | `*` | Comma-separated CORS allowed origins |
| `SERVE_FRONTEND` | No | `false` | Set `true` to serve `frontend/dist` from FastAPI |
| `PORT` | No | `8000` | Server bind port |

---

## Docker & Production Deployment

Build and run the single-origin production image locally:

```bash
docker build -t rag-system .
docker run -p 8000:8000 --env-file .env rag-system
```

> **Resource Note:** Because `BAAI/bge-small-en-v1.5` and `BAAI/bge-reranker-base` run locally inside the container via `sentence-transformers` / PyTorch, production deployments (e.g., Railway, Render, Fly.io) should allocate **at least 2–4 GB RAM** to avoid OOM kills during model initialization or first query.

---

## Testing & Benchmarking

- **Tenancy Isolation (All 3 Modes):**
  ```bash
  python tests/test_tenancy_isolation.py
  ```
- **Cache Concurrency & Table Heuristics:**
  ```bash
  python tests/test_cache_concurrency.py
  python tests/test_table_heuristic.py
  ```
- **Backend Quality Gate:**
  ```bash
  python backend_quality_gate.py
  ```
- **User Mode Grounding Benchmark:**
  ```bash
  python user_mode_benchmark.py
  ```

---

## Known Limitations & Roadmap

- **Authentication:** Replace the `X-User-ID` dev header seam in `backend/api/dependencies.py` with verified JWT/OAuth authentication before public multi-user launch.
- **Test Harness:** Convert standalone scripts in `tests/` into proper `pytest` assertions (`test_*` functions) with mocked external services for CI/CD.
- **Startup Resilience:** `verify_llm_connection()` currently raises on startup failure; moving this to a non-blocking readiness check prevents cold-start crashes during transient upstream outages.
- **Inference Footprint:** Offloading embeddings/reranking to hosted inference APIs (or lazy-loading with sufficient RAM) will dramatically reduce container image size and memory requirements.
