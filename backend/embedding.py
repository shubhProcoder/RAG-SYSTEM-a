from llama_index.core import Settings
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from backend.config import EMBEDDING_MODEL_NAME

# Cached singleton to avoid reloading the model on every call
_embedding_model = None


def get_embedding_model():
    """Return the HuggingFaceEmbedding model (BAAI/bge-small-en-v1.5).

    Uses a module-level cache so the model is loaded only once.
    """
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = HuggingFaceEmbedding(model_name=EMBEDDING_MODEL_NAME)
    return _embedding_model


def setup_global_embedding():
    """Sets the global embedding model in LlamaIndex Settings."""
    embed_model = get_embedding_model()
    Settings.embed_model = embed_model
    return embed_model
