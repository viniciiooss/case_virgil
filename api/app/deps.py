"""Shared FastAPI dependencies."""
from __future__ import annotations

from fastapi import Header, HTTPException, Query, status

from app.config import settings


def require_dashboard_password(
    x_dashboard_password: str | None = Header(default=None),
    password: str | None = Query(default=None),
) -> None:
    """Gate admin/monitoring endpoints behind the shared dashboard password
    (case requirement: password-protected access). Accepts a header or a
    ?password= query param so the Next.js dashboard and curl both work."""
    supplied = x_dashboard_password or password
    if supplied != settings.dashboard_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid dashboard password"
        )
