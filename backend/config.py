import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Workspace Root Directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Grok (xAI) Settings
XAI_API_KEY = os.getenv("XAI_API_KEY", "").strip()
XAI_BASE_URL = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1").strip()
XAI_MODEL = os.getenv("XAI_MODEL", "grok-2-latest").strip()

# Local BGE Embeddings
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"

# Pinecone Vector Store
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY", "").strip()
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "rag-index").strip()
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
    """Validates configuration parameters at startup."""
    # Ensure upload folder exists
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    
    # We warn if xAI API Key is missing, since offline ingestion 
    # still works, but query/generation will fail.
    if not XAI_API_KEY:
        print("WARNING: XAI_API_KEY is not set. Chat will not function.")
