.PHONY: setup load load-all sample quality queries benchmark lint test smoke clean

PYTHON ?= python

setup:
	$(PYTHON) scripts/setup.py

load:
	$(PYTHON) scripts/load.py --ano $(ANO)

load-all:
	$(PYTHON) scripts/load.py --todos

sample:
	$(PYTHON) scripts/sample.py

quality:
	$(PYTHON) scripts/quality.py

queries:
	$(PYTHON) scripts/run_queries.py

benchmark:
	$(PYTHON) scripts/benchmark.py

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

test:
	$(PYTHON) -m pytest

smoke:
	$(PYTHON) scripts/setup.py --drop
	$(PYTHON) scripts/load.py --todos
	$(PYTHON) scripts/quality.py --limiar-cobertura 100
	$(PYTHON) scripts/run_queries.py --saida /tmp/results-smoke
