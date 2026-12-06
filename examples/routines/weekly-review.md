# Example routine prompt: weekly schedule and bot review (Sunday, about 10:00)

Review the previous 7 days:

- Per bot: output vs target, completion rate, failures, retries, median and 90th-percentile duration.
- Browser: utilization, handoff durations per transition pair, collisions, stale locks.
- CPU and disk: peaks, growth per bot, space recovered by cleanup.
- Weekend readiness: progress toward next week's prepared outreach packages.

Decide: any flexible-block change within the approved limits can be made and logged. For anything that
changes a target, an interval, a QC rule, security, or cleanup scope, write a proposal and wait for
approval. Test each change as an experiment with a baseline, a success criterion, and a rollback.
Send the founder one short report only if something needs a decision.
