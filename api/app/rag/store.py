"""RAG: ingest knowledge chunks and retrieve them for grounding.

Retrieval is scoped to the event's namespace (event-specific chunks) plus the
shared KB (``event_id IS NULL``). This is what lets one agent serve many events
with distinct knowledge — the scale bonus — without code changes.
"""
from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.llm.embeddings import embed_query, embed_texts
from app.models import KBChunk


def ingest(session: Session, chunks: list[dict], event_id: int | None = None) -> int:
    """Embed and persist chunks. ``chunks`` items: {title, content, source, tags}."""
    texts = [f"{c.get('title', '')}\n{c['content']}" for c in chunks]
    vectors = embed_texts(texts)
    for c, vec in zip(chunks, vectors):
        session.add(
            KBChunk(
                event_id=event_id,
                source=c.get("source", ""),
                title=c.get("title", ""),
                content=c["content"],
                tags=c.get("tags", []),
                embedding=vec,
            )
        )
    session.flush()
    return len(chunks)


def retrieve(session: Session, query: str, event_id: int | None, k: int = 4) -> list[KBChunk]:
    qvec = embed_query(query)
    stmt = (
        select(KBChunk)
        .where(KBChunk.embedding.isnot(None))
        .where(or_(KBChunk.event_id == event_id, KBChunk.event_id.is_(None)))
        .order_by(KBChunk.embedding.cosine_distance(qvec))
        .limit(k)
    )
    return list(session.scalars(stmt))


def retrieve_text(session: Session, query: str, event_id: int | None, k: int = 4) -> str:
    """Convenience: retrieved chunks flattened into a grounding block."""
    chunks = retrieve(session, query, event_id, k)
    return "\n\n".join(f"[{c.title}]\n{c.content}" for c in chunks)
