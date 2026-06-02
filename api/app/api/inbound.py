"""Inbound webhook — lets a human (or a real channel) talk to the agent.

POST a reply as a lead and the agent classifies it and reacts (confirm, answer,
schedule, unsubscribe). This is how "conversas demonstráveis" are exercised
manually, and where Twilio/WhatsApp webhooks would point in production.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Channel, Direction, Lead, Message
from app.schemas import InboundMessage

router = APIRouter(prefix="/inbound", tags=["inbound"])


@router.post("")
def inbound(payload: InboundMessage, session: Session = Depends(get_session)):
    lead = session.get(Lead, payload.lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="lead not found")
    try:
        channel = Channel(payload.channel)
    except ValueError as e:
        raise HTTPException(status_code=422, detail="invalid channel") from e

    # Watermark before the turn so we can surface any reply the agent generates.
    last_id = session.scalar(select(func.max(Message.id)).where(Message.lead_id == lead.id)) or 0

    from app.agent.orchestrator import on_inbound

    intent = on_inbound(session, lead, channel, payload.text)

    reply = session.scalar(
        select(Message)
        .where(
            Message.lead_id == lead.id,
            Message.direction == Direction.outbound,
            Message.id > last_id,
        )
        .order_by(Message.id.desc())
        .limit(1)
    )
    return {
        "intent": intent.value,
        "lead_status": lead.status.value,
        "confirmed": lead.confirmed,
        "reply": None if reply is None else {
            "channel": reply.channel.value, "subject": reply.subject,
            "body": reply.body, "step_key": reply.step_key,
        },
    }
