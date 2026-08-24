"""
backend/api/main.py

FastAPI application factory for Task 6A.

Registers all routers and runs config validation on startup.
The existing Streamlit app (app.py) continues to work unchanged —
this API runs as a separate process on port 8000.

To start:
    uvicorn backend.api.main:app --reload --port 8000

Swagger UI available at:
    http://localhost:8000/docs
"""

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api.routes import chat, documents, health
from backend.config import validate_config
from backend.llm import verify_llm_connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title="RAG System API",
    description=(
        "REST API layer for the RAG System backend. "
        "Provides document management and chat (retrieval + generation) endpoints. "
        "Use X-User-ID header for user identity (dev mode)."
    ),
    version="6C",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
frontend_origin = os.getenv("FRONTEND_ORIGIN", "*")
allow_origins = [origin.strip() for origin in frontend_origin.split(",")] if frontend_origin else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def on_startup() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("RAG System API starting up (Task 6A)...")
    validate_config()
    # P1.5 Verification: Ping LLM to ensure reachability
    verify_llm_connection()
    logger.info("Config validated. API ready.")


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)

# ---------------------------------------------------------------------------
# Frontend Static Files (Single-Origin Deployment)
# ---------------------------------------------------------------------------
# When SERVE_FRONTEND=true, FastAPI serves the built React app from frontend/dist.
serve_frontend = os.getenv("SERVE_FRONTEND", "false").lower() == "true"

if serve_frontend:
    frontend_dist = os.path.join(os.getcwd(), "frontend", "dist")
    if os.path.isdir(frontend_dist):
        logger.info(f"Serving frontend from {frontend_dist}")
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
    else:
        logger.warning(f"SERVE_FRONTEND is true, but {frontend_dist} does not exist. Frontend will not be served.")

