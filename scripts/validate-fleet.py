#!/usr/bin/env python3
"""Check a fleet file against the operating rules.

Usage: validate-fleet.py FILE [FILE ...]
Exit 0 when every file is valid. Problems go to stderr.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fleetops.config import validate_fleet  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print("usage: validate-fleet.py FILE [FILE ...]", file=sys.stderr)
        return 0 if len(argv) > 1 else 2
    failed = False
    for arg in argv[1:]:
        path = Path(arg)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            failed = True
            continue
        problems = validate_fleet(data)
        if problems:
            failed = True
            print(f"{path}:", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
        else:
            print(f"ok {path}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
