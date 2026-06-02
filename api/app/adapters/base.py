"""Adapter interfaces — the seam between the agent and the outside world.

Everything external (channels, enrichment, scheduling) is behind a Protocol.
The demo wires deterministic *mock* implementations so the funnel runs with no
secrets; swapping in Resend/Twilio/Apollo/Cal.com later is a one-line change in
the factory functions below — no agent code changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class SendResult:
    provider_id: str
    ok: bool = True


class ChannelAdapter(Protocol):
    name: str

    def send(self, *, to: str, subject: str, body: str, meta: dict) -> SendResult: ...


class EnrichmentProvider(Protocol):
    name: str

    def fetch(self, *, name: str, email: str, company: str, role: str) -> dict:
        """Return raw public-profile signals for a lead."""
        ...


class SchedulerAdapter(Protocol):
    name: str

    def book(self, *, lead_email: str, lead_name: str, when: datetime) -> str:
        """Book a meeting slot; return a booking reference."""
        ...
