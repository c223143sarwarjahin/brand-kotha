.PHONY: help dev dev-no-redis docker-up docker-down docker-logs api-dev web-dev db-migrate db-makemigrations seed create-admin test lint security codegen clean setup

# Python / venv helper (paths are relative to apps/api/ after cd)
PYTHON_BIN = $(shell if [ -f apps/api/.venv/bin/python3 ]; then echo ".venv/bin/python3"; else echo "python3"; fi)
UVICORN_BIN = $(shell if [ -f apps/api/.venv/bin/uvicorn ]; then echo ".venv/bin/uvicorn"; else echo "python3 -m uvicorn"; fi)
ALEMBIC_BIN = $(shell if [ -f apps/api/.venv/bin/alembic ]; then echo ".venv/bin/alembic"; else echo "alembic"; fi)

help:
	@echo "========================================================================"
	@echo " BrandKotha Developer Monorepo Commands (Team A)"
	@echo "========================================================================"
	@echo " setup             Bootstrap full environment (Python venv + pnpm install)"
	@echo " dev               Start local full stack (Postgres + Redis in Docker, Apps locally)"
	@echo " dev-no-redis      Start Postgres in Docker (WITHOUT Redis) and run Apps locally"
	@echo " docker-up         Start complete stack in Docker (Postgres, Redis, API, Web)"
	@echo " docker-down       Stop all Docker containers"
	@echo " docker-logs       Follow Docker container logs"
	@echo " api-dev           Run FastAPI backend standalone (http://localhost:8000)"
	@echo " web-dev           Run Next.js frontend standalone (http://localhost:3000)"
	@echo " db-migrate        Apply latest Alembic database migrations"
	@echo " db-makemigrations Create a new Alembic migration based on models"
	@echo " seed              Seed demo data (idempotent — safe to re-run)"
	@echo " create-admin      Create the first admin user (needs ADMIN_EMAIL/ADMIN_PASSWORD)"
	@echo " test              Run Pytest backend and frontend test suites"
	@echo " lint              Run Ruff (Python) and ESLint (Next.js)"
	@echo " codegen           Generate typed TypeScript API client from FastAPI OpenAPI"
	@echo " clean             Clean build artifacts, caches, and temp files"
	@echo "========================================================================"

setup:
	@bash scripts/setup.sh

# Start infra in Docker, run apps locally with hot-reloading
dev:
	@echo "Starting PostgreSQL 16, Redis 7, LocalStack S3 and Mailpit in Docker..."
	@docker compose -f docker/docker-compose.yml up -d postgres redis localstack mailpit
	@echo "Services ready. Starting Next.js (FastAPI can be run via 'make api-dev')..."
	@pnpm run dev

# Run when Redis is not needed / not installed locally — local-only: this
# disables the Redis-backed kill-switch path and must never describe a
# deployed environment.
dev-no-redis:
	@echo "Starting PostgreSQL 16 (WITHOUT Redis) in Docker..."
	@docker compose -f docker/docker-compose.yml up -d postgres
	@echo "Postgres ready. You can now run 'make api-dev' and 'make web-dev'."

# Full containerized stack
docker-up:
	@docker compose -f docker/docker-compose.yml up --build -d

docker-down:
	@docker compose -f docker/docker-compose.yml down

docker-logs:
	@docker compose -f docker/docker-compose.yml logs -f

# Standalone App Commands
api-dev:
	@cd apps/api && $(UVICORN_BIN) app.main:app --reload --host 0.0.0.0 --port 8000

web-dev:
	@pnpm --filter @brandkotha/web dev

# Database Migrations
db-migrate:
	@cd apps/api && $(ALEMBIC_BIN) upgrade head

db-makemigrations:
	@cd apps/api && $(ALEMBIC_BIN) revision --autogenerate -m "Auto migration"

seed:
	@echo "Seeding demo data (idempotent)..."
	@cd apps/api && uv run python -m app.db.seed

# Requires ADMIN_EMAIL and ADMIN_PASSWORD in the environment.
create-admin:
	@cd apps/api && uv run python -m app.db.create_admin

# Quality Assurance
test:
	@echo "Running backend Pytest suite..."
	@cd apps/api && uv run pytest --cov=app --cov-report=term-missing
	@echo "Running frontend typecheck..."
	@pnpm run typecheck

lint:
	@echo "Running Python Ruff (check + format) and mypy..."
	@cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app
	@echo "Running Frontend linter..."
	@pnpm run lint

security:
	@echo "Running bandit and pip-audit..."
	@cd apps/api && uv run bandit -q -r app && uv run pip-audit

codegen:
	@bash scripts/generate-client.sh

clean:
	@find . -type d -name "__pycache__" -exec rm -rf {} +
	@find . -type d -name ".pytest_cache" -exec rm -rf {} +
	@find . -type d -name ".ruff_cache" -exec rm -rf {} +
	@rm -rf apps/web/.next apps/web/out packages/*/dist
