import time
from functools import lru_cache
import hashlib
from contextlib import contextmanager
import re
import logging

logger = logging.getLogger(__name__)

fallback_counters = {
    "corpus_size_error": 0,
    "reranker_load_error": 0,
    "query_rewrite_error": 0,
    "hyde_generation_error": 0,
}

from llama_index.core import Settings
from llama_index.core.retrievers import QueryFusionRetriever
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.schema import TextNode, QueryBundle
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters, FilterOperator

# llama-index-retrievers-bm25==0.7.1 (bm25s backend)
# If this import fails, the environment is broken — we raise loudly rather
# than silently setting BM25Retriever=None and running vector-only.
from llama_index.retrievers.bm25 import BM25Retriever  # noqa: E402

from backend.config import (
    TOP_K,
    RERANK_TOP_N,
    RERANK_MODEL
)
from backend.llm import get_llm
from backend.embedding import get_embedding_model
from backend.ingestion import (
    get_vector_index, 
    get_chroma_collection,
    get_index_stats
)

# --- Caching singletons to avoid re-instantiation overhead ---
_reranker_instance = None
_bm25_cache = {}  # user_id -> {"retriever": instance, "size": int}
MAX_BM25_CACHE = 50


def get_corpus_size(user_id: str) -> int:
    """Returns the number of chunks currently stored in ChromaDB for a specific user."""
    try:
        count, _ = get_index_stats(user_id)
        return count
    except Exception as e:
        logger.warning(f"Failed to get corpus size, falling back to 0. Error: {e}")
        fallback_counters["corpus_size_error"] += 1
        return 0


COMPLEX_KEYWORDS = [
    "compare", "difference", "versus", "summarize", "summary", 
    "pipeline", "workflow", "explain", "findings", "conclusion", 
    "across", "all documents", "cross pdf"
]

FACT_KEYWORDS = [
    "what is", "how many", "count", "number of", "who", "when", 
    "where", "value", "score", "metric", "accuracy", "precision", 
    "recall", "f1"
]

def is_complex_query(query: str) -> bool:
    q = query.lower()
    return any(k in q for k in COMPLEX_KEYWORDS)

def is_fact_lookup(query: str) -> bool:
    q = query.lower()
    return any(k in q for k in FACT_KEYWORDS)

def heuristic_compress_content(query: str, rewrites: list, content: str) -> str:
    """Fast sentence-level heuristic extraction to reduce tokens."""
    all_queries = [query] + rewrites
    all_words = set()
    for q in all_queries:
        all_words.update(re.findall(r'\w{4,}', q.lower()))
    
    if not all_words:
        return content
        
    paragraphs = [p for p in content.split('\n') if p.strip()]
    if not paragraphs:
        return content
        
    retained = []
    for p in paragraphs:
        p_words = set(re.findall(r'\w{4,}', p.lower()))
        # Keep paragraphs with word overlap, or very short structure lines
        if len(all_words & p_words) > 0 or len(p_words) < 10:
            retained.append(p)
            
    if not retained:
        retained = paragraphs[:3] # fallback
        
    compressed = '\n'.join(retained)
    # Only use compressed version if it actually saves tokens
    if len(compressed) < len(content) * 0.75:
        return compressed + "\n...[compressed]"
    return content

@contextmanager
def timer(label: str, timing_dict: dict):
    start = time.perf_counter()
    yield
    elapsed = time.perf_counter() - start
    timing_dict[label] = round(elapsed, 4)
    print(f"[TIMER] {label}: {elapsed:.4f}s")


def get_reranker():
    global _reranker_instance
    if _reranker_instance is None:
        try:
            _reranker_instance = SentenceTransformerRerank(
                model=RERANK_MODEL,
                top_n=RERANK_TOP_N
            )
        except Exception as e:
            logger.error(f"Reranker model load failed, falling back to no reranker. Error: {e}")
            fallback_counters["reranker_load_error"] += 1
            return None
    return _reranker_instance


