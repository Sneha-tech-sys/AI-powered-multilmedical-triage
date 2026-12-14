import hashlib
import logging
import math
import re
from functools import lru_cache
from openai import OpenAI

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

EMBEDDING_DIM = 1536


def _resolve_embedding_model() -> str:
    """Resolve model name for OpenAI or OpenRouter embeddings."""
    model = (settings.EMBEDDING_MODEL or "text-embedding-3-small").strip()
    base_url = (settings.LLM_BASE_URL or "").lower()
    if "openrouter.ai" in base_url and "/" not in model:
        return f"openai/{model}"
    return model


@lru_cache(maxsize=1)
def _get_embedding_client() -> OpenAI | None:
    if not settings.LLM_API_KEY:
        return None
    return OpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL or None,
        timeout=25.0,
    )


def _deterministic_fallback_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Generate a normalized deterministic pseudo-embedding when API embeddings are unavailable."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-zA-Z0-9\u0900-\u097F]+", (text or "").lower())
    if not tokens:
        vec[0] = 1.0
        return vec

    # Project unigrams and character trigrams into 1536 dimensions via SHA-256 hashing
    features: list[str] = list(tokens)
    for tok in tokens:
        if len(tok) >= 3:
            features.extend(tok[i : i + 3] for i in range(len(tok) - 2))

    for feat in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        vec[0] = 1.0
        return vec
    return [v / norm for v in vec]


def embed_batch(texts: list[str]) -> list[list[float]]:
    """Embed a batch of strings using OpenAI text-embedding-3-small with fallback."""
    if not texts:
        return []

    cleaned = [t.strip() or " " for t in texts]
    client = _get_embedding_client()
    if client is None:
        return [_deterministic_fallback_embedding(t) for t in cleaned]

    model_name = _resolve_embedding_model()
    results: list[list[float]] = []
    batch_size = 64

    try:
        for i in range(0, len(cleaned), batch_size):
            chunk = cleaned[i : i + batch_size]
            response = client.embeddings.create(model=model_name, input=chunk)
            ordered = sorted(response.data, key=lambda item: item.index)
            results.extend([list(item.embedding) for item in ordered])
        if len(results) == len(cleaned):
            return results
    except Exception as exc:
        logger.warning("Embedding API call failed (%s); falling back to local vector hashing.", exc)

    return [_deterministic_fallback_embedding(t) for t in cleaned]


def embed_text(text: str) -> list[float]:
    """Embed a single text string into a 1536-dimensional vector."""
    return embed_batch([text])[0]
