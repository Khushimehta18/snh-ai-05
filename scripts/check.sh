#!/usr/bin/env bash
# Run every check locally, in the same order as CI. Run from the repository root.
# Needs: .venv with backend/requirements-dev.txt installed, and `npm ci` done in frontend/.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=.venv/bin/python
echo "== secrets scan"; python3 -I scripts/scan_secrets.py --history
echo "== phase manifest"; python3 -c "import json;json.load(open('docs/phases/phase-status.json'))"
echo "== gate script tests"; python3 -I -m unittest discover -s tests
echo "== backend lint"; .venv/bin/ruff check --config backend/pyproject.toml backend
echo "== backend types"; .venv/bin/mypy --config-file backend/pyproject.toml
echo "== backend tests"; $PY -W ignore -m unittest discover -s backend/tests -t .
echo "== frontend lint"; (cd frontend && npm run --silent lint)
echo "== frontend build"; (cd frontend && npm run --silent build)
echo "== frontend tests"; (cd frontend && npm run --silent test)
echo "all checks passed"
