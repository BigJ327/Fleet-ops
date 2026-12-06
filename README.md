# Fleet Ops

About thirteen AI agents share one computer, one browser, and a finite disk, and they still produce a business's daily posts, articles, emails, and direct messages.

Fleet Ops is the operating pattern for that setup on Grok Bot, where each agent has its own instructions, its own browser profile, and its own scheduled routines. Enforcement is a lock file, a master schedule, and an approval record. The agents do the work. A coordinator measures it once a day.

The shop in these files is a placeholder, **ACME Merch** (`https://example.com`). The headcount and the daily volumes are from one production deployment of this pattern.

## The problem

Put a dozen agents on one host and three things break first.

They open the same browser. Two of them render video at once and the machine stalls. Scratch files from posts that already went live fill the disk. Asking the agents to coordinate in chat does not hold up: a prompt is forgotten, a status ping wakes a bot that had nothing to do, and a producer that approves its own work will approve it.

The production fleet this pattern ran was about 13 bots: one coordinator, producers, two QC reviewers, publishers, an outreach bot, an email closer, and a few opportunistic workers. One shared browser. Fixed daily output. Disk kept under about 85-90% by deleting only files that were already verified live.

## How it holds together

Five rules do almost all of the work.

1. **Time windows.** The day is cut into browser slots and CPU windows. A routine fires inside its own window. `examples/schedule.md` is the human version. `examples/acme-merch.fleet.json` is the same plan in a file the validator can reject if two exclusive windows overlap.
2. **One browser lock.** A bot reads `scripts/lock-age.py`, waits if the stamp is fresh, writes its own stamp, works in its own browser profile, and clears the file when it finishes, including on failure. A stamp older than 30 minutes is stale and may be taken. Age of exactly 30 minutes is still held.
3. **QC is a record, bound to the bytes.** The producer never approves its own work. The reviewer writes `{artifact id, version, sha256}`. The publisher posts only when that record matches the file it is about to upload. One changed byte voids the approval. `scripts/qc-check.py` is that check.
4. **Caps are numbers.** 20 emails means 20. 20 direct messages means 20. Every send has an idempotent task id, checked before a retry, so a crash cannot double-send.
5. **The coordinator is light.** Once a day it compares logs to targets, reads the lock, and reads the disk. It can lend a free slot and clean an allowlisted scratch directory. It does not send, post, or publish. Lowering a target, weakening QC, or widening cleanup waits for a person.

Messages between bots follow the same idea. A message exists to hand off work the other bot must act on, or to ask something that needs an answer. Status goes in the sender's own log. A reviewer does not ping a publisher to say "approved"; the publisher reads the record.

## Architecture

```mermaid
flowchart TB
  founder[Founder]
  coord[Coordinator]
  founder -->|approves rule changes| coord
  subgraph host [One machine]
    lock[Browser lock]
    cpu[CPU windows]
    disk[Disk ladder]
  end
  prod[Producers]
  qc[QC reviewers]
  record[Approval record]
  pub[Publishers]
  outbound[Outreach and email]
  opp[Opportunistic workers]
  coord --> lock
  coord --> cpu
  coord --> disk
  prod -->|"handoff: id, version, checksum"| qc
  qc --> record
  record --> pub
  pub --> lock
  outbound -->|fixed daily cap| lock
  opp -->|borrow a free night slot| lock
  pub -->|verified live, then delete scratch media| disk
```

One reel, from render to deletion. The reviewer writes a record. The publisher reads the record.

```mermaid
sequenceDiagram
  participant Producer
  participant QC as QC Reviewer
  participant Record as Approval record
  participant Publisher
  participant Lock as Browser lock
  Producer->>QC: id, version, checksum
  QC->>Record: verdict bound to those three
  Publisher->>Record: read before posting
  Publisher->>Lock: acquire
  Publisher->>Publisher: post only if the file matches
  Publisher->>Lock: release
```

The long version is [docs/architecture.md](docs/architecture.md). The rules are [docs/protocols.md](docs/protocols.md). Role text you can paste into an agent is under [examples/briefs](examples/briefs). Scheduled prompts are under [examples/routines](examples/routines).

Deployment is four stages, and you do not skip ahead: observe, enforce the lock, clean up verified scratch files, then run with a weekly review and a rollback for every schedule change. The coordinator may lend time and pause nonessential heavy jobs on its own. Changing targets, intervals, QC, security, protected records, cleanup scope, account permissions, or anything financial waits for the founder.

## Scale

Measured on one production deployment:

| | |
|---|---|
| Bots on one machine | about 13 |
| Shared browsers | 1 |
| Weekday cold emails | 20, on a fixed cadence |
| Weekday direct messages | 20, one every 5 minutes |
| Social | 2 Reels and 2 carousels a day, QC'd at least 2 hours before the slot |
| SEO | 10 articles a day, plus 10 short listing posts |
| Clips | 5 accounts, 3 posts per account per platform per day (15 per platform) |
| Night browser slot | lent to the bot with the largest backlog when the owner has no job |
| Disk | kept under about 85-90% by deleting verified scratch files |

The disk ladder the coordinator actually follows is stricter than that outcome. Under 65% is normal. 65–79% cleans more often. 80–89% prioritizes verified disposable files. 90–94% pauses nonessential storage-heavy work. 95% and above is protective mode: stop new rendering, keep active work, clean only verified files, alert a person. A bot that usually writes 8 GB of temp files and suddenly writes 20 GB gets a look even when free space remains. `fleetops.disk` encodes both checks.

