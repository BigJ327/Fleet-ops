# Protocols

Paths in this document are from the repository root. `fleetops/` and the scripts check the rules a program can check: lock state, QC binding, the disk ladder, CPU admission, and overlapping windows. This file is still the rulebook.

Rules every bot in the fleet follows. The coordinator checks them; bots enforce them on themselves.

## 1. Browser lock

One shared lock file, one owner at a time.

**v1 (single line, what runs today)**

1. Read the lock (`scripts/lock-age.py`). Output is `free`, `held <owner> <age>`, `stale <owner> <age>`,
   or `unknown`.
2. If `held`: wait, recheck every minute, give up after 15 minutes and report instead of forcing it.
3. If `free` or `stale` (stamp older than 30 minutes): write `<Owner> <timestamp>`.
4. Do the work in your own browser profile only.
5. Clear the file when finished. Also clear it on failure, timeout, or early finish.
6. Release time is a hard deadline, not a suggestion. Release a few minutes early before the next slot.

Rules that go with it:
- Never sign in to, sign out of, or switch accounts in another bot's profile.
- Never click a site's "log out" to repair a leaked session. Clear that site's data in your own profile.
- A bot that cannot get the lock does not browse "just a little".

**v2 (draft, lease-based)** for when conversational compliance is not enough:

```json
{
  "version": 2,
  "owner": "Content Producer",
  "lease_id": "<random id>",
  "fencing_counter": 7,
  "pid": 12345,
  "task": "example-task",
  "acquired": "2026-01-01T22:50:00-08:00",
  "expires": "2026-01-02T02:45:00-08:00",
  "heartbeat": "2026-01-01T22:50:00-08:00",
  "heartbeat_interval_s": 60
}
```

- Acquire with an exclusive create (`O_CREAT|O_EXCL`) or an atomic `rename()` of a temp file.
- Do not steal an unexpired lease with a fresh heartbeat. A lease whose heartbeat is older than twice
  the interval plus a small grace is expired.
- Release only with the matching `lease_id`. A clearer without it is ignored.
- Every acquire bumps `fencing_counter`, so a stale writer cannot overwrite a newer lease.
- If coordinator state is uncertain, grant nothing: fail safe.
- A file whose first character is `{` is v2; anything else is a legacy v1 line and still counts as held.

**Handoff measurement.** Record for each bot-to-bot transition: browser shutdown, lock release, profile
start, account verification, total duration, failures, retries. Keep stats per transition pair. Start
with a five-minute gap. Never shorten security-sensitive transitions without controlled validation, and
restore the previous safe duration if reliability drops.

## 2. QC approval

- **The producer never self-approves.** A separate QC Reviewer bot, with its own instructions, reviews.
- A verdict is bound to **artifact ID + version + checksum**. If the artifact changes by one byte, the
  approval is void and review starts again.
- The publisher verifies the approval record (ID, version, checksum all match the file it is about to
  post) before every publish. No valid record, no post.
- Verdicts and checksums are small and are kept permanently, even after media is deleted.
- Review lead time: for scheduled posts, approval must exist a fixed time before the slot (for example
  2 hours) so a rejection can be fixed.
- Removing or weakening a QC requirement needs founder approval.
- Rejected or superseded content is retired; its scratch media may be deleted (see cleanup), its
  verdict is kept.

## 3. Daily targets and idempotency

- Targets are exact numbers per bot per day (for example 20 emails, 2 Reels, 2 carousels, 10 articles).
  "No fewer, no more" for outbound messages.
- Every external action has an idempotent task ID. Before retrying anything that may have succeeded
  (send, post, submit), check whether it already did. Never create duplicate emails, DMs, posts, or claims.
- Reducing a target needs founder approval.

## 4. Disk cleanup

A file is eligible for deletion only when all are true:

