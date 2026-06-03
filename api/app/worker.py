"""Celery worker — the production scheduler.

In production, beat fires ``tick_all_events`` on a schedule; ``tick`` then uses
each event's real wall clock (``clock_now`` is None) to dispatch due cadence
touches. The demo drives the same ``tick`` via the time-machine instead, so the
business logic is identical in both modes.
"""
from __future__ import annotations

from celery import Celery
import redis
from sqlalchemy import select

from app.config import settings

celery_app = Celery("vigil", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.timezone = "UTC"
celery_app.conf.worker_concurrency = 1
celery_app.conf.worker_prefetch_multiplier = 1

_TICK_LOCK_KEY = "vigil:tick_all_events:lock"
_TICK_LOCK_TTL_SECONDS = 600


@celery_app.task(name="app.worker.tick_all_events")
def tick_all_events() -> dict:
    from app.cadence.engine import tick
    from app.db import SessionLocal
    from app.models import Event

    lock = redis.Redis.from_url(settings.redis_url)
    if not lock.set(_TICK_LOCK_KEY, "1", nx=True, ex=_TICK_LOCK_TTL_SECONDS):
        return {"status": "skipped", "reason": "tick_already_running"}

    session = SessionLocal()
    out: dict[str, dict] = {}
    try:
        for event in session.scalars(select(Event)):
            if lock.exists(f"vigil:sim_run:{event.id}"):
                out[event.slug] = {"status": "skipped", "reason": "simulation_running"}
                continue
            out[event.slug] = tick(session, event)
    finally:
        session.close()
        lock.delete(_TICK_LOCK_KEY)
    return out


celery_app.conf.beat_schedule = (
    {"tick-every-minute": {"task": "app.worker.tick_all_events", "schedule": 60.0}}
    if settings.worker_beat_enabled
    else {}
)
