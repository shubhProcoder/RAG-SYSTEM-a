# pyrefly: ignore [missing-import]
from llama_index.llms.openai_like import OpenAILike
# pyrefly: ignore [missing-import]
from llama_index.core import Settings
from backend.config import GROQ_API_KEY, GROQ_BASE_URL, GROQ_MODEL

# Module-level singleton — avoids re-creating the client on every call
_llm_instance = None


def get_llm() -> OpenAILike:
    """
    Initializes and returns an OpenAILike wrapper configured for Groq Cloud.
    Uses a module-level cache so the client is created only once.
    """
    import os
    global _llm_instance
    if _llm_instance is not None:
        return _llm_instance

    key = (os.getenv("GROQ_API_KEY") or os.getenv("XAI_API_KEY") or GROQ_API_KEY or "").strip().strip('"').strip("'")
    if not key:
        raise ValueError(
            "GROQ_API_KEY is not set. Please set the key in Railway / .env."
        )

    base_url = (os.getenv("GROQ_BASE_URL") or os.getenv("XAI_BASE_URL") or GROQ_BASE_URL).strip().strip('"').strip("'")
    model_name = (os.getenv("GROQ_MODEL") or os.getenv("XAI_MODEL") or GROQ_MODEL).strip().strip('"').strip("'")

    _llm_instance = OpenAILike(
        model=model_name,
        api_key=key,
        api_base=base_url,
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
    import os
    import logging
    logger = logging.getLogger(__name__)
    
    key = (os.getenv("GROQ_API_KEY") or os.getenv("XAI_API_KEY") or GROQ_API_KEY or "").strip().strip('"').strip("'")
    if not key:
        logger.warning("LLM Verification Skipped: GROQ_API_KEY is not set.")
        return

    base_url = (os.getenv("GROQ_BASE_URL") or os.getenv("XAI_BASE_URL") or GROQ_BASE_URL).strip().strip('"').strip("'")
    model_name = (os.getenv("GROQ_MODEL") or os.getenv("XAI_MODEL") or GROQ_MODEL).strip().strip('"').strip("'")

    try:
        logger.info(f"Verifying LLM connection to {model_name} at {base_url}...")
        llm = get_llm()
        # A lightweight prompt
        response = llm.complete("Ping. Respond with 'Pong' only.")
        logger.info(f"LLM Verification Successful. Received: {str(response).strip()}")
    except Exception as e:
        logger.error(f"LLM Verification Failed: {e}", exc_info=True)
        raise RuntimeError(f"Failed to verify LLM connection: {e}")
