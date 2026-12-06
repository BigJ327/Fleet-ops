"""QC approval records bound to artifact identity.

A verdict is valid for one artifact id, one version, and one sha256.
Any byte change voids it. This module checks records. It does not decide
who is allowed to write them. The producer is not that person.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Mapping

_SHA = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Verdict:
    artifact_id: str
    version: str
    sha256: str
    verdict: str
    reasons: tuple[str, ...] = ()
    reviewed_at: str = ""

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "Verdict":
        required = ("artifact_id", "version", "sha256", "verdict")
        missing = [key for key in required if not data.get(key)]
        if missing:
            raise ValueError("record is incomplete")
        digest = str(data["sha256"]).strip().lower()
        if not _SHA.fullmatch(digest):
            raise ValueError("record is incomplete")
        reasons = data.get("reasons") or ()
        if isinstance(reasons, str):
            reasons = (reasons,)
        return cls(
            artifact_id=str(data["artifact_id"]),
            version=str(data["version"]),
            sha256=digest,
            verdict=str(data["verdict"]).strip().lower(),
            reasons=tuple(str(item) for item in reasons),
            reviewed_at=str(data.get("reviewed_at") or ""),
        )


def sha256_hex(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def publish_block_reason(
    record: Mapping[str, Any] | Verdict,
    artifact_id: str,
    version: str,
    content: bytes,
) -> str | None:
    """None when a publisher may post this exact file. Otherwise a short reason."""
    try:
        verdict = record if isinstance(record, Verdict) else Verdict.from_mapping(record)
    except (TypeError, ValueError):
        return "record is incomplete"
    if verdict.verdict != "approved":
        return f"verdict is {verdict.verdict}"
    if verdict.artifact_id != artifact_id:
        return "artifact id differs"
    if verdict.version != str(version):
        return "version differs"
    if verdict.sha256 != sha256_hex(content):
        return "checksum differs"
    return None


def approval_holds(
    record: Mapping[str, Any] | Verdict,
    artifact_id: str,
    version: str,
    content: bytes,
) -> bool:
    return publish_block_reason(record, artifact_id, version, content) is None
