#!/usr/bin/env bash
#
# Layer 09-10.60E.26D.5
# Automated fail-closed Dashboard calibration UI guard patch
#
# What this script DOES:
#   - finds RuntimeCalibrationPanel.tsx
#   - makes a timestamped source backup
#   - preserves the existing sessionStorage session-id persistence
#   - injects a fail-closed Start Session guard: runtime mode must be IDLE
#   - injects a fail-closed applyStep guard: runtime status must be READY
#   - builds the frontend
#   - restores the source automatically if the frontend build fails
#   - reports the currently served Vite asset if port 4173 is reachable
#
# What this script DOES NOT do:
#   - does not stop/kill any process
#   - does not end/start a calibration session
#   - does not send a trajectory
#   - does not send ENCOS set-zero
#   - does not send CAN commands
#   - does not bypass JOINT_LIMIT_NOT_OK
#
# Optional override:
#   HUMANOID_ROOT=/some/path/humanoid_robot ./layer09_10_60E_26D5_apply_ui_guards.sh
#

ROOT="${HUMANOID_ROOT:-$HOME/robot_project/humanoid_robot}"
FRONTEND="$ROOT/dashboard/frontend"
SRCROOT="$FRONTEND/src"
BACKEND_STATUS_URL="http://127.0.0.1:8000/api/calibration/runtime/status"
SESSION_KEY="humanoid.calibration.runtime.session.v1"
STAMP="$(date +%Y%m%d_%H%M%S)"

echo
echo "============================================================"
echo " LAYER 09-10.60E.26D.5 — AUTOMATED UI GUARD PATCH"
echo "============================================================"
echo
echo "ROOT=$ROOT"
echo "FRONTEND=$FRONTEND"

if [ ! -d "$FRONTEND" ]; then
  echo
  echo "ERROR: frontend directory not found:"
  echo "  $FRONTEND"
  echo
  echo "No file changed."
  exit 1
fi

if [ ! -d "$SRCROOT" ]; then
  echo
  echo "ERROR: frontend src directory not found:"
  echo "  $SRCROOT"
  echo
  echo "No file changed."
  exit 1
fi

echo
echo "===== 01. READ-ONLY RUNTIME PRECHECK ====="

RUNTIME_JSON="$(curl -sS --max-time 3 "$BACKEND_STATUS_URL" 2>/dev/null)"

if [ -n "$RUNTIME_JSON" ]; then
  printf '%s\n' "$RUNTIME_JSON" | python3 -m json.tool 2>/dev/null || printf '%s\n' "$RUNTIME_JSON"

  printf '%s\n' "$RUNTIME_JSON" | python3 -c '
import json, sys
try:
    body = json.load(sys.stdin)
    status = body.get("response", {}).get("status", {})
    mode = str(status.get("mode", "UNKNOWN"))
    runtime_active = status.get("runtime_active", None)
    runtime_status = str(status.get("status", "UNKNOWN"))
    selected_joint = str(status.get("selected_joint", ""))
    print()
    print("RUNTIME_MODE=" + mode)
    print("RUNTIME_ACTIVE=" + str(runtime_active))
    print("RUNTIME_STATUS=" + runtime_status)
    print("SELECTED_JOINT=" + selected_joint)
    if mode != "IDLE":
        print()
        print("NOTE: Runtime is not IDLE.")
        print("      The source patch may still be applied safely,")
        print("      but refresh-persistence qualification must NOT start")
        print("      until the existing session is ended normally.")
except Exception as exc:
    print("RUNTIME_PRECHECK_PARSE=CHECK")
    print(str(exc))
'
else
  echo "RUNTIME_PRECHECK=UNAVAILABLE"
  echo "Backend status endpoint is not reachable."
  echo "This does not block a source-only patch."
fi

echo
echo "===== 02. LOCATE RUNTIME CALIBRATION PANEL ====="

PANEL="$(
  find "$SRCROOT" -type f \
    \( -name 'RuntimeCalibrationPanel.tsx' \
       -o -name 'RuntimeCalibrationPanel.ts' \
       -o -name 'RuntimeCalibrationPanel.jsx' \
       -o -name 'RuntimeCalibrationPanel.js' \) \
    -print 2>/dev/null | head -1
)"

if [ -z "$PANEL" ]; then
  PANEL="$(
    grep -RIl \
      --include='*.tsx' \
      --include='*.ts' \
      --include='*.jsx' \
      --include='*.js' \
      'humanoid.calibration.runtime.session.v1' \
      "$SRCROOT" 2>/dev/null | head -1
  )"
