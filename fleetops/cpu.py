"""Admission for heavy jobs.

Daytime rule: pause when available memory is under the floor, or when 1-minute load is above the cap.
Load equal to the daytime cap is still allowed.

Overnight rule: a balloon driver can make free memory look low, so the night slot uses a lower memory
floor. That slot also requires load under its cap, so load equal to the overnight cap pauses.
"""

from __future__ import annotations

from typing import Mapping


def heavy_job_admission(
    available_mib: float,
    load_1m: float,
    policy: Mapping[str, object],
    *,
    overnight: bool = False,
) -> str:
    if overnight:
        mem_key = "overnight_available_memory_mib_below"
        load_key = "overnight_load_above"
    else:
        mem_key = "pause_available_memory_mib_below"
        load_key = "pause_load_above"
    mem_floor = float(policy[mem_key])  # type: ignore[arg-type]
    load_cap = float(policy[load_key])  # type: ignore[arg-type]
    if available_mib < mem_floor:
        return "pause_memory"
    # "above 12" is strict. "under 8" means the overnight slot pauses at the cap too.
    load_blocks = load_1m >= load_cap if overnight else load_1m > load_cap
    if load_blocks:
        return "pause_load"
    return "ok"
