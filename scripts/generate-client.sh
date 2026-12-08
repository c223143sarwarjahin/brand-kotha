#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "--> Exporting FastAPI OpenAPI specification..."
(
  cd "$REPO_ROOT/apps/api"
  uv run python -c "
import json
from app.main import app
with open('../../packages/api-client/openapi.json', 'w') as f:
    json.dump(app.openapi(), f, indent=2)
"
)

echo "--> Generating TypeScript schema (schema.d.ts) from OpenAPI..."
(cd "$REPO_ROOT/packages/api-client" && pnpm run generate)

echo "--> Type-checking the generated client..."
(cd "$REPO_ROOT/packages/api-client" && pnpm run typecheck)

echo "--> API Client generation completed successfully!"
