# pyrefly: ignore [missing-import]
from llama_index.llms.openai_like import OpenAILike
# pyrefly: ignore [missing-import]
from llama_index.core import Settings
from backend.config import XAI_API_KEY, XAI_BASE_URL, XAI_MODEL

# Module-level singleton — avoids re-creating the client on every call
_llm_instance = None


def get_llm() -> OpenAILike:
    """
    Initializes and returns an OpenAILike wrapper configured for Grok (xAI).
    Uses a module-level cache so the client is created only once.
    Raises ValueError if XAI_API_KEY is missing.
    """
    global _llm_instance
    if _llm_instance is not None:
        return _llm_instance

    if not XAI_API_KEY:
        raise ValueError(
            "XAI_API_KEY is not set. Please set the key in the .env file."
        )

    _llm_instance = OpenAILike(
        model=XAI_MODEL,
        api_key=XAI_API_KEY,
        api_base=XAI_BASE_URL,
        temperature=0.1,
        max_tokens=1500,
        timeout=60.0,
        max_retries=3,
        is_chat_model=True,
    )
    return _llm_instance


def setup_global_llm():
    """Sets the global LLM in LlamaIndex Settings."""
    llm = get_llm()
    Settings.llm = llm
    return llm


def verify_llm_connection():
    """
    Attempts a lightweight LLM generation to verify connectivity,
    model availability, and API key validity.
    Logs warnings or raises exceptions based on failure severity.
    """
    import logging
    logger = logging.getLogger(__name__)
    
    if not XAI_API_KEY:
        logger.warning("LLM Verification Skipped: XAI_API_KEY is not set.")
        return

    try:
        logger.info(f"Verifying LLM connection to {XAI_MODEL} at {XAI_BASE_URL}...")
        llm = get_llm()
        # A lightweight prompt
        response = llm.complete("Ping. Respond with 'Pong' only.")
        logger.info(f"LLM Verification Successful. Received: {str(response).strip()}")
    except Exception as e:
        logger.error(f"LLM Verification Failed: {e}", exc_info=True)
        # We raise the exception to surface it clearly during startup testing,
        # but the caller can decide whether to crash the app or just log it.
        raise RuntimeError(f"Failed to verify LLM connection: {e}")
