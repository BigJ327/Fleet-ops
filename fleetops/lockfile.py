"""Load scripts/lock-age.py so the simulator and the checker share one parser."""

from __future__ import annotations

import importlib.util
from datetime import datetime
from pathlib import Path
from types import ModuleType

_MODULE: ModuleType | None = None


def lock_age() -> ModuleType:
    global _MODULE
    if _MODULE is None:
        path = Path(__file__).resolve().parents[1] / "scripts" / "lock-age.py"
        spec = importlib.util.spec_from_file_location("fleetops_lock_age", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MODULE = module
    return _MODULE


def classify(text: str, now: datetime, stale_min: int):
    return lock_age().classify(text, now, stale_min)
