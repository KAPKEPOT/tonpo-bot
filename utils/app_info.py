"""Application metadata, read from config.settings."""

from __future__ import annotations

from dataclasses import dataclass

from config.settings import settings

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


def get_app_info() -> AppInfo:
    return AppInfo(
        name=settings.APP_NAME,
        version=settings.APP_VERSION,
        author=settings.APP_AUTHOR,
        license=settings.APP_LICENSE,
        summary=settings.APP_DESCRIPTION,
    )
