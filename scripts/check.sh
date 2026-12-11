#!/usr/bin/env bash
# One command before every commit: skill validation, tests, template sync.
#   bash scripts/check.sh
# Dev tools: pip install -r requirements-dev.txt
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"

echo "== validate skills"
"$PY" scripts/validate_skills.py
echo "== pytest"
"$PY" -m pytest -q
echo "== methodology/templates in sync with skills/*/templates"
"$PY" scripts/sync_templates.py --check
echo "== all checks passed"
