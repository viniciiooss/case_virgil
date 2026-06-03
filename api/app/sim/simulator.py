"""Conversation simulator + time-machine.

Drives synthetic personas through the funnel so the whole multi-day cadence is
demonstrable in one sitting. The agent only ever sees the *resulting signals*
(opens, replies, confirmations) — never the latent ``behavior`` probabilities.

Decisions are deterministic (hash-based) given (lead, step, kind), so a run is
reproducible: same personas -> same funnel -> same metrics.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from datetime import datetime, timezone

from app.agent.inbound import handle_inbound
from app.agent.orchestrator import on_tick
from app.cadence.engine import plan_post_event
from app.clock import now_for
from app.models import Channel, Direction, Event, Lead, LeadStatus, Message
from app.schemas import LeadCreate
from app.seed.event import AGENDA
from app.seed.personas import PERSONAS
from app.services.lead_sources import SIMULATION_LEAD_SOURCE
from app.services.leads import register_lead

_BEHAVIOR = {p["email"]: p["behavior"] for p in PERSONAS}
DEFAULT_SIM_PERSONA_COUNT = 5


def _roll(*parts) -> float:
    h = hashlib.md5("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def behavior_for(email: str) -> dict:
    return _BEHAVIOR.get(email, {"open": 0.7, "confirm": 0.5, "attend": 0.6, "reply": 0.5, "meeting": 0.5})


# --------------------------------------------------------------------------- #
# Setup
# --------------------------------------------------------------------------- #
def reset(session: Session, event: Event) -> None:
    """Wipe an event's funnel data (keeps the event + KB) for a clean demo run."""
    from sqlalchemy import delete

    from app.models import CadenceStep, Consent, LeadIntelligence, Meeting

    lead_ids = select(Lead.id).where(Lead.event_id == event.id)
    session.execute(delete(Consent).where(Consent.lead_id.in_(lead_ids)))
    session.execute(delete(LeadIntelligence).where(LeadIntelligence.lead_id.in_(lead_ids)))
    # cadence_steps references messages -> delete steps before messages
    session.execute(delete(CadenceStep).where(CadenceStep.event_id == event.id))
    session.execute(delete(Meeting).where(Meeting.event_id == event.id))
    session.execute(delete(Message).where(Message.event_id == event.id))
    session.execute(delete(Lead).where(Lead.event_id == event.id))
    event.clock_now = None
    session.commit()


def register_all(session: Session, event: Event, personas: list[dict] | None = None) -> int:
    personas = personas or PERSONAS
    n = 0
    for p in personas:
        register_lead(
            session,
            LeadCreate(
                name=p["name"], email=p["email"], company=p["company"], role=p["role"],
                company_size=p["company_size"], phone=p["phone"], consent=True,
                event_slug=event.slug, source=SIMULATION_LEAD_SOURCE,
            ),
        )
        n += 1
    return n


# --------------------------------------------------------------------------- #
# Time machine
# --------------------------------------------------------------------------- #
def set_clock(session: Session, event: Event, when) -> None:
    event.clock_now = when
    session.commit()


# --------------------------------------------------------------------------- #
# Reactions: opens & replies to newly-sent outbound messages
# --------------------------------------------------------------------------- #
def _new_outbound(session: Session, event: Event) -> list[Message]:
    return list(
        session.scalars(
            select(Message)
            .where(
                Message.event_id == event.id,
                Message.direction == Direction.outbound,
                Message.meta["sim"].astext.is_(None),
            )
            .order_by(Message.id)
        )
    )


def process_reactions(session: Session, event: Event) -> dict:
    now = now_for(event)
    stats = {"opened": 0, "confirmed": 0, "declined": 0, "questions": 0, "meetings_interest": 0}

    for msg in _new_outbound(session, event):
        lead = msg.lead
        bhv = behavior_for(lead.email)
        opened = _roll(lead.email, msg.step_key, "open") < bhv["open"]
        if opened:
            msg.opened_at = now
            stats["opened"] += 1
        msg.meta = {**(msg.meta or {}), "sim": "processed"}
        session.flush()

        if not opened or lead.unsubscribed:
            continue

        # Pre-event RSVP -> confirm / decline / silence
        if msg.step_key == "pre_rsvp" and not lead.confirmed:
            if _roll(lead.email, "confirm") < bhv["confirm"]:
                handle_inbound(session, lead, Channel.whatsapp, "Sim, confirmo minha presença! 👍")
                stats["confirmed"] += 1
            elif _roll(lead.email, "decline") < (1 - bhv["confirm"]) * 0.35:
                handle_inbound(session, lead, Channel.whatsapp, "Infelizmente não vou conseguir ir dessa vez.")
                stats["declined"] += 1

        # Occasional question on early touches
        elif msg.step_key in ("pre_why_matters", "pre_why_nudge_wa"):
            question = "Qual o endereço exato e tem estacionamento?"
            if _roll(lead.email, msg.step_key, "q") < 0.15 and not _has_inbound_text(
                session, lead, question
            ):
                handle_inbound(session, lead, msg.channel, question)
                stats["questions"] += 1

        # Post-event nurture -> meeting interest (Day 4 régua)
        elif msg.regua and msg.regua.value == "post_event":
            if not _has_meeting(session, lead) and _roll(lead.email, msg.step_key, "meet") < bhv["meeting"] * 0.6:
                handle_inbound(session, lead, msg.channel, "Faz sentido sim, podemos agendar uma reunião/demo?")
                stats["meetings_interest"] += 1

    session.commit()
    return stats


