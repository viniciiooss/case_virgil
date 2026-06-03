"""Funnel analytics + pipeline read models for the monitoring dashboard."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Direction,
    Event,
    Lead,
    LeadIntelligence,
    LeadStatus,
    Meeting,
    Message,
)
from app.services.lead_sources import MANUAL_LEAD_SOURCES


def _count(session: Session, stmt) -> int:
    return session.scalar(stmt) or 0


def metrics(session: Session, event: Event) -> dict:
    base = select(func.count(Lead.id)).where(Lead.event_id == event.id)
    registered = _count(session, base)
    enriched = _count(
        session,
        select(func.count(LeadIntelligence.id))
        .join(Lead, Lead.id == LeadIntelligence.lead_id)
        .where(Lead.event_id == event.id),
    )
    confirmed = _count(session, base.where(Lead.confirmed.is_(True)))
    # Attendance is the durable event outcome (the flag), independent of any later
    # status change (e.g. a no-show who books a meeting flips to meeting_scheduled).
    attended = _count(session, base.where(Lead.attended.is_(True)))
    unsubscribed = _count(session, base.where(Lead.unsubscribed.is_(True)))
    attended_confirmed = _count(
        session, base.where(Lead.attended.is_(True), Lead.confirmed.is_(True))
    )
    meetings = _count(
        session, select(func.count(Meeting.id)).where(Meeting.event_id == event.id)
    )
    messages_sent = _count(
        session,
        select(func.count(Message.id)).where(
            Message.event_id == event.id, Message.direction == Direction.outbound
        ),
    )

    # The funnel "happened" once attendance was resolved (anyone has the flag set
    # or is marked no_show). Before that, no_show is not yet meaningful.
    resolved = _count(
        session, base.where(Lead.attended.is_(True) | (Lead.status == LeadStatus.no_show))
    )
    active = max(registered - unsubscribed, 1)
    no_show = max(registered - attended - unsubscribed, 0) if resolved else 0
    return {
        "event": event.slug,
        "registered": registered,
        "enriched": enriched,
        "confirmed": confirmed,
        "attended": attended,
        "no_show": no_show,
        "unsubscribed": unsubscribed,
        "meetings_scheduled": meetings,
        "attendance_rate": round(attended / active, 3),
        "confirmation_rate": round(confirmed / (registered or 1), 3),
        "attendance_of_confirmed": round(attended_confirmed / (confirmed or 1), 3),
        "no_show_rate": round(no_show / active, 3) if resolved else 0.0,
        "meeting_conversion": round(meetings / (registered or 1), 3),
        "messages_sent": messages_sent,
    }


def messages_by_step(session: Session, event: Event) -> dict[str, int]:
    rows = session.execute(
        select(Message.step_key, func.count(Message.id))
        .where(Message.event_id == event.id, Message.direction == Direction.outbound)
        .group_by(Message.step_key)
    ).all()
    return {k or "(none)": n for k, n in rows}


def pipeline(session: Session, event: Event) -> list[dict]:
    """Per-lead snapshot for the dashboard pipeline view."""
    leads = session.scalars(
        select(Lead).where(Lead.event_id == event.id).order_by(Lead.id)
    ).all()
    out = []
    for lead in leads:
        intel = lead.intelligence
        n_out = sum(1 for m in lead.messages if m.direction == Direction.outbound)
        n_in = sum(1 for m in lead.messages if m.direction == Direction.inbound)
        latest_inbound = max(
            (m for m in lead.messages if m.direction == Direction.inbound),
            key=lambda m: (m.created_at, m.id),
            default=None,
        )
        out.append({
            "id": lead.id,
            "name": lead.name,
            "company": lead.company,
            "role": lead.role,
            "source": lead.source,
            "manual_controls_enabled": lead.source in MANUAL_LEAD_SOURCES,
            "sector": intel.sector if intel else "",
            "segment": intel.persona_segment if intel else "",
            "status": lead.status.value,
            "confirmed": lead.confirmed,
            "attended": lead.attended,
            "unsubscribed": lead.unsubscribed,
            "messages_out": n_out,
            "messages_in": n_in,
            "latest_intent": latest_inbound.intent.value if latest_inbound and latest_inbound.intent else None,
        })
    return out
