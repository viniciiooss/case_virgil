"""Live channel test — register a REAL lead and fire real messages.

    python -m scripts.live_test --name "Carlos" --email you@gmail.com \
        --phone +5511999999999 --company "ACME" --role CISO

Sends (by default) the welcome e-mail, the "why it matters" e-mail and the RSVP
WhatsApp. Requires EMAIL_PROVIDER=smtp and/or WHATSAPP_PROVIDER=meta configured
in .env (otherwise the mock adapters are used and nothing real is sent).
"""
from __future__ import annotations

import argparse

from sqlalchemy import select

from app import observability as obs
from app.cadence.engine import send_named_step
from app.config import settings
from app.db import SessionLocal
from app.models import Event
from app.schemas import LeadCreate
from app.services.leads import register_lead


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--email", required=True)
    ap.add_argument("--phone", default="", help="E.164, e.g. +5511999999999")
    ap.add_argument("--company", default="Empresa Teste")
    ap.add_argument("--role", default="CISO")
    ap.add_argument("--steps", default="pre_welcome,pre_why_matters,pre_rsvp")
    ap.add_argument("--event", default="vigil-summit-2026")
    args = ap.parse_args()

    print(f"providers -> email={settings.email_provider} whatsapp={settings.whatsapp_provider} "
          f"llm={settings.llm_provider}(live={settings.llm_live})")

    session = SessionLocal()
    try:
        event = session.scalar(select(Event).where(Event.slug == args.event))
        if event is None:
            raise SystemExit("event not found — run `python -m app.seed.seed` first")

        lead = register_lead(
            session,
            LeadCreate(
                name=args.name, email=args.email, phone=args.phone, company=args.company,
                role=args.role, company_size="1000-5000", consent=True,
                event_slug=args.event, source="live-test",
            ),
        )
        intel = lead.intelligence
        print(f"\nlead #{lead.id} '{lead.name}' [{lead.status.value}] "
              f"-> {intel.sector}/{intel.seniority}; sinais: {intel.interest_signals[:2]}\n")

        for step_key in [s.strip() for s in args.steps.split(",") if s.strip()]:
            msg = send_named_step(session, lead, step_key)
            provider = (msg.meta or {}).get("provider_id")
            print(f"[{step_key:16}] {msg.channel.value:8} status={msg.status.value} ({provider})")
            if msg.subject:
                print(f"   assunto: {msg.subject}")
            print(f"   {msg.body[:180]}\n")
    finally:
        obs.flush()
        session.close()


if __name__ == "__main__":
    main()
