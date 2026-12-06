#!/usr/bin/env python3
"""Report the state of a shared browser lock file.

The lock file holds one line: an owner label plus a time stamp, or "free".
Output (one line):
    free <detail> | held <owner> <age_min>m | stale <owner> <age_min>m | unknown <raw>
A stamp older than STALE_MIN minutes is "stale" (the owner probably crashed).
Age equal to STALE_MIN is still held.

Configuration (environment variables, read when the process starts):
    LOCK_FILE   path to the lock file           (default: ./browser-lock.txt)
    LOCK_TZ     IANA time zone for stamps       (default: America/Los_Angeles)
    STALE_MIN   minutes before a stamp is stale (default: 30)

Understood stamp formats:
    'Owner HH:MM'                time only (today, or yesterday if that would be in the future)
    'Owner YYYY-MM-DD HH:MM[:SS]'
    ISO 8601 with or without an offset
    10-digit epoch seconds (13-digit milliseconds also accepted)
    'free ...' / 'released ...' / empty file

Usage:
    lock-age.py [--now 'YYYY-MM-DD HH:MM'] [FILE | -s TEXT]
    -s consumes the rest of the arguments. Put --now before -s.
"""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

TZ_NAME = os.environ.get("LOCK_TZ", "America/Los_Angeles")
try:
    from zoneinfo import ZoneInfo

    LOCAL = ZoneInfo(TZ_NAME)
except Exception:  # fall back to a fixed UTC-8 offset if zoneinfo is unavailable
    LOCAL = timezone(timedelta(hours=-8))

DEFAULT_LOCK = os.environ.get("LOCK_FILE", "./browser-lock.txt")
USAGE = "usage: lock-age.py [--now 'YYYY-MM-DD HH:MM'] [FILE | -s TEXT]"


def parse(text, now):
    t = " ".join(text.split())
    if not t:
        return ("free", "(empty)", None)
    if re.match(r"(?i)^(free|released|none|unlocked)\b", t):
        return ("free", t, None)
    owner = re.split(
        r"\s+(?=\d{4}-\d\d-\d\d|\d{1,2}:\d\d|\d{10}\b)|\s*[:(\u2014-]\s", t, maxsplit=1
    )[0].strip(" :-") or "unknown"

    # ISO 8601 with 'T' and an optional offset
    m = re.search(r"(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?)(Z|[+-]\d\d:?\d\d)?", t)
    if m:
        s = m.group(1) + (":00" if m.group(1).count(":") == 1 else "")
        dt = datetime.strptime(s, "%Y-%m-%dT%H:%M:%S")
        off = m.group(2)
        if off == "Z":
            dt = dt.replace(tzinfo=timezone.utc)
        elif off:
            sign = 1 if off[0] == "+" else -1
            d = off[1:].replace(":", "")
            dt = dt.replace(tzinfo=timezone(sign * timedelta(hours=int(d[:2]), minutes=int(d[2:]))))
        else:
            dt = dt.replace(tzinfo=LOCAL)
        return ("stamp", owner, dt.astimezone(LOCAL))

    # date + time
    m = re.search(r"(\d{4}-\d\d-\d\d)[ _]+(\d{1,2}):(\d\d)(?::(\d\d))?", t)
    if m:
        dt = datetime.strptime(m.group(1), "%Y-%m-%d").replace(
            hour=int(m.group(2)), minute=int(m.group(3)), tzinfo=LOCAL
        )
        return ("stamp", owner, dt)

    # epoch seconds (10 digits) or milliseconds (13 digits)
    m = re.search(r"(?<!\d)(\d{13}|\d{10})(?!\d)", t)
    if m:
        v = int(m.group(1))
        v = v / 1000 if len(m.group(1)) == 13 else v
        return ("stamp", owner if not owner.isdigit() else "unknown", datetime.fromtimestamp(v, LOCAL))

    # time only
    m = re.search(r"(?<!\d)(\d{1,2}):(\d\d)\s*(AM|PM|am|pm)?", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        ap = (m.group(3) or "").upper()
        if ap == "PM" and h < 12:
            h += 12
        if ap == "AM" and h == 12:
            h = 0
        dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if dt > now + timedelta(minutes=2):
            dt -= timedelta(days=1)
        return ("stamp", owner, dt)
    return ("unknown", t, None)


def stale_minutes(default=30):
    raw = os.environ.get("STALE_MIN", str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"STALE_MIN must be an integer, got {raw!r}") from exc
    if value < 0:
        raise ValueError("STALE_MIN must be >= 0")
    return value


def classify(text, now, stale_min=None):
    """Return (state, owner, age_minutes or None, one-line report)."""
    if stale_min is None:
        stale_min = stale_minutes()
    kind, owner, dt = parse(text, now)
    if kind == "free":
        line = owner if str(owner).startswith("free") else f"free {owner}"
        return ("free", owner, None, line)
    if kind == "unknown":
        shown = owner[:120]
        return ("unknown", shown, None, f"unknown {shown}")
    age = int((now - dt).total_seconds() // 60)
    state = "stale" if age > stale_min else "held"
    line = f"{state} {owner} {age}m (stamp {dt.strftime('%Y-%m-%d %H:%M')})"
    return (state, owner, age, line)


def main(argv):
    try:
        limit = stale_minutes()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    now = datetime.now(LOCAL)
    args = argv[1:]
    text = None
    path = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--now":
            if i + 1 >= len(args):
                print(USAGE, file=sys.stderr)
                return 2
            try:
                now = datetime.strptime(args[i + 1], "%Y-%m-%d %H:%M").replace(tzinfo=LOCAL)
            except ValueError:
                print("--now expects 'YYYY-MM-DD HH:MM'", file=sys.stderr)
                return 2
            i += 2
        elif arg in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        elif arg == "-s":
            text = " ".join(args[i + 1 :])
            break
        elif arg.startswith("-"):
            print(f"unknown argument: {arg}", file=sys.stderr)
            return 2
        else:
            if path is not None:
                print(USAGE, file=sys.stderr)
                return 2
            path = arg
            i += 1

    if text is None:
        path = path or DEFAULT_LOCK
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            text = ""
    _state, _owner, _age, line = classify(text, now, limit)
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
