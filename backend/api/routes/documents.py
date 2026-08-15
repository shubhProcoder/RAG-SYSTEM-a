"""
backend/api/routes/documents.py

Document management endpoints:
  GET    /api/documents               — list indexed documents for this user
  POST   /api/documents/upload        — upload + ingest a PDF
  DELETE /api/documents/{document_id} — delete a document from the index

FastAPI orchestrates. All heavy lifting is delegated to:
  backend.ingestion.index_pdf()
  backend.ingestion.get_indexed_files()
  backend.ingestion.delete_file_from_index()
  backend.ingestion.is_file_indexed()

FastAPI does NOT access Pinecone directly.
FastAPI does NOT implement retrieval, BM25, RRF, reranking, or grounding.
"""

import hashlib
import logging
import os
import re
import time
import unicodedata

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.api.dependencies import get_current_user_id
from backend.api.schemas import (
    DeleteResponse,
    DocumentListResponse,
    DocumentResponse,
    UploadResponse,
)
from backend.config import MAX_FILE_SIZE_MB, UPLOAD_FOLDER
from backend.ingestion import (
    delete_file_from_index,
    get_indexed_files,
    index_pdf,
    is_file_indexed,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["Documents"])

_MAX_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize_filename(raw: str) -> str:
    """
    Sanitize user-supplied filename for safe filesystem storage.

    1. Strip the basename (reject path traversal: ../../evil.pdf).
    2. Normalize unicode to prevent confusable characters.
    3. Remove non-printable and shell-dangerous characters.
    4. Reject empty/whitespace-only names.
    5. Reject names that are only dots (. or ..).
    """
    # Extract just the filename, stripping any directory path.
    name = os.path.basename(raw).strip()

    # Normalize unicode
    name = unicodedata.normalize("NFKD", name)

    # Remove characters that are dangerous in filenames / shells
    # Allow: alphanumeric, dot, hyphen, underscore, space
    name = re.sub(r"[^\w.\- ]", "_", name)

    # Collapse consecutive underscores/spaces
    name = re.sub(r"[_ ]{2,}", "_", name)
    name = name.strip("_. ")

    if not name or name in (".", ".."):
        return ""

    return name


# ---------------------------------------------------------------------------
# GET /api/documents
# ---------------------------------------------------------------------------

@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List indexed documents for the current user",
    responses={
        401: {"description": "Missing or invalid user identity"},
        500: {"description": "Unexpected backend failure"},
    },
)
async def list_documents(
    user_id: str = Depends(get_current_user_id),
) -> DocumentListResponse:
    """
    Returns all documents indexed for this user in the vector store.
    Each entry contains document_id and file_name.
    Documents belonging to other users are never returned.
    """
    start = time.perf_counter()
    try:
        files = await run_in_threadpool(get_indexed_files, user_id)
    except Exception:
        logger.exception("Failed to list documents for user=%s", user_id)
        raise HTTPException(status_code=500, detail="Failed to retrieve document list.")

    docs = [
        DocumentResponse(
            document_id=f.get("document_id", ""),
            file_name=f.get("file_name", "unknown"),
        )
        for f in files
    ]
    elapsed = round(time.perf_counter() - start, 4)
    logger.info(
        "list_documents user=%s count=%d latency=%.4fs",
        user_id, len(docs), elapsed,
    )
    return DocumentListResponse(documents=docs)


# ---------------------------------------------------------------------------
# POST /api/documents/upload
# ---------------------------------------------------------------------------

