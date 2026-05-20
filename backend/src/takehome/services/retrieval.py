from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from takehome.config import settings
from takehome.db.models import Chunk, Document
from takehome.services.embeddings import get_embedding_provider


@dataclass
class RetrievedChunk:
    id: str
    document_id: str
    filename: str
    page_number: int
    text: str


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]], k: int = 60
) -> list[tuple[str, float]]:
    """Fuse multiple ranked id lists into one. Higher score = better."""
    scores: dict[str, float] = {}
    for ranking in ranked_lists:
        for rank, item_id in enumerate(ranking):
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


async def search_chunks(
    session: AsyncSession, conversation_id: str, query: str, top_k: int | None = None
) -> list[RetrievedChunk]:
    """Hybrid search (dense vector + Postgres full-text) over all chunks in a
    conversation, fused with RRF."""
    top_k = top_k or settings.retrieval_top_k
    candidate_n = top_k * 4

    q_vec = get_embedding_provider().embed_query(query)

    base = (
        select(Chunk, Document.filename)
        .join(Document, Chunk.document_id == Document.id)
        .where(Chunk.conversation_id == conversation_id)
    )

    dense_rows = (
        await session.execute(
            base.order_by(Chunk.embedding.cosine_distance(q_vec)).limit(candidate_n)
        )
    ).all()

    ts = func.to_tsvector("english", Chunk.text)
    tsq = func.plainto_tsquery("english", query)
    keyword_rows = (
        await session.execute(
            base.where(ts.op("@@")(tsq))
            .order_by(func.ts_rank_cd(ts, tsq).desc())
            .limit(candidate_n)
        )
    ).all()

    by_id: dict[str, RetrievedChunk] = {}
    for chunk, filename in [*dense_rows, *keyword_rows]:
        by_id.setdefault(
            chunk.id,
            RetrievedChunk(
                id=chunk.id,
                document_id=chunk.document_id,
                filename=filename,
                page_number=chunk.page_number,
                text=chunk.text,
            ),
        )

    fused = reciprocal_rank_fusion(
        [[c.id for c, _ in dense_rows], [c.id for c, _ in keyword_rows]]
    )
    return [by_id[cid] for cid, _ in fused[:top_k] if cid in by_id]
