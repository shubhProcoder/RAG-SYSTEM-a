# backend/vectorstore.py
"""
Abstract VectorStore interface for the RAG pipeline.

Every method requires user_id as a mandatory argument — no defaults.
This interface exactly matches what ingestion.py and retrieval.py
currently produce/consume, so swapping implementations requires
zero changes to retrieval or generation logic.
"""

from abc import ABC, abstractmethod
from typing import Any


class VectorStore(ABC):
    """Abstract base class for vector storage backends."""

    @abstractmethod
    def add_nodes(
        self,
        user_id: str,
        document_id: str,
        nodes: list,
        embeddings: list[list[float]],
    ) -> None:
        """Store nodes with their embeddings. Metadata must include
        user_id, document_id, and content_hash on each node."""
        ...

    @abstractmethod
    def search(
        self,
        user_id: str,
        query_embedding: list[float],
        top_k: int,
    ) -> list:
        """Return top_k nodes matching the query, scoped to user_id.
        Returns list[NodeWithScore]."""
        ...

    @abstractmethod
    def delete_document(self, user_id: str, document_id: str) -> None:
        """Delete all chunks belonging to (user_id, document_id)."""
        ...

    @abstractmethod
    def list_documents(self, user_id: str) -> list[dict]:
        """Return list of dicts with keys 'document_id' and 'file_name',
        sorted by file_name, deduplicated by document_id."""
        ...

    @abstractmethod
    def is_document_indexed(self, user_id: str, content_hash: str) -> bool:
        """Return True if a document with this content_hash already
        exists for this user."""
        ...

    @abstractmethod
    def get_corpus_size(self, user_id: str) -> int:
        """Return the number of chunks stored for this user."""
        ...

    @abstractmethod
    def get_all_nodes(self, user_id: str) -> list:
        """Return all TextNodes for this user. Required by BM25 retriever
        to build its per-user keyword index."""
        ...
