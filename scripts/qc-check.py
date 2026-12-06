#!/usr/bin/env python3
"""Exit 0 when an approval record matches the file a publisher is about to post.

Usage: qc-check.py RECORD.json ARTIFACT_ID VERSION FILE
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fleetops.qc import publish_block_reason  # noqa: E402

USAGE = "usage: qc-check.py RECORD.json ARTIFACT_ID VERSION FILE"


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] in ("-h", "--help"):
        print(USAGE)
        return 0
    if len(argv) != 5:
        print(USAGE, file=sys.stderr)
        return 2
    _record_path, artifact_id, version, file_path = argv[1:]
    try:
        record = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        content = Path(file_path).read_bytes()
    except (OSError, json.JSONDecodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    reason = publish_block_reason(record, artifact_id, version, content)
    if reason:
        print(reason)
        return 1
    print("approved")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
