"""Monitoring dashboard endpoints (password-protected)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.deps import require_dashboard_password
from app.models import CadenceStep, Direction, Lead, Meeting
from app.services import funnel
from app.services.lead_sources import MANUAL_LEAD_SOURCES
from app.services.leads import get_event

router = APIRouter(
    prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(require_dashboard_password)]
)

DEFAULT_EVENT = "vigil-summit-2026"


@router.get("/metrics")
def metrics(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    return funnel.metrics(session, get_event(session, event_slug))


@router.get("/pipeline")
def pipeline(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    return funnel.pipeline(session, get_event(session, event_slug))


@router.get("/messages-by-step")
def messages_by_step(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    return funnel.messages_by_step(session, get_event(session, event_slug))


@router.get("/leads/{lead_id}/timeline")
def lead_timeline(lead_id: int, session: Session = Depends(get_session)):
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="lead not found")
    intel = lead.intelligence
    meeting = session.scalar(select(Meeting).where(Meeting.lead_id == lead_id))
    messages = sorted(lead.messages, key=lambda m: (m.created_at, m.id))
    steps = sorted(lead.steps, key=lambda s: s.scheduled_for)
    return {
        "lead": {
            "id": lead.id, "name": lead.name, "email": lead.email, "company": lead.company,
            "role": lead.role, "phone": lead.phone, "source": lead.source, "status": lead.status.value,
            "confirmed": lead.confirmed, "attended": lead.attended,
            "unsubscribed": lead.unsubscribed, "sessions_viewed": lead.sessions_viewed,
            "engagement_score": lead.engagement_score,
            "manual_controls_enabled": lead.source in MANUAL_LEAD_SOURCES,
        },
        "intelligence": None if intel is None else {
            "seniority": intel.seniority, "sector": intel.sector,
            "persona_segment": intel.persona_segment, "interest_signals": intel.interest_signals,
            "pain_points": intel.pain_points, "summary": intel.summary, "source": intel.source,
        },
        "meeting": None if meeting is None else {
            "scheduled_for": meeting.scheduled_for, "status": meeting.status,
            "booking_ref": meeting.booking_ref,
        },
        "messages": [
            {
                "id": m.id, "direction": m.direction.value, "channel": m.channel.value,
                "status": m.status.value, "regua": m.regua.value if m.regua else None,
                "step_key": m.step_key, "subject": m.subject, "body": m.body,
                "intent": m.intent.value if m.intent else None,
                "created_at": m.created_at, "opened_at": m.opened_at, "replied_at": m.replied_at,
            }
            for m in messages
        ],
        "steps": [
            {
                "step_key": s.step_key, "regua": s.regua.value, "channel": s.channel.value,
                "scheduled_for": s.scheduled_for, "status": s.status.value,
            }
            for s in steps
        ],
    }
