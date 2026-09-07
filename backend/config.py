import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Workspace Root Directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Groq LLM Settings (OpenAI-compatible protocol)
GROQ_API_KEY = (os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'") or os.getenv("XAI_API_KEY", "").strip().strip('"').strip("'"))
GROQ_BASE_URL = (os.getenv("GROQ_BASE_URL", "").strip().strip('"').strip("'") or os.getenv("XAI_BASE_URL", "").strip().strip('"').strip("'") or "https://api.groq.com/openai/v1")
GROQ_MODEL = (os.getenv("GROQ_MODEL", "").strip().strip('"').strip("'") or os.getenv("XAI_MODEL", "").strip().strip('"').strip("'") or "openai/gpt-oss-120b")

# Backwards compatibility aliases
XAI_API_KEY = GROQ_API_KEY
XAI_BASE_URL = GROQ_BASE_URL
XAI_MODEL = GROQ_MODEL

# Local BGE Embeddings
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"

# Pinecone Vector Store
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY", "").strip().strip('"').strip("'")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "rag-index").strip().strip('"').strip("'")
PINECONE_ENVIRONMENT = os.getenv("PINECONE_ENVIRONMENT", "").strip().strip('"').strip("'")
VECTOR_STORE_BACKEND = os.getenv("VECTOR_STORE_BACKEND", "pinecone").strip().lower()

# Local ChromaDB Vector Store (deprecated)
CHROMA_DB_PATH = str(BASE_DIR / "chroma_db")
CHROMA_COLLECTION_NAME = "rag_collection"

# Ingestion Parameters
UPLOAD_FOLDER = str(BASE_DIR / "uploaded_pdfs")
CHUNK_SIZE = 1024
CHUNK_OVERLAP = 200
MAX_FILE_SIZE_MB = 50

# Retrieval & Reranking Settings
TOP_K = 10
RERANK_TOP_N = 8
RERANK_MODEL = "BAAI/bge-reranker-base"

# Validation
def validate_config():
    """Validates configuration parameters at startup and logs provider status."""
    import logging
    logger = logging.getLogger(__name__)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    
    # Check Pinecone
    p_key = os.getenv("PINECONE_API_KEY", "").strip().strip('"').strip("'") or PINECONE_API_KEY
    if p_key:
        masked = p_key[:6] + "..." + p_key[-4:] if len(p_key) > 10 else "***"
        logger.info(f"PINECONE_API_KEY: Configured ({masked}) | Index: '{PINECONE_INDEX_NAME}'")
    else:
        logger.error("CRITICAL: PINECONE_API_KEY is NOT set in environment variables! Document operations will fail.")

    # Check LLM (Groq)
    llm_key = os.getenv("GROQ_API_KEY", "").strip().strip('"').strip("'") or os.getenv("XAI_API_KEY", "").strip().strip('"').strip("'") or GROQ_API_KEY
    if llm_key:
        masked_llm = llm_key[:6] + "..." + llm_key[-4:] if len(llm_key) > 10 else "***"
        logger.info(f"LLM Provider: Configured (Groq Cloud, Model: '{GROQ_MODEL}', Base URL: '{GROQ_BASE_URL}', Key: {masked_llm})")
    else:
        logger.warning("WARNING: GROQ_API_KEY is not set. Chat will not function.")