fi

if [ -z "$PANEL" ] || [ ! -f "$PANEL" ]; then
  echo "ERROR: RuntimeCalibrationPanel source could not be found."
  echo "No file changed."
  exit 2
fi

echo "PANEL=$PANEL"

echo
echo "===== 03. VERIFY EXISTING 26D.3 SESSION PERSISTENCE ====="

if grep -Fq "$SESSION_KEY" "$PANEL"; then
  echo "SESSION_STORAGE_KEY=PASS"
else
  echo "SESSION_STORAGE_KEY=FAIL"
  echo
  echo "The expected 26D.3 sessionStorage key is absent:"
  echo "  $SESSION_KEY"
  echo
  echo "Refusing to patch an unexpected source revision."
  echo "No file changed."
  exit 3
fi

echo
echo "===== 04. BACKUP SOURCE ====="

BACKUP_DIR="$FRONTEND/.layer09_10_backups"
mkdir -p "$BACKUP_DIR"

BACKUP="$BACKUP_DIR/$(basename "$PANEL").before_26D5_${STAMP}.bak"

if ! cp -a "$PANEL" "$BACKUP"; then
  echo "ERROR: backup failed."
  echo "No file changed."
  exit 4
fi

echo "BACKUP=$BACKUP"

echo
echo "===== 05. APPLY IDEMPOTENT SOURCE PATCH ====="

python3 - "$PANEL" <<'PY'
from pathlib import Path
import re
import sys

panel = Path(sys.argv[1])
text = panel.read_text(encoding="utf-8")
original = text

HELPER_MARKER = "LAYER_09_10_60E_26D_5_RUNTIME_GUARD_HELPER"
START_MARKER = "LAYER_09_10_60E_26D_5_START_GUARD"
APPLY_MARKER = "LAYER_09_10_60E_26D_5_APPLY_GUARD"

helper = r'''
/* LAYER_09_10_60E_26D_5_RUNTIME_GUARD_HELPER
 * Fail-closed Dashboard guard.
 * This is UI-side defense in depth only; it does not replace ROS-side safety.
 */
async function __layer0910ReadRuntimeGuard(): Promise<{ mode: string; status: string }> {
  const path = "/api/calibration/runtime/status"
  const candidates = [
    path,
    `${window.location.protocol}//${window.location.hostname}:8000${path}`,
  ]

  let lastError: unknown = null

  for (const url of Array.from(new Set(candidates))) {
    try {
      const response = await fetch(url, {
        method: "GET",
        cache: "no-store",
        headers: { Accept: "application/json" },
      })

      if (!response.ok) {
        throw new Error(`runtime status HTTP ${response.status}`)
      }

      const contentType = response.headers.get("content-type") ?? ""
      if (!contentType.toLowerCase().includes("application/json")) {
        throw new Error(`runtime status returned non-JSON content from ${url}`)
      }

      const body = await response.json()
      const runtime = body?.response?.status ?? body?.status ?? {}
      const mode = String(runtime?.mode ?? "")
      const status = String(runtime?.status ?? "")

      if (!mode || !status) {
        throw new Error("runtime status response is missing mode/status")
      }

      return { mode, status }
    } catch (error) {
      lastError = error
    }
  }

  if (lastError instanceof Error) {
    throw lastError
  }

  throw new Error("unable to verify calibration runtime state")
}
'''

start_guard = r'''
    /* LAYER_09_10_60E_26D_5_START_GUARD */
    try {
      const runtimeGuard = await __layer0910ReadRuntimeGuard()
      if (runtimeGuard.mode !== "IDLE") {
        const message =
          `Start Session blocked: calibration runtime mode is ${runtimeGuard.mode}; IDLE is required.`
        console.warn(message)
        window.alert(message)
        return
      }
    } catch (error) {
      console.error("Start Session guard failed closed", error)
      window.alert(
        "Start Session blocked: calibration runtime state could not be verified.",
      )
      return
    }
'''

apply_guard = r'''
    /* LAYER_09_10_60E_26D_5_APPLY_GUARD */
    try {
      const runtimeGuard = await __layer0910ReadRuntimeGuard()
      if (runtimeGuard.status !== "READY") {
        const message =
          `Calibration step blocked: runtime status is ${runtimeGuard.status}; READY is required.`
        console.warn(message)
        window.alert(message)
        return
      }
    } catch (error) {
      console.error("Calibration apply-step guard failed closed", error)
      window.alert(
        "Calibration step blocked: runtime readiness could not be verified.",
      )
      return
    }
'''

