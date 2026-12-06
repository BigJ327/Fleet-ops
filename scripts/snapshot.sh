#!/usr/bin/env bash
# Read-only health snapshot for the coordinator.
# Appends one JSON line (disk, load, memory, lock state) to a state file and prints it.
# Never touches the lock, browser profiles, or any path outside COORD_DIR.
#
# Configuration (environment variables):
#   COORD_DIR   coordinator working directory   (default: ./coordinator)
#   LOCK_FILE   shared browser lock file         (default: ./browser-lock.txt)
#   DISK_PATH   filesystem to measure            (default: /)
#   LOCK_TZ     IANA time zone for the timestamp (default: America/Los_Angeles)
#
# Linux only: GNU df and /proc. LC_ALL=C keeps the numbers unlocalized.
set -euo pipefail
export LC_ALL=C

COORD_DIR="${COORD_DIR:-./coordinator}"
LOCK_FILE="${LOCK_FILE:-./browser-lock.txt}"
DISK_PATH="${DISK_PATH:-/}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE_DIR="${COORD_DIR}/state"
STATE="${STATE_DIR}/health.jsonl"
mkdir -p "${STATE_DIR}"

# df (bytes): total used avail use%
read -r total used avail usepct < <(df -B1 --output=size,used,avail,pcent "${DISK_PATH}" | awk 'NR==2{print $1,$2,$3,$4}')
usepct="${usepct%\%}"

# load averages
read -r load1 load5 load15 _ < /proc/loadavg

# memory (kB)
mem_total_kb=$(awk '/MemTotal:/{print $2}' /proc/meminfo)
mem_avail_kb=$(awk '/MemAvailable:/{print $2}' /proc/meminfo)

lock_line=""
if [[ -f "${LOCK_FILE}" ]]; then
  lock_line=$(tr '\n' ' ' < "${LOCK_FILE}" | sed 's/[[:space:]]*$//')
fi
lock_state=$(LOCK_FILE="${LOCK_FILE}" python3 "${SCRIPT_DIR}/lock-age.py" "${LOCK_FILE}" 2>/dev/null || echo "unknown")

# Pass values through the environment so the lock text is JSON-escaped safely.
STATE="${STATE}" TOTAL="${total}" USED="${used}" AVAIL="${avail}" USEPCT="${usepct}" \
L1="${load1}" L5="${load5}" L15="${load15}" MT="${mem_total_kb}" MA="${mem_avail_kb}" \
LOCK_LINE="${lock_line}" LOCK_STATE="${lock_state}" python3 - << 'PY'
import json, os
from datetime import datetime
try:
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(os.environ.get("LOCK_TZ", "America/Los_Angeles"))
except Exception:
    tz = None
e = os.environ
avail = int(e["AVAIL"])
rec = {
    "timestamp": datetime.now(tz).isoformat(timespec="seconds"),
    "disk_percent": int(e["USEPCT"]),
    "free_gb": round(avail / 1024**3, 3),
    "disk_total_bytes": int(e["TOTAL"]),
    "disk_used_bytes": int(e["USED"]),
    "disk_avail_bytes": avail,
    "load_avg": [float(e["L1"]), float(e["L5"]), float(e["L15"])],
    "memory_kb": {
        "total": int(e["MT"]),
        "available": int(e["MA"]),
        "used": int(e["MT"]) - int(e["MA"]),
    },
    "browser_lock": e["LOCK_LINE"],
    "browser_lock_state": e["LOCK_STATE"],
}
with open(e["STATE"], "a") as f:
    f.write(json.dumps(rec, separators=(",", ":")) + "\n")
print(json.dumps(rec))
PY
