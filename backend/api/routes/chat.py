"""
backend/api/routes/chat.py

POST /api/chat — RAG query endpoint.

FastAPI orchestrates the two-step RAG pipeline:
  1. retrieve_and_rerank()  — Pinecone vector search + BM25 + RRF + reranking
  2. generate_response()    — LLM generation + grounding + sanitization

FastAPI does NOT implement retrieval, reranking, RRF, grounding, or generation.
All that logic lives in backend/retrieval.py and backend/generation.py unchanged.

──────────────────────────────────────────────────────────────────────────────
TASK 6C NOTES
──────────────────────────────────────────────────────────────────────────────
- Pydantic schema handles all request validation (query, mode, chat_history).
- Mode validation is enforced by Pydantic Literal["User","Research","Debug"].
- Query empty/whitespace validation is enforced by Pydantic field_validator.
- Chat history length limit (MAX_CHAT_HISTORY_MESSAGES=20) is enforced by
  Pydantic max_length on the list field.
- Chat history is client-supplied per request and is NOT persisted or cached
  server-side. There is no session store, Redis, database, or background
  task that retains chat history.
──────────────────────────────────────────────────────────────────────────────
"""

import logging
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from backend.api.dependencies import get_current_user_id
from backend.api.schemas import (
    ChatRequest,
    ChatResponse,
    EvidenceItem,
    LatencyBreakdown,
    SourceItem,
)
from backend.generation import generate_response
from backend.retrieval import retrieve_and_rerank

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post(
    "",
    response_model=ChatResponse,
    summary="Query the RAG system",
    responses={
        400: {"description": "Invalid request (empty query, bad mode, etc.)"},
        401: {"description": "Missing or invalid user identity"},
        500: {"description": "Retrieval or generation failure"},
    },
)
async def chat(
    request: ChatRequest,
    user_id: str = Depends(get_current_user_id),
) -> ChatResponse:
    """
    Runs the full RAG pipeline for the requesting user:

      retrieve_and_rerank() → context chunks from Pinecone + BM25 + RRF
           ↓
      generate_response() → LLM answer + grounding verification
           ↓
      ChatResponse (structured JSON)

    Mode options: User (fast, lightweight rerank), Research (MMR + HyDE),
    Debug (full fusion retriever).

    Returns a valid ChatResponse even when the corpus is empty — the answer
    will state that no documents were found (not a 500 error).

    All request validation (query, mode, chat_history) is handled by the
    Pydantic ChatRequest schema before this handler is invoked.
    """
    total_start = time.perf_counter()

    # ── Step 1: Retrieval ────────────────────────────────────────────────────
    try:
        retrieval_result = await run_in_threadpool(
            retrieve_and_rerank,
            user_id,
            request.query,
            request.mode,
        )
    except Exception:
        logger.exception(
            "Retrieval failed for user=%s mode=%s", user_id, request.mode,
        )
        raise HTTPException(status_code=500, detail="Retrieval failed.")

    context_str: str = retrieval_result["context_str"]
    nodes: list[dict] = retrieval_result["nodes"]
    query_rewrites: list[str] = retrieval_result["query_rewrites"]
    retrieval_latency: float = retrieval_result["latency"]

    # ── Step 2: Generation ───────────────────────────────────────────────────
    gen_start = time.perf_counter()
    try:
        gen_result = await run_in_threadpool(
            generate_response,
            request.query,
            context_str,
            nodes,
            [m.model_dump() for m in request.chat_history],
            request.mode,
        )
    except Exception:
        logger.exception(
            "Generation failed for user=%s mode=%s", user_id, request.mode,
        )
        raise HTTPException(status_code=500, detail="Generation failed.")

    generation_latency = round(time.perf_counter() - gen_start, 4)
    total_latency = round(time.perf_counter() - total_start, 4)

    # ── Build Evidence list ──────────────────────────────────────────────────
    evidence_items: list[EvidenceItem] = []
    raw_evidence = gen_result.get("evidence") or []
    for item in raw_evidence:
        if isinstance(item, dict):
            evidence_items.append(
                EvidenceItem(
                    chunk_id=item.get("chunk_id", ""),
                    source=item.get("source", ""),
                    page=item.get("page", "?"),
                    score=float(item.get("score", 0.0)),
                    content=item.get("content", ""),
                )
            )

    # ── Build Sources list ───────────────────────────────────────────────────
    source_items: list[SourceItem] = []
    for node in nodes:
        source_items.append(
            SourceItem(
                chunk_id=node.get("chunk_id", ""),
                source=node.get("source", ""),
                page=node.get("page", "?"),
                score=round(float(node.get("score", 0.0)), 4),
                content=node.get("content", ""),
            )
        )

    logger.info(
        "chat user=%s mode=%s grounded=%s retrieval=%.2fs generation=%.2fs total=%.2fs",
        user_id,
        request.mode,
        gen_result.get("grounded", False),
        retrieval_latency,
        generation_latency,
        total_latency,
    )

    return ChatResponse(
        answer=gen_result.get("answer", ""),
        grounded=gen_result.get("grounded", False),
        grounding_status=gen_result.get("grounding_status", "UNKNOWN"),
        evidence=evidence_items,
        confidence=gen_result.get("confidence"),
        sources=source_items,
        query_rewrites=query_rewrites,
        latency=LatencyBreakdown(
            retrieval=round(retrieval_latency, 4),
            generation=generation_latency,
            total=total_latency,
        ),
        error=gen_result.get("error"),
    )