## Quick start

Requires Python 3.11+ and, for the health snapshot, Linux with GNU `df` and `/proc`.

```bash
python3 scripts/lock-age.py --now "2026-06-01 09:10" -s "Content Producer 2026-06-01 09:00"
# held Content Producer 10m (stamp 2026-06-01 09:00)

python3 scripts/qc-check.py \
  examples/verdict.example.json reel-city-tee-014 3 \
  examples/artifacts/reel-city-tee-014.txt
# approved

python3 scripts/validate-fleet.py examples/acme-merch.fleet.json
# ok examples/acme-merch.fleet.json

python3 scripts/simulate-lock.py
```

The simulator is a virtual clock and a temp lock file. It does not open a browser. This is the run:

```text
v1 browser lock  stale after 30 minutes
timezone America/Los_Angeles

06-01 09:00  acquire   Content Producer        ok        held Content Producer 0m (stamp 2026-06-01 09:00)
06-01 09:10  acquire   Social Publisher        denied    held by Content Producer for 10m
06-01 09:12  release   Content Producer        ok        free
06-01 09:12  acquire   Social Publisher        ok        held Social Publisher 0m (stamp 2026-06-01 09:12)
06-01 09:20  crash     Social Publisher        left      held Social Publisher 8m (stamp 2026-06-01 09:12)
06-01 09:42  acquire   QC Reviewer             denied    held by Social Publisher for 30m
06-01 09:43  acquire   QC Reviewer             ok        held QC Reviewer 0m (stamp 2026-06-01 09:43)
06-01 09:50  release   QC Reviewer             ok        free

A stamp is stale only when its age is older than 30 minutes. Age 30 is still held.
Social Publisher stopped at 09:20 without releasing. QC Reviewer took the lock at 09:43.

Night slot. Opportunistic Worker B has no job at 22:50 and does not take the lock.
Backlog: clip-producer 6, content-producer 2, social-publisher 0.
Lent to clip-producer. Hard release 02:45.

06-01 22:51  acquire   Clip Producer           ok        held Clip Producer 0m (stamp 2026-06-01 22:51)
06-02 02:45  release   Clip Producer           ok        free
```

A tampered file fails the gate. Append one byte and `qc-check.py` prints `checksum differs` and exits 1.

The daily health check starts with a read-only snapshot. It prints one JSON object and appends the same line to `$COORD_DIR/state/health.jsonl`. It does not touch the lock file.

```bash
COORD_DIR=/tmp/fleet-coord LOCK_FILE=/tmp/fleet-lock.txt DISK_PATH=/ \
  bash scripts/snapshot.sh
```

Paths come from the environment. See `examples/config.example.env`.

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
```

## Layout

```text
docs/             architecture and the protocol rulebook
examples/         fleet file, schedule, briefs, routine prompts, one sample verdict
examples/briefs/  paste one file into that agent's instructions
examples/routines/  daily health check, weekly review, monthly cache cleanup, night-slot lending
fleetops/         QC gate, disk ladder, CPU admission, lock simulator, fleet validator
scripts/          lock-age.py, snapshot.sh, qc-check.py, validate-fleet.py, simulate-lock.py
tests/            pytest, including a placeholder scan
```

`fleetops` is importable. The two coordinator scripts also run on their own, with no install, which is how a bot should call them.

## Adapt it

1. Copy `examples/acme-merch.fleet.json`. Set the name, the IANA timezone, and `https://example.com` to your own public site. Delete duties you do not run.
2. Set targets and windows. `python3 scripts/validate-fleet.py YOUR-FLEET.json` has to pass: exclusive windows do not overlap (including across midnight), every publisher requires QC, every sender has an exact cap, and the coordinator cannot send, publish, or browse.
3. Copy the briefs and routines into each agent. Keep the numeric targets in the brief identical to the fleet file.
4. Export `LOCK_FILE`, `LOCK_TZ`, `STALE_MIN`, `COORD_DIR`, and `DISK_PATH`. One Chrome profile per bot. A bot never signs in, signs out, or switches accounts in another bot's profile.
5. **Stage 1 is observe.** Run `snapshot.sh` and `lock-age.py` on the real host. Change nothing about live posting until the picture matches the schedule.
6. Turn on the lock. Then allow deletion only where `fleetops.disk.deletion_allowed` would say yes, inside directories you have listed. Then change the schedule as an experiment: baseline, hypothesis, success criterion, rollback.

In this example, articles and listing posts use the same approval binding as Reels. The giveaway window is a duty of Opportunistic Worker B, and that bot does not publish. If a duty starts posting, set `may_publish` and `requires_qc_approval` together. The validator rejects one without the other.

## Limits

The v1 lock is a cooperative stamp. The write is an atomic rename, so a reader never sees a half-written line, and a process that ignores the checker can still overwrite the file. [docs/protocols.md](docs/protocols.md) describes a v2 lease (exclusive create, fencing counter, heartbeat) for when that matters.

`snapshot.sh` is Linux-specific. The rest of the checks are pure Python.

This repository does not delete files. Browser-cache cleanup in `examples/routines/monthly-cache-cleanup.md` is a prompt for a closed profile's cache directories, and it skips cookies and login data. Ship a deleter only after you have watched it on an allowlist.

## License

[MIT](LICENSE). See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
