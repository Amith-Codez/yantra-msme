.PHONY: install lint type test check-py check-js check run

PYTHON := .venv/bin/python
RUFF := .venv/bin/ruff
MYPY := .venv/bin/mypy
PYTEST := .venv/bin/pytest
UVICORN := .venv/bin/uvicorn

install:
	uv venv --python 3.12 .venv
	uv pip install --python $(PYTHON) -r requirements-dev.txt

lint:
	$(RUFF) check app tests
	$(RUFF) format --check app tests

type:
	$(MYPY) app tests

test:
	$(PYTEST) --cov=app --cov-report=term-missing --cov-fail-under=95

check-py: lint type test

check-js:
	npm test
	npm run lint

check: check-py check-js

run:
	$(UVICORN) app.main:app --reload
