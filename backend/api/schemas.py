"""
backend/api/schemas.py

Pydantic request and response models for the REST API.

These models define the wire contract between the API layer and callers.
They are deliberately decoupled from the internal backend data structures
so that the internal representation can change without breaking the API contract.

──────────────────────────────────────────────────────────────────────────────
API-LEVEL CONSTRAINTS (introduced in Task 6C)
──────────────────────────────────────────────────────────────────────────────
The following are API-boundary protections and are NOT existing RAG-layer
constraints:
  - MAX_QUERY_LENGTH = 4000 (API request validation)
  - MAX_CHAT_HISTORY_MESSAGES = 20 (API request validation)
──────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# API-level constants (NOT RAG-layer constraints)
# ---------------------------------------------------------------------------

MAX_QUERY_LENGTH = 4000
MAX_CHAT_HISTORY_MESSAGES = 20


# ---------------------------------------------------------------------------
# Error response
# ---------------------------------------------------------------------------

class ErrorResponse(BaseModel):
    """Standard error response body returned by all error paths."""
    detail: str


# ---------------------------------------------------------------------------
# /api/documents
# ---------------------------------------------------------------------------

class DocumentResponse(BaseModel):
    """A single document summary. Exposed by list, upload, and delete endpoints."""
    document_id: str
    file_name: str


class DocumentListResponse(BaseModel):
    """Response for GET /api/documents."""
    documents: list[DocumentResponse]


class UploadResponse(BaseModel):
    """Response for POST /api/documents/upload."""
    message: str
    document_id: str
    file_name: str
    pages_indexed: int


class DeleteResponse(BaseModel):
    """Response for DELETE /api/documents/{document_id}."""
    message: str
    document_id: str


# ---------------------------------------------------------------------------
# /api/chat — request models
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
    """A single turn in chat history (optional, sent by the caller).

    Roles must be 'user' or 'assistant'. These match the existing
    RAG pipeline's expectations in generate_response().
    Content must be non-empty.
    """
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Chat message content must not be empty or whitespace.")
        return v


class ChatRequest(BaseModel):
    """Request body for POST /api/chat.

    API-level constraints (introduced in Task 6C, not RAG-layer constraints):
      - query: 1–4000 characters, must not be whitespace-only
      - mode: one of User, Research, Debug (matches existing RAG modes)
      - chat_history: 0–20 messages
    """
    query: str = Field(
        ...,
        min_length=1,
        max_length=MAX_QUERY_LENGTH,
        description="The user's question. Must not be empty or whitespace-only.",
    )
    mode: Literal["User", "Research", "Debug"] = Field(
        default="User",
        description="RAG retrieval mode. Determines the pipeline path.",
    )
    chat_history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=MAX_CHAT_HISTORY_MESSAGES,
        description=(
            f"Previous conversation turns. Maximum {MAX_CHAT_HISTORY_MESSAGES} messages."
        ),
    )

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Query must not be empty or whitespace.")
        return v


# ---------------------------------------------------------------------------
# /api/chat — response models
# ---------------------------------------------------------------------------

class EvidenceItem(BaseModel):
    """One grounding evidence entry (User mode only)."""
    chunk_id: str
    source: str
    page: Any          # page label may be int or "?" string
    score: float
    content: str


class SourceItem(BaseModel):
    """One source chunk from the retrieval pipeline."""
    chunk_id: str
    source: str
    page: Any          # page label may be int or "?" string
    score: float
    content: str


class LatencyBreakdown(BaseModel):
    retrieval: float
    generation: float
    total: float


class ChatResponse(BaseModel):
    """Response for POST /api/chat.

    All fields preserve the existing RAG pipeline output contract.
    The frontend can rely on this shape being stable.
    """
    answer: str
    grounded: bool
    grounding_status: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    confidence: Optional[str] = None
    sources: list[SourceItem] = Field(default_factory=list)
    query_rewrites: list[str] = Field(default_factory=list)
    latency: LatencyBreakdown
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# /health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
