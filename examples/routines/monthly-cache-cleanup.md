# Example routine prompt: monthly browser cache cleanup (2nd of the month, 13:30)

1. List browser profiles that are closed (no running browser process). Skip any profile in use.
2. For each closed profile, delete only the cache directories (never cookies, login data, or profile
   settings).
3. Record space recovered per profile in the change log.
4. If a profile is running or the lock is held, skip it and try next month.
