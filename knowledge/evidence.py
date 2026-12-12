"""Helpers for identifying evidence and checking generated references."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any


def evidence_snapshot(bundle_commit: str, evidence: list[dict[str, Any]]) -> str:
    """Identify the exact evidence returned to the caller, including excerpts."""
    payload = json.dumps(
        {"bundle_commit": bundle_commit, "evidence": evidence},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def references_valid(answer: str, evidence_count: int) -> bool:
    """Reject absent or out-of-range numeric citations, without asserting entailment."""
    references = re.findall(r"\[(\d+)\]", answer)
    return bool(answer.strip() and references) and all(
        1 <= int(reference) <= evidence_count for reference in references
    )
