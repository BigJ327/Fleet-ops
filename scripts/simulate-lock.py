#!/usr/bin/env python3
"""Walk through the v1 browser lock and one night-slot loan on a virtual clock.

The clock is the lock file's zone (LOCK_TZ, default America/Los_Angeles).
Nothing here opens a browser. Exit 1 if a scripted step breaks the protocol.
"""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fleetops.lending import choose_borrower  # noqa: E402
from fleetops.lockfile import lock_age  # noqa: E402
from fleetops.locksim import BrowserLock, LockDenied, LockReleaseError  # noqa: E402


def _row(when: datetime, action: str, actor: str, result: str, detail: str) -> str:
    clock = when.strftime("%m-%d %H:%M")
    return f"{clock}  {action:<8}  {actor:<22}  {result:<8}  {detail}"


def main() -> int:
    module = lock_age()
    zone = module.LOCAL
    day = datetime(2026, 6, 1, tzinfo=zone)
    failed = False
    lines: list[str] = []

    def at(hour: int, minute: int, extra_days: int = 0) -> datetime:
        return day.replace(hour=hour, minute=minute) + timedelta(days=extra_days)

    def record(when, action, actor, result, detail, expected) -> None:
        nonlocal failed
        if result != expected:
            failed = True
        lines.append(_row(when, action, actor, result, detail))

    with tempfile.TemporaryDirectory(prefix="fleet-lock-") as directory:
        lock = BrowserLock(Path(directory) / "browser-lock.txt", stale_min=30)
        lines.append(f"v1 browser lock  stale after {lock.stale_min} minutes")
        lines.append(f"timezone {module.TZ_NAME}")
        lines.append("")

        plan = [
            (at(9, 0), "acquire", "Content Producer", "ok"),
            (at(9, 10), "acquire", "Social Publisher", "denied"),
            (at(9, 12), "release", "Content Producer", "ok"),
            (at(9, 12), "acquire", "Social Publisher", "ok"),
            (at(9, 20), "crash", "Social Publisher", "left"),
            (at(9, 42), "acquire", "QC Reviewer", "denied"),
            (at(9, 43), "acquire", "QC Reviewer", "ok"),
            (at(9, 50), "release", "QC Reviewer", "ok"),
        ]
        for when, action, actor, expected in plan:
            if action == "acquire":
                try:
                    lock.acquire(actor, when)
                except LockDenied as exc:
                    record(when, action, actor, "denied", str(exc), expected)
                else:
                    _state, _owner, _age, detail = lock.inspect(when)
                    record(when, action, actor, "ok", detail, expected)
            elif action == "release":
                try:
                    lock.release(actor, when)
                except LockReleaseError as exc:
                    record(when, action, actor, "denied", str(exc), expected)
                else:
                    _state, _owner, _age, detail = lock.inspect(when)
                    record(when, action, actor, "ok", detail, expected)
            elif action == "crash":
                _state, _owner, _age, detail = lock.inspect(when)
                record(when, action, actor, "left", detail, expected)
            else:
                raise AssertionError(action)

        lines.append("")
        lines.append("A stamp is stale only when its age is older than 30 minutes. Age 30 is still held.")
        lines.append("Social Publisher stopped at 09:20 without releasing. QC Reviewer took the lock at 09:43.")
        lines.append("")

        backlog = {"content-producer": 2, "clip-producer": 6, "social-publisher": 0}
        borrower = choose_borrower(backlog)
        if borrower != "clip-producer":
            failed = True
        shown = ", ".join(f"{name} {backlog[name]}" for name in sorted(backlog, key=lambda name: (-backlog[name], name)))
        lines.append("Night slot. Opportunistic Worker B has no job at 22:50 and does not take the lock.")
        lines.append(f"Backlog: {shown}.")
        lines.append(f"Lent to {borrower}. Hard release 02:45.")
        lines.append("")
        start = at(22, 51)
        lock.acquire("Clip Producer", start)
        _state, _owner, _age, detail = lock.inspect(start)
        record(start, "acquire", "Clip Producer", "ok", detail, "ok")
        end = at(2, 45, extra_days=1)
        lock.release("Clip Producer", end)
        _state, _owner, _age, detail = lock.inspect(end)
        record(end, "release", "Clip Producer", "ok", detail, "ok")
        if lock.inspect(end)[0] != "free":
            failed = True

    print("\n".join(lines))
    if failed:
        print("scenario failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
