"""Load a fleet file and reject the mistakes that are easy to copy in.

Overlapping exclusive windows, a publisher that skips QC, a sender with no
exact cap, a coordinator that can send or browse, and a disk ladder that does
not cover a full disk.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DAY_GROUPS = {
    "weekday": ("weekday",),
    "weekend": ("weekend",),
    "all": ("weekday", "weekend"),
}
BIND = ["artifact_id", "version", "sha256"]
TARGET_PERIODS = {"weekday", "day", "week"}
_CLOCK = re.compile(r"\d{2}:\d{2}")


class FleetConfigError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require_map(data: object, label: str, problems: list[str]) -> dict:
    if not isinstance(data, dict):
        problems.append(f"{label} must be an object")
        return {}
    return data


def _clock(value: object, label: str, problems: list[str]) -> int | None:
    if not isinstance(value, str) or not _CLOCK.fullmatch(value):
        problems.append(f"{label} must be HH:MM")
        return None
    hour, minute = int(value[:2]), int(value[3:])
    if hour > 23 or minute > 59:
        problems.append(f"{label} is not a valid clock time")
        return None
    return hour * 60 + minute


def _intervals(start: int, end: int) -> list[tuple[int, int]]:
    if end > start:
        return [(start, end)]
    return [(start, 24 * 60), (0, end)]


def _overlaps(left: list[tuple[int, int]], right: list[tuple[int, int]]) -> bool:
    return any(a0 < b1 and b0 < a1 for a0, a1 in left for b0, b1 in right)


def validate_fleet(data: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["fleet file must be a JSON object"]

    if data.get("version") != 1:
        problems.append("version must be 1")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        problems.append("name must be a non-empty string")
    timezone = data.get("timezone")
    if not isinstance(timezone, str) or not timezone.strip():
        problems.append("timezone must be an IANA time zone name")
    else:
        try:
            ZoneInfo(timezone)
        except ZoneInfoNotFoundError:
            problems.append(f"timezone {timezone!r} is not a known IANA zone")

    site = data.get("site")
    if site is not None:
        if not isinstance(site, str):
            problems.append("site must be a string")
        else:
            parsed = urlparse(site)
            if parsed.username or parsed.password:
                problems.append("site URL must not include credentials")
            if parsed.scheme not in ("https", "http") or not parsed.netloc:
                problems.append("site must be an http or https URL")

    deployment = data.get("deployment")
    if deployment is not None:
        deployment = _require_map(deployment, "deployment", problems)
        bots = deployment.get("bots")
        if bots is not None and (not _is_int(bots) or bots < 1):
            problems.append("deployment.bots must be an integer >= 1")

    _validate_lock(data.get("lock"), problems)
    _validate_approval(data.get("approval"), problems)
    _validate_disk(data.get("disk"), problems)
    _validate_cpu(data.get("cpu_policy"), problems)
    roles = _validate_roles(data.get("roles"), problems)
    _validate_targets(data.get("targets"), roles, problems)
    _validate_windows(data.get("windows"), roles, problems)
    return problems


def _validate_lock(raw: object, problems: list[str]) -> None:
    lock = _require_map(raw, "lock", problems)
    if not lock:
        return
    path = lock.get("file")
    if not isinstance(path, str) or not path.strip():
        problems.append("lock.file must be a relative path")
    else:
        parts = Path(path).parts
        if Path(path).is_absolute() or ".." in parts:
            problems.append("lock.file must be a relative path")
    for key, minimum in (
        ("stale_minutes", 0),
        ("recheck_seconds", 1),
        ("give_up_minutes", 1),
        ("handoff_gap_minutes", 0),
    ):
        value = lock.get(key)
        if not _is_int(value) or value < minimum:
            problems.append(f"lock.{key} must be an integer >= {minimum}")


def _validate_approval(raw: object, problems: list[str]) -> None:
    approval = _require_map(raw, "approval", problems)
    if not approval:
        return
    if approval.get("bind") != BIND:
        problems.append("approval.bind must be artifact_id, version, sha256")
    if approval.get("producer_may_self_approve") is not False:
        problems.append("approval.producer_may_self_approve must be false")
    lead = approval.get("lead_time_minutes")
    if not _is_int(lead) or lead < 0:
        problems.append("approval.lead_time_minutes must be an integer >= 0")


def _validate_disk(raw: object, problems: list[str]) -> None:
    disk = _require_map(raw, "disk", problems)
    if not disk:
        return
    factor = disk.get("growth_anomaly_factor")
    if not _is_number(factor) or float(factor) <= 1:
        problems.append("disk.growth_anomaly_factor must be a number greater than 1")
    ladder = disk.get("ladder")
    if not isinstance(ladder, list) or not ladder:
        problems.append("disk.ladder must be a non-empty list")
        return
    previous = None
    modes: set[str] = set()
    for index, band in enumerate(ladder):
        label = f"disk.ladder[{index}]"
        if not isinstance(band, dict):
            problems.append(f"{label} must be an object")
            continue
        threshold = band.get("used_percent_below")
        mode = band.get("mode")
        if not _is_number(threshold):
            problems.append(f"{label}.used_percent_below must be a number")
            continue
        if previous is not None and float(threshold) <= previous:
            problems.append(f"{label} threshold must be greater than the previous band")
        previous = float(threshold)
        if not isinstance(mode, str) or not mode.strip():
            problems.append(f"{label}.mode must be a non-empty string")
        elif mode in modes:
            problems.append(f"{label}.mode {mode!r} is duplicated")
        else:
            modes.add(mode)
    if previous is not None and previous <= 100:
        problems.append("disk.ladder must extend past 100 so a full disk has a mode")


def _validate_cpu(raw: object, problems: list[str]) -> None:
    if raw is None:
        return
    policy = _require_map(raw, "cpu_policy", problems)
    if not policy:
        return
    nice = policy.get("background_nice")
    if not _is_int(nice) or not 0 <= nice <= 19:
        problems.append("cpu_policy.background_nice must be an integer from 0 to 19")
    ionice = policy.get("background_ionice_class")
    if not _is_int(ionice) or ionice not in (1, 2, 3):
        problems.append("cpu_policy.background_ionice_class must be 1, 2, or 3")
    for key in (
        "pause_available_memory_mib_below",
        "overnight_available_memory_mib_below",
        "pause_load_above",
        "overnight_load_above",
    ):
        value = policy.get(key)
        if not _is_number(value) or float(value) <= 0:
            problems.append(f"cpu_policy.{key} must be a number > 0")


def _validate_roles(raw: object, problems: list[str]) -> dict[str, dict]:
    if not isinstance(raw, list) or not raw:
        problems.append("roles must be a non-empty list")
        return {}
    roles: dict[str, dict] = {}
    coordinators = 0
    for index, role in enumerate(raw):
        label = f"roles[{index}]"
        if not isinstance(role, dict):
            problems.append(f"{label} must be an object")
            continue
        role_id = role.get("id")
        if not isinstance(role_id, str) or not role_id.strip():
            problems.append(f"{label}.id must be a non-empty string")
            continue
        if role_id in roles:
            problems.append(f"duplicate role id {role_id!r}")
        roles[role_id] = role
        if not isinstance(role.get("title"), str) or not role["title"].strip():
            problems.append(f"{label}.title must be a non-empty string")
        if not _is_int(role.get("count")) or role["count"] < 1:
            problems.append(f"{label}.count must be an integer >= 1")
        for flag in ("may_publish", "may_send", "requires_qc_approval", "browser"):
            if not isinstance(role.get(flag), bool):
                problems.append(f"{label}.{flag} must be a boolean")
        if role.get("may_publish") is True and role.get("requires_qc_approval") is not True:
            problems.append(f"{role_id} may publish only with requires_qc_approval true")
        if role.get("coordinator") is True:
            coordinators += 1
            if role.get("count") != 1 or role.get("may_publish") or role.get("may_send") or role.get("browser"):
                problems.append("the coordinator count is 1 and it must not publish, send, or browse")
        elif role.get("coordinator") is not None and role.get("coordinator") is not False:
            problems.append(f"{label}.coordinator must be a boolean when set")
    if coordinators != 1:
        problems.append("exactly one role must have coordinator true")
    return roles


def _validate_targets(raw: object, roles: dict[str, dict], problems: list[str]) -> None:
    if not isinstance(raw, list):
        problems.append("targets must be a list")
        return
    exact_roles: set[str] = set()
    for index, target in enumerate(raw):
        label = f"targets[{index}]"
        if not isinstance(target, dict):
            problems.append(f"{label} must be an object")
            continue
        role_id = target.get("role")
        if role_id not in roles:
            problems.append(f"{label}.role {role_id!r} is not a role")
        metric = target.get("metric")
        if not isinstance(metric, str) or not metric.strip():
            problems.append(f"{label}.metric must be a non-empty string")
        if target.get("per") not in TARGET_PERIODS:
            problems.append(f"{label}.per must be weekday, day, or week")
        count = target.get("count")
        if not _is_int(count) or count < 0:
            problems.append(f"{label}.count must be an integer >= 0")
        if not isinstance(target.get("exact"), bool):
            problems.append(f"{label}.exact must be a boolean")
        elif target["exact"] is True and isinstance(role_id, str):
            exact_roles.add(role_id)
    for role_id, role in roles.items():
        if role.get("may_send") is True and role_id not in exact_roles:
            problems.append(f"{role_id} may send and needs an exact target")


def _validate_windows(raw: object, roles: dict[str, dict], problems: list[str]) -> None:
    if not isinstance(raw, list) or not raw:
        problems.append("windows must be a non-empty list")
        return
    parsed: list[dict[str, Any]] = []
    for index, window in enumerate(raw):
        label = f"windows[{index}]"
        if not isinstance(window, dict):
            problems.append(f"{label} must be an object")
            continue
        role_id = window.get("role")
        resource = window.get("resource")
        days = window.get("days")
        if not isinstance(resource, str) or not resource.strip():
            problems.append(f"{label}.resource must be a non-empty string")
            continue
        if role_id not in roles:
            problems.append(f"{label}.role {role_id!r} is not a role")
            continue
        if resource == "browser" and roles[role_id].get("browser") is not True:
            problems.append(f"{label} gives the browser to {role_id}, which has browser false")
        if days not in DAY_GROUPS:
            problems.append(f"{label}.days must be weekday, weekend, or all")
            continue
        start = _clock(window.get("start"), f"{label}.start", problems)
        end = _clock(window.get("end"), f"{label}.end", problems)
        if start is None or end is None:
            continue
        if start == end:
            problems.append(f"{label} has zero length")
            continue
        exclusive = window.get("exclusive", True)
        if not isinstance(exclusive, bool):
            problems.append(f"{label}.exclusive must be a boolean")
            continue
        name = window.get("label") or role_id
        if not isinstance(name, str):
            problems.append(f"{label}.label must be a string")
            continue
        parsed.append(
            {
                "i": index,
                "label": name,
                "resource": resource,
                "days": days,
                "exclusive": exclusive,
                "intervals": _intervals(start, end),
            }
        )

    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for window in parsed:
        if not window["exclusive"]:
            continue
        for day in DAY_GROUPS[window["days"]]:
            groups[(window["resource"], day)].append(window)
    for (resource, day), items in groups.items():
        for left, right in combinations(items, 2):
            if _overlaps(left["intervals"], right["intervals"]):
                problems.append(
                    f"windows[{left['i']}] {left['label']!r} overlaps "
                    f"windows[{right['i']}] {right['label']!r} on {day} ({resource})"
                )


def load_fleet(path: str | Path) -> dict:
    file = Path(path)
    data = json.loads(file.read_text(encoding="utf-8"))
    problems = validate_fleet(data)
    if problems:
        raise FleetConfigError(problems)
    return data
