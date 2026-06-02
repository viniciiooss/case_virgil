"""Inbound handling — the agent reacts to a lead's reply.

Classifies the message into an Intent and takes the coherent autonomous action:
confirm presence, stop the cadence on decline/unsubscribe, answer a question,
or hand off to scheduling when the lead wants a meeting.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app import guardrails
from app.agent.copywriter import generate_inbound_reply_result, generate_message_result
from app.adapters.channels import get_channel
from app.agent.intents import classify_intent
from app.cadence.rules import Step
from app.clock import now_for
from app.models import (
    Channel,
    Direction,
    Intent,
    Lead,
    LeadStatus,
    Message,
    MessageStatus,
    Regua,
    StepStatus,
)


_CONFIRMED_USEFUL_STEPS = {"pre_anticipation", "pre_logistics", "pre_day_of"}
_SKIP_AFTER_CONFIRM_STEPS = {"pre_why_nudge_wa", "pre_rsvp"}
_LOGISTICS_STEPS = {"pre_logistics", "pre_day_of"}


def _normalise_text(text: str) -> str:
    return " ".join((text or "").lower().replace(".", " ").replace(",", " ").split())


def _looks_negative(text: str) -> bool:
    low = _normalise_text(text)
    return any(
        phrase in low
        for phrase in (
            "não",
            "nao",
            "não gostaria",
            "nao gostaria",
            "não tenho interesse",
            "nao tenho interesse",
            "não quero",
            "nao quero",
            "sem interesse",
        )
    )


def _ambiguous_logistics_negative(text: str) -> bool:
    low = _normalise_text(text)
    return low in {"não", "nao", "n", "não sei", "nao sei", "não está", "nao esta"}


def _cancel_pending(session: Session, lead: Lead, regua: Regua | None = None) -> None:
    for cs in lead.steps:
        if (
            cs.status == StepStatus.pending
            and cs.message_id is None
            and (regua is None or cs.regua == regua)
        ):
            cs.status = StepStatus.cancelled


def _restore_confirmed_pre_event_steps(lead: Lead, when) -> None:
    """Keep only useful pre-event touches alive after a lead confirms."""
    for cs in lead.steps:
        if cs.regua != Regua.pre_event or cs.scheduled_for < when:
            continue
        if cs.step_key in _CONFIRMED_USEFUL_STEPS and cs.status == StepStatus.cancelled:
            cs.status = StepStatus.pending
        elif cs.step_key in _SKIP_AFTER_CONFIRM_STEPS and cs.status == StepStatus.pending:
            cs.status = StepStatus.skipped


def _mark_last_outbound_replied(session: Session, lead: Lead, channel: Channel, when) -> None:
    last = session.scalar(
        select(Message)
        .where(
            Message.lead_id == lead.id,
            Message.direction == Direction.outbound,
            Message.channel == channel,
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    )
    if last and last.replied_at is None:
        last.replied_at = when
        if last.status != MessageStatus.failed:
            last.status = MessageStatus.replied


def _last_regua_outbound(session: Session, lead: Lead) -> Message | None:
    return session.scalar(
        select(Message)
        .where(
            Message.lead_id == lead.id,
            Message.direction == Direction.outbound,
            Message.regua.is_not(None),
        )
        .order_by(desc(Message.created_at), desc(Message.id))
        .limit(1)
    )


def _decline_retry_already_sent(lead: Lead, last_regua_message: Message | None) -> bool:
    if last_regua_message is None:
        return True
    for msg in lead.messages:
        meta = msg.meta or {}
        if (
            msg.direction == Direction.outbound
            and meta.get("reply_type") == "decline_retry"
            and meta.get("retry_for_step_key") == last_regua_message.step_key
        ):
            return True
    return False


def _send_reply(
    session: Session, lead: Lead, channel: Channel, key: str, objective: str, *, safe_mode: bool = False
) -> Message:
    regua = Regua.post_event if lead.status in (
        LeadStatus.attended, LeadStatus.no_show, LeadStatus.following_up
    ) else Regua.pre_event
    if safe_mode:
        # A prompt-injection attempt was detected — do NOT invoke the LLM; send a
        # safe canned reply and hand off to a human.
        subject, body = "", guardrails.SAFE_FALLBACK_REPLY
    else:
        step = Step(key=key, regua=regua, channel=channel, anchor="registration",
                    offset=timedelta(0), objective=objective)
        copy = generate_message_result(session, lead, lead.event, step)
        subject, body = copy.subject, copy.body
    to = lead.email if channel == Channel.email else lead.phone
    result = get_channel(channel).send(to=to, subject=subject, body=body, meta={"reply": key})
    msg = Message(
        event_id=lead.event_id, lead_id=lead.id, direction=Direction.outbound, channel=channel,
        status=MessageStatus.delivered if result.ok else MessageStatus.failed,
        regua=regua, step_key=key, subject=subject, body=body,
        meta={
            **({} if safe_mode else copy.meta),
            "reply": key,
            "provider_id": result.provider_id,
        },
    )
    session.add(msg)
    session.flush()
    return msg


def _send_inbound_reply(
    session: Session,
    lead: Lead,
    channel: Channel,
    reply_type: str,
    *,
    inbound_text: str,
    last_outbound: Message | None = None,
) -> Message:
    key = f"reply_{reply_type}"
    copy = generate_inbound_reply_result(
        session,
        lead,
        channel,
        reply_type,  # type: ignore[arg-type]
        inbound_text=inbound_text,
        last_outbound=last_outbound,
    )
    subject, body = copy.subject, copy.body
    to = lead.email if channel == Channel.email else lead.phone
    meta = {"reply_type": reply_type}
    if last_outbound is not None:
        meta.update({
            "retry_for_message_id": last_outbound.id,
            "retry_for_step_key": last_outbound.step_key,
        })
    result = get_channel(channel).send(to=to, subject=subject, body=body, meta=meta)
    msg = Message(
        event_id=lead.event_id,
        lead_id=lead.id,
        direction=Direction.outbound,
        channel=channel,
        status=MessageStatus.delivered if result.ok else MessageStatus.failed,
        step_key=key,
        subject=subject,
        body=body,
        meta={**copy.meta, **meta, "provider_id": result.provider_id},
    )
    session.add(msg)
    session.flush()
    return msg


def handle_inbound(session: Session, lead: Lead, channel: Channel, text: str) -> Intent:
    now = now_for(lead.event)
    # INPUT guardrail: sanitize + scan for prompt injection before anything else.
    text = guardrails.sanitize_text(text)
    scan = guardrails.scan_input(text)
    intent = classify_intent(text)
    last_regua = _last_regua_outbound(session, lead)
    if _looks_negative(text) and intent in (Intent.other, Intent.reschedule, Intent.question):
        intent = Intent.decline

    session.add(Message(
        event_id=lead.event_id, lead_id=lead.id, direction=Direction.inbound, channel=channel,
        status=MessageStatus.delivered, body=text, intent=intent,
        meta={"guardrail": {"flagged": scan.flagged, "risk": scan.risk, "reasons": scan.reasons[:3]}},
    ))
    _mark_last_outbound_replied(session, lead, channel, now)

    if (
        intent in (Intent.decline, Intent.reschedule)
        and last_regua is not None
        and last_regua.regua == Regua.pre_event
        and last_regua.step_key in _LOGISTICS_STEPS
        and _ambiguous_logistics_negative(text)
    ):
        _send_inbound_reply(
            session,
            lead,
            channel,
            "logistics_help",
            inbound_text=text,
            last_outbound=last_regua,
        )
        session.commit()
        return Intent.question

    if intent == Intent.confirm:
        if last_regua and last_regua.regua == Regua.post_event:
            from app.agent.scheduling import offer_meeting
            offer_meeting(session, lead, channel)
            session.commit()
            return Intent.interested_meeting
        # The cadence branches handle the rest: pre_rsvp self-skips (send_if not
        # confirmed), pre_anticipation now fires (send_if confirmed), logistics
        # & day-of still reach everyone.
        lead.confirmed = True
        lead.confirmed_at = now
        _restore_confirmed_pre_event_steps(lead, now)
        _send_inbound_reply(
            session,
            lead,
            channel,
            "confirm_thanks",
            inbound_text=text,
            last_outbound=last_regua,
        )

    elif intent == Intent.decline:
        if last_regua is not None and last_regua.regua == Regua.post_event:
            _cancel_pending(session, lead, Regua.post_event)
            lead.status = LeadStatus.closed_lost
            _send_inbound_reply(
                session,
                lead,
                channel,
                "decline_ack",
                inbound_text=text,
                last_outbound=last_regua,
            )
            session.commit()
            return intent

        _cancel_pending(session, lead, Regua.pre_event)
        lead.confirmed = False
        lead.confirmed_at = None
        if not _decline_retry_already_sent(lead, last_regua):
            _send_inbound_reply(
                session,
                lead,
                channel,
                "decline_retry",
                inbound_text=text,
                last_outbound=last_regua,
            )
        # stays in funnel — will receive the post-event "recording" track.

    elif intent == Intent.unsubscribe:
        lead.unsubscribed = True
        lead.status = LeadStatus.unsubscribed
        _cancel_pending(session, lead)

    elif intent == Intent.question:
        if scan.flagged:
            # Prompt-injection attempt — do NOT invoke the LLM; send a safe canned reply.
            _send_reply(session, lead, channel, "reply_question", "", safe_mode=True)
        else:
            # Answer the ACTUAL question. The inbound-reply path forwards the lead's
            # text to the model (the old _send_reply path never did), so the agent
            # responds on-topic instead of pitching over the question.
            _send_inbound_reply(
                session,
                lead,
                channel,
                "question",
                inbound_text=text,
                last_outbound=last_regua,
            )

    elif intent == Intent.reschedule:
        _send_reply(session, lead, channel, "reply_reschedule",
                    "Acolher o pedido de remarcação com flexibilidade e oferecer o link de "
                    "agendamento para o lead escolher um novo horário.", safe_mode=scan.flagged)

    elif intent == Intent.interested_meeting:
        from app.agent.scheduling import offer_meeting
        offer_meeting(session, lead, channel)

    session.commit()
    return intent