def build_bm25_retriever(user_id: str, top_k: int = 6):
    """
    Reconstructs LlamaIndex TextNodes from ChromaDB and initializes BM25Retriever.
    Returns None only when the corpus is empty.
    Cached per-user; cache is invalidated when user's corpus size changes.
    top_k is always capped to the actual corpus size to prevent bm25s ValueError.
    """
    global _bm25_cache

    corpus_size = get_corpus_size(user_id)
    if corpus_size == 0:
        logger.info(f"BM25: corpus empty for user {user_id}, skipping BM25 retriever initialization.")
        if user_id in _bm25_cache:
            del _bm25_cache[user_id]
        return None

    actual_top_k = min(top_k, corpus_size)

    if user_id in _bm25_cache:
        cached = _bm25_cache[user_id]
        if cached["size"] == corpus_size:
            cached["retriever"].similarity_top_k = actual_top_k
            val = _bm25_cache.pop(user_id)
            _bm25_cache[user_id] = val
            return val["retriever"]

    collection = get_chroma_collection()
    results = collection.get(where={"user_id": user_id}, include=["documents", "metadatas"])

    if not results or not results.get("ids"):
        if user_id in _bm25_cache:
            del _bm25_cache[user_id]
        return None

    nodes = []
    for doc_text, meta, node_id in zip(
        results.get("documents", []),
        results.get("metadatas", []),
        results.get("ids", [])
    ):
        nodes.append(TextNode(text=doc_text, id_=node_id, metadata=meta))

    if not nodes:
        if user_id in _bm25_cache:
            del _bm25_cache[user_id]
        return None

    actual_top_k = min(top_k, len(nodes))
    inst = BM25Retriever.from_defaults(nodes=nodes, similarity_top_k=actual_top_k)
    
    _bm25_cache[user_id] = {"retriever": inst, "size": len(nodes)}
    if len(_bm25_cache) > MAX_BM25_CACHE:
        _bm25_cache.pop(next(iter(_bm25_cache)))

    return inst


@lru_cache(maxsize=512)
def _cached_generate_query_rewrites(query_hash: str, query: str, llm_id: int, num_queries: int = 3) -> tuple:
    """Cached internal implementation. Returns a tuple since lists aren't hashable."""
    llm = get_llm()
    prompt = (
        f"You are an AI search specialist. Generate {num_queries} alternative search queries "
        f"to retrieve information for: '{query}'.\n"
        f"Output only the alternative queries, one per line. Do not add numbers, bullets, "
        f"or explanations."
    )
    try:
        response = llm.complete(prompt)
        raw_lines = str(response).split("\n")
        rewrites = []
        for line in raw_lines:
            cleaned = line.strip().lstrip("0123456789.-*• ")
            if cleaned and cleaned.lower() != query.lower():
                rewrites.append(cleaned)
        if not rewrites:
            rewrites = [query]
        return tuple(rewrites[:num_queries])
    except Exception as e:
        logger.warning(f"Error generating query rewrites, falling back to original query. Error: {e}")
        fallback_counters["query_rewrite_error"] += 1
        return (query,)


def generate_query_rewrites(query: str, num_queries: int = 3) -> list[str]:
    """Uses LLM (Grok) to rewrite query. Cached to save API latency."""
    query_hash = hashlib.md5(query.encode()).hexdigest()
    # pass id of get_llm() to handle different instances, though it's a singleton now
    llm_id = id(get_llm())
    rewrites = _cached_generate_query_rewrites(query_hash, query, llm_id, num_queries)
    return list(rewrites)


def retrieve_user(user_id: str, query: str, timings: dict) -> tuple[list, list]:
    index = get_vector_index()
    corpus_size = get_corpus_size(user_id)
    FAST_TOP_K = min(12, corpus_size) if corpus_size > 0 else 4
    FAST_RERANK_TOP_N = min(8, FAST_TOP_K)
    
    is_fact = is_fact_lookup(query)
    is_complex = is_complex_query(query)
    
    query_rewrites = []
    if is_complex:
        with timer("rewrite_query", timings):
            query_rewrites = generate_query_rewrites(query, num_queries=2)
            
    with timer("retrieve_vector", timings):
        filters = MetadataFilters(filters=[MetadataFilter(key="user_id", value=user_id, operator=FilterOperator.EQ)])
        vector_retriever = index.as_retriever(similarity_top_k=FAST_TOP_K, filters=filters)
        v_nodes = vector_retriever.retrieve(query)

        bm25_retriever = build_bm25_retriever(user_id, top_k=FAST_TOP_K)
        b_nodes = bm25_retriever.retrieve(query) if bm25_retriever is not None else []

        # Fuse via RRF (same k=60 as Research mode for consistency).
        # If BM25 returned nothing, lists_to_fuse == [v_nodes] and RRF
        # degrades to the original vector ranking — no error.
        lists_to_fuse = [v_nodes]
        if b_nodes:
            lists_to_fuse.append(b_nodes)
        nodes = reciprocal_rank_fusion(lists_to_fuse, k=60)
        
    with timer("rerank_light", timings):
        # In User mode, bypass cross-encoder completely for speed
        reranked_nodes = nodes[:FAST_RERANK_TOP_N]
        
    return reranked_nodes, query_rewrites


