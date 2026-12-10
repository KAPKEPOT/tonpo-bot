#tnp/utils/app_info.py
"""Application metadata, read from the installed package (single source: pyproject.toml)."""
from __future__ import annotations

import email.utils
import logging
from dataclasses import dataclass
from functools import lru_cache
from importlib import metadata as importlib_metadata

logger = logging.getLogger(__name__)

# Must match [project].name in pyproject.toml
DISTRIBUTION_NAME = "Tonpo-Bot"

_UNKNOWN = "unknown"
_MARKDOWN_SPECIAL = str.maketrans({c: f"\\{c}" for c in "_*`["})


@dataclass(frozen=True)
class AppInfo:
    name: str
    version: str
    author: str
    license: str
    summary: str


def escape_markdown(text: str) -> str:
    """Escape characters that break Telegram legacy Markdown."""
    return text.translate(_MARKDOWN_SPECIAL)


def _authors(meta: importlib_metadata.PackageMetadata) -> str:
    # setuptools writes [project].authors as "Author-email" (no "Author" field)
    if meta.get("Author"):
        return meta["Author"]
    pairs = email.utils.getaddresses(meta.get_all("Author-email") or [])
    names = [name or addr for name, addr in pairs if name or addr]
    return ", ".join(names) if names else _UNKNOWN


@lru_cache(maxsize=1)
def get_app_info() -> AppInfo:
    try:
        meta = importlib_metadata.metadata(DISTRIBUTION_NAME)
    except importlib_metadata.PackageNotFoundError:
        logger.warning(
            "Package %s is not installed; run `pip install -e .` for accurate /about output",
            DISTRIBUTION_NAME,
        )
        return AppInfo(DISTRIBUTION_NAME, _UNKNOWN, _UNKNOWN, _UNKNOWN, "")

    return AppInfo(
        name=meta["Name"],
        version=meta["Version"],
        author=_authors(meta),
        # PEP 639 field first, legacy field second
        license=meta.get("License-Expression") or meta.get("License") or _UNKNOWN,
        summary=meta.get("Summary", ""),
    )