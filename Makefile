PYTHON ?= python3
CONFIG ?= config.toml

.PHONY: setup dry-run run leaderboard test

setup:
	$(PYTHON) experiment.py setup

dry-run:
	$(PYTHON) experiment.py dry-run --config $(CONFIG)

run:
	$(PYTHON) experiment.py run --config $(CONFIG)

leaderboard:
	$(PYTHON) experiment.py leaderboard

test:
	$(PYTHON) experiment.py test
