from __future__ import annotations

import re
from dataclasses import dataclass

# Lines that look like a clause/section heading start a fresh chunk so that
# retrieved passages align with the document's legal structure.
_HEADING_RE = re.compile(r"^\s*(Section\s+\d+|\d+\.\d+(\.\d+)?|\([a-z0-9]+\))\b", re.IGNORECASE)


@dataclass
class Line:
    page_number: int
    text: str


@dataclass
class Chunk:
    page_number: int
    text: str


def _is_heading(text: str) -> bool:
    return bool(_HEADING_RE.match(text))


def pack_lines_into_chunks(
    lines: list[Line], target_chars: int, overlap_lines: int
) -> list[Chunk]:
    """Greedily pack lines into chunks.

    Rules: chunks never span pages; a heading line starts a new chunk; a chunk
    closes once it reaches ``target_chars``; ``overlap_lines`` trailing lines are
    carried into the next chunk on the same page for context continuity.
    """
    chunks: list[Chunk] = []
    buffer: list[Line] = []

    def flush() -> None:
        if buffer:
            chunks.append(
                Chunk(page_number=buffer[0].page_number, text="\n".join(li.text for li in buffer))
            )

    for line in lines:
        page_changed = bool(buffer) and line.page_number != buffer[0].page_number
        heading = bool(buffer) and _is_heading(line.text)
        too_big = sum(len(li.text) for li in buffer) >= target_chars

        if page_changed:
            flush()
            buffer = [line]
            continue
        if heading or too_big:
            flush()
            tail = buffer[-overlap_lines:] if overlap_lines and not heading else []
            buffer = [li for li in tail if li.page_number == line.page_number] + [line]
            continue
        buffer.append(line)

    flush()
    return chunks
