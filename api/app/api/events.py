"""Event endpoints — public read for the landing page."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Event

router = APIRouter(prefix="/events", tags=["events"])


def _serialize(e: Event) -> dict:
    return {
        "id": e.id,
        "slug": e.slug,
        "name": e.name,
        "segment": e.segment,
        "starts_at": e.starts_at,
        "ends_at": e.ends_at,
        "location": e.location,
        "capacity": e.capacity,
        "description": e.description,
        "config": e.config,
        "clock_now": e.clock_now,
    }


@router.get("")
def list_events(session: Session = Depends(get_session)):
    return [_serialize(e) for e in session.scalars(select(Event).order_by(Event.id))]


@router.get("/{slug}")
def get_event(slug: str, session: Session = Depends(get_session)):
    event = session.scalar(select(Event).where(Event.slug == slug))
    if event is None:
        raise HTTPException(status_code=404, detail="event not found")
    return _serialize(event)
