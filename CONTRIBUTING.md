# Contributing

The useful change is a rule you can check, or a doc that makes an existing rule easier to adapt. A new role that only exists in prose will drift from the fleet file.

## Before you open a change

1. `python3 -m pip install -r requirements-dev.txt`
2. `python3 -m pytest -q`
3. `python3 scripts/validate-fleet.py examples/acme-merch.fleet.json`
4. If you have [gitleaks](https://github.com/gitleaks/gitleaks) installed: `gitleaks detect --source . --redact --config .gitleaks.toml`

CI runs the tests and the same secret scan.

## Keep it generic

The example business is ACME Merch. The example site is `https://example.com`. Do not add real names, addresses, account handles, customer lists, logs from a live fleet, screenshots of a logged-in session, or credentials. A verdict checksum in an example has to be the hash of a file that is also in the repo.

`scripts/lock-age.py` and `scripts/snapshot.sh` take their paths from the environment. Do not hard-code a machine path.

## What belongs where

- A rule every bot follows goes in `docs/protocols.md`.
- If a program can enforce that rule, add the check under `fleetops/` and a test.
- A duty a person would paste into an agent goes in `examples/briefs/` or `examples/routines/`.
- Windows and targets go in `examples/acme-merch.fleet.json`. If you change a clock time, change `examples/schedule.md` so the same `HH:MM-HH:MM` range appears there.

The coordinator does not send, publish, or browse. A publisher does not post without a matching approval record. A sender has an exact cap. Those three are checked on purpose. Weakening them in the example is a protocol change and needs a paragraph in `docs/protocols.md` that says why.

## License

Contributions are under the MIT license in `LICENSE`.
