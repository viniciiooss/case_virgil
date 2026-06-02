"""Channel adapter tests."""
from __future__ import annotations

from typing import Any

from app.adapters import channels
from app.config import Settings


def _settings(**values: Any) -> Settings:
    return Settings(_env_file=None, **values)


class _FakeSMTP:
    instances: list["_FakeSMTP"] = []

    def __init__(self, host: str, port: int, timeout: float):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.calls: list[str] = []
        self.message = None
        self.__class__.instances.append(self)

    def __enter__(self) -> "_FakeSMTP":
        self.calls.append("enter")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.calls.append("exit")

    def starttls(self, context) -> None:
        self.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        self.calls.append(f"login:{user}:{password}")

    def send_message(self, message) -> None:
        self.calls.append("send_message")
        self.message = message


class _FakeSMTPSSL(_FakeSMTP):
    instances: list["_FakeSMTPSSL"] = []


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict:
        return self._payload


def test_smtp_adapter_uses_starttls_and_login(monkeypatch):
    _FakeSMTP.instances = []
    monkeypatch.setattr(channels, "settings", _settings(
        email_provider="smtp",
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_use_tls=True,
        smtp_use_ssl=False,
        smtp_timeout_seconds=7,
        smtp_user="user@example.com",
        smtp_password="secret",
        email_from="sender@example.com",
    ))
    monkeypatch.setattr(channels.smtplib, "SMTP", _FakeSMTP)

    result = channels.SMTPEmailAdapter().send(
        to="lead@example.com",
        subject="Assunto",
        body="Mensagem",
        meta={},
    )

    smtp = _FakeSMTP.instances[0]
    assert result.ok is True
    assert smtp.host == "smtp.example.com"
    assert smtp.port == 587
    assert smtp.timeout == 7
    assert smtp.calls == [
        "enter",
        "starttls",
        "login:user@example.com:secret",
        "send_message",
        "exit",
    ]
    assert smtp.message["From"] == "sender@example.com"
    assert smtp.message["To"] == "lead@example.com"
    assert smtp.message["Subject"] == "Assunto"
    assert smtp.message.get_content().strip() == "Mensagem"


def test_smtp_adapter_supports_ssl_without_auth(monkeypatch):
    _FakeSMTPSSL.instances = []
    monkeypatch.setattr(channels, "settings", _settings(
        email_provider="smtp",
        smtp_host="smtp.example.com",
        smtp_port=465,
        smtp_use_tls=False,
        smtp_use_ssl=True,
        smtp_user=None,
        smtp_password=None,
        email_from="sender@example.com",
    ))
    monkeypatch.setattr(channels.smtplib, "SMTP_SSL", _FakeSMTPSSL)

    result = channels.SMTPEmailAdapter().send(
        to="lead@example.com",
        subject="Assunto",
        body="Mensagem",
        meta={},
    )

    smtp = _FakeSMTPSSL.instances[0]
    assert result.ok is True
    assert smtp.calls == ["enter", "send_message", "exit"]


def test_smtp_adapter_reports_missing_sender(monkeypatch):
    monkeypatch.setattr(channels, "settings", _settings(
        email_provider="smtp",
        smtp_user=None,
        smtp_password=None,
        email_from=None,
    ))

    result = channels.SMTPEmailAdapter().send(to="lead@example.com", subject="", body="", meta={})

    assert result.ok is False
    assert result.provider_id == "smtp-misconfig:from"


def test_smtp_adapter_reports_partial_auth(monkeypatch):
    monkeypatch.setattr(channels, "settings", _settings(
        email_provider="smtp",
        smtp_user="user@example.com",
        smtp_password=None,
        email_from="sender@example.com",
    ))

    result = channels.SMTPEmailAdapter().send(to="lead@example.com", subject="", body="", meta={})

    assert result.ok is False
    assert result.provider_id == "smtp-misconfig:auth"


def test_evolution_adapter_sends_text(monkeypatch):
    monkeypatch.setattr(channels, "settings", _settings(
        whatsapp_provider="evolution",
        evolution_api_url="http://evolution:8080",
        evolution_api_key="key",
        evolution_instance_name="vigil-funnel",
        evolution_timeout_seconds=9,
        evolution_message_delay_ms=1200,
    ))
    calls: list[dict[str, Any]] = []

    def fake_post(url: str, *, headers: dict, json: dict, timeout: float):
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _FakeResponse(201, {"key": {"id": "ABC123"}})

    monkeypatch.setattr(channels.httpx, "post", fake_post)

    result = channels.EvolutionWhatsAppAdapter().send(
        to="+55 93 99127-1984",
        subject="",
        body="Mensagem",
        meta={},
    )

    assert result.ok is True
    assert result.provider_id == "evolution:ABC123"
    assert calls == [
        {
            "url": "http://evolution:8080/message/sendText/vigil-funnel",
            "headers": {"apikey": "key", "Content-Type": "application/json"},
            "json": {"number": "5593991271984", "text": "Mensagem", "delay": 1200},
            "timeout": 9,
        }
    ]


def test_evolution_adapter_reports_http_error(monkeypatch):
    monkeypatch.setattr(channels, "settings", _settings(
        whatsapp_provider="evolution",
        evolution_api_url="http://evolution:8080",
        evolution_api_key="key",
        evolution_instance_name="vigil-funnel",
    ))
    monkeypatch.setattr(
        channels.httpx,
        "post",
        lambda *args, **kwargs: _FakeResponse(404, {"error": "not found"}),
    )

    result = channels.EvolutionWhatsAppAdapter().send(
        to="+5593991271984",
        subject="",
        body="Mensagem",
        meta={},
    )

    assert result.ok is False
    assert result.provider_id == "evolution-error:404"


def test_evolution_adapter_blocks_numbers_outside_allowlist(monkeypatch):
    monkeypatch.setattr(channels, "settings", _settings(
        whatsapp_provider="evolution",
        evolution_api_url="http://evolution:8080",
        evolution_api_key="key",
        evolution_instance_name="vigil-funnel",
        whatsapp_allowed_numbers="5593991271984",
    ))
    calls: list[dict[str, Any]] = []

    def fake_post(url: str, *, headers: dict, json: dict, timeout: float):
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _FakeResponse(201, {"key": {"id": "ABC123"}})

    monkeypatch.setattr(channels.httpx, "post", fake_post)

    result = channels.EvolutionWhatsAppAdapter().send(
        to="+5511990000000",
        subject="",
        body="Mensagem",
        meta={},
    )

    assert result.ok is False
    assert result.provider_id == "evolution-blocked:not-allowed:5511990000000"
    assert calls == []


def test_mock_channels_context_overrides_real_providers(monkeypatch):
    monkeypatch.setattr(channels, "settings", _settings(
        email_provider="smtp",
        whatsapp_provider="evolution",
        evolution_api_url="http://evolution:8080",
        evolution_api_key="key",
        evolution_instance_name="vigil-funnel",
    ))

    with channels.mock_channels():
        email = channels.get_channel(channels.Channel.email)
        whatsapp = channels.get_channel(channels.Channel.whatsapp)

    assert email.name == "email-mock"
    assert whatsapp.name == "whatsapp-mock"
