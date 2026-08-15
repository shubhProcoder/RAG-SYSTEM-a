"""
backend/api/dependencies.py

FastAPI dependency functions shared across routes.

──────────────────────────────────────────────────────────────────────────────
DEV-ONLY NOTICE
──────────────────────────────────────────────────────────────────────────────
get_current_user_id() extracts the user identity from the X-User-ID HTTP
header. This is an identity-injection seam for local development ONLY.

In Task 6F this dependency will be replaced with a function that:
  1. Validates a JWT / session token from the Authorization header.
  2. Extracts the verified user_id from the token claims.
  3. Returns a cryptographically verified user_id.

The RAG backend (ingestion.py, retrieval.py, pinecone_store.py) does NOT
need to change at that point — only this file changes.
──────────────────────────────────────────────────────────────────────────────
"""

import logging
from typing import Optional

from fastapi import Header, HTTPException

logger = logging.getLogger(__name__)


def get_current_user_id(
    x_user_id: Optional[str] = Header(
        default=None,
        description=(
            "DEV-ONLY: User identity header. "
            "Will be replaced by verified JWT claims in Task 6F."
        ),
        examples=["demo-user"],
    )
) -> str:
    """
    DEV-ONLY: Extract user_id from the X-User-ID request header.

    Returns HTTP 401 if the header is missing.
    Returns HTTP 401 if the header value is empty or whitespace-only.

    There is NO default user_id. There is NO fallback identity.
    Every request must carry an explicit user identity.

    Does NOT perform authentication — this is a development seam only.
    """
    if x_user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Missing X-User-ID header. Authentication required.",
        )

    user_id = x_user_id.strip()
    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="X-User-ID header must not be empty. Authentication required.",
        )

    return user_id
