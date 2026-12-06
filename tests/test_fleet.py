import copy
import json
import subprocess
import sys
from pathlib import Path

from fleetops.config import load_fleet, validate_fleet
from fleetops.cpu import heavy_job_admission
from fleetops.disk import disk_mode

ROOT = Path(__file__).resolve().parents[1]
FLEET = ROOT / "examples" / "acme-merch.fleet.json"
SCHEDULE = ROOT / "examples" / "schedule.md"
PROTOCOLS = ROOT / "docs" / "protocols.md"


def load():
    return json.loads(FLEET.read_text(encoding="utf-8"))


def test_example_fleet_is_valid_and_matches_the_schedule():
    data = load_fleet(FLEET)
    assert data["deployment"]["bots"] == 13
    assert sum(role["count"] for role in data["roles"]) == 13
    assert data["approval"]["producer_may_self_approve"] is False
    assert data["approval"]["bind"] == ["artifact_id", "version", "sha256"]
    assert data["lock"]["stale_minutes"] == 30
    assert data["cpu_policy"]["background_nice"] == 19
    assert data["cpu_policy"]["background_ionice_class"] == 3
    schedule = SCHEDULE.read_text(encoding="utf-8")
    for window in data["windows"]:
        assert f"{window['start']}-{window['end']}" in schedule
    protocols = PROTOCOLS.read_text(encoding="utf-8")
    assert "30 minutes" in protocols
    daily = next(item for item in data["targets"] if item["role"] == "email-closer" and item["per"] == "weekday")
    weekly = next(
        item
        for item in data["targets"]
        if item["role"] == "email-closer" and item["per"] == "week" and item["metric"] == "cold_emails"
    )
    assert weekly["count"] == daily["count"] * 5
    assert disk_mode(64, data["disk"]["ladder"]) == "normal"
    assert disk_mode(95, data["disk"]["ladder"]) == "protective"
    assert heavy_job_admission(3072, 12, data["cpu_policy"]) == "ok"


def test_validator_catches_broken_rules():
    data = load()

    self_approve = copy.deepcopy(data)
    self_approve["approval"]["producer_may_self_approve"] = True
    assert any("self" in problem for problem in validate_fleet(self_approve))

    skip_qc = copy.deepcopy(data)
    for role in skip_qc["roles"]:
        if role["id"] == "social-publisher":
            role["requires_qc_approval"] = False
    assert any("social-publisher" in problem for problem in validate_fleet(skip_qc))

    sender = copy.deepcopy(data)
    for role in sender["roles"]:
        if role["id"] == "coordinator":
            role["may_send"] = True
    assert any("coordinator" in problem for problem in validate_fleet(sender))

    overlap = copy.deepcopy(data)
    overlap["windows"].append(
        {
            "resource": "browser",
            "role": "social-publisher",
            "days": "weekday",
            "start": "08:30",
            "end": "09:10",
            "exclusive": True,
            "label": "double booked",
        }
    )
    assert any("overlaps" in problem for problem in validate_fleet(overlap))

    midnight = copy.deepcopy(data)
    midnight["windows"].append(
        {
            "resource": "browser",
            "role": "opportunistic-a",
            "days": "all",
            "start": "23:00",
            "end": "03:30",
            "exclusive": True,
            "label": "collides with the night slot",
        }
    )
    assert any("Night slot" in problem for problem in validate_fleet(midnight))

    ladder = copy.deepcopy(data)
    ladder["disk"]["ladder"][-1]["used_percent_below"] = 100
    assert any("past 100" in problem for problem in validate_fleet(ladder))

    uncapped = copy.deepcopy(data)
    uncapped["targets"] = [item for item in uncapped["targets"] if item["role"] != "dm-outreach"]
    assert any("dm-outreach" in problem for problem in validate_fleet(uncapped))

    browser = copy.deepcopy(data)
    browser["windows"].append(
        {
            "resource": "browser",
            "role": "coordinator",
            "days": "weekday",
            "start": "19:00",
            "end": "19:20",
            "exclusive": True,
            "label": "coordinator browsing",
        }
    )
    assert any("browser false" in problem for problem in validate_fleet(browser))

    secret_site = copy.deepcopy(data)
    secret_site["site"] = "https://user:password@example.com/admin"
    assert any("credentials" in problem for problem in validate_fleet(secret_site))


def test_validate_cli():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate-fleet.py"), str(FLEET)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("ok ")
