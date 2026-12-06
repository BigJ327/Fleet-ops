"""Simulate the v1 browser lock on a virtual clock.

One lock file, one owner. A stamp older than stale_minutes may be taken.
Age equal to stale_minutes is still held. A bot that loses the acquire does not
proceed. Release is the holder's job, including after a failure.

v1 is a cooperative stamp. The write is an atomic rename so a reader never sees
a half-written line, and it is not a lock against a process that ignores this
module. docs/protocols.md describes the v2 lease for that case.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from fleetops.lockfile import classify, lock_age


class LockError(Exception):
    pass


class LockDenied(LockError):
    pass


class LockReleaseError(LockError):
    pass


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


class BrowserLock:
    def __init__(self, path: str | Path, stale_min: int = 30):
        if isinstance(stale_min, bool) or not isinstance(stale_min, int) or stale_min < 0:
            raise ValueError("stale_min must be an integer >= 0")
        self.path = Path(path)
        self.stale_min = stale_min

    def _now(self, now: datetime) -> datetime:
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        return now.astimezone(lock_age().LOCAL)

    def read(self) -> str:
        if not self.path.exists():
            return ""
        return self.path.read_text(encoding="utf-8")

    def inspect(self, now: datetime):
        return classify(self.read(), self._now(now), self.stale_min)

    def _check_owner(self, owner: str, now: datetime) -> str:
        if not isinstance(owner, str) or not owner.strip() or "\n" in owner:
            raise ValueError("owner must be a single-line label")
        stamp = f"{owner} {now.strftime('%Y-%m-%d %H:%M')}\n"
        kind, holder, age, _line = classify(stamp, now, self.stale_min)
        if kind != "held" or holder != owner or age != 0:
            raise ValueError(f"owner label {owner!r} does not round-trip as a v1 stamp")
        return stamp

    def acquire(self, owner: str, now: datetime) -> str:
        local = self._now(now)
        stamp = self._check_owner(owner, local)
        kind, holder, age, _line = self.inspect(local)
        if kind == "held":
            raise LockDenied(f"held by {holder} for {age}m")
        if kind == "unknown":
            raise LockDenied("lock state unknown; refusing to take it")
        if kind not in ("free", "stale"):
            raise LockDenied(f"refusing lock state {kind}")
        _atomic_write(self.path, stamp)
        return stamp.strip()

    def release(self, owner: str, now: datetime) -> None:
        local = self._now(now)
        if not self.path.exists() or not self.read().strip():
            _atomic_write(self.path, "free\n")
            return
        kind, holder, _age, _line = self.inspect(local)
        if kind == "free":
            return
        if holder != owner:
            raise LockReleaseError(f"held by {holder}; only that owner can release it")
        _atomic_write(self.path, "free\n")

    @contextmanager
    def hold(self, owner: str, now: datetime):
        """Acquire and release at the same instant. For a virtual clock, advance time yourself."""
        self.acquire(owner, now)
        try:
            yield
        finally:
            self.release(owner, now)
