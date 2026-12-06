import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "lock-age.py"
ZONE = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 6, 1, 12, 0, tzinfo=ZONE)


def load():
    import importlib.util

    spec = importlib.util.spec_from_file_location("lock_age_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(*args, env=None):
    merged = os.environ.copy()
    merged["LOCK_TZ"] = "America/Los_Angeles"
    if env:
        merged.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=merged,
        check=False,
    )


def test_free_empty_released_and_missing(tmp_path):
    module = load()
    assert module.classify("", NOW, 30)[3] == "free (empty)"
    assert module.classify("free", NOW, 30)[3] == "free"
    assert module.classify("released by Content Producer", NOW, 30)[3] == "free released by Content Producer"
    missing = tmp_path / "absent.txt"
    result = run(str(missing), "--now", "2026-06-01 12:00")
    assert result.returncode == 0
    assert result.stdout.strip() == "free (empty)"


def test_held_stale_boundary_and_spaces_in_owner():
    held = run("--now", "2026-06-01 09:10", "-s", "Content Producer 2026-06-01 09:00")
    assert held.returncode == 0
    assert held.stdout.strip() == "held Content Producer 10m (stamp 2026-06-01 09:00)"
    exactly = run("--now", "2026-06-01 09:30", "-s", "Content Producer 2026-06-01 09:00")
    assert exactly.stdout.startswith("held Content Producer 30m")
    stale = run("--now", "2026-06-01 09:31", "-s", "Content Producer 2026-06-01 09:00")
    assert stale.stdout.startswith("stale Content Producer 31m")


def test_iso_epoch_and_clock_times():
    module = load()
    iso = module.classify("Social Publisher 2026-06-01T19:00:00Z", NOW, 30)
    assert iso[0] == "held" and iso[2] == 0
    offset = module.classify("Social Publisher 2026-06-01T12:00:00-07:00", NOW, 30)
    assert offset[0] == "held" and offset[2] == 0
    epoch = int(NOW.timestamp())
    assert module.classify(f"QC Reviewer {epoch}", NOW, 30)[2] == 0
    assert module.classify(f"QC Reviewer {epoch * 1000}", NOW, 30)[2] == 0
    # 11:40 is 20 minutes old, so it is held. 11:00 is 60 minutes old, so it is stale.
    assert module.classify("DM Outreach 11:40", NOW, 30) == (
        "held",
        "DM Outreach",
        20,
        "held DM Outreach 20m (stamp 2026-06-01 11:40)",
    )
    assert module.classify("DM Outreach 11:00 AM", NOW, 30)[0] == "stale"
    assert module.classify("DM Outreach 11:00 AM", NOW, 30)[2] == 60
    evening = module.classify("DM Outreach 1:00 PM", NOW, 30)
    assert evening[0] == "stale"
    assert evening[2] == 23 * 60


def test_unknown_is_capped_and_file_is_not_modified(tmp_path):
    module = load()
    raw = "x" * 200
    state, owner, _age, line = module.classify(raw, NOW, 30)
    assert state == "unknown"
    assert len(owner) == 120
    assert line.startswith("unknown ")
    lock = tmp_path / "browser-lock.txt"
    lock.write_text("Content Producer 2026-06-01 09:00\n", encoding="utf-8")
    before = lock.read_bytes()
    result = run(str(lock), "--now", "2026-06-01 09:05")
    assert result.returncode == 0
    assert result.stdout.startswith("held Content Producer 5m")
    assert lock.read_bytes() == before


def test_flag_order_help_and_bad_stale_min():
    result = run("ignored-without-dash", "--now", "2026-06-01 09:10")
    # A positional file that does not exist is free. Order: file then --now.
    missing = run("--now", "2026-06-01 09:10")
    assert missing.returncode == 0
    ordered = run("--now", "2026-06-01 09:10", "-s", "Content Producer 2026-06-01 09:00")
    swapped_now = run("-s", "Content Producer 2026-06-01 09:00")
    assert "held" in ordered.stdout or ordered.stdout.startswith("stale")
    assert swapped_now.returncode == 0
    help_result = run("--help")
    assert help_result.returncode == 0
    assert "STALE_MIN" in help_result.stdout
    bad = run("-s", "free", env={"STALE_MIN": "soon"})
    assert bad.returncode == 2
    assert "STALE_MIN" in bad.stderr
    broken = run("--now", "Monday")
    assert broken.returncode == 2
    assert result.returncode == 0


def test_stale_min_override_and_path_with_a_space(tmp_path):
    fresh = run("--now", "2026-06-01 09:20", "-s", "Owner 2026-06-01 09:00", env={"STALE_MIN": "10"})
    assert fresh.stdout.startswith("stale Owner 20m")
    still = run("--now", "2026-06-01 09:10", "-s", "Owner 2026-06-01 09:00", env={"STALE_MIN": "10"})
    assert still.stdout.startswith("held Owner 10m")
    folder = tmp_path / "lock dir"
    folder.mkdir()
    lock = folder / "browser lock.txt"
    lock.write_text("free\n", encoding="utf-8")
    result = run(str(lock), "--now", "2026-06-01 09:00")
    assert result.returncode == 0
    assert result.stdout.strip() == "free"
