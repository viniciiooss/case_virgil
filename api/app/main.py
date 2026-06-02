"""FastAPI application entry point."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import dashboard, events, inbound, leads, simulation, webhooks
from app.config import settings

app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
def health():
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "llm_live": settings.llm_live,
        "embeddings_live": settings.embeddings_live,
        "observability_live": settings.observability_live,
        "email_provider": settings.email_provider,
        "whatsapp_provider": settings.whatsapp_provider,
    }


@app.on_event("shutdown")
def _flush_observability():
    from app import observability as obs

    obs.flush()


app.include_router(events.router)
app.include_router(leads.router)
app.include_router(inbound.router)
app.include_router(dashboard.router)
app.include_router(simulation.router)
app.include_router(webhooks.router)
