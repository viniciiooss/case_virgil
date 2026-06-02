"""Observed end-to-end flow for terminal + Langfuse.

This script runs the same application services used by the API, but prints each
stage in the terminal and wraps the run in Langfuse spans when Langfuse is
configured.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime, timezone

import httpx
from sqlalchemy import select

from app import observability as obs
from app.cadence.engine import send_named_step
from app.config import settings
from app.db import SessionLocal
from app.models import CadenceStep, Event
from app.schemas import LeadCreate
from app.services.leads import register_lead


def _log(step: str, message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {step:<22} {message}", flush=True)


def _run_pytest() -> None:
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:rerunfailures",
        "tests/test_agent.py",
        "tests/test_channels.py",
        "tests/test_llm_client.py",
    ]
    _log("tests", "running targeted pytest suite")
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    _log("tests", "passed")


def _evolution_state() -> str:
    if settings.whatsapp_provider != "evolution":
        return "skipped"
    url = (
        f"{settings.evolution_api_url.rstrip('/')}"
        f"/instance/connectionState/{settings.evolution_instance_name}"
    )
    response = httpx.get(
        url,
        headers={"apikey": settings.evolution_api_key or ""},
        timeout=settings.evolution_timeout_seconds,
    )
    response.raise_for_status()
    return response.json().get("instance", {}).get("state", "unknown")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="Carlos Observability")
    parser.add_argument("--email", default="")
    parser.add_argument("--phone", default="+5593991271984")
    parser.add_argument("--company", default="Banco Observability")
    parser.add_argument("--role", default="CISO")
    parser.add_argument("--event", default="vigil-summit-2026")
    parser.add_argument("--steps", default="pre_rsvp")
    parser.add_argument("--run-tests", action="store_true")
    args = parser.parse_args()

    email = args.email or f"observability+{int(datetime.now(timezone.utc).timestamp())}@example.com"

    _log("config", f"env={settings.environment} langfuse={settings.observability_live}")
    _log("providers", f"email={settings.email_provider} whatsapp={settings.whatsapp_provider}")
    _log("llm", f"{settings.llm_provider} live={settings.llm_live} model={settings.llm_model()}")
    _log("embeddings", f"live={settings.embeddings_live} model={settings.embed_model}")

    if args.run_tests:
        _run_pytest()

    with obs.turn(
        "terminal.observed_flow",
        {
            "email": email,
            "phone": args.phone,
            "steps": args.steps,
            "whatsapp_provider": settings.whatsapp_provider,
        },
    ):
        with obs.turn("tool.whatsapp.connection_state", {"provider": settings.whatsapp_provider}):
            state = _evolution_state()
        _log("whatsapp", f"state={state}")
        if settings.whatsapp_provider == "evolution" and state != "open":
            raise SystemExit(f"Evolution instance is not open: {state}")

        session = SessionLocal()
        try:
            event = session.scalar(select(Event).where(Event.slug == args.event))
            if event is None:
                raise SystemExit("event not found - run `python -m app.seed.seed` first")
            _log("event", f"{event.slug} starts_at={event.starts_at.isoformat()}")

            payload = LeadCreate(
                name=args.name,
                email=email,
                phone=args.phone,
                company=args.company,
                role=args.role,
                company_size="1000-5000",
                consent=True,
                event_slug=args.event,
                source="observed-flow",
            )

            _log("lead.register", f"email={email} phone={args.phone}")
            with obs.turn("tool.lead.register", {"email": email, "event": args.event}):
                lead = register_lead(session, payload)
            intel = lead.intelligence
            _log(
                "lead.enriched",
                f"id={lead.id} status={lead.status.value} "
                f"sector={intel.sector if intel else 'n/a'} seniority={intel.seniority if intel else 'n/a'}",
            )

            steps = session.scalars(
                select(CadenceStep)
                .where(CadenceStep.lead_id == lead.id)
                .order_by(CadenceStep.scheduled_for, CadenceStep.id)
            ).all()
            _log("cadence.plan", ", ".join(f"{s.step_key}:{s.status.value}" for s in steps))

            for step_key in [s.strip() for s in args.steps.split(",") if s.strip()]:
                _log("cadence.send", f"step={step_key}")
                msg = send_named_step(session, lead, step_key)
                provider_id = (msg.meta or {}).get("provider_id")
                _log(
                    "channel.result",
                    f"step={step_key} channel={msg.channel.value} "
                    f"status={msg.status.value} provider_id={provider_id}",
                )
                if msg.subject:
                    _log("message.subject", msg.subject)
                _log("message.body", msg.body.replace("\n", " ")[:240])
        finally:
            obs.flush()
            session.close()

    _log("langfuse", "flushed")
    _log("done", "observed flow finished")


if __name__ == "__main__":
    main()
