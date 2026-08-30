#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
echo "Backend:  cd $ROOT/dashboard/backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
echo "Frontend: cd $ROOT/dashboard/frontend && npm run dev -- --host 0.0.0.0"
