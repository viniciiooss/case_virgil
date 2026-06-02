"""Lead endpoints — Fase 1 capture + read models for the dashboard."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Lead, Message
from app.schemas import IntelligenceOut, LeadCreate, LeadOut, MessageOut
from app.services.leads import ConsentRequired, register_lead

router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("", response_model=LeadOut, status_code=201)
def create_lead(payload: LeadCreate, session: Session = Depends(get_session)):
    try:
        lead = register_lead(session, payload)
    except ConsentRequired as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return lead


@router.get("", response_model=list[LeadOut])
def list_leads(event_id: int | None = None, session: Session = Depends(get_session)):
    stmt = select(Lead).order_by(Lead.id)
    if event_id:
        stmt = stmt.where(Lead.event_id == event_id)
    return list(session.scalars(stmt))


def _get_lead(session: Session, lead_id: int) -> Lead:
    lead = session.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="lead not found")
    return lead


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: int, session: Session = Depends(get_session)):
    return _get_lead(session, lead_id)


@router.get("/{lead_id}/intelligence", response_model=IntelligenceOut)
def get_intelligence(lead_id: int, session: Session = Depends(get_session)):
    lead = _get_lead(session, lead_id)
    if lead.intelligence is None:
        raise HTTPException(status_code=404, detail="lead not enriched yet")
    return lead.intelligence


@router.get("/{lead_id}/messages", response_model=list[MessageOut])
def get_messages(lead_id: int, session: Session = Depends(get_session)):
    _get_lead(session, lead_id)
    stmt = select(Message).where(Message.lead_id == lead_id).order_by(Message.created_at, Message.id)
    return list(session.scalars(stmt))