@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=200,
    summary="Upload and ingest a PDF",
    responses={
        400: {"description": "Invalid file (not PDF, too large, empty)"},
        401: {"description": "Missing or invalid user identity"},
        409: {"description": "Document already indexed (duplicate content)"},
        500: {"description": "Unexpected ingestion failure"},
    },
)
async def upload_document(
    file: UploadFile = File(..., description="PDF file to ingest"),
    user_id: str = Depends(get_current_user_id),
) -> UploadResponse:
    """
    Accepts a PDF via multipart upload, validates it, saves to UPLOAD_FOLDER,
    then delegates to the existing ingestion pipeline (index_pdf).

    - Returns 400 for invalid requests (not PDF, too large, empty filename).
    - Returns 409 if the identical content is already indexed for this user.
    - Returns 500 for unexpected backend failures.

    The response includes document_id, file_name, and pages_indexed.
    """
    start = time.perf_counter()

    # --- Validate filename exists ---
    raw_filename = file.filename or ""
    if not raw_filename.strip():
        raise HTTPException(status_code=400, detail="Filename is required.")

    # --- Validate content type (lightweight: extension + MIME) ---
    content_type = file.content_type or ""
    if content_type != "application/pdf" and not raw_filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    # --- Sanitize filename ---
    safe_filename = _sanitize_filename(raw_filename)
    if not safe_filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename after sanitization.",
        )
    # Ensure the sanitized name keeps .pdf extension
    if not safe_filename.lower().endswith(".pdf"):
        safe_filename += ".pdf"

    # --- Read and size-check ---
    try:
        data = await file.read()
    except Exception:
        logger.exception("Failed to read uploaded file")
        raise HTTPException(status_code=500, detail="Failed to read uploaded file.")

    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(data) > _MAX_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds the {MAX_FILE_SIZE_MB} MB size limit.",
        )

    # --- Duplicate detection via content hash ---
    # Uses the same MD5 content_hash that index_pdf computes internally.
    # This check runs BEFORE writing the file to disk, avoiding unnecessary I/O.
    content_hash = hashlib.md5(data).hexdigest()
    try:
        already_indexed = await run_in_threadpool(is_file_indexed, user_id, content_hash)
    except Exception:
        logger.exception("Failed to check duplicate for user=%s", user_id)
        raise HTTPException(status_code=500, detail="Failed to check for duplicates.")

    if already_indexed:
        # Find the existing document_id so the client knows which doc it is.
        try:
            existing_files = await run_in_threadpool(get_indexed_files, user_id)
        except Exception:
            existing_files = []

        existing_doc_id = ""
        for f in existing_files:
            if f.get("file_name") == safe_filename:
                existing_doc_id = f.get("document_id", "")
                break

        raise HTTPException(
            status_code=409,
            detail="Document with identical content is already indexed.",
        )

    # --- Persist to UPLOAD_FOLDER ---
    dest_path = os.path.join(UPLOAD_FOLDER, safe_filename)
    try:
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        with open(dest_path, "wb") as f:
            f.write(data)
    except OSError:
        logger.exception("Failed to save uploaded file to disk")
        raise HTTPException(status_code=500, detail="Failed to save file.")

    # --- Delegate to existing ingestion pipeline ---
    try:
        pages_indexed = await run_in_threadpool(index_pdf, safe_filename, user_id)
    except FileNotFoundError:
        raise HTTPException(
            status_code=500,
            detail="File was written but could not be found by ingestion.",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception(
            "Ingestion failed for file=%s user=%s", safe_filename, user_id,
        )
        # Clean up saved file so a retry can re-upload cleanly.
        try:
            os.remove(dest_path)
        except OSError:
            pass
        raise HTTPException(
            status_code=500, detail="Ingestion failed. Please try again.",
        )

    # --- Discover the document_id assigned by index_pdf ---
    # index_pdf generates a UUID internally but returns only the page count.
    # We query get_indexed_files to find the document_id that was just created.
    document_id = ""
    try:
        files_after = await run_in_threadpool(get_indexed_files, user_id)
        # Match by file_name — in the common case, this is unique enough.
        # If the same filename was re-uploaded (content differs), there could
        # be multiple entries; we take the last one, which is the newest.
        for f in files_after:
            if f.get("file_name") == safe_filename:
                document_id = f.get("document_id", "")
    except Exception:
        logger.warning("Could not look up document_id after ingestion")

    elapsed = round(time.perf_counter() - start, 4)
    logger.info(
        "upload_document user=%s file=%s pages=%d doc_id=%s latency=%.4fs",
        user_id, safe_filename, pages_indexed, document_id, elapsed,
    )

    return UploadResponse(
        message="Indexed successfully.",
        document_id=document_id,
        file_name=safe_filename,
        pages_indexed=pages_indexed,
    )


# ---------------------------------------------------------------------------
# DELETE /api/documents/{document_id}
# ---------------------------------------------------------------------------

@router.delete(
    "/{document_id}",
    response_model=DeleteResponse,
    summary="Delete a document from the index",
    responses={
        401: {"description": "Missing or invalid user identity"},
        404: {"description": "Document not found for this user"},
        500: {"description": "Unexpected backend failure"},
    },
)
async def delete_document(
    document_id: str,
    user_id: str = Depends(get_current_user_id),
) -> DeleteResponse:
    """
    Removes the document identified by document_id from the vector store.
    Scoped strictly to the requesting user's namespace.

    Returns 404 if the document does not exist for this user.
    Does not reveal whether another user owns the document.
    """
    start = time.perf_counter()

    # Verify the document belongs to this user before deleting.
    try:
        files = await run_in_threadpool(get_indexed_files, user_id)
    except Exception:
        logger.exception(
            "Failed to list documents before delete for user=%s", user_id,
        )
        raise HTTPException(
            status_code=500, detail="Failed to verify document ownership.",
        )

    known_ids = {f.get("document_id") for f in files}
    if document_id not in known_ids:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        await run_in_threadpool(delete_file_from_index, user_id, document_id)
    except Exception:
        logger.exception(
            "Failed to delete document_id=%s user=%s", document_id, user_id,
        )
        raise HTTPException(status_code=500, detail="Failed to delete document.")

    elapsed = round(time.perf_counter() - start, 4)
    logger.info(
        "delete_document user=%s doc_id=%s latency=%.4fs",
        user_id, document_id, elapsed,
    )

    return DeleteResponse(
        message="Deleted successfully.",
        document_id=document_id,
    )
