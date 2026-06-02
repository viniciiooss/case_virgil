"""Controlled live cadence runner.

Use this for WhatsApp demos where several personas share the same operator
number. It advances one lead at a time and calls the same cadence engine used by
the worker, but never ticks the whole event.

Examples:
    python -m scripts.live_cadence_flow create --persona atlas --phone +5593991271984
    python -m scripts.live_cadence_flow next --lead-id 220
    python -m scripts.live_cadence_flow attendance --lead-id 220 --result attended
    python -m scripts.live_cadence_flow status --lead-id 220
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.cadence.engine import plan_post_event, tick_lead
from app.db import SessionLocal
from app.models import CadenceStep, Event, Lead, LeadStatus, Message, StepStatus
from app.schemas import LeadCreate
from app.services.leads import register_lead


DEFAULT_EVENT = "vigil-summit-2026"

PERSONAS = {
    "atlas": {
        "name": "Carlos Vinicios",
        "email": "carlos.vinicios+atlas@demo.com",
        "company": "Banco Atlas",
        "role": "CEO",
        "company_size": "1000-5000",
    },
    "hospital": {
        "name": "Carlos Mendes",
        "email": "carlos.mendes+hospital@demo.com",
        "company": "Hospital Santa Maria",
        "role": "CTO",
        "company_size": "500-1000",
    },
    "industria": {
        "name": "Juliana Castro",
        "email": "juliana.castro+industria@demo.com",
        "company": "MetalForja Industria",
        "role": "Diretora de TI",
        "company_size": "1000-5000",
    },
    "tech": {
        "name": "Diego Nunes",
        "email": "diego.nunes+tech@demo.com",
        "company": "CloudWave Tech",
        "role": "CTO",
        "company_size": "200-500",
    },
}


def _event(session, slug: str) -> Event:
    event = session.scalar(select(Event).where(Event.slug == slug))
    if event is None:
        raise SystemExit(f"event not found: {slug}")
    return event


def _lead(session, lead_id: int) -> Lead:
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise SystemExit(f"lead not found: {lead_id}")
    return lead


def _reset_event_window(event: Event) -> None:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = (now + timedelta(days=10)).replace(hour=9, minute=0, second=0)
    if start <= now:
        start += timedelta(days=1)
    event.starts_at = start
    event.ends_at = start + timedelta(hours=9)
    event.clock_now = now


def _print_messages(messages: list[Message]) -> None:
    if not messages:
        print("messages: none")
        return
    for msg in messages:
        provider = (msg.meta or {}).get("provider_id", "")
        body = (msg.body or "").replace("\n", " ")
        print(
            f"message #{msg.id} {msg.channel.value} {msg.direction.value} "
            f"{msg.status.value} step={msg.step_key} provider={provider}"
        )
        if msg.subject:
            print(f"subject: {msg.subject}")
        print(f"body: {body[:500]}")


def _print_status(lead: Lead) -> None:
    print(
        f"lead #{lead.id} {lead.name} | {lead.company} | status={lead.status.value} "
        f"confirmed={lead.confirmed} attended={lead.attended}"
    )
    if lead.intelligence:
        print(
            "intel: "
            f"{lead.intelligence.sector}/{lead.intelligence.seniority} | "
            f"signals={lead.intelligence.interest_signals} | "
            f"pains={lead.intelligence.pain_points}"
        )
    for step in sorted(lead.steps, key=lambda item: (item.scheduled_for, item.id)):
        print(
            f"step #{step.id} {step.step_key:18} {step.channel.value:8} "
            f"{step.status.value:9} {step.scheduled_for.isoformat()} msg={step.message_id or '-'}"
        )


def cmd_create(args) -> None:
    persona = dict(PERSONAS[args.persona])
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    local, domain = persona["email"].split("@", 1)
    persona["email"] = args.email or f"{local}.{suffix}@{domain}"
    persona["phone"] = args.phone

    session = SessionLocal()
    try:
        event = _event(session, args.event)
        if args.reset_event_window:
            _reset_event_window(event)
            session.commit()

        lead = register_lead(
            session,
            LeadCreate(
                **persona,
                consent=True,
                event_slug=args.event,
                source="codex_live_worker_test",
            ),
        )
        print(f"created lead_id={lead.id}")
        _print_status(lead)
    finally:
        session.close()


def cmd_next(args) -> None:
    session = SessionLocal()
    try:
        lead = _lead(session, args.lead_id)
        step = session.scalar(
            select(CadenceStep)
            .where(CadenceStep.lead_id == lead.id, CadenceStep.status == StepStatus.pending)
            .order_by(CadenceStep.scheduled_for, CadenceStep.id)
            .limit(1)
        )
        if step is None:
            print("no pending step. If pre-event ended, run attendance next.")
            _print_status(lead)
            return

        before_id = session.scalar(select(Message.id).order_by(Message.id.desc()).limit(1)) or 0
        lead.event.clock_now = step.scheduled_for
        session.commit()
        summary = tick_lead(session, lead, through=step.scheduled_for)
        session.refresh(lead)
        print(f"advanced_to={step.scheduled_for.isoformat()} summary={summary}")
        messages = list(
            session.scalars(
                select(Message)
                .where(Message.lead_id == lead.id, Message.id > before_id)
                .order_by(Message.id)
            )
        )
        _print_messages(messages)
        _print_status(lead)
    finally:
        session.close()


def cmd_attendance(args) -> None:
    session = SessionLocal()
    try:
        lead = _lead(session, args.lead_id)
        event = lead.event
        event.clock_now = event.ends_at
        if args.result == "attended":
            lead.attended = True
            lead.attended_at = event.ends_at
            lead.status = LeadStatus.attended
            lead.sessions_viewed = [
                "Keynote: Segurança para a Era da IA",
                "Track Executivo: Quantificação de risco para o board",
                "Track Compliance: Evidências contínuas para auditoria",
            ]
            lead.engagement_score = 0.95
        else:
            lead.attended = False
            lead.attended_at = None
            lead.status = LeadStatus.no_show
            lead.engagement_score = 0.25
        planned = plan_post_event(session, lead)
        session.commit()
        print(f"attendance={args.result} planned_post_steps={planned}")
        _print_status(lead)
    finally:
        session.close()


def cmd_status(args) -> None:
    session = SessionLocal()
    try:
        _print_status(_lead(session, args.lead_id))
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    create = sub.add_parser("create")
    create.add_argument("--persona", choices=sorted(PERSONAS), required=True)
    create.add_argument("--phone", required=True)
    create.add_argument("--email")
    create.add_argument("--event", default=DEFAULT_EVENT)
    create.add_argument("--reset-event-window", action=argparse.BooleanOptionalAction, default=True)
    create.set_defaults(func=cmd_create)

    nxt = sub.add_parser("next")
    nxt.add_argument("--lead-id", type=int, required=True)
    nxt.set_defaults(func=cmd_next)

    attendance = sub.add_parser("attendance")
    attendance.add_argument("--lead-id", type=int, required=True)
    attendance.add_argument("--result", choices=["attended", "noshow"], required=True)
    attendance.set_defaults(func=cmd_attendance)

    status = sub.add_parser("status")
    status.add_argument("--lead-id", type=int, required=True)
    status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
