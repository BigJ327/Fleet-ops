import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from fleetops.lending import choose_borrower
from fleetops.locksim import BrowserLock, LockDenied, LockReleaseError

ROOT = Path(__file__).resolve().parents[1]
ZONE = ZoneInfo("America/Los_Angeles")
T0 = datetime(2026, 6, 1, 9, 0, tzinfo=ZONE)


def test_one_owner_stale_takeover_and_release_on_failure(tmp_path):
    lock = BrowserLock(tmp_path / "browser-lock.txt", stale_min=30)
    lock.acquire("Content Producer", T0)
    with pytest.raises(LockDenied, match="Content Producer"):
        lock.acquire("Social Publisher", T0 + timedelta(minutes=10))
    with pytest.raises(LockReleaseError):
        lock.release("Social Publisher", T0 + timedelta(minutes=10))
    lock.release("Content Producer", T0 + timedelta(minutes=12))
    assert lock.inspect(T0 + timedelta(minutes=12))[0] == "free"

    lock.acquire("Social Publisher", T0)
    with pytest.raises(LockDenied):
        lock.acquire("QC Reviewer", T0 + timedelta(minutes=30))
    lock.acquire("QC Reviewer", T0 + timedelta(minutes=31))
    state, owner, age, _line = lock.inspect(T0 + timedelta(minutes=31))
    assert state == "held" and owner == "QC Reviewer" and age == 0

    try:
        with lock.hold("Content Producer", T0 + timedelta(hours=2)):
            raise RuntimeError("render failed")
    except RuntimeError:
        pass
    assert lock.inspect(T0 + timedelta(hours=2))[0] == "free"
    assert not (tmp_path / "browser-lock.txt.tmp").exists()


def test_unknown_lock_is_refused_and_left_in_place(tmp_path):
    path = tmp_path / "browser-lock.txt"
    path.write_text("not a stamp\n", encoding="utf-8")
    lock = BrowserLock(path)
    with pytest.raises(LockDenied, match="unknown"):
        lock.acquire("Content Producer", T0)
    assert path.read_text(encoding="utf-8") == "not a stamp\n"
    with pytest.raises(ValueError):
        lock.acquire("free", T0)


def test_checker_agrees_with_the_simulator(tmp_path):
    path = tmp_path / "browser-lock.txt"
    lock = BrowserLock(path)
    lock.acquire("Content Producer", T0)
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "lock-age.py"), "--now", "2026-06-01 09:00", str(path)],
        capture_output=True,
        text=True,
        check=False,
        env={**os_env(), "LOCK_TZ": "America/Los_Angeles", "STALE_MIN": "30"},
    )
    assert result.returncode == 0
    assert result.stdout.strip() == lock.inspect(T0)[3]


def test_choose_borrower_picks_the_largest_backlog():
    assert choose_borrower({"content-producer": 2, "clip-producer": 6, "social-publisher": 0}) == "clip-producer"
    assert choose_borrower({"b": 3, "a": 3}) == "a"
    assert choose_borrower({"a": 0, "b": 0}) is None
    assert choose_borrower({}) is None
    with pytest.raises(ValueError):
        choose_borrower({"a": True})


def test_readme_demo_matches_the_simulator():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    fenced = readme.split("```text\n", 1)[1].split("\n```", 1)[0]
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "simulate-lock.py")],
        capture_output=True,
        text=True,
        check=False,
        env={**os_env(), "LOCK_TZ": "America/Los_Angeles"},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == fenced.strip()


def test_demo_scenario_exits_clean():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "simulate-lock.py")],
        capture_output=True,
        text=True,
        check=False,
        env={**os_env(), "LOCK_TZ": "America/Los_Angeles"},
    )
    assert result.returncode == 0, result.stderr
    assert "stale after 30 minutes" in result.stdout
    assert "QC Reviewer" in result.stdout
    assert "Lent to clip-producer" in result.stdout
    assert "denied" in result.stdout


def os_env():
    import os

    return os.environ.copy()
