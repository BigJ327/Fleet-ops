"""Disk pressure ladder and the deletion gate.

A file is eligible for deletion only when the work is verified, delivery is
confirmed, records are kept, nothing downstream needs it, the path is on an
allowlist, and no retention rule blocks it. Protected paths are never eligible.
Age alone is not a reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

# Tops of each band. 100% has to fall in the last band, so its threshold is 101.
DEFAULT_LADDER: tuple[Mapping[str, object], ...] = (
    {"used_percent_below": 65, "mode": "normal"},
    {"used_percent_below": 80, "mode": "clean_more_often"},
    {"used_percent_below": 90, "mode": "prioritize_verified_cleanup"},
    {"used_percent_below": 95, "mode": "pause_nonessential"},
    {"used_percent_below": 101, "mode": "protective"},
)


def disk_mode(used_percent: float, ladder: Sequence[Mapping[str, object]] | None = None) -> str:
    if isinstance(used_percent, bool) or not isinstance(used_percent, (int, float)):
        raise TypeError("used_percent must be a number")
    if used_percent < 0 or used_percent > 100:
        raise ValueError("used_percent must be between 0 and 100")
    bands = list(DEFAULT_LADDER if ladder is None else ladder)
    for band in sorted(bands, key=lambda item: float(item["used_percent_below"])):
        if used_percent < float(band["used_percent_below"]):
            return str(band["mode"])
    raise ValueError("disk ladder does not cover this percent")


def growth_is_anomalous(usual_bytes: int, observed_bytes: int, factor: float = 2.5) -> bool:
    """True when a bot's daily write is at or above `factor` times its usual write.

    The production note this encodes: 8 GB usual and 20 GB observed, at 2.5x, is worth a look
    even when the disk is not full yet.
    """
    if isinstance(usual_bytes, bool) or isinstance(observed_bytes, bool):
        raise TypeError("byte counts must be integers")
    if not isinstance(usual_bytes, int) or not isinstance(observed_bytes, int):
        raise TypeError("byte counts must be integers")
    if usual_bytes < 0 or observed_bytes < 0:
        raise ValueError("byte counts must be >= 0")
    if isinstance(factor, bool) or not isinstance(factor, (int, float)) or factor <= 1:
        raise ValueError("factor must be a number greater than 1")
    if usual_bytes == 0:
        return observed_bytes > 0
    return observed_bytes >= usual_bytes * factor


@dataclass(frozen=True)
class DeletionRequest:
    task_verified_complete: bool
    delivery_confirmed: bool
    records_preserved: bool
    downstream_clear: bool
    in_allowlist: bool
    retention_clear: bool
    protected: bool = False


def deletion_allowed(request: DeletionRequest) -> bool:
    if request.protected:
        return False
    return all(
        (
            request.task_verified_complete,
            request.delivery_confirmed,
            request.records_preserved,
            request.downstream_clear,
            request.in_allowlist,
            request.retention_clear,
        )
    )