def insert_helper(source: str) -> str:
    if HELPER_MARKER in source:
        return source

    patterns = [
        r'(?m)^export\s+default\s+function\s+RuntimeCalibrationPanel\b',
        r'(?m)^export\s+function\s+RuntimeCalibrationPanel\b',
        r'(?m)^export\s+const\s+RuntimeCalibrationPanel\b',
        r'(?m)^function\s+RuntimeCalibrationPanel\b',
        r'(?m)^const\s+RuntimeCalibrationPanel\b',
    ]

    for pattern in patterns:
        match = re.search(pattern, source)
        if match:
            return source[:match.start()] + helper + "\n" + source[match.start():]

    imports = list(re.finditer(r'(?ms)^import\b.*?;\s*', source))
    if imports:
        pos = imports[-1].end()
        return source[:pos] + "\n" + helper + "\n" + source[pos:]

    raise RuntimeError(
        "Could not find a safe insertion point for the runtime guard helper."
    )

def function_open_brace(source: str, name: str) -> int:
    patterns = [
        re.compile(
            rf'(?ms)\basync\s+function\s+{re.escape(name)}\s*\([^)]*\)\s*(?::\s*[^{{]+)?\s*\{{'
        ),
        re.compile(
            rf'(?ms)\b(?:const|let)\s+{re.escape(name)}\s*=\s*async\s*\([^)]*\)\s*(?::\s*[^=]+)?=>\s*\{{'
        ),
        re.compile(
            rf'(?ms)\b(?:const|let)\s+{re.escape(name)}\s*=\s*useCallback\s*\(\s*async\s*\([^)]*\)\s*=>\s*\{{'
        ),
    ]

    for pattern in patterns:
        match = pattern.search(source)
        if match:
            return match.end() - 1

    if re.search(rf'\b{re.escape(name)}\b', source):
        raise RuntimeError(
            f"Found {name!r}, but its async function form was not recognized. "
            "No speculative edit was made."
        )

    raise RuntimeError(f"Could not find async function {name!r}.")

def inject_at_function_start(source: str, name: str, marker: str, guard: str) -> str:
    if marker in source:
        return source

    brace = function_open_brace(source, name)
    return source[:brace + 1] + "\n" + guard + source[brace + 1:]

session_key = "humanoid.calibration.runtime.session.v1"
if session_key not in text:
    raise RuntimeError(
        "Expected 26D.3 sessionStorage key is missing; refusing to patch."
    )

text = insert_helper(text)
text = inject_at_function_start(text, "startSession", START_MARKER, start_guard)
text = inject_at_function_start(text, "applyStep", APPLY_MARKER, apply_guard)

required = [
    HELPER_MARKER,
    START_MARKER,
    APPLY_MARKER,
    session_key,
]
missing = [item for item in required if item not in text]
if missing:
    raise RuntimeError("Patch verification failed; missing: " + ", ".join(missing))

if text == original:
    print("PATCH_RESULT=ALREADY_PRESENT")
    sys.exit(10)

panel.write_text(text, encoding="utf-8")
print("PATCH_RESULT=APPLIED")
print(f"PATCHED_FILE={panel}")
PY

PATCH_RC=$?

if [ "$PATCH_RC" -eq 10 ]; then
  echo "PATCH_STATE=ALREADY_PRESENT"
elif [ "$PATCH_RC" -ne 0 ]; then
  echo
  echo "PATCH_STATE=FAILED"
  echo "Restoring original source from backup."
  cp -a "$BACKUP" "$PANEL"
  echo "SOURCE_RESTORED=YES"
  exit 5
else
  echo "PATCH_STATE=APPLIED"
fi

echo
echo "===== 06. SOURCE VERIFICATION ====="

VERIFY_FAIL=0

for MARKER in \
  "LAYER_09_10_60E_26D_5_RUNTIME_GUARD_HELPER" \
  "LAYER_09_10_60E_26D_5_START_GUARD" \
  "LAYER_09_10_60E_26D_5_APPLY_GUARD" \
  "$SESSION_KEY"
do
  if grep -Fq "$MARKER" "$PANEL"; then
    echo "$MARKER : PASS"
  else
    echo "$MARKER : FAIL"
    VERIFY_FAIL=1
  fi
done

