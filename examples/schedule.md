# Example master schedule (generic)

`examples/acme-merch.fleet.json` is the machine-checked copy of the windows below. `scripts/validate-fleet.py` rejects overlapping exclusive windows. The nested "flexible" period in the weekday table is flattened there into the slices that actually take the lock.

All times are in one fixed local time zone (the example uses `America/Los_Angeles`). This file is
documentation; it does not start routines or enforce locks by itself. Roles replace real bot names.
Slot lengths are examples.

## Shared browser lock

One lock file (`browser-lock.txt`). If another owner's stamp is under 30 minutes old, wait (recheck every
minute, up to 15 minutes). Write your stamp, work, clear it when done, including on failure. Each bot uses
only its own browser profile. Handoff gap between browser-owning bots: 5 minutes, shortened only after
measured, successful testing.

## Weekday browser schedule

| Time | Activity |
|---|---|
| 04:15-05:10 | Opportunistic Worker A (release by 05:10) |
| 05:15-08:15 | Clip Publisher, morning (30-minute slot per account, accounts 1-5) |
| 08:15-08:20 | Handoff |
| 08:20-09:00 | Social Publisher round 1 (carousel at 08:20, Reel at 08:40) |
| 09:00-09:05 | Handoff / DM Outreach sign-in check (folded into the first DM fire) |
| 09:05-11:05 | DM Outreach (20 DMs, one every 5 minutes) |
| 11:05-11:10 | Handoff |
| 11:10-11:50 | Social Publisher round 2 (carousel 11:10, Reel 11:30) |
| 11:50-14:40 | Flexible browser window (Social safety check at 12:00; monthly sweep job by request; Opportunistic Worker A 12:05-14:05) |
| 14:10-14:35 | DM Outreach end-of-day inbox check (read-only; fallback 21:15) |
| 14:40-14:45 | Handoff |
| 14:45-17:45 | Clip Publisher, afternoon |
| 17:45-18:15 | Clip Publisher recovery (owed posts) |
| 18:15-21:15 | Clip Publisher, evening |
| 21:15-21:40 | DM Outreach inbox-check fallback (only if the afternoon pass was missed) |
| 21:45-21:55 | Content Marketer: business-listing cover photos (short, own profile) |
| 21:55-22:00 | Handoff |
| 22:00-22:45 | Giveaway Worker |
| 22:45-22:50 | Handoff |
| 22:50-02:50 | Night slot owner (Opportunistic Worker B). Check for work at 22:50: if yes, hold the slot (release by 02:45); if no, release and tell the Coordinator, who lends the slot to the bot with the most backlog |
| 02:50-02:55 | Handoff |
| 02:55-04:10 | Business-listing posts (Content Marketer: one session around 03:00 posts the day's batch; a single retry at about 03:40 only if the first run was skipped by the memory gate) |
| 04:10-04:15 | Handoff |

## Weekend browser schedule

Same as weekdays except: Opportunistic Worker A may hold 08:20-14:40 (a business bot that needs the
browser posts a request and the worker yields at its next checkpoint); 21:15-21:55 is flexible
research/prep time.

## CPU schedule

| Time | Assignment |
|---|---|
| 22:00-01:00 | Clip Producer (exclusive heavy job) |
| 01:00-05:30 | Clip QC Reviewer (exclusive heavy; a mandatory sweep near 04:00) |
| 05:30-22:00 | Business production and QC (video rendering, OCR, etc.). One heavy job at a time unless measured capacity safely supports more |
| 12:00-16:00 (shared, daily) | Clip Producer afternoon work plus a Clip QC fix round, as background jobs: `nice -n 19` and `ionice -c3`, at most one render/transcription job at a time, pause new jobs when available memory is under 3 GiB or load is above 12, business QC/rendering always has priority. Checkpoint by 16:00 |

Overnight memory note: when the host reclaims idle memory (balloon driver), "available" memory looks
low at night. For the overnight business-listing slot the gate is "available memory at least 1.5 GiB and
1-minute load under 8", not the general 3 GiB rule.

## Per-bot daily rules (generic)

| Role | Rule |
|---|---|
| Email Closer | Exactly 20 emails per weekday. Sent as small batches every ~40 minutes between 07:00 and 13:20, plus two recovery fires until 15:40; reply monitor around 16:00; circuit breaker on repeated failure; weekend prospecting builds the next week's 100-125 ready packages; weekly summary Saturday morning; audit Sunday night |
| Content Marketer | 10 articles per day through an API (no browser) early morning; evening prep (drafts, covers, 10 short listing summaries); listing posts in the night slot |
| Social Publisher | Weekdays: 2 carousels + 2 Reels. Reels need a valid QC approval at least 2 hours before their slot |
| DM Outreach | Weekdays: 20 DMs, one every 5 minutes in its slot |
| Video Producer | Heavy renders only 05:30-22:00, one at a time; a watchdog checks and queues work a few times a day (no browser) |
| QC Reviewer (business) | Reviews and a scratch cleanup around 21:00; heavy work only 05:30-22:00; no browser |
| Clip Producer | Production 22:00-01:00; 3 posts per account per platform per day across 5 accounts (15 per platform); evening report 21:15 |
| Clip QC Reviewer | Reviews 01:00-05:30; afternoon fix round in the shared window |
| Back-office | Weekday morning sheet reconcile (10-20 min, API only); writes only its own dashboard |
| Coordinator | Daily health check at about 19:00 (reviews the last 24 hours); weekly review Sunday morning; monthly browser-cache cleanup |

## Posting rule for multi-account publishers

Each account gets its own 30-minute browser slot. Keep at least two hours between posts to the same
account. When an account is retired, its slot is freed for recovery work rather than reassigned.

## Changing the schedule

Edit by the coordinator within flexible blocks. Every change is logged with: previous config, new
config, reason, measurements, expected benefit, approval status, and rollback instructions.

## Checked windows

These ranges are the exclusive slices in `examples/acme-merch.fleet.json`. A range that ends when the next one starts does not overlap: the end minute is free. The weekday flexible block (11:50-14:40 in the table above) is the safety check, the midday opportunistic slice, and the inbox check, with gaps between them. Handoff gaps are not windows.

| Days | Range | Duty |
|---|---|---|
| all | 04:15-05:10 | Opportunistic Worker A |
| all | 05:15-08:15 | Clip Publisher, morning |
| weekday | 08:20-09:00 | Social Publisher round 1 |
| weekday | 09:05-11:05 | DM Outreach |
| weekday | 11:10-11:50 | Social Publisher round 2 |
| weekday | 11:50-12:05 | Social Publisher safety check |
| weekday | 12:05-14:05 | Opportunistic Worker A, midday |
| weekday | 14:10-14:35 | DM Outreach inbox check |
| all | 14:45-17:45 | Clip Publisher, afternoon |
| all | 17:45-18:15 | Clip Publisher recovery |
| all | 18:15-21:15 | Clip Publisher, evening |
| weekday | 21:15-21:40 | DM Outreach inbox fallback (only if the afternoon pass was missed) |
| weekday | 21:45-21:55 | Content Marketer cover photos |
| all | 22:00-22:45 | Giveaway duty, run by Opportunistic Worker B |
| all | 22:50-02:50 | Night slot |
| all | 02:55-04:10 | Business-listing posts |
| weekend | 08:20-14:40 | Opportunistic Worker A holds the block weekday bots use |
| weekend | 21:15-21:55 | Flexible research and prep |
| all | 22:00-01:00 | Clip Producer CPU, exclusive |
| all | 01:00-05:30 | Clip QC Reviewer CPU, exclusive |
| all | 05:30-22:00 | Business production and QC CPU, shared, one heavy job at a time |
| all | 12:00-16:00 | Afternoon clip background CPU, shared, low priority |
