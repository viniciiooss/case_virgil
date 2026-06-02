"""Meeting scheduler adapter (Cal.com-shaped).

Mock books a slot and returns a reference. Going live = returning a
CalComAdapter that hits the Cal.com API; the agent code is unchanged.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from app.adapters.base import SchedulerAdapter


class MockSchedulerAdapter:
    name = "calcom-mock"

    def book(self, *, lead_email: str, lead_name: str, when: datetime) -> str:
        return f"cal_{uuid.uuid4().hex[:12]}"


def get_scheduler() -> SchedulerAdapter:
    return MockSchedulerAdapter()
