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

## Priorities & next steps

Core was the two named features + a golden-set eval, time-boxed to budget; then
deeper on temporal reconciliation and OCR (central to the real-docs example).
Cut / next: bbox highlight on scanned pages (no text layer to highlight),
token-level streaming, ANN/GIN indexes for scale, an LLM-judge eval, async
embedding.

## Models & tools

Claude Sonnet agent; local fastembed embeddings (swappable to OpenAI via env);
local Tesseract OCR. Runs with only the provided Anthropic key.
