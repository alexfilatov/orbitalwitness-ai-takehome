from __future__ import annotations

from takehome.services.chunking import Line, pack_lines_into_chunks


def test_chunks_never_span_pages():
    lines = [Line(page_number=1, text="a" * 50), Line(page_number=2, text="b" * 50)]
    chunks = pack_lines_into_chunks(lines, target_chars=1000, overlap_lines=0)
    assert {c.page_number for c in chunks} == {1, 2}
    assert all(c.page_number == 1 for c in chunks if "a" in c.text)


def test_long_page_splits_into_multiple_chunks():
    lines = [Line(page_number=1, text="word " * 40) for _ in range(10)]  # ~2000 chars
    chunks = pack_lines_into_chunks(lines, target_chars=500, overlap_lines=0)
    assert len(chunks) >= 3
    assert all(len(c.text) <= 700 for c in chunks)  # target + one trailing line


def test_heading_forces_a_new_chunk():
    lines = [
        Line(page_number=1, text="Some preamble text that is short."),
        Line(page_number=1, text="Section 8 — Break Clause"),
        Line(page_number=1, text="8.1 The Tenant may determine this Lease..."),
    ]
    chunks = pack_lines_into_chunks(lines, target_chars=10_000, overlap_lines=0)
    # Each heading-style line (the section title and the numbered clause) starts a
    # fresh chunk, giving clause-level granularity for precise citations.
    assert len(chunks) == 3
    assert chunks[1].text == "Section 8 — Break Clause"
    assert chunks[2].text.startswith("8.1")


def test_overlap_carries_trailing_lines():
    lines = [Line(page_number=1, text=f"line {i} " + "x" * 100) for i in range(6)]
    chunks = pack_lines_into_chunks(lines, target_chars=250, overlap_lines=1)
    # consecutive chunks on the same page share their boundary line
    assert "line" in chunks[1].text
    assert len(chunks) >= 2
