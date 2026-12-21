.PHONY: setup ingest run test lint eval clean help

PYTHON ?= python

help:
	@echo "Available Makefile targets:"
	@echo "  make setup   - Install dependencies in environment"
	@echo "  make ingest  - Seed database and index policy docs into ChromaDB"
	@echo "  make run     - Run interactive Helpdesk CLI"
	@echo "  make test    - Run pytest test suite"
	@echo "  make eval    - Run 10-question evaluation benchmark and update results.md"
	@echo "  make lint    - Run ruff code linter"
	@echo "  make clean   - Remove cache, temporary databases, and chroma files"

setup:
	$(PYTHON) -m pip install -e .
	$(PYTHON) -m pip install pytest ruff

ingest:
	$(PYTHON) -m db.seed
	$(PYTHON) -m src.helpdesk.rag.ingest

run:
	$(PYTHON) cli.py --company samy_web_technologies --user E102 --role employee

test:
	pytest -v

eval:
	$(PYTHON) -m tests.run_eval

lint:
	ruff check .

clean:
	rm -rf __pycache__ .pytest_cache .ruff_cache chroma_db db/*.db
