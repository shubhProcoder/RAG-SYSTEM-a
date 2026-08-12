# backend/chroma_store.py
"""
ChromaVectorStore — wraps the existing Chroma logic from ingestion.py.

This is a wrap, not a rewrite. Same where filters, same metadata fields,
same $and compound-filter syntax. Produces byte-identical behavior to
the previous direct-Chroma code.
"""

import chromadb
import logging

from llama_index.core.schema import TextNode

from backend.vectorstore import VectorStore
from backend.config import CHROMA_DB_PATH, CHROMA_COLLECTION_NAME

logger = logging.getLogger(__name__)


class ChromaVectorStore(VectorStore):
    """VectorStore implementation backed by ChromaDB."""

    def __init__(self):
        self._db = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        self._collection = self._db.get_or_create_collection(CHROMA_COLLECTION_NAME)

    @property
    def collection(self):
        """Expose raw collection for LlamaIndex ChromaVectorStore interop.
        Used by get_vector_index() to build the LlamaIndex retriever."""
        return self._collection

    def add_nodes(
        self,
        user_id: str,
        document_id: str,
        nodes: list,
        embeddings: list[list[float]],
    ) -> None:
        """Store nodes with embeddings into ChromaDB."""
        ids = []
        documents = []
        metadatas = []
        for node in nodes:
            ids.append(node.node_id if hasattr(node, 'node_id') else node.id_)
            documents.append(node.get_content())
            meta = dict(node.metadata) if node.metadata else {}
            meta["user_id"] = user_id
            meta["document_id"] = document_id
            metadatas.append(meta)

        self._collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )

    def search(
        self,
        user_id: str,
        query_embedding: list[float],
        top_k: int,
    ) -> list:
        """Query ChromaDB scoped to user_id. Returns raw Chroma results."""
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where={"user_id": user_id},
            include=["documents", "metadatas", "distances"],
        )
        return results

    def delete_document(self, user_id: str, document_id: str) -> None:
        """Delete all chunks for (user_id, document_id)."""
        self._collection.delete(
            where={"$and": [{"user_id": user_id}, {"document_id": document_id}]}
        )
        logger.info(f"Deleted document_id={document_id} for user_id={user_id}")

    def list_documents(self, user_id: str) -> list[dict]:
        """Return deduplicated list of {file_name, document_id} for this user."""
        results = self._collection.get(
            where={"user_id": user_id}, include=["metadatas"]
        )
        metadatas = results.get("metadatas", []) or []
        files_map = {}
        for meta in metadatas:
            if meta and "file_name" in meta and "document_id" in meta:
                doc_id = meta["document_id"]
                if doc_id not in files_map:
                    files_map[doc_id] = {
                        "file_name": meta["file_name"],
                        "document_id": doc_id,
                    }
        return sorted(list(files_map.values()), key=lambda x: x["file_name"])

    def is_document_indexed(self, user_id: str, content_hash: str) -> bool:
        """Check if a document with this content_hash exists for this user."""
        results = self._collection.get(
            where={"$and": [{"user_id": user_id}, {"content_hash": content_hash}]}
        )
        return len(results.get("ids", [])) > 0

    def get_corpus_size(self, user_id: str) -> int:
        """Return chunk count for this user."""
        return len(
            self._collection.get(where={"user_id": user_id}).get("ids", [])
        )

    def get_all_nodes(self, user_id: str) -> list:
        """Return all TextNodes for this user. Used by BM25 retriever."""
        results = self._collection.get(
            where={"user_id": user_id}, include=["documents", "metadatas"]
        )
        if not results or not results.get("ids"):
            return []

        nodes = []
        for doc_text, meta, node_id in zip(
            results.get("documents", []),
            results.get("metadatas", []),
            results.get("ids", []),
        ):
            nodes.append(TextNode(text=doc_text, id_=node_id, metadata=meta))
        return nodes

    def get_total_count(self) -> int:
        """Return total collection count (all users). Used for debug logging."""
        return self._collection.count()
