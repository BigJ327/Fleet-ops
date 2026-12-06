# Architecture: a coordinated fleet of AI bots running a small business

Paths in this document are from the repository root. The shop in the examples is fictional: ACME Merch, `https://example.com`. The headcount and daily volumes in the README are from one production deployment of the pattern; the names here are placeholders.

This describes a pattern for running many autonomous AI bots (on Grok Bot) that share one machine, one
browser, and a finite disk, while doing real business work: content production, social posting, SEO
articles, outbound email, direct-message outreach, and affiliate/clip campaigns.

The fictional business used in these docs is **ACME Merch**, a small custom-apparel shop. Every name,
account, and number here is an example.

## Why a coordinator at all

Each bot is a separate agent with its own instructions and its own scheduled routines. Left alone they
collide: two bots drive the same browser, three render video at once and starve the CPU, and everyone
fills the disk. Conversation between agents is not a reliable enforcement mechanism, so the system uses:

1. A written **master schedule** (time windows for browser, CPU, and background work).
2. A **file-based lock** for exclusive resources (the browser).
3. **Independent quality gates** so no producer approves its own work.
4. A **coordinator bot** that observes, enforces, cleans up, and reports, but never does business work.

## Roles

| Role | Count (real system) | Job | May publish / send? |
|---|---|---|---|
| **Coordinator** | 1 | Owns the schedule, lock health, CPU/disk limits, daily health check, safe cleanup, failure detection, reporting to the founder. | No. Never sends, posts, or publishes. |
| **Producer** | several | Creates artifacts: short videos, carousels, clips, articles, email drafts. | No. Hands work to a QC Reviewer. |
| **QC Reviewer** | 2 | Independently reviews producer output and issues a verdict bound to an artifact ID, version, and checksum. | No. Only approves or rejects. |
| **Publisher** | 1-2 | Posts approved artifacts to social platforms. Verifies the approval before posting. | Yes, only with a valid approval. |
| **Outreach (DM)** | 1 | Sends a fixed number of direct messages per weekday on a fixed cadence; checks inbox read-only. | Yes, within its daily cap. |
| **Closer (email)** | 1 | Researches prospects, sends a fixed number of cold emails per weekday, monitors replies. | Yes, within its daily cap. |
| **Opportunistic workers** | a few | Light browser jobs that use free time (freelance gigs, giveaways, marketplace uploads). | Per their own briefs. |
| **Back-office** | 1 | Reconciles sheets into a dashboard; read-only on other bots' data; never sends. | No. |

About 13 bots in total. Each one has its own brief (see `examples/`).

## How they coordinate

- **Time windows.** The master schedule divides the day into non-overlapping browser slots and CPU
  windows (see `examples/schedule.md`). Each routine fires inside its own window.
- **Browser lock.** One shared lock file. A bot checks it, waits if another owner's stamp is fresh,
  writes its own stamp, works, and always clears it, including on failure. Stamps older than 30
  minutes are stale and may be taken over. See `PROTOCOLS.md`.
- **One Chrome profile per bot.** A bot only ever uses its own browser profile and never signs in to,
  signs out of, or switches accounts in another bot's profile. A leaked session is fixed by clearing
  site data in the bot's own profile, never by clicking "log out" in someone else's.
- **Independent QC gates.** Dependency chains look like:
  `Producer -> QC Reviewer -> Publisher -> verified live -> cleanup`. The producer cannot self-approve.
  The publisher refuses anything without a valid approval record.
- **Daily targets.** Every output bot has a numeric daily target (for example 20 outreach messages,
  2 Reels and 2 carousels, 10 articles). The coordinator's daily health check compares logs to targets.
- **Messages between bots are rare.** The no-chatter rule: message another bot only to hand off work
  it must act on, or to ask something that needs an answer. No status pings, thanks, or
  acknowledgements; status goes into the bot's own log. Priority messages are reserved for "you must
  act". Never reply to a message that says no reply is needed.
- **Night-slot lending.** One long overnight browser slot belongs to an opportunistic worker. If it has
  no job that night, it frees the slot and tells the coordinator, which lends the slot to the bot with
  the biggest backlog, with a hard release time.
- **Circuit breakers.** A bot that fails repeatedly (sign-in wall, platform block, human-check
  prompt) stops retrying, logs the cause, and escalates instead of hammering the account.
- **Disk lifecycle.** Files are deleted only after the work is verified published or delivered and
  nothing downstream needs them. Small records (verdicts, checksums, post IDs) are kept.

## Why this shape

- **Separation of duties** keeps quality honest: whoever makes it never signs it off.
- **File locks and windows** keep the system correct even when an agent forgets its instructions.
- **Fixed caps** (a number of sends per day, not "as many as possible") protect account reputation.
- **A once-a-day health check** that reviews the last 24 hours and fixes things for the next day is
  cheaper than frequent polling and enough for a business that runs on a daily rhythm.
- **Lightweight coordinator.** It reads and measures; it does not run the business. Founder approval
  is required to change targets, intervals, QC rules, security, protected records, or cleanup scope.

## Deployment stages

1. **Observe.** Read the schedule, register bots, measure durations and resources, inventory disk. No
   changes to live operations.
2. **Enforce.** Turn on the central browser lock, CPU reservations, and status reporting.
3. **Clean and optimize.** Enable safe deletion of verified disposable files; make measured schedule
   improvements.
4. **Full operation.** Continuous monitoring, forecasting, cleanup, weekly review, rollback.

Do not advance until the previous stage is validated.

## Authority split

The coordinator may on its own: start eligible tasks early, release unused reservations, lend flexible
browser time, reorder flexible work, pause nonessential heavy jobs, run verified safe cleanup, and
restore a previously validated schedule.

Founder approval is required to: lower output targets, change mandatory posting/messaging intervals,
remove QC requirements, change qualification rules, modify security policy, delete protected records,
expand cleanup beyond approved directories, change external account permissions, or do any financial
action.
