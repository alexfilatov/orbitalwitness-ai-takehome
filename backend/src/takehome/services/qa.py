from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher

import structlog
from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.usage import UsageLimits
from sqlalchemy.ext.asyncio import AsyncSession

from takehome.config import settings
from takehome.services.retrieval import RetrievedChunk, search_chunks

logger = structlog.get_logger()

MAX_SEARCHES = 6

_WS = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return _WS.sub(" ", text).strip().lower()


def quote_supported_by(quote: str, chunk_text: str, threshold: float = 0.9) -> bool:
    """True if ``quote`` is (near-)verbatim present in ``chunk_text``.

    Exact normalized substring match first; otherwise the longest contiguous
    shared block must cover at least ``threshold`` of the quote. This guards
    against fabrication while tolerating minor edge differences, independent of
    where the quote sits in the chunk.
    """
    q = _normalize(quote)
    c = _normalize(chunk_text)
    if not q:
        return False
    if q in c:
        return True
    match = SequenceMatcher(None, q, c).find_longest_match(0, len(q), 0, len(c))
    return match.size / len(q) >= threshold


class ModelCitation(BaseModel):
    chunk_id: str = Field(description="The [chunk_id: ...] of the passage this claim came from")
    quote: str = Field(description="A short verbatim quote from that passage supporting the claim")


class AgentAnswer(BaseModel):
    answer: str = Field(description="The answer in clear prose for a commercial real estate lawyer")
    citations: list[ModelCitation] = Field(default_factory=list[ModelCitation])


@dataclass
class QADeps:
    session: AsyncSession
    conversation_id: str
    retrieved: dict[str, RetrievedChunk] = field(default_factory=dict[str, RetrievedChunk])
    search_count: int = 0
    # AsyncSession is not safe for concurrent operations; the model may emit
    # several search_documents calls in one turn, which pydantic-ai runs
    # concurrently. Serialise DB access so they don't collide on one session.
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class ResolvedCitation(BaseModel):
    chunk_id: str
    document_id: str
    document: str
    page: int
    quote: str


_SYSTEM_PROMPT = (
    "You are a precise assistant for commercial real estate lawyers performing due "
    "diligence across a bundle of documents (leases, title registers, environmental "
    "reports, deeds).\n\n"
    "To answer, you MUST use the `search_documents` tool to find relevant passages. "
    "Issue a few targeted searches (typically two to five) when a question "
    "spans documents or time — for example search separately for 'current "
    "rent', 'rent review', and 'deed of variation'. Once the retrieved "
    "passages cover the question, STOP searching and answer. Do not repeat "
    "similar searches or search indefinitely; if you have enough to answer, "
    "answer now. Never "
    "answer from prior knowledge.\n\n"
    "Documents in a bundle often amend one another over time: a deed of "
    "variation amends the lease from its effective date; a rent review "
    "memorandum records a revised rent from a review date; later documents "
    "supersede earlier ones for the periods they cover. When a question "
    "concerns a point in time (e.g. 'as at today', 'as at <date>', "
    "'currently'), establish the effective date of each relevant provision "
    "and apply the one in force on that date — the most recent amendment "
    "effective on or before the date prevails. Always search for the base "
    "position in the lease AND any later variations, deeds, or review "
    "memoranda before answering a question about rent, term, or rights.\n\n"
    "Rules:\n"
    "- Base every factual claim only on retrieved passages.\n"
    "- For each claim, add a citation: the passage's chunk_id and a short VERBATIM "
    "quote copied exactly from that passage.\n"
    "- If the documents do not contain the answer, say so plainly and return no "
    "citations. Do not speculate.\n"
    "- Be concise and exact; lawyers value accuracy over verbosity."
)

qa_agent = Agent(
    settings.answer_model,
    deps_type=QADeps,
    output_type=AgentAnswer,
    system_prompt=_SYSTEM_PROMPT,
)


@qa_agent.tool
async def search_documents(ctx: RunContext[QADeps], query: str) -> str:
    """Search the conversation's documents for passages relevant to `query`."""
    ctx.deps.search_count += 1
    async with ctx.deps.lock:
        chunks = await search_chunks(ctx.deps.session, ctx.deps.conversation_id, query)
    for c in chunks:
        ctx.deps.retrieved[c.id] = c
    budget_note = ""
    if ctx.deps.search_count >= MAX_SEARCHES:
        budget_note = (
            "\n\n[Search limit reached. Do NOT search again — answer the user's "
            "question now using the passages already retrieved, and state plainly "
            "if some information was not found in the documents.]"
        )
    if not chunks:
        return "No matching passages found." + budget_note
    body = "\n\n".join(
        f"[chunk_id: {c.id}] (Document: {c.filename}, page {c.page_number})\n{c.text}"
        for c in chunks
    )
    return body + budget_note


@qa_agent.system_prompt
def _current_date() -> str:
    return f"Today's date is {date.today().isoformat()}."


def _resolve_citations(
    model_citations: list[ModelCitation], retrieved: dict[str, RetrievedChunk]
) -> list[ResolvedCitation]:
    resolved: list[ResolvedCitation] = []
    seen: set[tuple[str, str]] = set()
    for mc in model_citations:
        chunk = retrieved.get(mc.chunk_id)
        if chunk is None:
            logger.warning("Citation referenced unknown chunk", chunk_id=mc.chunk_id)
            continue
        if not quote_supported_by(mc.quote, chunk.text):
            logger.warning("Dropped unverifiable citation", chunk_id=mc.chunk_id, quote=mc.quote)
            continue
        key = (chunk.id, _normalize(mc.quote))
        if key in seen:
            continue
        seen.add(key)
        resolved.append(
            ResolvedCitation(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document=chunk.filename,
                page=chunk.page_number,
                quote=mc.quote.strip(),
            )
        )
    return resolved


async def answer_question(
    session: AsyncSession, conversation_id: str, question: str, history: str
) -> tuple[str, list[dict[str, object]]]:
    """Run the agent and return (answer_text, verified_citation_dicts)."""
    deps = QADeps(session=session, conversation_id=conversation_id)
    prompt = f"{history}\n\nQuestion: {question}" if history else question
    try:
        result = await qa_agent.run(
            prompt, deps=deps, usage_limits=UsageLimits(request_limit=12)
        )
    except UsageLimitExceeded:
        logger.warning(
            "Agent exceeded search budget",
            conversation_id=conversation_id,
            question=question,
        )
        return (
            "I wasn't able to finish researching that question within the search "
            "budget. Please try asking it more specifically (for example, focus on "
            "one document or one point in time).",
            [],
        )
    answer = result.output.answer
    citations = _resolve_citations(result.output.citations, deps.retrieved)
    return answer, [c.model_dump() for c in citations]
