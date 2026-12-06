PYTHON ?= python3

.PHONY: test demo validate scan

test:
	$(PYTHON) -m pytest -q

demo:
	$(PYTHON) scripts/simulate-lock.py

validate:
	$(PYTHON) scripts/validate-fleet.py examples/acme-merch.fleet.json

scan:
	gitleaks detect --source . --redact --config .gitleaks.toml