def retrieve_debug(user_id: str, query: str, timings: dict) -> tuple[list, list]:
    corpus_size = get_corpus_size(user_id)
    DEBUG_TOP_K = min(15, corpus_size) if corpus_size > 0 else 4
    DEBUG_RERANK_TOP_N = min(8, DEBUG_TOP_K)
    llm = get_llm()
    
    with timer("rewrite_query", timings):
        query_rewrites = generate_query_rewrites(query, num_queries=3)
        
    with timer("retrieve_fusion", timings):
        index = get_vector_index()
        filters = MetadataFilters(filters=[MetadataFilter(key="user_id", value=user_id, operator=FilterOperator.EQ)])
        vector_retriever = index.as_retriever(similarity_top_k=DEBUG_TOP_K, filters=filters)
        bm25_retriever = build_bm25_retriever(user_id, top_k=DEBUG_TOP_K)
        
        retrievers = [vector_retriever]
        if bm25_retriever is not None:
            retrievers.append(bm25_retriever)
            
        fusion_retriever = QueryFusionRetriever(
            retrievers=retrievers,
            llm=llm,
            similarity_top_k=DEBUG_TOP_K,
            num_queries=len(query_rewrites),
            mode="reciprocal_rerank",
            use_async=False
        )
        fused_nodes = fusion_retriever.retrieve(query)
        
    with timer("rerank", timings):
        # Mandatory cross-encoder rerank in Debug mode
        reranker = get_reranker()
        if reranker:
            from llama_index.core.schema import QueryBundle
            reranked_nodes = reranker.postprocess_nodes(fused_nodes, query_bundle=QueryBundle(query))[:DEBUG_RERANK_TOP_N]
        else:
            reranked_nodes = fused_nodes[:DEBUG_RERANK_TOP_N]
        
    return reranked_nodes, query_rewrites


def generate_hyde_query(query: str) -> str:
    """Generates a hypothetical document/passage to use for semantic similarity search."""
    llm = get_llm()
    prompt = (
        f"Please write a hypothetical passage that directly and completely answers the following query. "
        f"Do not include any introductory remarks, meta-commentary, or references. "
        f"Provide only the direct factual text.\n\n"
        f"Query: {query}"
    )
    try:
        response = llm.complete(prompt)
        hyde_text = str(response).strip()
        print(f"\n[HyDE] Generated Hypothetical Document:\n{hyde_text[:300]}...\n")
        return hyde_text
    except Exception as e:
        logger.warning(f"Error generating HyDE query, falling back to original query. Error: {e}")
        fallback_counters["hyde_generation_error"] += 1
        return query


def reciprocal_rank_fusion(retrieval_results: list[list], k: int = 60) -> list:
    """
    Fuses multiple lists of retrieved nodes using Reciprocal Rank Fusion (RRF).
    Each list in retrieval_results should be sorted by score/relevance.
    """
    rrf_scores = {}
    node_map = {}
    
    for results in retrieval_results:
        for rank, node in enumerate(results):
            node_id = getattr(node.node, "node_id", None) or getattr(node.node, "id_", None) or node.node.hash
            node_map[node_id] = node
            
            if node_id not in rrf_scores:
                rrf_scores[node_id] = 0.0
            rrf_scores[node_id] += 1.0 / (k + rank)
            
    # Sort nodes by fused score
    sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
    
    # Assign fused score to nodes and return
    fused_nodes = []
    for node_id in sorted_ids:
        node = node_map[node_id]
        node.score = rrf_scores[node_id]
        fused_nodes.append(node)
        
    return fused_nodes


