"""Embeddings with a no-key fallback.

* With ``GEMINI_API_KEY``: real ``gemini-embedding-2`` semantic embeddings.
* Without it: deterministic feature-hashing (bag-of-words hashed into the same
  dimension, L2-normalised). Crude but functional — cosine similarity then
  reflects lexical overlap, so RAG retrieval still returns sensible chunks and
  the pipeline (single pgvector code path) is unchanged.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import time

import httpx

from app.config import settings

_TOKEN = re.compile(r"[a-z0-9]+")
_gemini_unavailable = False
_strict_mode = False
_last_embedding_meta: dict = {"embedding_source": None, "embedding_retries": 0}


def _eval_max_retries() -> int:
    return max(1, int(os.getenv("EVAL_MAX_RETRIES", "5")))


def _eval_backoffs() -> list[float]:
    raw = os.getenv("EVAL_EMBED_BACKOFF_SECONDS", "5,10,20,40,60")
    values = [float(v.strip()) for v in raw.split(",") if v.strip()]
    return values or [5, 10, 20, 40, 60]


def _eval_embed_pace() -> float:
    return max(0.0, float(os.getenv("EVAL_EMBED_PACE_SECONDS", "0")))


def set_strict_mode(enabled: bool) -> None:
    global _strict_mode
    _strict_mode = enabled


def reset_runtime_state() -> None:
    global _gemini_unavailable, _last_embedding_meta
    _gemini_unavailable = False
    _last_embedding_meta = {"embedding_source": None, "embedding_retries": 0}


def last_embedding_meta() -> dict:
    return dict(_last_embedding_meta)


def _prepare_gemini_text(text: str, *, input_type: str) -> str:
    if input_type == "query":
        return f"task: question answering | query: {text}"
    return f"title: none | text: {text}"


def _extract_gemini_vector(response: dict) -> list[float]:
    if isinstance(response.get("embedding"), dict):
        values = response["embedding"].get("values")
        if isinstance(values, list):
            return [float(v) for v in values]
    embeddings = response.get("embeddings")
    if isinstance(embeddings, list) and embeddings and isinstance(embeddings[0], dict):
        values = embeddings[0].get("values")
        if isinstance(values, list):
            return [float(v) for v in values]
    raise RuntimeError(f"Gemini embedding response did not include values: {response}")


def _gemini_embed_once(text: str, *, input_type: str) -> list[float]:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is required for Gemini embeddings")

    model = settings.embed_model
    url = f"{settings.gemini_embed_base_url.rstrip('/')}/models/{model}:embedContent"
    resp = httpx.post(
        url,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": settings.gemini_api_key,
        },
        json={
            "model": f"models/{model}",
            "content": {"parts": [{"text": _prepare_gemini_text(text, input_type=input_type)}]},
        },
        timeout=settings.llm_timeout_seconds,
    )
    resp.raise_for_status()
    vector = _extract_gemini_vector(resp.json())
    if len(vector) != settings.embed_dim:
        raise RuntimeError(
            f"Gemini embedding dimension mismatch: got {len(vector)}, expected {settings.embed_dim}"
        )
    return vector


def _gemini_embed(texts: list[str], *, input_type: str) -> list[list[float]]:
    global _last_embedding_meta
    if not settings.embeddings_live:
        raise RuntimeError("GEMINI_API_KEY is required for strict embedding evaluation")

    max_retries = _eval_max_retries()
    backoffs = _eval_backoffs()
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        if _eval_embed_pace():
            time.sleep(_eval_embed_pace())
        try:
            result = [_gemini_embed_once(text, input_type=input_type) for text in texts]
            _last_embedding_meta = {
                "embedding_source": "gemini",
                "embedding_retries": attempt - 1,
            }
            return result
        except Exception as exc:
            last_exc = exc
            if attempt >= max_retries:
                break
            time.sleep(backoffs[min(attempt - 1, len(backoffs) - 1)])
    _last_embedding_meta = {
        "embedding_source": "error",
        "embedding_retries": max_retries - 1,
        "embedding_error": last_exc.__class__.__name__ if last_exc else "UnknownError",
    }
    raise last_exc or RuntimeError("Strict Gemini embedding failed")


def _hash_embed(text: str, dim: int) -> list[float]:
    vec = [0.0] * dim
    for tok in _TOKEN.findall(text.lower()):
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if (h >> 8) & 1 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    global _gemini_unavailable, _last_embedding_meta
    if _strict_mode:
        return _gemini_embed(texts, input_type="document")
    if settings.embeddings_live and not _gemini_unavailable:
        try:
            result = _gemini_embed(texts, input_type="document")
            _last_embedding_meta = {"embedding_source": "gemini", "embedding_retries": 0}
            return result
        except Exception:
            _gemini_unavailable = True
    _last_embedding_meta = {"embedding_source": "hash", "embedding_retries": 0}
    return [_hash_embed(t, settings.embed_dim) for t in texts]


def embed_query(text: str) -> list[float]:
    global _gemini_unavailable, _last_embedding_meta
    if _strict_mode:
        return _gemini_embed([text], input_type="query")[0]
    if settings.embeddings_live and not _gemini_unavailable:
        try:
            result = _gemini_embed([text], input_type="query")
            _last_embedding_meta = {"embedding_source": "gemini", "embedding_retries": 0}
            return result[0]
        except Exception:
            _gemini_unavailable = True
    _last_embedding_meta = {"embedding_source": "hash", "embedding_retries": 0}
    return _hash_embed(text, settings.embed_dim)
