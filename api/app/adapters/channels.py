"""Channel adapters — mock by default, real SMTP / WhatsApp when configured.

The factory selects the implementation from settings (`EMAIL_PROVIDER`,
`WHATSAPP_PROVIDER`), so going live is a `.env` change — the agent/cadence code
never changes. Real adapters never raise into the funnel: on error they return
``SendResult(ok=False)`` and the message is marked failed (visible in the dash).
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import smtplib
import ssl
import uuid
from email.message import EmailMessage

import httpx

from app.adapters.base import ChannelAdapter, SendResult
from app.config import settings
from app.models import Channel

_force_mock_channels: ContextVar[bool] = ContextVar("force_mock_channels", default=False)


@contextmanager
def mock_channels():
    """Temporarily route all channel sends to deterministic mock adapters."""
    token = _force_mock_channels.set(True)
    try:
        yield
    finally:
        _force_mock_channels.reset(token)


# --------------------------------------------------------------------------- #
# Mocks (default — zero secrets)
# --------------------------------------------------------------------------- #
class MockEmailAdapter:
    name = "email-mock"

    def send(self, *, to: str, subject: str, body: str, meta: dict) -> SendResult:
        return SendResult(provider_id=f"mock-email-{uuid.uuid4().hex[:10]}")


class MockWhatsAppAdapter:
    name = "whatsapp-mock"

    def send(self, *, to: str, subject: str, body: str, meta: dict) -> SendResult:
        return SendResult(provider_id=f"mock-wa-{uuid.uuid4().hex[:10]}")


# --------------------------------------------------------------------------- #
# Real — Email via SMTP (e.g. Gmail app password)
# --------------------------------------------------------------------------- #
class SMTPEmailAdapter:
    name = "email-smtp"

    def send(self, *, to: str, subject: str, body: str, meta: dict) -> SendResult:
        sender = settings.email_from or settings.smtp_user
        if not sender:
            return SendResult(provider_id="smtp-misconfig:from", ok=False)
        if bool(settings.smtp_user) != bool(settings.smtp_password):
            return SendResult(provider_id="smtp-misconfig:auth", ok=False)

        msg = EmailMessage()
        msg["From"] = sender
        msg["To"] = to
        msg["Subject"] = subject or "Vigil Summit"
        msg.set_content(body)

        try:
            smtp_cls = smtplib.SMTP_SSL if settings.smtp_use_ssl else smtplib.SMTP
            with smtp_cls(
                settings.smtp_host,
                settings.smtp_port,
                timeout=settings.smtp_timeout_seconds,
            ) as server:
                if not settings.smtp_use_ssl and settings.smtp_use_tls:
                    server.starttls(context=ssl.create_default_context())
                if settings.smtp_user and settings.smtp_password:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
            return SendResult(provider_id=f"smtp:{to}")
        except Exception as exc:  # never break the funnel
            return SendResult(provider_id=f"smtp-error:{type(exc).__name__}", ok=False)


# --------------------------------------------------------------------------- #
# Real — WhatsApp via Meta Cloud API
# --------------------------------------------------------------------------- #
def _digits(value: str) -> str:
    return "".join(c for c in (value or "") if c.isdigit())


def _allowed_numbers() -> set[str]:
    return {
        _digits(value)
        for value in settings.whatsapp_allowed_numbers.split(",")
        if _digits(value)
    }


def _number_allowed(phone: str) -> bool:
    allowed = _allowed_numbers()
    if not allowed:
        return True
    phone_digits = _digits(phone)
    return any(phone_digits == item or phone_digits[-8:] == item[-8:] for item in allowed)


class MetaWhatsAppAdapter:
    name = "whatsapp-meta"

    def _url(self) -> str:
        return (
            f"https://graph.facebook.com/{settings.whatsapp_api_version}"
            f"/{settings.whatsapp_phone_number_id}/messages"
        )

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {settings.whatsapp_access_token}", "Content-Type": "application/json"}

    def send(self, *, to: str, subject: str, body: str, meta: dict) -> SendResult:
        if not (settings.whatsapp_access_token and settings.whatsapp_phone_number_id):
            return SendResult(provider_id="wa-misconfig", ok=False)
        to_num = _digits(to)
        if not _number_allowed(to_num):
            return SendResult(provider_id=f"wa-blocked:not-allowed:{to_num}", ok=False)
        text_payload = {
            "messaging_product": "whatsapp",
            "to": to_num,
            "type": "text",
            "text": {"body": body},
        }
        try:
            resp = httpx.post(self._url(), headers=self._headers(), json=text_payload, timeout=20)
            if resp.status_code < 400:
                mid = resp.json().get("messages", [{}])[0].get("id", "")
                return SendResult(provider_id=f"wa:{mid}")
            # Likely the 24h customer-service window is closed -> business-initiated
            # messages require an approved template. Fall back to the template.
            tmpl_payload = {
                "messaging_product": "whatsapp",
                "to": to_num,
                "type": "template",
                "template": {"name": settings.whatsapp_template, "language": {"code": "en_US"}},
            }
            resp2 = httpx.post(self._url(), headers=self._headers(), json=tmpl_payload, timeout=20)
            if resp2.status_code < 400:
                mid = resp2.json().get("messages", [{}])[0].get("id", "")
                return SendResult(provider_id=f"wa-template:{mid}")
            return SendResult(provider_id=f"wa-error:{resp.status_code}", ok=False)
        except Exception as exc:
            return SendResult(provider_id=f"wa-error:{type(exc).__name__}", ok=False)


# --------------------------------------------------------------------------- #
# Real — WhatsApp via Evolution API
# --------------------------------------------------------------------------- #
class EvolutionWhatsAppAdapter:
    name = "whatsapp-evolution"

    def _url(self, path: str) -> str:
        return f"{settings.evolution_api_url.rstrip('/')}/{path.lstrip('/')}"

    def _headers(self) -> dict:
        return {
            "apikey": settings.evolution_api_key or "",
            "Content-Type": "application/json",
        }

    def send(self, *, to: str, subject: str, body: str, meta: dict) -> SendResult:
        if not (settings.evolution_api_url and settings.evolution_api_key):
            return SendResult(provider_id="evolution-misconfig:auth", ok=False)
        if not settings.evolution_instance_name:
            return SendResult(provider_id="evolution-misconfig:instance", ok=False)

        to_num = _digits(to)
        if not _number_allowed(to_num):
            return SendResult(provider_id=f"evolution-blocked:not-allowed:{to_num}", ok=False)
        payload = {
            "number": to_num,
            "text": body,
            "delay": settings.evolution_message_delay_ms,
        }

        try:
            resp = httpx.post(
                self._url(f"/message/sendText/{settings.evolution_instance_name}"),
                headers=self._headers(),
                json=payload,
                timeout=settings.evolution_timeout_seconds,
            )
            if resp.status_code >= 400:
                return SendResult(provider_id=f"evolution-error:{resp.status_code}", ok=False)
            data = resp.json()
            mid = (
                data.get("key", {}).get("id")
                or data.get("message", {}).get("key", {}).get("id")
                or data.get("id")
                or to_num
            )
            return SendResult(provider_id=f"evolution:{mid}")
        except Exception as exc:
            return SendResult(provider_id=f"evolution-error:{type(exc).__name__}", ok=False)


# --------------------------------------------------------------------------- #
# Factory (provider selected via settings)
# --------------------------------------------------------------------------- #
_cache: dict[str, ChannelAdapter] = {}


def _email_adapter() -> ChannelAdapter:
    if _force_mock_channels.get():
        return MockEmailAdapter()
    key = f"email:{settings.email_provider}"
    if key not in _cache:
        _cache[key] = SMTPEmailAdapter() if settings.email_provider == "smtp" else MockEmailAdapter()
    return _cache[key]


def _whatsapp_adapter() -> ChannelAdapter:
    if _force_mock_channels.get():
        return MockWhatsAppAdapter()
    key = f"whatsapp:{settings.whatsapp_provider}"
    if key not in _cache:
        if settings.whatsapp_provider == "meta":
            _cache[key] = MetaWhatsAppAdapter()
        elif settings.whatsapp_provider == "evolution":
            _cache[key] = EvolutionWhatsAppAdapter()
        else:
            _cache[key] = MockWhatsAppAdapter()
    return _cache[key]


def get_channel(channel: Channel) -> ChannelAdapter:
    return _email_adapter() if channel == Channel.email else _whatsapp_adapter()
