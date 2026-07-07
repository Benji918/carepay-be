.PHONY: all install format lint test run deploy help migrate-init init-db migrate upgrade celery-worker celery-beat celery

PY_FILES := $(shell git ls-files '*.py')
AERICH := uv run aerich
PYTHON := uv run python
UVICORN := uv run uvicorn

all: help

install:
	@echo "Installing project dependencies (incl. dev tools)..."
	@uv sync --all-groups
	@uv run pre-commit install

format:
	@echo "Applying Ruff import sorting and style formatting..."
	@uv run ruff check --select I --fix .
	@uv run ruff format .

lint:
	@echo "Linting Python files..."
	@uv run ruff check .

lint-fix:
	@echo "Fixing lint errors..."
	@uv run ruff check . --fix


test:
	@uv run pytest tests/ --tb=short -v

run:
	$(UVICORN) main:app --reload --host 127.0.0.1 --port 8000

celery-worker:
	uv run celery -A app.workers.celery_worker worker --loglevel=info -Q celery,reconciliation,default

celery-beat:
	uv run celery -A app.workers.celery_worker beat --loglevel=info

celery:
	uv run celery -A app.workers.celery_worker worker --beat --loglevel=info -Q celery,reconciliation,default

heads:
	$(AERICH) heads

history:
	$(AERICH) history

migrate-init:
	$(AERICH) init -t app.core.database.TORTOISE_ORM

init-db:
	$(AERICH) init-db

migrate:
	@read -p "Enter migration message: " msg; \
	safe_name=$$(echo "$$msg" | tr ' ' '_' | tr '/' '-'); \
	$(AERICH) migrate --name "$$safe_name"

upgrade:
	$(AERICH) upgrade

downgrade:
	$(AERICH) downgrade


help:
	@echo "Waybl Makefile"
	@echo "----------------------"
	@echo "Available commands:"
	@echo "  install       - Install dependencies"
	@echo "  format        - Format Python code"
	@echo "  lint          - Lint Python code"
	@echo "  run           - Run the application"
	@echo "  migrate-init  - Initialize database (Aerich)"
	@echo "  init-db       - Initialize database"
	@echo "  migrate       - Create a new migration"
	@echo "  upgrade       - Apply migrations"
	@echo "  downgrade     - Rollback last migration"
	@echo "  celery-worker - Run Celery worker"
	@echo "  celery-beat   - Run Celery Beat scheduler"
	@echo "  celery        - Run Celery worker + Beat together"
	@echo "  help          - Show this help message"
