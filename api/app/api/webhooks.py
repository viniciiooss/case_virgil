"""Meta WhatsApp Cloud API webhook — receive real inbound replies.

GET  /webhooks/whatsapp  -> Meta verification handshake (hub.challenge).
POST /webhooks/whatsapp  -> incoming messages: map phone -> lead -> on_inbound
                            (reuses guardrails + intent classification + actions).
                            Also consumes delivery statuses to update Message.status.

Expose this publicly via a tunnel (cloudflared/ngrok) and set the URL as the
Callback URL in the Meta app, using WHATSAPP_VERIFY_TOKEN.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import Channel, Direction, Lead, Message

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _digits(value: str) -> str:
    return "".join(c for c in (value or "") if c.isdigit())


def _find_lead_by_phone(session: Session, from_digits: str) -> Lead | None:
    if not from_digits:
        return None
    matches = []
    for lead in session.scalars(select(Lead).where(Lead.phone != "").order_by(desc(Lead.id))):
        d = _digits(lead.phone)
        if d and (d == from_digits or d[-8:] == from_digits[-8:]):
            matches.append(lead)
    if not matches:
        return None

    # Several live-test personas can intentionally share the operator's number.
    # Route a plain WhatsApp reply to the lead that most recently received an
    # outbound WhatsApp, instead of blindly choosing the newest lead record.
    lead_ids = [lead.id for lead in matches]
    last_whatsapp = session.scalar(
        select(Message)
        .where(
            Message.lead_id.in_(lead_ids),
            Message.direction == Direction.outbound,
            Message.channel == Channel.whatsapp,
        )
        .order_by(desc(Message.created_at), desc(Message.id))
        .limit(1)
    )
    if last_whatsapp is not None:
        return next((lead for lead in matches if lead.id == last_whatsapp.lead_id), matches[0])
    return matches[0]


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


def _evolution_text(message: dict) -> str:
    return (
        message.get("conversation")
        or message.get("extendedTextMessage", {}).get("text")
        or message.get("imageMessage", {}).get("caption")
        or message.get("videoMessage", {}).get("caption")
        or ""
    )


def _evolution_phone(data: dict) -> str:
    key = data.get("key", {})
    candidates = [
        key.get("remoteJidAlt"),
        key.get("remoteJid"),
        data.get("remoteJidAlt"),
        data.get("remoteJid"),
    ]
    for jid in candidates:
        jid = str(jid or "")
        if "@s.whatsapp.net" in jid:
            return _digits(jid.split("@", 1)[0])
    for jid in candidates:
        if jid:
            return _digits(str(jid).split("@", 1)[0])
    return ""


def _receive_evolution(body: dict, session: Session) -> dict:
    event = body.get("event")
    if event and event != "messages.upsert":
        return {"status": "ignored", "event": event}

    data = body.get("data", body)
    key = data.get("key", {})

    from_digits = _evolution_phone(data)
    if not _number_allowed(from_digits):
        return {"status": "ignored", "reason": "number_not_allowed", "phone": from_digits}
    if key.get("fromMe") and not settings.whatsapp_test_mode:
        return {"status": "ignored", "reason": "from_me"}

    text = _evolution_text(data.get("message", {})).strip()
    if not text:
        return {"status": "ignored", "reason": "unsupported_message"}

    from app.agent.orchestrator import on_inbound

    lead = _find_lead_by_phone(session, from_digits)
    if lead is None:
        return {"status": "ok", "messages": 0, "statuses": 0, "unmatched": 1}

    on_inbound(session, lead, Channel.whatsapp, text)
    return {"status": "ok", "messages": 1, "statuses": 0, "unmatched": 0}


@router.get("/whatsapp")
def verify(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return PlainTextResponse(challenge or "")
    return PlainTextResponse("forbidden", status_code=403)


@router.post("/whatsapp")
async def receive(request: Request, session: Session = Depends(get_session)):
    body = await request.json()
    if "entry" not in body and ("data" in body or body.get("event") == "messages.upsert"):
        return _receive_evolution(body, session)

    handled = {"messages": 0, "statuses": 0, "unmatched": 0}

    from app.agent.orchestrator import on_inbound

    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})

            # Inbound text messages from leads
            for msg in value.get("messages", []):
                if msg.get("type") != "text":
                    continue
                from_digits = _digits(msg.get("from", ""))
                if not _number_allowed(from_digits):
                    handled["unmatched"] += 1
                    continue
                text = msg.get("text", {}).get("body", "")
                lead = _find_lead_by_phone(session, from_digits)
                if lead is None:
                    handled["unmatched"] += 1
                    continue
                on_inbound(session, lead, Channel.whatsapp, text)
                handled["messages"] += 1

            # Delivery/read receipts -> update our outbound message status
            for status in value.get("statuses", []):
                wamid = status.get("id", "")
                new_status = status.get("status", "")  # sent|delivered|read|failed
                if not wamid:
                    continue
                sent = session.scalar(
                    select(Message).where(Message.meta["provider_id"].astext == f"wa:{wamid}")
                )
                if sent is not None:
                    sent.meta = {**(sent.meta or {}), "delivery": new_status}
                    handled["statuses"] += 1
            session.commit()

    return {"status": "ok", **handled}


@router.post("/whatsapp/messages-upsert")
async def receive_messages_upsert(request: Request, session: Session = Depends(get_session)):
    return await receive(request, session)
