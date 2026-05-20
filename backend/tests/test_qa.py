from __future__ import annotations

from takehome.services.qa import quote_supported_by


def test_exact_quote_is_supported():
    chunk = "8.2.1 The Tenant must give the Landlord not less than twelve (12) months' prior written notice."
    assert quote_supported_by("twelve (12) months' prior written notice", chunk)


def test_whitespace_and_case_differences_are_tolerated():
    chunk = "The   Initial Rent means Eight Hundred and Fifty Thousand Pounds (£850,000) per annum"
    assert quote_supported_by("eight hundred and fifty thousand pounds (£850,000) per annum", chunk)


def test_unrelated_quote_is_not_supported():
    chunk = "Section 5 — Insurance. The Landlord shall insure the Building."
    assert not quote_supported_by("the tenant may sublet the whole of the premises", chunk)


def test_near_verbatim_quote_deep_in_chunk_is_supported():
    chunk = (
        "preamble preamble preamble preamble preamble. "
        "The Tenant must give the Landlord not less than twelve months prior written notice "
        "and more trailing text follows here for length."
    )
    assert quote_supported_by(
        "the tenant must give the landlord not less than twelve months prior written notice",
        chunk,
    )