if [ "$VERIFY_FAIL" -ne 0 ]; then
  echo
  echo "Source verification failed. Restoring backup."
  cp -a "$BACKUP" "$PANEL"
  echo "SOURCE_RESTORED=YES"
  exit 6
fi

echo
echo "===== 07. FRONTEND BUILD ====="

cd "$FRONTEND" || exit 7

npm run build
BUILD_RC=$?

if [ "$BUILD_RC" -ne 0 ]; then
  echo
  echo "FRONTEND_BUILD=FAIL"
  echo "Restoring source backup so the working source is not left half-qualified."
  cp -a "$BACKUP" "$PANEL"
  echo "SOURCE_RESTORED=YES"
  echo
  echo "NOTE: dist/ may contain output from the failed build attempt."
  echo "      No process was stopped."
  exit 8
fi

echo
echo "FRONTEND_BUILD=PASS"

echo
echo "===== 08. DIST GUARD STRING CHECK ====="

DIST_START_COUNT="$(
  grep -RIl \
    --include='*.js' \
    'Start Session blocked: calibration runtime mode is' \
    "$FRONTEND/dist/assets" 2>/dev/null | wc -l
)"

DIST_APPLY_COUNT="$(
  grep -RIl \
    --include='*.js' \
    'Calibration step blocked: runtime status is' \
    "$FRONTEND/dist/assets" 2>/dev/null | wc -l
)"

echo "DIST_START_GUARD_FILES=$DIST_START_COUNT"
echo "DIST_APPLY_GUARD_FILES=$DIST_APPLY_COUNT"

if [ "$DIST_START_COUNT" -gt 0 ] && [ "$DIST_APPLY_COUNT" -gt 0 ]; then
  echo "DIST_GUARDS=PASS"
else
  echo "DIST_GUARDS=CHECK"
fi

echo
echo "===== 09. CURRENT VITE PREVIEW ASSET ====="

LIVE_HTML="$(curl -sS --max-time 3 http://127.0.0.1:4173/ 2>/dev/null)"
LIVE_ASSET="$(
  printf '%s\n' "$LIVE_HTML" \
    | grep -oE '/assets/index-[^"]+\.js' \
    | head -1
)"

if [ -n "$LIVE_ASSET" ]; then
  echo "LIVE_ASSET=$LIVE_ASSET"

  LIVE_JS="$(curl -sS --max-time 5 "http://127.0.0.1:4173$LIVE_ASSET" 2>/dev/null)"

  if printf '%s' "$LIVE_JS" | grep -Fq 'Start Session blocked: calibration runtime mode is' \
     && printf '%s' "$LIVE_JS" | grep -Fq 'Calibration step blocked: runtime status is'
  then
    echo "SERVED_GUARDS=PASS"
  else
    echo "SERVED_GUARDS=CHECK"
    echo "The preview may still be serving an older dist bundle."
    echo "Do not use broad process-kill commands."
    echo "If a preview restart is required, stop it with Ctrl+C in its owning terminal"
    echo "and restart only that preview command."
  fi
else
  echo "LIVE_ASSET=<not-found>"
  echo "VITE_PREVIEW=NOT_REACHABLE_OR_NOT_RUNNING"
fi

echo
echo "===== 10. GIT DIFF ====="

cd "$ROOT" || exit 9
git diff -- "$PANEL" 2>/dev/null || true

echo
echo "===== 11. FINAL RESULT ====="
echo
echo "============================================================"
echo " LAYER 09-10.60E.26D.5 — SOURCE PATCH + BUILD COMPLETE"
echo "============================================================"
echo
echo "Patched file:"
echo "  $PANEL"
echo
echo "Backup:"
echo "  $BACKUP"
echo
echo "Safety:"
echo "  Start Session requires runtime mode IDLE."
echo "  applyStep requires runtime status READY."
echo "  JOINT_LIMIT_NOT_OK is NOT bypassed."
echo "  sessionStorage persistence is preserved."
echo
echo "No calibration apply-step called by this script."
echo "No trajectory sent."
echo "No ENCOS set-zero sent."
echo "No CAN command sent."
echo "No process stopped."
echo "Terminal remains open."
echo
echo "NEXT VALIDATION PRECONDITION:"
echo "  End the currently active VIRTUAL session normally in the Dashboard."
echo "  Confirm:"
echo "    mode=IDLE"
echo "    selected_joint=\"\""
echo "  Then run the refresh qualification:"
echo "    Start Session -> Ctrl+Shift+R -> End Session"
