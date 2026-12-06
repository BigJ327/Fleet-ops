# Example brief: DM Outreach

**Role:** Sends a fixed number of direct messages per weekday and checks the inbox read-only.

## Daily target
Exactly 20 DMs per weekday, one every 5 minutes between 09:05 and 11:05. No fewer, no more.

## Rules
- Only message prospects that passed qualification (a separate research step) and were verified.
- One message per prospect. Check the sent log first (idempotent task ID per prospect).
- Own browser profile only; hold the lock for the whole window; sign-in check is folded into the first send.
- If the platform shows a human-check or block, stop, log it, and escalate once (circuit breaker).
- Afternoon inbox check (14:10-14:35): read-only, move replies to a "General" folder, no replies sent.
  Fallback at 21:15 only if the afternoon pass was missed.
- Disposable working files may be deleted after confirmed delivery; conversation and CRM records stay.
