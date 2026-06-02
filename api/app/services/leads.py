"""Lead lifecycle services (Fase 1 capture entry-point)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import guardrails
from app.models import Consent, Event, Lead, LeadStatus
from app.schemas import LeadCreate


class ConsentRequired(Exception):
    pass


def get_event(session: Session, slug: str) -> Event:
    event = session.scalar(select(Event).where(Event.slug == slug))
    if event is None:
        raise LookupError(f"event '{slug}' not found")
    return event


def register_lead(session: Session, payload: LeadCreate) -> Lead:
    """Capture a lead (Fase 1), record LGPD consent, then run the agent's
    onboarding turn (enrichment + cadence planning)."""
    if not payload.consent:
        raise ConsentRequired("LGPD consent is required to process the lead")

    event = get_event(session, payload.event_slug)
    lead = session.scalar(
        select(Lead).where(Lead.event_id == event.id, Lead.email == payload.email)
    )
    # Defense in depth: sanitize lead-controlled free-text before it is ever
    # persisted or fed to an LLM downstream.
    clean = lambda v: guardrails.sanitize_text(v, guardrails.MAX_FIELD_CHARS)
    if lead is None:
        lead = Lead(
            event_id=event.id,
            name=clean(payload.name),
            email=payload.email,
            company=clean(payload.company),
            role=clean(payload.role),
            company_size=clean(payload.company_size),
            phone=clean(payload.phone),
            source=payload.source,
            status=LeadStatus.registered,
        )
        session.add(lead)
        session.flush()
    else:
        # Re-inscrição: atualiza os dados declarados (ex.: telefone corrigido).
        lead.name = clean(payload.name)
        lead.company = clean(payload.company)
        lead.role = clean(payload.role)
        lead.company_size = clean(payload.company_size)
        if payload.phone:
            lead.phone = clean(payload.phone)
        session.flush()

    session.add(
        Consent(lead_id=lead.id, granted=True, legal_basis="consent", source=f"{payload.source}_form")
    )

    # Agent onboarding turn: enrich now; cadence planning is wired in by the
    # orchestrator (imported lazily to avoid a circular import at module load).
    from app.agent.orchestrator import on_lead_registered

    on_lead_registered(session, lead)
    session.commit()
    return lead
