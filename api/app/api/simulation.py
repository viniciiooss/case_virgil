"""Simulation control (password-protected) — drives the time-machine so the
Pareto team can watch the whole funnel unfold from the dashboard."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
import redis
from sqlalchemy.orm import Session

from app.adapters.channels import mock_channels
from app.cadence.engine import send_named_step
from app.config import settings
from app.db import get_session
from app.deps import require_dashboard_password
from app.models import Lead
from app.schemas import LeadCreate
from app.services import funnel
from app.services.lead_sources import MANUAL_LEAD_SOURCES
from app.services.leads import get_event, register_lead
from app.sim import simulator as sim

router = APIRouter(
    prefix="/sim", tags=["simulation"], dependencies=[Depends(require_dashboard_password)]
)

DEFAULT_EVENT = "vigil-summit-2026"
_SIM_RUN_LOCK_TTL_SECONDS = 900


def _msg_view(msg) -> dict:
    return {
        "channel": msg.channel.value,
        "subject": msg.subject,
        "body": msg.body,
        "send_status": msg.status.value,
        "provider_id": (msg.meta or {}).get("provider_id"),
    }


class TestLeadIn(BaseModel):
    name: str
    email: EmailStr
    phone: str = ""
    company: str = ""
    role: str = ""
    company_size: str = "1000-5000"


@router.post("/test-lead")
def test_lead(payload: TestLeadIn, event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    """Register a REAL lead (your email/WhatsApp), enrich it, and send the welcome
    on the real channel. Use /sim/send-step to fire the other régua messages."""
    event = get_event(session, event_slug)
    lead = register_lead(
        session,
        LeadCreate(
            name=payload.name, email=payload.email, phone=payload.phone, company=payload.company,
            role=payload.role, company_size=payload.company_size, consent=True,
            event_slug=event_slug, source="live-test",
        ),
    )
    welcome = send_named_step(session, lead, "pre_welcome")
    return {"lead_id": lead.id, "status": lead.status.value, "welcome": _msg_view(welcome)}


@router.post("/send-step")
def send_step(
    lead_id: int,
    step_key: str,
    force: bool = False,
    session: Session = Depends(get_session),
):
    """Fire one named régua step to a lead on its real channel (e.g. pre_rsvp)."""
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="lead not found")
    lock = redis.Redis.from_url(settings.redis_url)
    if lock.exists(f"vigil:sim_run:{lead.event_id}"):
        raise HTTPException(status_code=409, detail="simulation already running")
    if lead.source not in MANUAL_LEAD_SOURCES:
        raise HTTPException(status_code=403, detail="manual dispatch is only available for manually registered leads")
    try:
        msg = send_named_step(session, lead, step_key, force=force)
    except KeyError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return {"lead_id": lead_id, "step": step_key, "message": _msg_view(msg)}


@router.post("/reset")
def reset(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    event = get_event(session, event_slug)
    sim.reset(session, event)
    return {"ok": True, "event": event_slug}


@router.post("/register")
def register(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    event = get_event(session, event_slug)
    with mock_channels():
        n = sim.register_all(session, event, sim.PERSONAS[: sim.DEFAULT_SIM_PERSONA_COUNT])
    return {"registered": n, "metrics": funnel.metrics(session, event)}


@router.post("/run")
def run(event_slug: str = DEFAULT_EVENT, reset_first: bool = True, session: Session = Depends(get_session)):
    """Run the entire campaign (capture -> pre -> event -> post) and return the
    phase-by-phase log plus final metrics."""
    event = get_event(session, event_slug)
    lock_key = f"vigil:sim_run:{event.id}"
    lock = redis.Redis.from_url(settings.redis_url)
    if not lock.set(lock_key, "1", nx=True, ex=_SIM_RUN_LOCK_TTL_SECONDS):
        raise HTTPException(status_code=409, detail="simulation already running")
    try:
        if reset_first:
            sim.reset(session, event)
        with mock_channels():
            log = sim.run_full(session, event, sim.PERSONAS[: sim.DEFAULT_SIM_PERSONA_COUNT])
        event.clock_now = None
        session.commit()
        return {"log": log, "metrics": funnel.metrics(session, event)}
    finally:
        try:
            event.clock_now = None
            session.commit()
        except Exception:
            session.rollback()
        lock.delete(lock_key)


@router.post("/step")
def step(when: datetime, event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    """Advance the campaign clock to ``when``, tick the agent, process reactions."""
    event = get_event(session, event_slug)
    with mock_channels():
        result = sim.step(session, event, when)
    return {"step": result, "metrics": funnel.metrics(session, event)}


@router.post("/resolve-attendance")
def resolve_attendance(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    event = get_event(session, event_slug)
    with mock_channels():
        stats = sim.resolve_attendance(session, event)
    return {"attendance": stats, "metrics": funnel.metrics(session, event)}


@router.get("/clock")
def clock(event_slug: str = DEFAULT_EVENT, session: Session = Depends(get_session)):
    event = get_event(session, event_slug)
    return {"clock_now": event.clock_now, "starts_at": event.starts_at, "ends_at": event.ends_at}