1. The task that made it is verified complete.
2. External publication or delivery is confirmed.
3. Required records are preserved (verdicts, checksums, post IDs, sent-mail records, CRM data).
4. No downstream task depends on it.
5. It is inside an allowlisted scratch directory.
6. No retention rule blocks it.

Never delete: system files, browser profiles, credentials, shared config, live lock files, active
databases, active task files, unverified publications, or anything with unresolved dependencies.
Never run unrestricted recursive deletes. Never decide on file age alone. Log every deletion.

Disk pressure ladder (provisional thresholds):

| Disk used | Response |
|---|---|
| under 65% | Normal |
| 65-79% | Clean more often |
| 80-89% | Prioritize verified disposable cleanup |
| 90-94% | Pause nonessential storage-heavy work |
| 95%+ | Protective mode: stop new rendering, keep active work, clean verified files only, alert the owner, no risky emergency deletion |

Also forecast growth per bot. If a bot normally writes 8 GB of temp files a day and suddenly writes
20 GB, investigate even if free space remains. Expanding the cleanup scope beyond approved
directories needs founder approval. Once content is verified live on every required platform, its local
media is deleted right away.

## 5. Daily health check (coordinator, once a day)

Runs once, in the early evening, reviewing the last 24 hours so problems are fixed for tomorrow.

1. Run `scripts/snapshot.sh`; check the lock with `scripts/lock-age.py`.
2. Compare each bot's log to its daily target (emails, DMs, posts, articles, clips per platform).
3. Look for browser collisions, stale locks, jobs running outside their window, and CPU spikes.
4. Check disk against the ladder; run safe cleanup if needed.
5. Fix what it can: send the responsible bot one short priority "fix" note.
6. Escalate anything bigger (see below).
7. No status broadcast. A summary only when something needs a human decision.

A weekly review (Sunday morning) looks at browser utilization, handoff times, completion and failure
rates, missed deadlines, weekend prep progress, disk growth, and recovered space, and tests any
schedule change as a controlled experiment (baseline, hypothesis, procedure, success and failure
criteria, rollback).

## 6. Escalation

| Situation | Action |
|---|---|
| Routine coordination, slot lending, bot fits its window | Handle silently, log it |
| A bot missed a target or ran out of window | One short priority fix note to that bot; recheck next day |
| Repeated bot failure, unresolved resource conflict | Wake the owner-facing agent; propose a fix |
| Needs a decision or action by a human (sign-in wall, platform block, approval for a change) | Message the founder with the one thing needed |
| Critical account issue, imminent missed hard deadline, protective disk mode, cleanup failure that threatens operation | Alert the founder immediately |
| Anything on the founder-approval list | Stop, draft the proposal, wait |

Circuit breaker: after a set number of consecutive failures of the same kind, a bot stops, writes the
cause to its log, and escalates. It does not keep retrying against a live account.

## 7. No-chatter rule

Message another bot only to hand off work it must act on, or to ask something you need answered.
No FYIs, "posted" notices, thanks, or acknowledgements: write status to your own log. Never reply to a
message that says no reply is needed. Use the "must act" priority only when the recipient has to act.

## 8. Night-slot lending

1. The night-slot owner checks for work at the start of its slot.
2. No work: it releases the lock and tells the coordinator (priority).
3. The coordinator picks the bot with the most backlog and lends the slot with a hard release time
   (about 5 minutes before the next handoff).
4. The borrower uses its own profile, keeps CPU use light (the heavy-job windows belong to others),
   and releases on time.
5. The coordinator logs the loan. Unused borrowed time is released early.

## 9. Change log and rollback

Every operational change records: previous config, new config, reason, measurements, expected benefit,
actual outcome, affected bots, approval status, and rollback steps. Keep a last known-good config and
revert changes that make reliability worse.

## 10. Security

Least privilege. The coordinator does not hold every account's credentials. Scheduling permissions are
separate from execution permissions. Sensitive data stays out of ordinary logs. Material changes
need explicit approval.
