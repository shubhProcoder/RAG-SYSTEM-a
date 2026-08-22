# ============================================================
# Dockerfile — RAG System Production Image
# Multi-stage build: Node (frontend) + Python (backend)
# ============================================================

# ── Stage 1: Build React Frontend ────────────────────────────
FROM node:22-slim AS frontend-build

WORKDIR /app/frontend

# Install dependencies first (layer caching)
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

# Copy source and build
COPY frontend/ ./
RUN npm run build


# ── Stage 2: Python Production Runtime ───────────────────────
FROM python:3.11-slim AS production

# System dependencies for PyMuPDF, OCR (Tesseract), and sentence-transformers
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libmupdf-dev \
        gcc \
        g++ \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies (layer caching)
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY backend/ ./backend/

# Copy built frontend from Stage 1
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

# Copy app.py (Streamlit demo, not started in production)
COPY app.py ./

# Runtime configuration
ENV SERVE_FRONTEND=true
ENV PORT=8000
ENV PYTHONUNBUFFERED=1

# Health check
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT}/health')" || exit 1

EXPOSE ${PORT}

# Production startup — no --reload, bind 0.0.0.0
CMD uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT}
