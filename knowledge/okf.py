"""Small, loss-conscious reader and writer for OKF concept documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from typing import Any

import yaml


RESERVED_NAMES = {"index.md", "log.md"}


@dataclass(frozen=True)
class Concept:
    id: str
    path: str
    type: str
    title: str
    description: str
    body: str
    metadata: dict[str, Any]


def parse_concept(path: str, content: str) -> Concept | None:
    """Parse an OKF concept. Non-concepts are skipped as required by OKF."""
    normalized = path.replace("\\", "/").lstrip("/")
    if PurePosixPath(normalized).name in RESERVED_NAMES or normalized.startswith("."):
        return None
    if not content.startswith("---\n") and not content.startswith("---\r\n"):
        return None
    match = re.search(r"(?m)^---[ \t]*\r?$", content[4:])
    if match is None:
        raise ValueError(f"{path}: frontmatter closing delimiter not found")
    end = 4 + match.start()
    raw = content[4:end]
    try:
        metadata = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise ValueError(f"{path}: invalid YAML frontmatter: {exc}") from exc
    if not isinstance(metadata, dict):
        raise ValueError(f"{path}: frontmatter must be a YAML mapping")
    kind = metadata.get("type")
    if not isinstance(kind, str) or not kind.strip():
        return None
    body_start = 4 + match.end()
    body = content[body_start:].lstrip("\r\n")
    title = metadata.get("title") or PurePosixPath(normalized).stem.replace("-", " ").title()
    description = metadata.get("description") or ""
    return Concept(
        id=normalized[:-3] if normalized.endswith(".md") else normalized,
        path=normalized,
        type=kind.strip(),
        title=str(title),
        description=str(description),
        body=body,
        metadata=metadata,
    )


def render_concept(metadata: dict[str, Any], body: str) -> str:
    """Serialize OKF frontmatter while retaining unknown extension keys."""
    if not isinstance(metadata.get("type"), str) or not metadata["type"].strip():
        raise ValueError("OKF concepts require a non-empty string 'type'")
    frontmatter = yaml.safe_dump(
        metadata,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=1000,
    ).rstrip()
    return f"---\n{frontmatter}\n---\n\n{body.rstrip()}\n"
