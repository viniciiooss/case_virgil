"""Provider-selectable LLM wrapper.

Exposes two primitives used across the agent:
  * ``complete``  -> free-form text (cadence copy)
  * ``structured`` -> a dict matching a JSON schema (intent, enrichment)

``live`` tells callers whether a real key is configured. When it is False the
*callers* fall back to deterministic logic (see copywriter / intents / enrichment),
so the whole funnel still runs without any secret.

Claude keeps the original Anthropic tool-use path. OpenRouter uses its
OpenAI-compatible Chat Completions REST API with JSON schema structured output.
"""
from __future__ import annotations

import json
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app import observability as obs
from app.config import settings

_anthropic_client = None


def _get_anthropic_client():
    global _anthropic_client
    if _anthropic_client is None:
        import anthropic

        _anthropic_client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _anthropic_client


live: bool = settings.llm_live
provider: str = settings.llm_provider


def _openai_compatible_payload(
    system: str,
    user: str,
    *,
    model: str,
    max_tokens: int,
    response_schema: dict[str, Any] | None = None,
    response_schema_name: str = "response",
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
    }
    if response_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": response_schema_name,
                "strict": False,
                "schema": response_schema,
            },
        }
    return payload


def _openrouter_generate(payload: dict[str, Any]) -> dict[str, Any]:
    if not settings.openrouter_api_key:
        raise RuntimeError("OPENROUTER_API_KEY is required when LLM_PROVIDER=openrouter")

    url = f"{settings.openrouter_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.openrouter_api_key}",
    }
    if settings.openrouter_site_url:
        headers["HTTP-Referer"] = settings.openrouter_site_url
    if settings.openrouter_app_name:
        headers["X-OpenRouter-Title"] = settings.openrouter_app_name
    resp = httpx.post(
        url,
        headers=headers,
        json=payload,
        timeout=settings.llm_timeout_seconds,
    )
    resp.raise_for_status()
    return resp.json()


def _text_from_openai_compatible_response(response: dict[str, Any]) -> str:
    try:
        text = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"OpenRouter response did not include a text choice: {response}") from exc

    text = (text or "").strip()
    if not text:
        raise RuntimeError(f"OpenRouter response did not include text: {response}")
    return text


def _json_from_text(text: str) -> dict[str, Any]:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Structured LLM response must be a JSON object")
    return data


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=2, max=30), reraise=True)
def complete(system: str, user: str, *, smart: bool = False, max_tokens: int | None = None, model: str | None = None) -> str:
    model = model or settings.llm_model(smart=smart)
    with obs.generation("llm.complete", model=model, provider=settings.llm_provider, input=user) as gen:
        if settings.llm_provider == "openrouter":
            payload = _openai_compatible_payload(
                system, user, model=model, max_tokens=max_tokens or settings.llm_max_tokens
            )
            result = _text_from_openai_compatible_response(_openrouter_generate(payload))
        else:
            resp = _get_anthropic_client().messages.create(
                model=model,
                max_tokens=max_tokens or settings.llm_max_tokens,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user}],
            )
            result = "".join(block.text for block in resp.content if block.type == "text").strip()
        obs.set_output(gen, result)
        return result


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=2, max=30), reraise=True)
def structured(
    system: str, user: str, tool_name: str, tool_schema: dict[str, Any], *, smart: bool = False, model: str | None = None
) -> dict[str, Any]:
    """Force a structured result via a single required tool call."""
    model = model or settings.llm_model(smart=smart)
    with obs.generation(
        f"llm.structured:{tool_name}", model=model, provider=settings.llm_provider, input=user
    ) as gen:
        if settings.llm_provider == "openrouter":
            payload = _openai_compatible_payload(
                system,
                f"{user}\n\nRetorne apenas o objeto JSON para `{tool_name}`.",
                model=model,
                max_tokens=settings.llm_max_tokens,
                response_schema=tool_schema,
                response_schema_name=tool_name,
            )
            text = _text_from_openai_compatible_response(_openrouter_generate(payload))
            result = _json_from_text(text)
        else:
            resp = _get_anthropic_client().messages.create(
                model=model,
                max_tokens=settings.llm_max_tokens,
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user}],
                tools=[{"name": tool_name, "description": f"Return the {tool_name}.", "input_schema": tool_schema}],
                tool_choice={"type": "tool", "name": tool_name},
            )
            result = next((dict(b.input) for b in resp.content if b.type == "tool_use"), None)
            if result is None:  # defensive: model returned text instead of a tool call
                result = json.loads("".join(b.text for b in resp.content if b.type == "text"))
        obs.set_output(gen, result)
        return result
