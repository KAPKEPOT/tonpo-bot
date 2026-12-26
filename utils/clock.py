#tnp/utils/clock.py
from datetime import datetime, timezone

def utc_now() -> datetime:
    """Naive UTC, matching the naive DateTime columns in database/models.py."""
    return datetime.now(timezone.utc).replace(tzinfo=None)