def retrieve_research(user_id: str, query: str, timings: dict) -> tuple[list, list]:
    RESEARCH_TOP_K = 15
    RESEARCH_RERANK_TOP_N = 8
    
    is_complex = is_complex_query(query)
    query_rewrites = []
    hyde_query = query
    
    # 1. Conditional Query Rewrite & HyDE
    if is_complex:
        with timer("rewrite_query", timings):
            query_rewrites = generate_query_rewrites(query, num_queries=2)
            
        with timer("hyde_generation", timings):
            hyde_query = generate_hyde_query(query)
            
    # 3. Vector and BM25 retrievals
    with timer("multi_retrieval", timings):
        index = get_vector_index()
        filters = MetadataFilters(filters=[MetadataFilter(key="user_id", value=user_id, operator=FilterOperator.EQ)])
        
        # Semantic vector retrievers (with MMR for diversity)
        vector_retriever_mmr = index.as_retriever(
            similarity_top_k=RESEARCH_TOP_K, 
            vector_store_query_mode="mmr",
            filters=filters
        )
        
        # Retrieve on HyDE query
        vector_nodes_hyde = vector_retriever_mmr.retrieve(hyde_query) if hyde_query != query else []
        # Retrieve on original query
        vector_nodes_raw = vector_retriever_mmr.retrieve(query)
        
        # Keyword retriever
        bm25_retriever = build_bm25_retriever(user_id, top_k=RESEARCH_TOP_K)
        bm25_nodes = bm25_retriever.retrieve(query) if bm25_retriever is not None else []
        
    # 4. Reciprocal Rank Fusion (RRF)
    with timer("rrf_fusion", timings):
        lists_to_fuse = [vector_nodes_raw]
        if vector_nodes_hyde: lists_to_fuse.append(vector_nodes_hyde)
        if bm25_nodes: lists_to_fuse.append(bm25_nodes)
        
        fused_nodes = reciprocal_rank_fusion(lists_to_fuse, k=60)
        
    # 5. Rerank using cross-encoder
    with timer("rerank", timings):
        reranker = get_reranker()
        if reranker:
            from llama_index.core.schema import QueryBundle
            reranked_nodes = reranker.postprocess_nodes(fused_nodes, query_bundle=QueryBundle(query))
        else:
            reranked_nodes = fused_nodes
            
        # 6. Apply Source Diversity Limit (max chunks per doc = 2)
        final_nodes = []
        doc_counts = {}
        for node in reranked_nodes:
            source = node.metadata.get("file_name", "unknown")
            doc_counts[source] = doc_counts.get(source, 0) + 1
            if doc_counts[source] <= 2:
                final_nodes.append(node)
            if len(final_nodes) >= RESEARCH_RERANK_TOP_N:
                break
                
    return final_nodes, list(query_rewrites)


def retrieve_and_rerank(user_id: str, query: str, mode: str = "User") -> dict:
    """
    Dispatcher for multi-mode retrieval architecture.
    Modes: User, Balanced, Debug, Research
    """
    start_time = time.perf_counter()
    timings = {}
    
    total_nodes, indexed_files = get_index_stats(user_id)
    if total_nodes == 0:
        return {
            "context_str": "",
            "nodes": [],
            "query_rewrites": [],
            "latency": 0.0,
            "timings": {}
        }
        
    query_rewrites = []
    if mode == "User":
        reranked_nodes, query_rewrites = retrieve_user(user_id, query, timings)
    elif mode == "Research":
        reranked_nodes, query_rewrites = retrieve_research(user_id, query, timings)
    else:  # Debug
        reranked_nodes, query_rewrites = retrieve_debug(user_id, query, timings)
        
    latency = time.perf_counter() - start_time
    timings["total_retrieval"] = round(latency, 4)
    
    context_parts = []
    formatted_nodes = []
    
    comp_start = time.perf_counter()
    for idx, node in enumerate(reranked_nodes):
        chunk_id = f"C{idx + 1}"
        file_name = node.metadata.get("file_name", "unknown")
        page = node.metadata.get("page_label", "?")
        content = node.node.get_content().strip()
        
        # Apply heuristic context compression
        if mode in ["User", "Research", "Debug"]:
            content = heuristic_compress_content(query, query_rewrites, content)
            
        score = node.score if hasattr(node, "score") and node.score is not None else 0.0
        
        citation = f"[{chunk_id}] [{file_name}, Page {page}]"
        context_parts.append(f"{citation}\n{content}")
        
        formatted_nodes.append({
            "chunk_id": chunk_id,
            "source": file_name,
            "page": page,
            "score": round(score, 4),
            "content": content
        })
    timings["context_compression"] = round(time.perf_counter() - comp_start, 4)
        
    context_str = "\n\n---\n\n".join(context_parts)
    
    return {
        "context_str": context_str,
        "nodes": formatted_nodes,
        "query_rewrites": query_rewrites,
        "latency": round(latency, 4),
        "timings": timings
    }
