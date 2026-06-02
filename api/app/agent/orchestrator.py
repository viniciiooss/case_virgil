"""Agent orchestrator — entry points for each trigger in the lead lifecycle.

The durable source of truth for funnel state is Postgres; the LangGraph graph
(``graph.py``) models a single *agent turn* — an inspectable decision flow that
runs on a trigger and writes its effects back to the DB.

Triggers:
  * on_lead_registered -> LangGraph onboarding turn (enrich + plan pre-event)
  * on_tick            -> dispatch any cadence touches that are due
  * on_inbound         -> classify a reply and react
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app import observability as obs
from app.models import Channel, Event, Lead


def on_lead_registered(session: Session, lead: Lead) -> list[str]:
    from app.agent.graph import run_onboarding

    with obs.turn("agent.onboarding", {"lead_id": lead.id, "email": lead.email}):
        return run_onboarding(session, lead)


def on_tick(session: Session, event: Event) -> dict:
    from app.cadence.engine import tick

    return tick(session, event)


def on_inbound(session: Session, lead: Lead, channel: Channel, text: str):
    from app.agent.inbound import handle_inbound

    with obs.turn("agent.inbound", {"lead_id": lead.id, "channel": channel.value}):
        return handle_inbound(session, lead, channel, text)
