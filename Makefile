PYTHON ?= python3

.PHONY: test test-python test-config

test: test-python test-config

test-python:
	$(PYTHON) -m unittest discover -s tests -v

test-config:
	$(PYTHON) -m json.tool leratultime/models.json >/dev/null
	$(PYTHON) -m json.tool opencode.jsonc >/dev/null
