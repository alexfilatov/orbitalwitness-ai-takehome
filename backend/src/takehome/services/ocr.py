from __future__ import annotations

import fitz  # PyMuPDF  # type: ignore[import-untyped]  # no stubs shipped
import structlog

from takehome.config import settings

logger = structlog.get_logger()


def page_needs_ocr(page: fitz.Page, min_chars: int | None = None) -> bool:
    """True if the page has little/no embedded text layer (i.e. it's scanned)."""
    threshold = settings.ocr_min_chars_per_page if min_chars is None else min_chars
    text = page.get_text() or ""  # type: ignore[reportUnknownMemberType]  # fitz untyped
    return len(text.strip()) < threshold


def ocr_textpage(page: fitz.Page) -> fitz.TextPage:
    """Run Tesseract OCR over a full page and return a TextPage.

    The returned TextPage can be passed to ``page.get_text("dict", textpage=tp)``
    so OCR'd text flows through the same extraction path as embedded text,
    including per-line bounding boxes (in PDF coordinates).
    """
    return page.get_textpage_ocr(  # type: ignore[reportUnknownMemberType]  # fitz untyped
        language=settings.ocr_language,
        dpi=settings.ocr_dpi,
        full=True,
    )
