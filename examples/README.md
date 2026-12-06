# Examples

Placeholders only. The shop is ACME Merch and the site is `https://example.com`.

| Path | What it is |
|---|---|
| `acme-merch.fleet.json` | Roles, targets, windows, lock, QC, disk ladder, CPU gates. Check it with `scripts/validate-fleet.py`. |
| `config.example.env` | Environment variables for `scripts/lock-age.py` and `scripts/snapshot.sh`. |
| `schedule.md` | The same day, written out for a human. |
| `verdict.example.json` | One QC record. It matches `artifacts/reel-city-tee-014.txt`. |
| `briefs/` | Instructions for each role. Paste one into that agent's brief. |
| `routines/` | Scheduled prompts for the coordinator and the night-slot owner. |

A brief is a job description, not a program. The publisher still has to run the checksum check. The coordinator still has to read the lock file. Chat between agents is not how those rules are enforced.
