"""SQLAlchemy data model for the Vigil funnel agent.

Design notes
------------
* Multi-tenant from day one: every funnel row carries ``event_id`` so the same
  agent code serves N simultaneous events (the scale bonus) without a rewrite.
* The funnel macro-state lives in ``Lead.status``; finer signals (confirmed,
  attended, engagement) are explicit columns so the cadence rules engine can
  branch on them.
* ``Event.clock_now`` powers the "time machine": the demo can fast-forward the
  campaign clock so a multi-day cadence is demonstrable in one session.
"""
from __future__ import annotations

import enum
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- #
# Enums
# --------------------------------------------------------------------------- #
class LeadStatus(str, enum.Enum):
    registered = "registered"
    enriched = "enriched"
    engaging = "engaging"          # inside the pre-event cadence
    attended = "attended"
    no_show = "no_show"
    following_up = "following_up"  # inside the post-event cadence
    meeting_scheduled = "meeting_scheduled"
    closed_lost = "closed_lost"
    unsubscribed = "unsubscribed"


class Channel(str, enum.Enum):
    email = "email"
    whatsapp = "whatsapp"


class Direction(str, enum.Enum):
    outbound = "outbound"
    inbound = "inbound"


class MessageStatus(str, enum.Enum):
    queued = "queued"
    sent = "sent"
    delivered = "delivered"
    opened = "opened"
    replied = "replied"
    failed = "failed"


class Intent(str, enum.Enum):
    confirm = "confirm"
    decline = "decline"
    reschedule = "reschedule"
    question = "question"
    interested_meeting = "interested_meeting"
    unsubscribe = "unsubscribe"
    other = "other"


class Regua(str, enum.Enum):
    pre_event = "pre_event"
    post_event = "post_event"


class StepStatus(str, enum.Enum):
    pending = "pending"
    sent = "sent"
    skipped = "skipped"
    cancelled = "cancelled"


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #
class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    segment: Mapped[str] = mapped_column(String(80), default="cybersecurity")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[str] = mapped_column(String(255), default="")
    capacity: Mapped[int] = mapped_column(Integer, default=120)
    description: Mapped[str] = mapped_column(Text, default="")
    # Per-event config object (ICP/persona, value props, cadence params, booking link).
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Time-machine: simulated "now" for this campaign (None => real wall clock).
    clock_now: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    leads: Mapped[list["Lead"]] = relationship(back_populates="event")


class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (UniqueConstraint("event_id", "email", name="uq_lead_event_email"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)

    # Declared at capture (Fase 1)
    name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), index=True)
    company: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(160), default="")
    company_size: Mapped[str] = mapped_column(String(40), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    source: Mapped[str] = mapped_column(String(80), default="landing")

    # Funnel state
    status: Mapped[LeadStatus] = mapped_column(
        Enum(LeadStatus, name="lead_status"), default=LeadStatus.registered, index=True
    )
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attended: Mapped[bool] = mapped_column(Boolean, default=False)
    attended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    unsubscribed: Mapped[bool] = mapped_column(Boolean, default=False)

    # What the lead engaged with at the event (drives post-event personalization)
    sessions_viewed: Mapped[list] = mapped_column(JSONB, default=list)
    engagement_score: Mapped[float] = mapped_column(Float, default=0.0)

    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    event: Mapped["Event"] = relationship(back_populates="leads")
    intelligence: Mapped["LeadIntelligence | None"] = relationship(
        back_populates="lead", uselist=False, cascade="all, delete-orphan"
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan"
    )
    steps: Mapped[list["CadenceStep"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan"
    )


class LeadIntelligence(Base):
    """Structured output of Fase 2 enrichment. One-to-one with a lead."""

    __tablename__ = "lead_intelligence"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), unique=True, index=True)

    seniority: Mapped[str] = mapped_column(String(60), default="")        # e.g. C-level, Director
    sector: Mapped[str] = mapped_column(String(80), default="")           # e.g. financial, health
    company_size_band: Mapped[str] = mapped_column(String(40), default="")
    persona_segment: Mapped[str] = mapped_column(String(80), default="")  # routing key for prompts
    interest_signals: Mapped[list] = mapped_column(JSONB, default=list)   # ["ISO 27001", "ransomware"]
    pain_points: Mapped[list] = mapped_column(JSONB, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")                # 1-paragraph brief for the agent
    raw: Mapped[dict] = mapped_column(JSONB, default=dict)                # raw provider payload (provenance)
    source: Mapped[str] = mapped_column(String(80), default="mock")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    lead: Mapped["Lead"] = relationship(back_populates="intelligence")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)

    direction: Mapped[Direction] = mapped_column(Enum(Direction, name="msg_direction"))
    channel: Mapped[Channel] = mapped_column(Enum(Channel, name="msg_channel"))
    status: Mapped[MessageStatus] = mapped_column(
        Enum(MessageStatus, name="msg_status"), default=MessageStatus.queued
    )
    regua: Mapped[Regua | None] = mapped_column(Enum(Regua, name="msg_regua"), nullable=True)
    step_key: Mapped[str] = mapped_column(String(80), default="")   # which cadence touch produced it
    subject: Mapped[str] = mapped_column(String(255), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    intent: Mapped[Intent | None] = mapped_column(Enum(Intent, name="msg_intent"), nullable=True)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead: Mapped["Lead"] = relationship(back_populates="messages")


class CadenceStep(Base):
    """A planned/sent touch in a régua. The rules engine creates these as the
    schedule of comms for each lead and marks them sent/skipped over time."""

    __tablename__ = "cadence_steps"
    __table_args__ = (
        UniqueConstraint("lead_id", "step_key", name="uq_step_lead_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)

    regua: Mapped[Regua] = mapped_column(Enum(Regua, name="step_regua"))
    step_key: Mapped[str] = mapped_column(String(80))
    channel: Mapped[Channel] = mapped_column(Enum(Channel, name="step_channel"))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[StepStatus] = mapped_column(
        Enum(StepStatus, name="step_status"), default=StepStatus.pending, index=True
    )
    message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    lead: Mapped["Lead"] = relationship(back_populates="steps")


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(40), default="booked")
    booking_ref: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Consent(Base):
    """LGPD audit trail: what the lead agreed to, when, on what legal basis."""

    __tablename__ = "consents"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(120), default="event_comms")
    granted: Mapped[bool] = mapped_column(Boolean, default=True)
    legal_basis: Mapped[str] = mapped_column(String(80), default="consent")
    source: Mapped[str] = mapped_column(String(120), default="landing_form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KBChunk(Base):
    """Retrievable knowledge for grounding (RAG). ``event_id`` NULL = shared KB;
    a value scopes the chunk to one event's namespace (scale bonus)."""

    __tablename__ = "kb_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("events.id"), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(120), default="")
    title: Mapped[str] = mapped_column(String(255), default="")
    content: Mapped[str] = mapped_column(Text)
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(settings.embed_dim), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
