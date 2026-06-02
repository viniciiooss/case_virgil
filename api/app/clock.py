"""Campaign clock = the time-machine.

The cadence is multi-day, but a reviewer should be able to watch the whole
funnel unfold in one sitting. Every time-aware decision asks the *campaign
clock* for "now" instead of the wall clock. ``Event.clock_now`` can be advanced
via the simulation API to fast-forward days in seconds.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.models import Event


def now_for(event: Event) -> datetime:
    if event.clock_now is not None:
        ts = event.clock_now
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)
