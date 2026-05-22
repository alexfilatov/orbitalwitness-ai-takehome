from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from pydantic import PlainSerializer


def _to_utc_iso(dt: datetime) -> str:
    """Serialize a datetime as a UTC ISO-8601 string with an explicit offset.

    The database stores naive timestamps (``func.now()``) that are actually in
    UTC. Without an explicit timezone the browser parses them as *local* time,
    which shifts every value by the local offset (e.g. a just-created chat shows
    "1h ago" in BST). Stamping UTC here makes the client convert correctly.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat()


# Use in API response schemas in place of ``datetime`` for any field that is
# sent to the frontend, so timestamps are unambiguous.
UtcDatetime = Annotated[datetime, PlainSerializer(_to_utc_iso, return_type=str)]
