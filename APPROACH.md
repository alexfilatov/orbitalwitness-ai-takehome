# Approach

## How I built this

I read the brief by hand, put it (as markdown) next to a clone of the starter
repo, and opened a Claude Code session there — first analysing the brief and the
codebase separately, then brainstorming what fit the 2–3h budget. That became a
written plan, executed task-by-task with a fresh sub-agent per task and a
spec + code-quality review after each. Pure logic was built test-first; the
agent, retrieval and UI were verified with a golden-set eval and Playwright
checks (citations render, click-to-source works, layout holds across widths),
plus a manual pass that found no bugs.

## What it does

An agentic, multi-document RAG system where every cited claim is a verbatim quote
verified against its source — click a citation, land on the exact page. The
principle: under-cite rather than fabricate.

## Architecture

- **Ingestion** — PyMuPDF lines + page numbers → page-scoped, clause-aware chunks
  → local fastembed vectors in Postgres/pgvector. Scanned pages are OCR'd
  (Tesseract via PyMuPDF) through the same path.
- **Retrieval** — hybrid dense (pgvector) + keyword (Postgres FTS) fused with RRF,
  scoped to the conversation's documents.
- **Agent** — a PydanticAI/Claude agent drives its own `search_documents` tool,
  decomposing cross-document and point-in-time questions. Given today's date and
  amendment rules (later documents supersede earlier), it answers "rent as at
  today" vs "rent on 15 March 2025" across a lease, deed of variation and review
  memo; a search-budget cap keeps it converging.
- **Grounding** — each quote is verified present in its chunk (normalized +
  fuzzy); unverifiable ones are dropped, then resolved to (document, page) for
  click-to-source highlighting.

## UX & data-integrity polish

A capable legal assistant also has to *feel* trustworthy, so I spent time
hardening the experience around the two core features:

- **Multi-document workflow** — upload a whole bundle at once via the file
  picker or by dragging files anywhere onto the chat window; uploads run
  sequentially with a per-file **"Indexing N of M"** progress bar, and the
  composer is locked until indexing finishes so you can't query a half-indexed
  corpus.
- **Citations that actually navigate** — clicking a citation jumps to the right
  document *and* page (not page 1), highlights every cited quote on that page,
  auto-scrolls to the first, and marks the pagination arrows when other pages
  hold highlights. Repeated citations to the same page collapse into one chip.
- **Duplicate prevention by content hash** — a document is identified by the
  SHA-256 of its bytes, not its filename, so the same file is rejected even when
  renamed (two genuinely different files sharing a name are still allowed);
  enforced in the backend and pre-filtered client-side.
- **Smaller correctness touches** — UTC-stamped timestamps (so "just now" isn't
  rendered as "1h ago"), and an inline confirm/cancel before a conversation is
  deleted.

## Known limitation (found testing `real-docs`)

On the real bundle, "rent as at today" is answered correctly (£1,750,000, cited
to the rent review memorandum). But "rent on 15 August 2016" is **wrong** — the
system confidently returns the post-concession rent (£1,361,833) instead of the
correct answer, *a peppercorn*. Root cause: clause 6.1 of the scanned Deed of
Variation hand-dates the peppercorn period to "15 August 2016", and that date is
**handwritten** into the printed deed. Tesseract garbles it at every DPI
(300–600) because handwriting is a different problem from printed OCR — so the
agent never connects the concession to the queried date. A **vision model reads
it correctly** (verified: Claude transcribed "15 August 2016" from the page
image). Handwritten fill-ins are common in real deeds, so this is a real class
of failure, not a one-off.

## Priorities & next steps

Core was the two named features + a golden-set eval, time-boxed to budget; then
deeper on temporal reconciliation and OCR (central to the real-docs example).
Highest-value next steps, in order:

1. **Vision-model OCR for scanned pages.** Route low-text-layer / scanned pages
   through a vision model instead of Tesseract — it reads the handwritten dates
   and stamps that defeat Tesseract (see limitation above), which directly
   affects answer accuracy on real documents.
2. **Background ingestion with status.** Ingestion is synchronous today —
   OCR-ing a large scanned bundle blocks the request. Move it to a job queue
   so the worker stays responsive (the UI's indexing lock is currently
   covering for this).
3. **Reranking for precision at 12–50 docs.** A cross-encoder rerank over
   hybrid candidates (and/or document routing) keeps the right passage on top
   as the bundle grows — the real scale risk, not latency.
4. **A real eval harness.** Grow beyond the synthetic golden set: retrieval
   recall@k, faithfulness scoring, and runs over `real-docs`.
5. **Surface conflict & uncertainty.** Flag disagreeing sources and
   under-supported claims instead of answering smoothly — the peppercorn miss
   above was returned with full confidence.

Deliberately deferred (low value at this scope): ANN indexes (brute-force
pgvector is ample at ≤50 docs), bbox highlight on scanned pages, and real
token streaming (today's is simulated).

## Models & tools

Claude Sonnet agent; local fastembed embeddings (swappable to OpenAI via env);
local Tesseract OCR. Runs with only the provided Anthropic key.
