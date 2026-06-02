"""LLM provider selection and OpenRouter REST payload tests."""
from __future__ import annotations

from typing import Any

from app.config import Settings
from app.llm import client as llm_client


def _settings(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


def test_llm_live_uses_selected_provider():
    assert _settings(llm_provider="claude", anthropic_api_key="sk").llm_live is True
    assert (
        _settings(
            llm_provider="claude",
            anthropic_api_key=None,
            openrouter_api_key="openrouter-key",
        ).llm_live
        is False
    )
    assert _settings(llm_provider="openrouter", openrouter_api_key="openrouter-key").llm_live is True
    assert (
        _settings(
            llm_provider="openrouter",
            anthropic_api_key="sk",
            openrouter_api_key=None,
        ).llm_live
        is False
    )


def test_llm_model_uses_provider_specific_defaults():
    claude = _settings(llm_provider="claude")
    openrouter = _settings(llm_provider="openrouter")
    openrouter_alias = _settings(llm_provider="Open-Router")

    assert claude.llm_model() == "claude-sonnet-4-6"
    assert claude.llm_model(smart=True) == "claude-opus-4-8"
    assert openrouter.llm_model() == "deepseek/deepseek-v4-flash"
    assert openrouter.llm_model(smart=True) == "deepseek/deepseek-v4-flash"
    assert openrouter.judge_model() == "deepseek/deepseek-v4-flash"
    assert openrouter_alias.llm_provider == "openrouter"


def test_openrouter_complete_uses_chat_completions_rest(monkeypatch):
    settings = _settings(
        llm_provider="openrouter",
        openrouter_api_key="openrouter-key",
        openrouter_model_fast="openrouter-test",
        openrouter_site_url="http://localhost:3000",
        openrouter_app_name="Vigil Tests",
        llm_max_tokens=42,
        llm_timeout_seconds=7,
    )
    monkeypatch.setattr(llm_client, "settings", settings)
    calls: list[dict[str, Any]] = []

    def fake_post(
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any],
        timeout: float,
    ) -> _FakeResponse:
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _FakeResponse(
            {"choices": [{"message": {"content": "Mensagem gerada"}}]}
        )

    monkeypatch.setattr(llm_client.httpx, "post", fake_post)

    assert llm_client.complete("system prompt", "lead brief") == "Mensagem gerada"

    call = calls[0]
    assert call["url"].endswith("/chat/completions")
    assert call["headers"]["Authorization"] == "Bearer openrouter-key"
    assert call["headers"]["HTTP-Referer"] == "http://localhost:3000"
    assert call["headers"]["X-OpenRouter-Title"] == "Vigil Tests"
    assert call["timeout"] == 7
    assert call["json"]["model"] == "openrouter-test"
    assert call["json"]["messages"] == [
        {"role": "system", "content": "system prompt"},
        {"role": "user", "content": "lead brief"},
    ]
    assert call["json"]["max_tokens"] == 42


def test_openrouter_structured_requests_json_schema(monkeypatch):
    settings = _settings(
        llm_provider="openrouter",
        openrouter_api_key="openrouter-key",
        openrouter_model_smart="openrouter-smart-test",
        llm_max_tokens=99,
    )
    monkeypatch.setattr(llm_client, "settings", settings)
    calls: list[dict[str, Any]] = []
    schema = {
        "type": "object",
        "properties": {"intent": {"type": "string", "enum": ["confirm", "other"]}},
        "required": ["intent"],
    }

    def fake_post(
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any],
        timeout: float,
    ) -> _FakeResponse:
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _FakeResponse(
            {"choices": [{"message": {"content": '{"intent": "confirm"}'}}]}
        )

    monkeypatch.setattr(llm_client.httpx, "post", fake_post)

    data = llm_client.structured("system", "Resposta do lead: sim", "intent", schema, smart=True)

    call = calls[0]
    assert data == {"intent": "confirm"}
    assert call["url"].endswith("/chat/completions")
    assert call["json"]["model"] == "openrouter-smart-test"
    assert call["json"]["max_tokens"] == 99
    assert call["json"]["response_format"] == {
        "type": "json_schema",
        "json_schema": {
            "name": "intent",
            "strict": False,
            "schema": schema,
        },
    }
    assert call["json"]["messages"][1]["content"].endswith("`intent`.")
