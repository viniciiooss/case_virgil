"""API request/response schemas."""
from __future__ import annotations

from datetime import datetime
import re

from pydantic import BaseModel, EmailStr, Field, field_validator


_EMAIL_COM_RE = re.compile(r"^[^\s@]+@[^\s@]+\.com(?:\.[A-Za-z]{2,})?$", re.IGNORECASE)


class LeadCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr = Field(max_length=120)
    company: str = Field(min_length=2, max_length=100)
    role: str = Field(min_length=2, max_length=80)
    company_size: str = Field(min_length=1, max_length=20)
    phone: str = Field(min_length=9, max_length=16, pattern=r"^\+\d{8,15}$")
    consent: bool = Field(description="LGPD opt-in. Must be true to process the lead.")
    event_slug: str = "vigil-summit-2026"
    source: str = "landing"

    @field_validator("name", "company", "role", "company_size", "phone", mode="before")
    @classmethod
    def strip_text_fields(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("email")
    @classmethod
    def require_com_domain(cls, value: EmailStr) -> EmailStr:
        if not _EMAIL_COM_RE.match(str(value)):
            raise ValueError("email must include @ and a .com domain")
        return value


class LeadOut(BaseModel):
    id: int
    name: str
    email: str
    company: str
    role: str
    status: str
    confirmed: bool
    attended: bool
    engagement_score: float

    class Config:
        from_attributes = True


class IntelligenceOut(BaseModel):
    seniority: str
    sector: str
    persona_segment: str
    interest_signals: list[str]
    pain_points: list[str]
    summary: str
    source: str

    class Config:
        from_attributes = True


class MessageOut(BaseModel):
    id: int
    direction: str
    channel: str
    status: str
    regua: str | None
    step_key: str
    subject: str
    body: str
    intent: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class InboundMessage(BaseModel):
    lead_id: int
    channel: str = "whatsapp"
    text: str


class FunnelMetrics(BaseModel):
    event: str
    registered: int
    enriched: int
    confirmed: int
    attended: int
    no_show: int
    meetings_scheduled: int
    attendance_rate: float
    no_show_rate: float
    messages_sent: int