def _has_meeting(session: Session, lead: Lead) -> bool:
    from app.models import Meeting

    return session.scalar(select(Meeting).where(Meeting.lead_id == lead.id).limit(1)) is not None


def _has_inbound_text(session: Session, lead: Lead, text: str) -> bool:
    return (
        session.scalar(
            select(Message.id)
            .where(
                Message.lead_id == lead.id,
                Message.direction == Direction.inbound,
                Message.body == text,
            )
            .limit(1)
        )
        is not None
    )


# --------------------------------------------------------------------------- #
# One simulated step = advance clock, tick the agent, then process reactions
# --------------------------------------------------------------------------- #
def step(session: Session, event: Event, when) -> dict:
    set_clock(session, event, when)
    sent = on_tick(session, event)
    reactions = process_reactions(session, event)
    return {"clock": when.isoformat(), "dispatch": sent, "reactions": reactions}


# --------------------------------------------------------------------------- #
# Attendance resolution (the event happens) + post-event planning
# --------------------------------------------------------------------------- #
def _sessions_for(intel) -> list[str]:
    titles = [a["title"] for a in AGENDA]
    keynote = [t for t in titles if "Keynote" in t]
    demo = [t for t in titles if "Demo" in t]
    seg = intel.persona_segment if intel else ""
    if seg in ("health", "government"):
        track = [t for t in titles if "Compliance" in t]
    elif intel and intel.seniority in ("c-level", "director"):
        track = [t for t in titles if "Executivo" in t]
    else:
        track = [t for t in titles if "Técnico" in t]
    return (keynote + track + demo)[:3]


def resolve_attendance(session: Session, event: Event) -> dict:
    """The event happens: decide who showed up, record what attendees saw, and
    plan the post-event régua for everyone still in the funnel."""
    set_clock(session, event, event.ends_at)
    stats = {"attended": 0, "no_show": 0}
    leads = session.scalars(select(Lead).where(Lead.event_id == event.id)).all()
    for lead in leads:
        if lead.unsubscribed or lead.status in (LeadStatus.meeting_scheduled, LeadStatus.unsubscribed):
            continue
        bhv = behavior_for(lead.email)
        # The réguas matter: a confirmed lead who got reminders shows up more
        # often; an unconfirmed one is far likelier to be a no-show.
        p = min(0.97, bhv["attend"] + 0.25) if lead.confirmed else bhv["attend"] * 0.35
        if _roll(lead.email, "attend") < p:
            lead.attended = True
            lead.attended_at = event.ends_at
            lead.status = LeadStatus.attended
            lead.sessions_viewed = _sessions_for(lead.intelligence)
            lead.engagement_score = round(min(1.0, p + 0.2), 2)
            stats["attended"] += 1
        else:
            lead.status = LeadStatus.no_show
            stats["no_show"] += 1
        plan_post_event(session, lead)
    session.commit()
    return stats


# --------------------------------------------------------------------------- #
# Full campaign: capture -> pre-event -> event -> post-event
# --------------------------------------------------------------------------- #
def run_full(session: Session, event: Event, personas: list[dict] | None = None) -> list[dict]:
    """Drive the entire funnel via the time-machine. Returns a per-phase log."""
    from datetime import timedelta

    log: list[dict] = []
    n = register_all(session, event, personas)
    log.append({"phase": "capture", "registered": n})

    start, end = event.starts_at, event.ends_at
    pre = [
        ("T0", datetime.now(timezone.utc)),
        ("E-7d", start - timedelta(days=7)),
        ("E-5d", start - timedelta(days=5)),
        ("E-3d", start - timedelta(days=3)),
        ("E-2d", start - timedelta(days=2)),
        ("E-1d", start - timedelta(days=1)),
        ("E-day", start - timedelta(hours=2)),
    ]
    for label, when in pre:
        log.append({"phase": "pre_event", "checkpoint": label, **step(session, event, when)})

    log.append({"phase": "event", **resolve_attendance(session, event)})

    post = [
        ("E+2h", end + timedelta(hours=2)),
        ("E+1d", end + timedelta(days=1)),
        ("E+3d", end + timedelta(days=3)),
        ("E+4d", end + timedelta(days=4)),
        ("E+7d", end + timedelta(days=7)),
    ]
    for label, when in post:
        log.append({"phase": "post_event", "checkpoint": label, **step(session, event, when)})

    return log
