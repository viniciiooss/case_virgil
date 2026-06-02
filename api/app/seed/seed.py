"""Idempotent seed: create the Vigil Summit event and ingest its knowledge base.

Run with:  python -m app.seed.seed
"""
from __future__ import annotations

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Event, KBChunk
from app.rag.store import ingest
from app.seed.event import AGENDA, EVENT
from app.seed.knowledge_base import KNOWLEDGE_BASE


def run() -> Event:
    session = SessionLocal()
    try:
        event = session.scalar(select(Event).where(Event.slug == EVENT["slug"]))
        if event is None:
            event = Event(**EVENT)
            session.add(event)
            session.flush()
            print(f"[seed] created event '{event.slug}' (id={event.id})")
        else:
            print(f"[seed] event '{event.slug}' already exists (id={event.id})")

        chunk_count = session.scalar(select(func.count(KBChunk.id))) or 0
        if chunk_count == 0:
            n_shared = ingest(session, KNOWLEDGE_BASE, event_id=None)
            n_agenda = ingest(session, AGENDA, event_id=event.id)
            print(f"[seed] ingested {n_shared} shared + {n_agenda} agenda chunks")
            # Guard: the KB and the live queries MUST share an embedding space.
            # If Gemini is configured but the ingest fell back to hash (e.g. 429),
            # warn loudly — Gemini queries would mismatch a hash-embedded KB.
            from app.config import settings
            from app.llm import embeddings

            src = embeddings.last_embedding_meta().get("embedding_source")
            if settings.embeddings_live and src != "gemini":
                print(
                    f"[seed] ⚠ KB embedada com '{src}' apesar de GEMINI_API_KEY setado "
                    "(provável rate limit). Re-ingerir com Gemini saudável: "
                    "DELETE kb_chunks + reseed, senão o RAG retorna lixo."
                )
        else:
            print(f"[seed] KB already has {chunk_count} chunks — skipping ingest")

        session.commit()
        return event
    finally:
        session.close()


if __name__ == "__main__":
    run()
