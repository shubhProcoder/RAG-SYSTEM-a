# backend/pinecone_store.py
"""
PineconeVectorStore — implements the VectorStore interface for Pinecone.
Ensures strict tenant isolation via namespaces and deterministic vector IDs.
"""

import time
import logging
from typing import List, Dict, Any

from pinecone import Pinecone, ServerlessSpec
from llama_index.core.schema import TextNode

from backend.vectorstore import VectorStore
from backend.config import PINECONE_API_KEY, PINECONE_INDEX_NAME

logger = logging.getLogger(__name__)

# BGE-small-en-v1.5 has an embedding dimension of 384
EMBEDDING_DIMENSION = 384

class PineconeVectorStore(VectorStore):
    """VectorStore implementation backed by Pinecone."""

    def __init__(self):
        import os
        api_key = (os.getenv("PINECONE_API_KEY") or PINECONE_API_KEY or "").strip().strip('"').strip("'")
        if not api_key:
            raise ValueError("PINECONE_API_KEY must be set in the environment.")
        
        self.pc = Pinecone(api_key=api_key)
        self.index_name = (os.getenv("PINECONE_INDEX_NAME") or PINECONE_INDEX_NAME or "rag-index").strip().strip('"').strip("'")
        
        # Ensure index exists
        existing_indexes = [index_info["name"] for index_info in self.pc.list_indexes()]
        if self.index_name not in existing_indexes:
            logger.info(f"Creating Pinecone index '{self.index_name}' with dimension {EMBEDDING_DIMENSION}...")
            self.pc.create_index(
                name=self.index_name,
                dimension=EMBEDDING_DIMENSION,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1")
            )
            # Wait for index to be ready
            while not self.pc.describe_index(self.index_name).status["ready"]:
                time.sleep(1)
        
        self.index = self.pc.Index(self.index_name)

    def add_nodes(
        self,
        user_id: str,
        document_id: str,
        nodes: list,
        embeddings: list[list[float]],
    ) -> None:
        """Store nodes with embeddings into Pinecone."""
        vectors = []
        for i, (node, emb) in enumerate(zip(nodes, embeddings)):
            # Deterministic vector ID: document_id + chunk_index
            vector_id = f"{document_id}#{i}"
            
            meta = dict(node.metadata) if node.metadata else {}
            meta["user_id"] = user_id
            meta["document_id"] = document_id
            # Pinecone cannot store raw LlamaIndex node objects, so we store the text explicitly
            meta["text"] = node.get_content()
            
            # Pinecone requires metadata values to be string, number, boolean, or list of strings
            clean_meta = {}
            for k, v in meta.items():
                if v is None:
                    continue
                if isinstance(v, (str, int, float, bool)):
                    clean_meta[k] = v
                elif isinstance(v, list) and all(isinstance(x, str) for x in v):
                    clean_meta[k] = v
                else:
                    clean_meta[k] = str(v)

            vectors.append({
                "id": vector_id,
                "values": emb,
                "metadata": clean_meta
            })
            
        # Upsert in batches of 100
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self.index.upsert(vectors=batch, namespace=user_id)

    def search(
        self,
        user_id: str,
        query_embedding: list[float],
        top_k: int,
    ) -> list:
        """Query Pinecone scoped to user_id (namespace). Returns standardized dictionary results."""
        response = self.index.query(
            namespace=user_id,
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True
        )
        
        results = []
        for match in response.get("matches", []):
            metadata = match.get("metadata", {})
            text = metadata.pop("text", "")
            results.append({
                "id": match["id"],
                "score": match.get("score", 0.0),
                "text": text,
                "metadata": metadata
            })
        return results

    def delete_document(self, user_id: str, document_id: str) -> None:
        """Delete all chunks for a specific document within the user's namespace."""
        # Pinecone serverless supports deletion by metadata filter
        self.index.delete(
            filter={"document_id": {"$eq": document_id}},
            namespace=user_id
        )
        logger.info(f"Deleted document_id={document_id} for user_id={user_id} in Pinecone")

    def list_documents(self, user_id: str) -> list[dict]:
        """Return deduplicated list of {file_name, document_id} for this user."""
        # Pinecone doesn't have a direct 'get distinct metadata' API.
        # But we can query for top_k=10000 with dummy vector to retrieve metadata.
        # A more scalable approach is to maintain a separate relational db, 
        # but for this iteration, we extract it via vector query.
        dummy_vector = [0.0] * EMBEDDING_DIMENSION
        response = self.index.query(
            namespace=user_id,
            vector=dummy_vector,
            top_k=10000,
            include_metadata=True
        )
        
        files_map = {}
        for match in response.get("matches", []):
            meta = match.get("metadata", {})
            if "file_name" in meta and "document_id" in meta:
                doc_id = meta["document_id"]
                if doc_id not in files_map:
                    files_map[doc_id] = {
                        "file_name": meta["file_name"],
                        "document_id": doc_id,
                    }
        return sorted(list(files_map.values()), key=lambda x: x["file_name"])

    def is_document_indexed(self, user_id: str, content_hash: str) -> bool:
        """Check if a document with this content_hash exists for this user."""
        # Query with metadata filter
        dummy_vector = [0.0] * EMBEDDING_DIMENSION
        response = self.index.query(
            namespace=user_id,
            vector=dummy_vector,
            top_k=1,
            filter={"content_hash": {"$eq": content_hash}}
        )
        return len(response.get("matches", [])) > 0

    def get_corpus_size(self, user_id: str) -> int:
        """Return chunk count for this user via describe_index_stats."""
        stats = self.index.describe_index_stats()
        namespaces = stats.get("namespaces", {})
        if user_id in namespaces:
            return namespaces[user_id].get("vector_count", 0)
        return 0

    def get_all_nodes(self, user_id: str) -> list:
        """Return all TextNodes for this user. Used by BM25 retriever."""
        # Query for all vectors in namespace to reconstruct nodes
        dummy_vector = [0.0] * EMBEDDING_DIMENSION
        response = self.index.query(
            namespace=user_id,
            vector=dummy_vector,
            top_k=10000,
            include_metadata=True
        )
        
        nodes = []
        for match in response.get("matches", []):
            meta = match.get("metadata", {})
            text = meta.pop("text", "")
            nodes.append(TextNode(text=text, id_=match["id"], metadata=meta))
        return nodes
