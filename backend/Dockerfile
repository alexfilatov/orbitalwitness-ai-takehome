FROM python:3.12-slim

WORKDIR /app

# libatomic for pyright's node runtime; tesseract for OCR of scanned PDFs
RUN apt-get update && apt-get install -y --no-install-recommends \
    libatomic1 tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

# PyMuPDF's get_textpage_ocr expects TESSDATA_PREFIX = the tessdata dir containing eng.traineddata
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Python needs to find the takehome package inside backend/src
ENV PYTHONPATH=/app/backend/src:$PYTHONPATH

# Copy dependency files first (layer caching)
COPY pyproject.toml uv.lock* ./

# Install dependencies
RUN uv sync --group dev

# Cache the local embedding model into the image so first query has no download
ENV FASTEMBED_CACHE_PATH=/app/.fastembed_cache
RUN uv run python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"

# Copy source (will be overridden by volume mount in dev)
COPY backend/src ./backend/src
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini

# Create uploads directory
RUN mkdir -p uploads

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "takehome.web.app:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
