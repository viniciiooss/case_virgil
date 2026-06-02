"""Test fixtures.

Force the LLM "offline" for the whole suite so unit tests exercise the
deterministic fallbacks (heuristics/templates) — deterministic, fast and free,
regardless of whether a provider key is configured in the environment.
"""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _offline_llm(monkeypatch):
    import app.llm.client as client

    monkeypatch.setattr(client, "live", False, raising=False)
