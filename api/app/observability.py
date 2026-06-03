"""Observability — Langfuse tracing for every LLM call.

Wraps the Langfuse v4 client behind safe context managers. If Langfuse keys are
absent (or the SDK errors), everything is a **no-op** — observability never
breaks the funnel. Each LLM call becomes a *generation* (model, input, output,
provider); agent turns wrap them in a *span* so traces group by lead/turn.
"""
from __future__ import annotations

from contextlib import contextmanager

from app.config import settings

_client = None
_initialized = False


def get_client():
    global _client, _initialized
    if not _initialized:
        _initialized = True
        if settings.observability_live:
            try:
                from langfuse import Langfuse

                _client = Langfuse(
                    public_key=settings.langfuse_public_key,
                    secret_key=settings.langfuse_secret_key,
                    host=settings.langfuse_host,
                )
            except Exception:
                _client = None
    return _client


@contextmanager
def turn(name: str, metadata: dict | None = None):
    """Group the LLM calls of one agent turn under a named span."""
    client = get_client()
    if client is None:
        yield None
        return
    try:
        observation = client.start_as_current_observation(
            as_type="span", name=name, metadata=metadata
        )
    except Exception:
        yield None
        return
    with observation as span:
        yield span


@contextmanager
def generation(name: str, *, model: str, provider: str, input, metadata: dict | None = None):
    client = get_client()
    if client is None:
        yield None
        return
    try:
        md = {"provider": provider, **(metadata or {})}
        observation = client.start_as_current_observation(
            as_type="generation", name=name, model=model, input=input, metadata=md
        )
    except Exception:
        yield None
        return
    with observation as gen:
        yield gen


def set_output(gen, output, *, usage: dict | None = None) -> None:
    """Update the generation with output and optional token usage.

    ``usage`` should be a dict with any of:
      - ``input``        (int) — prompt tokens
      - ``output``       (int) — completion tokens
      - ``total``        (int) — total tokens (used when input/output aren't split)
      - ``unit``         (str) — "TOKENS" (default) | "CHARACTERS" | "MILLISECONDS"

    Langfuse uses these to compute cost when a model price entry exists.
    For OpenRouter models that aren't in Langfuse's price catalogue, the token
    counts still appear in the trace so cost can be calculated externally.
    """
    if gen is None:
        return
    try:
        update_kwargs: dict = {"output": output}
        if usage:
            update_kwargs["usage"] = usage
        gen.update(**update_kwargs)
    except Exception:
        pass


def flush() -> None:
    client = get_client()
    if client is not None:
        try:
            client.flush()
        except Exception:
            pass
