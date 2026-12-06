"""Keep the tree free of the things this template is not allowed to carry."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".pytest_cache", "__pycache__", ".venv", "coordinator", "dist", ".eggs"}
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Pieces are concatenated so this file does not contain the needles it searches for.
FORBIDDEN = (
    re.compile("AKIA" + r"[0-9A-Z]{16}"),
    re.compile("-----BEGIN " + r"[A-Z ]*PRIVATE KEY-----"),
    re.compile("xox" + "[baprs]-"),
    re.compile("ghp_" + r"[A-Za-z0-9]{20,}"),
    re.compile("github" + "_pat_"),
    re.compile("sk_" + "live_"),
    re.compile("origin" + r"\.cursor\.com"),
    re.compile("NOTES" + "-FOR-BUILDER"),
    re.compile("SCRUB" + "-REPORT"),
)


def tracked_files():
    for path in ROOT.rglob("*"):
        if any(part in SKIP for part in path.parts):
            continue
        if path.is_file():
            yield path


def test_no_private_markers_or_foreign_emails():
    leaks = []
    for path in tracked_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        relative = path.relative_to(ROOT).as_posix()
        for pattern in FORBIDDEN:
            if pattern.search(text):
                leaks.append(f"{relative}: {pattern.pattern}")
        for match in EMAIL.findall(text):
            domain = match.rsplit("@", 1)[1].lower()
            if domain != "example.com":
                leaks.append(f"{relative}: {match}")
    assert leaks == []
