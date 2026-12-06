# Security

This repository is an operating pattern and a few local scripts. It does not ship account credentials, and the example fleet file rejects a site URL that embeds a username or password.

## What the tools will not do

- `scripts/snapshot.sh` reads disk, load, memory, and the lock file. It does not change them.
- `scripts/lock-age.py` only reads the lock file.
- Nothing in this repository deletes files. `fleetops.disk.deletion_allowed` is a predicate. A deleter belongs in your own allowlist, after you have watched it on real paths.
- The v1 lock is a cooperative stamp. A process that ignores the checker can overwrite the file. It is not a security boundary against a hostile program. The v2 lease in `docs/protocols.md` is the stronger shape.

## Reporting a problem

If you find a credential, a personal identifier, or a script that writes outside the directory it was given, contact the repository owner privately. Do not open a public issue that contains the secret itself.

Do not send the coordinator your account passwords. Scheduling permission and the permission to post are different, and the coordinator holds neither.
