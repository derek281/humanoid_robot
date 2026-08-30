#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC="$ROOT/simulation/mujoco"
DST="$ROOT/dashboard/frontend/public/mujoco"
mkdir -p "$DST"
rsync -a --delete "$SRC/" "$DST/"
echo "MuJoCo browser assets synchronized: $SRC -> $DST"
