"""Cadence engine — plans touches, then dispatches the ones that are due.

``tick(event)`` is the scheduler heartbeat: it finds every pending step whose
time has come (per the campaign clock), evaluates its branch condition against
the lead's live state, and either sends, skips, or cancels it. Celery beat calls
this on a schedule in production; the simulation/time-machine calls it directly.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import observability as obs
from app.agent.copywriter import generate_message_result
from app.adapters.channels import get_channel
from app.cadence.post_event import POST_EVENT
from app.cadence.rules import PRE_EVENT, Ctx, Step
from app.clock import now_for
from app.models import (
    CadenceStep,
    Channel,
    Direction,
    Event,
    Lead,
    LeadStatus,
    Message,
    MessageStatus,
    Regua,
    StepStatus,
)

_REGISTRY: dict[str, Step] = {s.key: s for s in (*PRE_EVENT, *POST_EVENT)}


def step_registry() -> dict[str, Step]:
    # Rebuilt lazily so post-event steps added after import are visible.
    return {s.key: s for s in (*PRE_EVENT, *POST_EVENT)}


def anchor_time(lead: Lead, event: Event, anchor: str) -> datetime:
    return {
        "registration": lead.registered_at,
        "event_start": event.starts_at,
        "event_end": event.ends_at,
    }[anchor]


def _plan(session: Session, lead: Lead, steps: list[Step]) -> int:
    existing = {cs.step_key for cs in lead.steps}
    n = 0
    for step in steps:
        if step.key in existing:
            continue
        scheduled = anchor_time(lead, lead.event, step.anchor) + step.offset
        session.add(
            CadenceStep(
                event_id=lead.event_id,
                lead_id=lead.id,
                regua=step.regua,
                step_key=step.key,
                channel=step.channel,
                scheduled_for=scheduled,
                status=StepStatus.pending,
            )
        )
        n += 1
    session.flush()
    return n


def plan_pre_event(session: Session, lead: Lead) -> int:
    return _plan(session, lead, PRE_EVENT)


def plan_post_event(session: Session, lead: Lead) -> int:
    return _plan(session, lead, POST_EVENT)


def ctx_for(session: Session, lead: Lead) -> Ctx:
    sent = {
        m.step_key: m
        for m in lead.messages
        if m.direction == Direction.outbound and m.step_key
    }
    has_meeting = lead.status == LeadStatus.meeting_scheduled or any(
        m.step_key == "meeting_confirm" for m in lead.messages
    )
    return Ctx(lead=lead, intel=lead.intelligence, sent=sent, has_meeting=has_meeting)


def dispatch_step(session: Session, step: Step, lead: Lead, event: Event) -> Message:
    copy = generate_message_result(session, lead, event, step)
    msg = Message(
        event_id=event.id,
        lead_id=lead.id,
        direction=Direction.outbound,
        channel=step.channel,
        status=MessageStatus.queued,
        regua=step.regua,
        step_key=step.key,
        subject=copy.subject,
        body=copy.body,
        meta=copy.meta,
    )
    session.add(msg)
    session.flush()

    to = lead.email if step.channel == Channel.email else lead.phone
    adapter = get_channel(step.channel)
    with obs.turn(
        "tool.channel.send",
        {"lead_id": lead.id, "step": step.key, "channel": step.channel.value, "adapter": adapter.name},
    ):
        result = adapter.send(to=to, subject=copy.subject, body=copy.body, meta={"step": step.key})
    msg.status = MessageStatus.delivered if result.ok else MessageStatus.failed
    msg.meta = {**(msg.meta or {}), "provider_id": result.provider_id}
    session.flush()
    return msg


def send_named_step(session: Session, lead: Lead, step_key: str, *, force: bool = False) -> Message:
    """Dispatch one named cadence step on demand (used by the live test harness)."""
    step = step_registry().get(step_key)
    if step is None:
        raise KeyError(f"unknown step '{step_key}'")
    cs = next((c for c in lead.steps if c.step_key == step_key), None)
    already_sent = session.scalar(
        select(Message)
        .where(
            Message.lead_id == lead.id,
            Message.direction == Direction.outbound,
            Message.step_key == step_key,
        )
        .order_by(Message.id.desc())
        .limit(1)
    )
    if not force and already_sent is not None:
        raise ValueError(f"step '{step_key}' was already sent for lead {lead.id}")
    if not force and cs is not None and cs.status != StepStatus.pending:
        raise ValueError(
            f"step '{step_key}' is already {cs.status.value} for lead {lead.id}"
        )
    if not step.send_if(ctx_for(session, lead)):
        raise ValueError(f"step '{step_key}' is not eligible for lead {lead.id}")
    with obs.turn("cadence.send_step", {"lead_id": lead.id, "step": step_key}):
        msg = dispatch_step(session, step, lead, lead.event)
    if cs is not None:
        cs.status = StepStatus.sent
        cs.message_id = msg.id
    session.commit()
    return msg


def _advance_status(lead: Lead, regua: Regua) -> None:
    if regua == Regua.pre_event and lead.status == LeadStatus.enriched:
        lead.status = LeadStatus.engaging
    elif regua == Regua.post_event and lead.status in (LeadStatus.attended, LeadStatus.no_show):
        lead.status = LeadStatus.following_up


def _process_step(session: Session, cs: CadenceStep, registry: dict[str, Step], summary: dict) -> None:
    lead = cs.lead
    step = registry.get(cs.step_key)
    if step is None or lead.unsubscribed or lead.status in (
        LeadStatus.unsubscribed, LeadStatus.closed_lost
    ):
        cs.status = StepStatus.cancelled
        summary["cancelled"] += 1
    elif not step.send_if(ctx_for(session, lead)):
        cs.status = StepStatus.skipped
        summary["skipped"] += 1
    else:
        with obs.turn("cadence.dispatch", {"lead_id": lead.id, "step": step.key, "regua": cs.regua.value}):
            msg = dispatch_step(session, step, lead, lead.event)
        cs.status = StepStatus.sent
        cs.message_id = msg.id
        _advance_status(lead, cs.regua)
        summary["sent"] += 1


def tick_lead(session: Session, lead: Lead, *, through: datetime | None = None) -> dict:
    """Process due cadence steps for a single lead.

    The live WhatsApp demo uses this instead of the global heartbeat so one
    persona/checkpoint can be tested without another lead being picked up by the
    same event clock.
    """
    now = through or now_for(lead.event)
    registry = step_registry()
    due = session.scalars(
        select(CadenceStep)
        .where(
            CadenceStep.lead_id == lead.id,
            CadenceStep.status == StepStatus.pending,
            CadenceStep.scheduled_for <= now,
        )
        .order_by(CadenceStep.scheduled_for, CadenceStep.id)
    ).all()
    summary = {"sent": 0, "skipped": 0, "cancelled": 0, "errors": 0}
    for cs in due:
        try:
            _process_step(session, cs, registry, summary)
            session.commit()
        except Exception:
            session.rollback()
            summary["errors"] += 1
    return summary


def tick(session: Session, event: Event) -> dict:
    """Process every due cadence step for an event. Returns a counts summary."""
    now = now_for(event)
    registry = step_registry()
    due = session.scalars(
        select(CadenceStep)
        .where(
            CadenceStep.event_id == event.id,
            CadenceStep.status == StepStatus.pending,
            CadenceStep.scheduled_for <= now,
        )
        .order_by(CadenceStep.scheduled_for, CadenceStep.id)
    ).all()

    summary = {"sent": 0, "skipped": 0, "cancelled": 0, "errors": 0}
    # IMPORTANT: commit after EACH step so row locks (lead/cadence_step) are held
    # only for that step's duration — never across the whole batch + slow HTTP
    # calls (LLM/Evolution). Holding locks across the batch caused a lock storm.
    for cs in due:
        try:
            _process_step(session, cs, registry, summary)
            session.commit()
        except Exception:
            session.rollback()
            summary["errors"] += 1
    return summary
