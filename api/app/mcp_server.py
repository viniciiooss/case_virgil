"""MCP server exposing the funnel database as tools.

An MCP client (Claude Desktop, the agent, or the Pareto reviewer) can introspect
the funnel through typed tools instead of raw DB access. All tools are
**read-only**; ``query_readonly`` additionally validates that the statement is a
single SELECT/CTE and caps the row count — so the DB can be explored safely.

Run (stdio transport):
    python -m app.mcp_server
Register it with an MCP client pointing `command` at the venv python and
`args` at ["-m", "app.mcp_server"].
"""
from __future__ import annotations

import re

from mcp.server.fastmcp import FastMCP
from sqlalchemy import select, text

from app.db import SessionLocal, engine
from app.models import Event
from app.services import funnel
from app.services.leads import get_event

mcp = FastMCP("vigil-funnel-db")

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|grant|revoke|create|copy|merge|call|do)\b",
    re.IGNORECASE,
)


@mcp.tool()
def get_funnel_metrics(event_slug: str = "vigil-summit-2026") -> dict:
    """Funnel KPIs for an event (registered, confirmed, attended, no-show, meetings, rates)."""
    with SessionLocal() as s:
        return funnel.metrics(s, get_event(s, event_slug))


@mcp.tool()
def list_leads(event_slug: str = "vigil-summit-2026", status: str | None = None) -> list[dict]:
    """List leads in the funnel, optionally filtered by status (e.g. 'meeting_scheduled')."""
    with SessionLocal() as s:
        rows = funnel.pipeline(s, get_event(s, event_slug))
        return [r for r in rows if status is None or r["status"] == status]


@mcp.tool()
def messages_by_step(event_slug: str = "vigil-summit-2026") -> dict:
    """Count of outbound messages per cadence step (régua coverage)."""
    with SessionLocal() as s:
        return funnel.messages_by_step(s, get_event(s, event_slug))


@mcp.tool()
def list_events() -> list[dict]:
    """All events (tenants) in the system."""
    with SessionLocal() as s:
        return [
            {"id": e.id, "slug": e.slug, "name": e.name, "starts_at": e.starts_at.isoformat()}
            for e in s.scalars(select(Event).order_by(Event.id))
        ]


@mcp.tool()
def query_readonly(sql: str, limit: int = 200) -> list[dict]:
    """Run a READ-ONLY SQL query (single SELECT/CTE). Mutations are rejected.

    Tables: events, leads, lead_intelligence, messages, cadence_steps, meetings,
    consents, kb_chunks.
    """
    stmt = sql.strip().rstrip(";").strip()
    low = stmt.lower()
    if not (low.startswith("select") or low.startswith("with")):
        raise ValueError("only SELECT/CTE queries are allowed")
    if ";" in stmt:
        raise ValueError("only a single statement is allowed")
    if _FORBIDDEN.search(stmt):
        raise ValueError("mutating keywords are not allowed")
    if " limit " not in low:
        stmt = f"{stmt} LIMIT {int(limit)}"

    with engine.connect() as conn:
        conn.execution_options(isolation_level="AUTOCOMMIT")
        result = conn.execute(text(stmt))
        return [dict(row._mapping) for row in result]


if __name__ == "__main__":
    mcp.run()
