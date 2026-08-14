"""
backend/api/routes/health.py

GET /health — liveness probe.

Does NOT call the LLM, Pinecone, or any RAG function.
Returns {"status": "ok"} immediately.
"""

from fastapi import APIRouter
from backend.api.schemas import HealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness probe",
    tags=["Health"],
)
def health_check() -> HealthResponse:
    """Returns OK immediately. No backend I/O."""
    return HealthResponse(status="ok")
