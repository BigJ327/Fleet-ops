"""Pin the lock file's zone so tests do not follow the machine timezone."""

import os

os.environ["LOCK_TZ"] = "America/Los_Angeles"
os.environ["STALE_MIN"] = "30"
