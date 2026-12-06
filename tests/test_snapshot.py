import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "snapshot.sh"


def run(env):
    merged = os.environ.copy()
    merged.update(env)
    return subprocess.run(
        ["bash", str(SCRIPT)],
        capture_output=True,
        text=True,
        env=merged,
        check=False,
    )


def test_snapshot_appends_json_and_does_not_touch_the_lock(tmp_path):
    lock = tmp_path / "browser lock.txt"
    lock.write_text('Owner "quote" \\\\ slash\n', encoding="utf-8")
    before = lock.read_bytes()
    env = {
        "COORD_DIR": str(tmp_path / "coord"),
        "LOCK_FILE": str(lock),
        "DISK_PATH": "/",
        "LOCK_TZ": "America/Los_Angeles",
    }
    first = run(env)
    assert first.returncode == 0, first.stderr
    record = json.loads(first.stdout)
    for key in (
        "timestamp",
        "disk_percent",
        "free_gb",
        "disk_total_bytes",
        "disk_used_bytes",
        "disk_avail_bytes",
        "load_avg",
        "memory_kb",
        "browser_lock",
        "browser_lock_state",
    ):
        assert key in record
    assert 0 <= record["disk_percent"] <= 100
    assert len(record["load_avg"]) == 3
    assert record["memory_kb"]["total"] > 0
    assert record["memory_kb"]["available"] >= 0
    assert record["browser_lock"] == 'Owner "quote" \\\\ slash'
    assert record["browser_lock_state"].startswith(("held ", "stale ", "free", "unknown"))
    assert lock.read_bytes() == before

    second = run(env)
    assert second.returncode == 0, second.stderr
    state = tmp_path / "coord" / "state" / "health.jsonl"
    lines = state.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    json.loads(lines[0])
    json.loads(lines[1])
    assert lock.read_bytes() == before


def test_missing_lock_is_free(tmp_path):
    env = {
        "COORD_DIR": str(tmp_path / "coord"),
        "LOCK_FILE": str(tmp_path / "missing.txt"),
        "DISK_PATH": "/",
        "LOCK_TZ": "America/Los_Angeles",
    }
    result = run(env)
    assert result.returncode == 0, result.stderr
    record = json.loads(result.stdout)
    assert record["browser_lock"] == ""
    assert "free" in record["browser_lock_state"]
