import json
import subprocess
import sys
from pathlib import Path

import pytest

from fleetops.qc import Verdict, approval_holds, publish_block_reason, sha256_hex

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "examples" / "artifacts" / "reel-city-tee-014.txt"
VERDICT = ROOT / "examples" / "verdict.example.json"
BODY = b"ACME Merch reel-city-tee-014 v3"


def record(**overrides):
    base = {
        "artifact_id": "reel-city-tee-014",
        "version": "3",
        "sha256": sha256_hex(BODY),
        "verdict": "approved",
        "reasons": ["on brief"],
        "reviewed_at": "2026-06-01T16:00:00-07:00",
    }
    base.update(overrides)
    return base


def test_example_verdict_matches_the_artifact_bytes():
    assert ARTIFACT.read_bytes() == BODY
    saved = json.loads(VERDICT.read_text(encoding="utf-8"))
    assert saved["sha256"] == sha256_hex(BODY)
    assert approval_holds(saved, "reel-city-tee-014", "3", BODY)
    assert publish_block_reason(saved, "reel-city-tee-014", "3", BODY) is None


def test_any_change_voids_the_approval():
    good = record()
    assert publish_block_reason(good, "reel-city-tee-014", "3", BODY + b" ") == "checksum differs"
    assert publish_block_reason(good, "other", "3", BODY) == "artifact id differs"
    assert publish_block_reason(good, "reel-city-tee-014", "4", BODY) == "version differs"
    assert publish_block_reason(record(verdict="rejected"), "reel-city-tee-014", "3", BODY) == "verdict is rejected"
    assert publish_block_reason(record(sha256="abc"), "reel-city-tee-014", "3", BODY) == "record is incomplete"
    assert publish_block_reason({"verdict": "approved"}, "reel-city-tee-014", "3", BODY) == "record is incomplete"


def test_hex_case_and_approved_spelling():
    upper = record(sha256=sha256_hex(BODY).upper(), verdict="Approved")
    verdict = Verdict.from_mapping(upper)
    assert verdict.sha256 == sha256_hex(BODY)
    assert approval_holds(verdict, "reel-city-tee-014", 3, BODY)


def test_qc_check_cli(tmp_path):
    ok = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "qc-check.py"),
            str(VERDICT),
            "reel-city-tee-014",
            "3",
            str(ARTIFACT),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok.returncode == 0
    assert ok.stdout.strip() == "approved"
    tampered = tmp_path / "reel.txt"
    tampered.write_bytes(BODY + b"x")
    bad = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "qc-check.py"),
            str(VERDICT),
            "reel-city-tee-014",
            "3",
            str(tampered),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode == 1
    assert bad.stdout.strip() == "checksum differs"
    usage = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "qc-check.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert usage.returncode == 2


def test_version_must_be_passed_as_given():
    with pytest.raises(ValueError):
        Verdict.from_mapping(record(artifact_id=""))
