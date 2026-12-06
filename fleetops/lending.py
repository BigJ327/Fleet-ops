"""Night-slot lending.

The slot owner checks for work. With nothing to do, it leaves the lock free and the coordinator
lends the slot to the bot with the largest backlog. Ties break by role id so the choice is stable.
A zero backlog is not a loan.
"""

from __future__ import annotations

from typing import Mapping


def choose_borrower(backlog: Mapping[str, int]) -> str | None:
    best: str | None = None
    best_n = 0
    for name in sorted(backlog):
        count = backlog[name]
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"backlog for {name} must be a non-negative integer")
        if count > best_n:
            best = name
            best_n = count
    return best
