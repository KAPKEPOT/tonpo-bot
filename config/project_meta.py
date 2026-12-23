"""Read [project] metadata straight from pyproject.toml (standard library only, no install)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

PROJECT_NAME = "Tonpo-Bot"
_UNKNOWN = "unknown"
_SECTION_RE = re.compile(r"^\s*\[\s*([^\]]+?)\s*\]\s*$")


@dataclass(frozen=True)
class ProjectMeta:
    name: str
    version: str
    author: str
    license: str
    description: str


def _strip_comment(line: str) -> str:
    out, quote = [], None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out)


def _project_table(text: str) -> str:
    body, in_project = [], False
    for raw in text.splitlines():
        line = _strip_comment(raw)
        match = _SECTION_RE.match(line)
        if match:
            in_project = match.group(1) == "project"
            continue
        if in_project:
            body.append(line)
    return "\n".join(body)


def _string_value(body: str, key: str) -> Optional[str]:
    m = re.search(rf'^\s*{key}\s*=\s*"((?:[^"\\]|\\.)*)"', body, re.MULTILINE)
    return m.group(1) if m else None


def _authors(body: str) -> str:
    block = re.search(r"^\s*authors\s*=\s*\[(.*?)\]", body, re.MULTILINE | re.DOTALL)
    if not block:
        return _UNKNOWN
    names = re.findall(r'\bname\s*=\s*"([^"]*)"', block.group(1))
    if not names:
        names = re.findall(r'\bemail\s*=\s*"([^"]*)"', block.group(1))
    return ", ".join(names) if names else _UNKNOWN


def _license(body: str) -> str:
    expr = re.search(r'^\s*license\s*=\s*"([^"]*)"', body, re.MULTILINE)
    if expr:
        return expr.group(1)
    table = re.search(r"^\s*license\s*=\s*\{(.*?)\}", body, re.MULTILINE | re.DOTALL)
    if table:
        text = re.search(r'\btext\s*=\s*"([^"]*)"', table.group(1))
        if text:
            return text.group(1)
        file_ = re.search(r'\bfile\s*=\s*"([^"]*)"', table.group(1))
        if file_:
            return f"see {file_.group(1)}"
    return _UNKNOWN


def read_project_metadata(start: Optional[Path] = None) -> Optional[ProjectMeta]:
    """Walk up from `start` (default: this file) to the pyproject.toml for PROJECT_NAME."""
    origin = (start or Path(__file__)).resolve()
    for parent in origin.parents:
        path = parent / "pyproject.toml"
        if not path.is_file():
            continue
        body = _project_table(path.read_text(encoding="utf-8"))
        if _string_value(body, "name") != PROJECT_NAME:
            continue
        top_level = re.sub(
            r"^\s*authors\s*=\s*\[.*?\]", "", body, flags=re.MULTILINE | re.DOTALL
        )
        version = _string_value(top_level, "version")
        if not version:
            return None  # dynamic version: caller falls back
        return ProjectMeta(
            name=PROJECT_NAME,
            version=version,
            author=_authors(body),
            license=_license(body),
            description=_string_value(top_level, "description") or "",
        )
    return None
