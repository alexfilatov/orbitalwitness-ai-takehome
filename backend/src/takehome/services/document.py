from __future__ import annotations

import hashlib
import os
import uuid
from typing import cast

import fitz  # PyMuPDF  # type: ignore[import-untyped]  # no stubs shipped
import structlog
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from takehome.config import settings
from takehome.db.models import Chunk, Document
from takehome.services.chunking import Line, pack_lines_into_chunks
from takehome.services.embeddings import get_embedding_provider
from takehome.services.ocr import ocr_textpage, page_needs_ocr

logger = structlog.get_logger()


async def upload_document(
    session: AsyncSession, conversation_id: str, file: UploadFile
) -> Document:
    """Upload and process a PDF document for a conversation.

    Validates the file is a PDF, saves it to disk, extracts text using PyMuPDF,
    and stores metadata in the database.

    Raises ValueError if the file is not a PDF.
    """
    # Validate file type
    if file.content_type not in ("application/pdf", "application/x-pdf"):
        filename = file.filename or ""
        if not filename.lower().endswith(".pdf"):
            raise ValueError("Only PDF files are supported.")

    original_filename = file.filename or "document.pdf"

    # Read file content
    content = await file.read()

    # Validate file size
    if len(content) > settings.max_upload_size:
        raise ValueError(
            f"File too large. Maximum size is {settings.max_upload_size // (1024 * 1024)}MB."
        )

    # Reject a document already present in this conversation, identified by the
    # SHA-256 of its bytes — so the same file is caught even if renamed, and two
    # genuinely different files sharing a name are still allowed. Avoids
    # duplicate chunks polluting retrieval.
    content_hash = hashlib.sha256(content).hexdigest()
    existing = await session.execute(
        select(Document.filename).where(
            Document.conversation_id == conversation_id,
            Document.content_hash == content_hash,
        )
    )
    existing_name = existing.scalars().first()
    if existing_name is not None:
        raise ValueError(
            f'This document is already in the conversation (as "{existing_name}").'
        )

    # Generate a unique filename to avoid collisions
    unique_name = f"{uuid.uuid4().hex}_{original_filename}"
    file_path = os.path.join(settings.upload_dir, unique_name)

    # Ensure upload directory exists
    os.makedirs(settings.upload_dir, exist_ok=True)

    # Save the file to disk
    with open(file_path, "wb") as f:
        f.write(content)

    logger.info("Saved uploaded PDF", filename=original_filename, path=file_path, size=len(content))

    # Extract text using PyMuPDF
    extracted_text = ""
    page_count = 0
    try:
        doc = fitz.open(file_path)
        page_count = len(doc)
        pages: list[str] = []
        for page_num in range(page_count):
            page = doc[page_num]
            text = cast(str, page.get_text())  # type: ignore[reportUnknownMemberType]  # fitz untyped
            if text.strip():
                pages.append(f"--- Page {page_num + 1} ---\n{text}")
        extracted_text = "\n\n".join(pages)
        doc.close()
    except Exception:
        logger.exception("Failed to extract text from PDF", filename=original_filename)
        extracted_text = ""

    logger.info(
        "Extracted text from PDF",
        filename=original_filename,
        page_count=page_count,
        text_length=len(extracted_text),
    )

    # Create the document record
    document = Document(
        conversation_id=conversation_id,
        filename=original_filename,
        file_path=file_path,
        extracted_text=extracted_text if extracted_text else None,
        page_count=page_count,
        content_hash=content_hash,
    )
    session.add(document)
    await session.commit()
    await session.refresh(document)

    # Chunk + embed for retrieval. Re-open the PDF (the earlier handle is closed).
    try:
        with fitz.open(file_path) as doc:
            n = await ingest_chunks(session, document, doc)
        logger.info("Ingested chunks", document_id=document.id, chunk_count=n)
    except Exception:
        logger.exception("Failed to ingest chunks", document_id=document.id)

    return document


def _extract_lines(doc: fitz.Document) -> list[Line]:
    """Pull text lines with page numbers from a PDF, OCR-ing scanned pages."""
    lines: list[Line] = []
    for page_index in range(len(doc)):
        page = doc[page_index]
        textpage = None
        if settings.ocr_enabled and page_needs_ocr(page):
            try:
                textpage = ocr_textpage(page)
                logger.info("OCR applied to page", page=page_index + 1)
            except Exception:
                logger.exception("OCR failed for page", page=page_index + 1)
                textpage = None
        data = page.get_text("dict", textpage=textpage)  # type: ignore[union-attr]
        for block in data.get("blocks", []):
            for line in block.get("lines", []):
                text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
                if text:
                    lines.append(Line(page_number=page_index + 1, text=text))
    return lines


async def ingest_chunks(session: AsyncSession, document: Document, doc: fitz.Document) -> int:
    """Chunk, embed, and persist passages for a document. Returns chunk count."""
    lines = _extract_lines(doc)
    chunks = pack_lines_into_chunks(
        lines, settings.chunk_target_chars, settings.chunk_overlap_lines
    )
    if not chunks:
        return 0
    embeddings = get_embedding_provider().embed_documents([c.text for c in chunks])
    for i, (chunk, vector) in enumerate(zip(chunks, embeddings, strict=False)):
        session.add(
            Chunk(
                document_id=document.id,
                conversation_id=document.conversation_id,
                chunk_index=i,
                page_number=chunk.page_number,
                text=chunk.text,
                embedding=vector,
            )
        )
    await session.commit()
    return len(chunks)


async def get_document(session: AsyncSession, document_id: str) -> Document | None:
    """Get a document by its ID."""
    stmt = select(Document).where(Document.id == document_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_document_for_conversation(
    session: AsyncSession, conversation_id: str
) -> Document | None:
    """Get the document for a conversation, if one exists."""
    stmt = select(Document).where(Document.conversation_id == conversation_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
