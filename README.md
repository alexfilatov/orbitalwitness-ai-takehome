# Orbital — AI Engineering Take-Home

Welcome! This is a take-home assessment for an AI engineering role at Orbital.

You've been given a working baseline application: a document Q&A tool for commercial real estate lawyers. Users upload legal documents (leases, title reports, environmental assessments) and ask questions about them. The AI assistant answers questions grounded in the document content.

The app works, but it has limitations. Your job is to extend it.

---

## What's new

This submission extends the baseline into an agentic, multi-document RAG system
with verifiable citations. See `APPROACH.md` for the design rationale.

- **Multi-document agentic RAG** — a PydanticAI agent drives its own
  `search_documents` queries across every document in a conversation, decomposing
  cross-document and temporal questions instead of relying on a single top-k pull.
- **Verifiable click-to-source citations** — every answer cites verbatim quotes
  that are verified against their source chunk; unverifiable citations are
  dropped. Citations resolve to (document, page) and render as clickable chips
  that jump the viewer to the page and highlight the quoted text.
- **Hybrid retrieval** — dense (pgvector cosine) + keyword (Postgres full-text)
  fused with Reciprocal Rank Fusion.
- **Temporal cross-document reasoning** — the agent is given the current date and
  amendment-reconciliation rules, so point-in-time questions ("rent as at today",
  "rent on 15 March 2025") resolve correctly across a lease, deed of variation and
  rent review memo.
- **OCR for scanned documents** — pages with no text layer (the `real-docs`
  bundle) are detected and OCR'd locally with Tesseract via PyMuPDF, making
  scanned leases, deeds and title registers searchable and citable (no extra key).
- **Local, pluggable embeddings** — fastembed (`bge-small-en-v1.5`) runs locally
  with no API key. Toggle to OpenAI by setting `EMBEDDING_PROVIDER=openai` (plus
  `OPENAI_API_KEY` and `EMBEDDING_DIM=1536`).
- **Grounding smoke test** — `just eval` runs a golden-set check over the
  synthetic docs (answerable questions return verified citations; out-of-corpus
  questions correctly abstain).

Nothing beyond the provided Anthropic key is required to run the system.

---

## Setup

### Prerequisites
- Docker and Docker Compose
- just (command runner) — install via `brew install just` or `cargo install just`

That's it. Everything else runs inside containers.

### Getting Started

1. Clone this repository

2. Run the setup command:
```
just setup
```
   This copies `.env.example` to `.env` and builds the Docker images.

3. Add your Anthropic API key to `.env`:
```
ANTHROPIC_API_KEY=your_key_here
```
   We've provided an API key in the task email. You can also use your own.

4. Start everything:
```
just dev
```
   This starts PostgreSQL, the FastAPI backend (port 8000), and the React frontend (port 5173).
   Database migrations run automatically when the backend starts — no separate step needed.

5. Open http://localhost:5173 in your browser.

Your local `backend/src/` and `frontend/src/` directories are mounted into the containers —
edit files normally on your machine and changes hot-reload automatically.

### Sample Documents

We've included two sets of documents:

- `synthetic-docs/` — Programmatically generated legal documents (clean text PDFs). Use these as your primary test case. You can generate more using `scripts/generate-synthetic-docs.py`.
- `real-docs/` — Real-world legal documents including scanned pages and title plans. Use these if you want a harder challenge and visual elments.

### Project Structure

- `frontend/` — React frontend (Vite + Tailwind + shadcn/Radix UI)
- `backend/` — FastAPI backend (Python 3.12 + SQLAlchemy + PydanticAI)
- `alembic/` — Database migrations
- `synthetic-docs/` — Synthetic legal documents for testing
- `real-docs/` — Real-world legal documents (includes scanned/visual content)

### Useful Commands

- `just dev` — Start full stack (Postgres + backend + frontend)
- `just stop` — Stop all services
- `just reset` — Stop everything and clear database
- `just check` — Run all linters and type checks
- `just fmt` — Format all code
- `just db-init` — Run database migrations
- `just db-shell` — Open a psql shell
- `just shell-backend` — Shell into backend container
- `just logs-backend` — Tail backend logs
