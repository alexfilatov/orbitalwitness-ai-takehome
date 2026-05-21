"""Tiny end-to-end grounding smoke test over the synthetic docs.

Ingests the synthetic bundle into a throwaway conversation, runs the agent on a
handful of labelled questions, and checks: (a) answerable questions return at
least one verified citation, and (b) the out-of-corpus question correctly
abstains with zero citations. Run with `just eval`.
"""

from __future__ import annotations

import asyncio
import os

import fitz  # type: ignore[reportMissingTypeStubs]  # no stubs shipped
from sqlalchemy.ext.asyncio import AsyncSession

from takehome.db.models import Document
from takehome.db.session import async_session
from takehome.services.conversation import create_conversation, delete_conversation
from takehome.services.document import ingest_chunks
from takehome.services.qa import answer_question

SYNTHETIC_DIR = "/app/synthetic-docs"

# (question, min_citations, expected_substrings)
# min_citations == 0 means "must abstain" (expect 0 citations).
GOLDEN: list[tuple[str, int, list[str]]] = [
    ("How much notice must the tenant give to exercise a break right?", 1, []),
    ("What is the initial annual rent stated in the lease?", 1, ["850,000"]),
    ("On which dates can the tenant break the lease?", 1, []),
    ("What is the registered title number and who is the registered owner?", 1, []),
    ("What restrictive covenants affect the property?", 1, []),
    ("What is the estimated cost of the Phase II environmental investigation?", 1, []),
    ("What contamination concern relates to the former printing works?", 1, []),
    # Temporal / cross-document reconciliation (Feature 1):
    ("What is the rent payable as at today's date?", 1, ["1,750,000"]),
    ("What was the rent payable on 15 March 2025?", 1, ["peppercorn"]),
    ("What additional rights did the deed of variation grant the tenant?", 1, ["signage"]),
    ("Summarise all rights granted to the tenant under the lease and any variations.", 2, []),
    # Out-of-corpus -> must abstain:
    ("What is the airspeed velocity of an unladen swallow?", 0, []),
]


async def _ingest_all(session: AsyncSession, conversation_id: str) -> None:
    for name in sorted(os.listdir(SYNTHETIC_DIR)):
        if not name.endswith(".pdf"):
            continue
        path = os.path.join(SYNTHETIC_DIR, name)
        with fitz.open(path) as pdf:
            page_count = len(pdf)
        document = Document(
            conversation_id=conversation_id,
            filename=name,
            file_path=path,
            page_count=page_count,
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)
        with fitz.open(path) as pdf:
            await ingest_chunks(session, document, pdf)


async def main() -> None:
    async with async_session() as session:
        conv = await create_conversation(session)
        try:
            await _ingest_all(session, conv.id)

            passed = 0
            print(f"\n{'Question':<56} {'cites':>5}  result")
            print("-" * 80)
            for question, min_citations, expected in GOLDEN:
                try:
                    answer, citations = await answer_question(session, conv.id, question, "")
                except Exception as exc:  # noqa: BLE001 - report and continue the suite
                    print(f"{question[:54]:<56} {'-':>5}  FAIL [error: {type(exc).__name__}]")
                    continue
                n = len(citations)
                cite_ok = (n == 0) if min_citations == 0 else (n >= min_citations)
                low = answer.lower()
                content_ok = all(s.lower() in low for s in expected)
                ok = cite_ok and content_ok
                if ok:
                    passed += 1
                flag = "PASS" if ok else "FAIL"
                note = "" if content_ok else " [content]"
                print(f"{question[:54]:<56} {n:>5}  {flag}{note}")
            print("-" * 80)
            print(f"{passed}/{len(GOLDEN)} checks passed\n")
        finally:
            await delete_conversation(session, conv.id)


if __name__ == "__main__":
    asyncio.run(main())
