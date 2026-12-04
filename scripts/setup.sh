#!/usr/bin/env bash
set -e

echo "========================================================================"
echo " BrandKotha Developer Environment Bootstrap"
echo "========================================================================"

# 1. Environment template check
if [ ! -f .env ]; then
  echo "--> Creating .env from .env.example..."
  cp .env.example .env
fi

# 2. uv presence check
if ! command -v uv >/dev/null 2>&1; then
  echo "ERROR: 'uv' is not installed. Install it first: https://docs.astral.sh/uv/"
  exit 1
fi

# 3. Python 3.12 toolchain + venv — `requires-python = ">=3.12,<3.13"` in
#    pyproject.toml is pinned deliberately: the only Python on most dev
#    machines today is 3.14+, on which `passlib` and several wheels break.
#    `uv python install 3.12` fetches an isolated interpreter without
#    touching the system Python.
echo "--> Ensuring Python 3.12 is available via uv..."
uv python install 3.12

echo "--> Syncing backend dependencies (apps/api/.venv) from the committed lockfile..."
(cd apps/api && uv sync --frozen)

INTERPRETER_VERSION=$(apps/api/.venv/bin/python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
if [ "$INTERPRETER_VERSION" != "3.12" ]; then
  echo "ERROR: apps/api/.venv is Python $INTERPRETER_VERSION, expected 3.12. Delete apps/api/.venv and re-run."
  exit 1
fi
echo "--> Confirmed apps/api/.venv runs Python $INTERPRETER_VERSION."

# 4. Node / pnpm Dependencies Check
echo "--> Installing pnpm workspace packages..."
pnpm install

echo "========================================================================"
echo " Setup complete! Run 'make dev' to start the full stack."
echo "========================================================================"
