"""Meeting scheduling — the funnel's goal state.

When a lead shows interest, the agent books a slot (scheduler adapter), records
a Meeting (the sales hand-off signal), moves the lead to ``meeting_scheduled``,
stops the cadence, and sends a confirmation. This closes the funnel end-to-end.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.adapters.channels import get_channel
from app.adapters.scheduler import get_scheduler
from app.cadence.rules import Step
from app.agent.copywriter import generate_message_result
from app.clock import now_for
from app.models import (
    Channel,
    Direction,
    Lead,
    LeadStatus,
    Meeting,
    Message,
    MessageStatus,
    Regua,
    StepStatus,
)


def _next_slot(now):
    """Pick the next business-day 10:00 slot (skip weekends)."""
    slot = (now + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
    while slot.weekday() >= 5:  # Sat/Sun
        slot += timedelta(days=1)
    return slot


def _meeting_anchor_now(lead: Lead):
    now = now_for(lead.event)
    if lead.status in (LeadStatus.attended, LeadStatus.following_up, LeadStatus.no_show):
        return max(now, lead.event.ends_at)
    return now


def offer_meeting(session: Session, lead: Lead, channel: Channel) -> Meeting:
    now = _meeting_anchor_now(lead)
    slot = _next_slot(now)

    booking_ref = get_scheduler().book(lead_email=lead.email, lead_name=lead.name, when=slot)
    meeting = Meeting(
        event_id=lead.event_id, lead_id=lead.id, scheduled_for=slot,
        status="booked", booking_ref=booking_ref,
    )
    session.add(meeting)

    # Close the funnel for this lead + stop nurturing.
    lead.status = LeadStatus.meeting_scheduled
    for cs in lead.steps:
        if cs.status == StepStatus.pending:
            cs.status = StepStatus.cancelled

    # Confirmation message (also the sales hand-off is the Meeting row itself).
    step = Step(key="meeting_confirm", regua=Regua.post_event, channel=channel,
                anchor="event_end", offset=timedelta(0),
                objective="Confirmar a reunião agendada e antecipar o foco da conversa.")
    copy = generate_message_result(
        session,
        lead,
        lead.event,
        step,
        runtime_context={"meeting_scheduled_for": slot, "booking_ref": booking_ref},
    )
    subject, body = copy.subject, copy.body
    to = lead.email if channel == Channel.email else lead.phone
    result = get_channel(channel).send(to=to, subject=subject, body=body, meta={"meeting": booking_ref})
    msg = Message(
        event_id=lead.event_id, lead_id=lead.id, direction=Direction.outbound, channel=channel,
        status=MessageStatus.delivered if result.ok else MessageStatus.failed,
        regua=Regua.post_event, step_key="meeting_confirm", subject=subject, body=body,
        meta={
            **copy.meta,
            "booking_ref": booking_ref,
            "slot": slot.isoformat(),
            "provider_id": result.provider_id,
        },
    )
    session.add(msg)
    session.flush()
    return meeting
