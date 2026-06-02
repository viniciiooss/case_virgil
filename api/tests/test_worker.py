"""Worker scheduling safeguards."""
from __future__ import annotations

from app import worker


def test_tick_all_events_skips_when_lock_exists(monkeypatch):
    class FakeRedis:
        def set(self, *args, **kwargs):
            return False

        def delete(self, *args, **kwargs):  # pragma: no cover - should not be called
            raise AssertionError("lock should not be deleted when it was not acquired")

    monkeypatch.setattr(worker.redis.Redis, "from_url", lambda _url: FakeRedis())

    assert worker.tick_all_events.run() == {
        "status": "skipped",
        "reason": "tick_already_running",
    }
