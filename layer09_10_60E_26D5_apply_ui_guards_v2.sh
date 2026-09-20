#!/usr/bin/env bash
#
# Layer 09-10.60E.26D.5
# V2 automated fail-closed Dashboard calibration UI guard patch.
#
# V2 FIX:
#   Handles applyStep/startSession declared as:
#     async function name(...) { ... }
#     function name(...) { ... }
#     const name = async (...) => { ... }
#     const name = (...) => { ... }
#     const name = useCallback(async (...) => { ... })
#     const name = useCallback((...) => { ... })
#
# The patcher automatically adds "async" only when required so that
# the runtime guard can await the status GET request.
#
# This script DOES NOT:
#   - stop/kill processes
#   - start/end calibration sessions
#   - call calibration apply-step endpoints
#   - send trajectories
#   - send ENCOS set-zero
#   - send CAN commands
#   - bypass JOINT_LIMIT_NOT_OK
#
# No set -e / set -u / pipefail is used.
#

ROOT="${HUMANOID_ROOT:-$HOME/robot_project/humanoid_robot}"
FRONTEND="$ROOT/dashboard/frontend"
SRCROOT="$FRONTEND/src"
STATUS_URL="http://127.0.0.1:8000/api/calibration/runtime/status"
SESSION_KEY="humanoid.calibration.runtime.session.v1"
STAMP="$(date +%Y%m%d_%H%M%S)"

echo
echo "============================================================"
echo " LAYER 09-10.60E.26D.5 — AUTOMATED UI GUARD PATCH V2"
echo "============================================================"
echo
echo "ROOT=$ROOT"
echo "FRONTEND=$FRONTEND"

if [ ! -d "$FRONTEND" ]; then
  echo "ERROR: Frontend not found: $FRONTEND"
  echo "No source changed."
  exit 1
fi

if [ ! -d "$SRCROOT" ]; then
  echo "ERROR: Frontend src not found: $SRCROOT"
  echo "No source changed."
  exit 1
fi

echo
echo "===== 01. READ-ONLY RUNTIME PRECHECK ====="

RUNTIME_JSON="$(curl -sS --max-time 3 "$STATUS_URL" 2>/dev/null)"

if [ -n "$RUNTIME_JSON" ]; then
  printf '%s\n' "$RUNTIME_JSON" | python3 -m json.tool 2>/dev/null || printf '%s\n' "$RUNTIME_JSON"

  printf '%s\n' "$RUNTIME_JSON" | python3 -c '
import json, sys
try:
    body = json.load(sys.stdin)
    s = body.get("response", {}).get("status", {})
    print()
    print("RUNTIME_MODE=" + str(s.get("mode", "UNKNOWN")))
    print("RUNTIME_ACTIVE=" + str(s.get("runtime_active", "UNKNOWN")))
    print("RUNTIME_STATUS=" + str(s.get("status", "UNKNOWN")))
    print("SELECTED_JOINT=" + str(s.get("selected_joint", "")))
except Exception as exc:
    print("RUNTIME_PRECHECK_PARSE=CHECK")
    print(str(exc))
'
else
  echo "RUNTIME_PRECHECK=UNAVAILABLE"
  echo "The source patch can still be performed, but runtime qualification cannot."
fi

echo
echo "===== 02. LOCATE PANEL ====="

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
      "$SESSION_KEY" \
      "$SRCROOT" 2>/dev/null | head -1
  )"
fi

if [ -z "$PANEL" ] || [ ! -f "$PANEL" ]; then
  echo "ERROR: RuntimeCalibrationPanel source was not found."
  echo "No source changed."
  exit 2
fi

echo "PANEL=$PANEL"

echo
echo "===== 03. VERIFY SESSION PERSISTENCE BASELINE ====="

if grep -Fq "$SESSION_KEY" "$PANEL"; then
  echo "SESSION_STORAGE_KEY=PASS"
else
  echo "SESSION_STORAGE_KEY=FAIL"
  echo "Expected 26D.3 persistence implementation is absent."
  echo "Refusing to modify an unexpected source revision."
  exit 3
fi

echo
echo "===== 04. BACKUP ====="

BACKUP_DIR="$FRONTEND/.layer09_10_backups"
mkdir -p "$BACKUP_DIR"

BACKUP="$BACKUP_DIR/$(basename "$PANEL").before_26D5_v2_${STAMP}.bak"

if ! cp -a "$PANEL" "$BACKUP"; then
  echo "ERROR: Backup failed."
  echo "No source changed."
  exit 4
fi

echo "BACKUP=$BACKUP"

echo
echo "===== 05. APPLY V2 PATCH ====="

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
SESSION_KEY = "humanoid.calibration.runtime.session.v1"

helper = r'''
/* LAYER_09_10_60E_26D_5_RUNTIME_GUARD_HELPER
 * Fail-closed Dashboard defense-in-depth guard.
 * ROS-side calibration/runtime safety remains authoritative.
 */
async function __layer0910ReadRuntimeGuard(): Promise<{
  mode: string
  status: string
  runtimeActive: boolean | null
  selectedJoint: string
}> {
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
      const selectedJoint = String(runtime?.selected_joint ?? "")
      const runtimeActive =
        typeof runtime?.runtime_active === "boolean"
          ? runtime.runtime_active
          : null

      if (!mode || !status) {
        throw new Error("runtime status response is missing mode/status")
      }

      return {
        mode,
        status,
        runtimeActive,
        selectedJoint,
      }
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

      if (
        runtimeGuard.mode !== "IDLE" ||
        runtimeGuard.runtimeActive === true
      ) {
        const message =
          `Start Session blocked: runtime mode=${runtimeGuard.mode}, ` +
          `runtime_active=${String(runtimeGuard.runtimeActive)}; ` +
          "IDLE/inactive is required."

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
          `Calibration step blocked: runtime status=${runtimeGuard.status}; ` +
          "READY is required."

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

def add_helper(source: str) -> str:
    if HELPER_MARKER in source:
        return source

    component_patterns = [
        r'(?m)^export\s+default\s+function\s+RuntimeCalibrationPanel\b',
        r'(?m)^export\s+function\s+RuntimeCalibrationPanel\b',
        r'(?m)^export\s+const\s+RuntimeCalibrationPanel\b',
        r'(?m)^function\s+RuntimeCalibrationPanel\b',
        r'(?m)^const\s+RuntimeCalibrationPanel\b',
    ]

    for pat in component_patterns:
        m = re.search(pat, source)
        if m:
            return source[:m.start()] + helper + "\n" + source[m.start():]

    imports = list(re.finditer(r'(?ms)^import\b.*?(?:;\s*|\n)', source))
    if imports:
        pos = imports[-1].end()
        return source[:pos] + "\n" + helper + "\n" + source[pos:]

    raise RuntimeError("No safe helper insertion point was found.")

def locate_named_callable(source: str, name: str):
    esc = re.escape(name)

    patterns = [
        (
            "async_function",
            re.compile(
                rf'(?ms)\basync\s+function\s+{esc}\s*\([^)]*\)'
                rf'\s*(?::\s*[^{{]+)?\s*\{{'
            ),
            False,
            None,
        ),
        (
            "function",
            re.compile(
                rf'(?ms)\bfunction\s+{esc}\s*\([^)]*\)'
                rf'\s*(?::\s*[^{{]+)?\s*\{{'
            ),
            True,
            "before_function",
        ),
        (
            "async_arrow",
            re.compile(
                rf'(?ms)\b(?:const|let)\s+{esc}\s*=\s*async\s*'
                rf'(?:\([^)]*\)|[A-Za-z_$][\w$]*)'
                rf'\s*(?::\s*[^=]+)?=>\s*\{{'
            ),
            False,
            None,
        ),
        (
            "arrow",
            re.compile(
                rf'(?ms)\b(?:const|let)\s+{esc}\s*=\s*'
                rf'(?:\([^)]*\)|[A-Za-z_$][\w$]*)'
                rf'\s*(?::\s*[^=]+)?=>\s*\{{'
            ),
            True,
            "after_equals",
        ),
        (
            "usecallback_async",
            re.compile(
                rf'(?ms)\b(?:const|let)\s+{esc}\s*=\s*'
                rf'useCallback\s*\(\s*async\s*'
                rf'(?:\([^)]*\)|[A-Za-z_$][\w$]*)'
                rf'\s*(?::\s*[^=]+)?=>\s*\{{'
            ),
            False,
            None,
        ),
        (
            "usecallback",
            re.compile(
                rf'(?ms)\b(?:const|let)\s+{esc}\s*=\s*'
                rf'useCallback\s*\(\s*'
                rf'(?:\([^)]*\)|[A-Za-z_$][\w$]*)'
                rf'\s*(?::\s*[^=]+)?=>\s*\{{'
            ),
            True,
            "after_usecallback_paren",
        ),
    ]

    for kind, pattern, needs_async, async_mode in patterns:
        m = pattern.search(source)
        if not m:
            continue

        brace = source.rfind("{", m.start(), m.end())
        if brace < 0:
            continue

        async_insert = None

        if needs_async:
            snippet = source[m.start():m.end()]

            if async_mode == "before_function":
                rel = snippet.find("function")
                if rel < 0:
                    raise RuntimeError(f"Internal parser error for {name}.")
                async_insert = m.start() + rel

            elif async_mode == "after_equals":
                eq = snippet.find("=")
                if eq < 0:
                    raise RuntimeError(f"Internal parser error for {name}.")
                j = eq + 1
                while j < len(snippet) and snippet[j].isspace():
                    j += 1
                async_insert = m.start() + j

            elif async_mode == "after_usecallback_paren":
                uc = re.search(r'useCallback\s*\(\s*', snippet)
                if not uc:
                    raise RuntimeError(f"Internal useCallback parser error for {name}.")
                async_insert = m.start() + uc.end()

        return {
            "kind": kind,
            "brace": brace,
            "needs_async": needs_async,
            "async_insert": async_insert,
        }

    refs = list(re.finditer(rf'\b{esc}\b', source))
    if refs:
        ref = refs[0]
        line = source.count("\n", 0, ref.start()) + 1
        line_start = source.rfind("\n", 0, ref.start())
        line_start = 0 if line_start < 0 else line_start + 1
        line_end = source.find("\n", ref.end())
        line_end = len(source) if line_end < 0 else line_end
        context = source[line_start:line_end].strip()

        raise RuntimeError(
            f"Found {name!r} near line {line}, but its block-bodied "
            f"function form is still not recognized. Context: {context[:300]!r}"
        )

    raise RuntimeError(f"Could not find {name!r}.")

def make_async_and_inject(source: str, name: str, marker: str, guard: str):
    if marker in source:
        return source, "ALREADY_PRESENT"

    info = locate_named_callable(source, name)

    if info["needs_async"]:
        pos = info["async_insert"]
        if pos is None:
            raise RuntimeError(f"Could not determine async insertion for {name}.")

        source = source[:pos] + "async " + source[pos:]
        info = locate_named_callable(source, name)

        if info["needs_async"]:
            raise RuntimeError(f"Failed to convert {name} to async.")

    brace = info["brace"]
    source = source[:brace + 1] + "\n" + guard + source[brace + 1:]

    return source, info["kind"]

if SESSION_KEY not in text:
    raise RuntimeError(
        "Expected 26D.3 sessionStorage key is missing; refusing to patch."
    )

text = add_helper(text)

text, start_kind = make_async_and_inject(
    text,
    "startSession",
    START_MARKER,
    start_guard,
)

text, apply_kind = make_async_and_inject(
    text,
    "applyStep",
    APPLY_MARKER,
    apply_guard,
)

required = [
    HELPER_MARKER,
    START_MARKER,
    APPLY_MARKER,
    SESSION_KEY,
]

missing = [x for x in required if x not in text]
if missing:
    raise RuntimeError("Post-patch verification missing: " + ", ".join(missing))

if text == original:
    print("PATCH_RESULT=ALREADY_PRESENT")
    sys.exit(10)

panel.write_text(text, encoding="utf-8")

print("PATCH_RESULT=APPLIED")
print("START_SESSION_FORM=" + start_kind)
print("APPLY_STEP_FORM=" + apply_kind)
print("PATCHED_FILE=" + str(panel))
PY

PATCH_RC=$?

if [ "$PATCH_RC" -eq 10 ]; then
  echo "PATCH_STATE=ALREADY_PRESENT"
elif [ "$PATCH_RC" -ne 0 ]; then
  echo
  echo "PATCH_STATE=FAILED"
  echo "Restoring source from V2 backup."
  cp -a "$BACKUP" "$PANEL"
  echo "SOURCE_RESTORED=YES"
  echo
  echo "No frontend build was run."
  echo "No runtime command was sent."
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
  echo "Source verification failed."
  echo "Restoring source from V2 backup."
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
  echo "Restoring RuntimeCalibrationPanel.tsx from V2 backup."
  cp -a "$BACKUP" "$PANEL"
  echo "SOURCE_RESTORED=YES"
  echo
  echo "No process was stopped."
  echo "The terminal remains open."
  exit 8
fi

echo
echo "FRONTEND_BUILD=PASS"

echo
echo "===== 08. BUILT BUNDLE GUARD CHECK ====="

DIST_START_COUNT="$(
  grep -RIl \
    --include='*.js' \
    'Start Session blocked: runtime mode=' \
    "$FRONTEND/dist/assets" 2>/dev/null | wc -l
)"

DIST_APPLY_COUNT="$(
  grep -RIl \
    --include='*.js' \
    'Calibration step blocked: runtime status=' \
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
echo "===== 09. CURRENT SERVED ASSET ====="

LIVE_HTML="$(curl -sS --max-time 3 http://127.0.0.1:4173/ 2>/dev/null)"

LIVE_ASSET="$(
  printf '%s\n' "$LIVE_HTML" \
    | grep -oE '/assets/index-[^"]+\.js' \
    | head -1
)"

echo "LIVE_ASSET=${LIVE_ASSET:-<not-found>}"

if [ -n "$LIVE_ASSET" ]; then
  LIVE_JS="$(curl -sS --max-time 5 "http://127.0.0.1:4173$LIVE_ASSET" 2>/dev/null)"

  SERVED_START=0
  SERVED_APPLY=0

  if printf '%s' "$LIVE_JS" | grep -Fq 'Start Session blocked: runtime mode='; then
    SERVED_START=1
  fi

  if printf '%s' "$LIVE_JS" | grep -Fq 'Calibration step blocked: runtime status='; then
    SERVED_APPLY=1
  fi

  echo "SERVED_START_GUARD=$SERVED_START"
  echo "SERVED_APPLY_GUARD=$SERVED_APPLY"

  if [ "$SERVED_START" -eq 1 ] && [ "$SERVED_APPLY" -eq 1 ]; then
    echo "SERVED_GUARDS=PASS"
  else
    echo "SERVED_GUARDS=CHECK"
    echo
    echo "The build passed, but port 4173 may still be serving the previous dist."
    echo "Do NOT use pkill/killall."
    echo "If necessary, Ctrl+C only the Vite preview in its owning terminal,"
    echo "then start that preview again normally."
  fi
else
  echo "VITE_PREVIEW=NOT_REACHABLE_OR_NOT_RUNNING"
fi

echo
echo "===== 10. READ-ONLY RUNTIME AFTER PATCH ====="

RUNTIME_AFTER="$(curl -sS --max-time 3 "$STATUS_URL" 2>/dev/null)"

if [ -n "$RUNTIME_AFTER" ]; then
  printf '%s\n' "$RUNTIME_AFTER" | python3 -m json.tool 2>/dev/null || printf '%s\n' "$RUNTIME_AFTER"
else
  echo "RUNTIME_AFTER=UNAVAILABLE"
fi

echo
echo "===== 11. GIT DIFF ====="

cd "$ROOT" || exit 9
git diff -- "$PANEL" 2>/dev/null || true

echo
echo "============================================================"
echo " LAYER 09-10.60E.26D.5 — V2 PATCH COMPLETE"
echo "============================================================"
echo
echo "PATCH SAFETY CONTRACT:"
echo "  Start Session is UI-blocked unless runtime is IDLE/inactive."
echo "  applyStep is UI-blocked unless runtime status is READY."
echo "  Existing sessionStorage persistence is retained."
echo "  JOINT_LIMIT_NOT_OK is not bypassed."
echo
echo "No calibration session was started or ended by this script."
echo "No calibration apply-step was called by this script."
echo "No trajectory was sent."
echo "No ENCOS set-zero was sent."
echo "No CAN command was sent."
echo "No process was stopped."
echo "Terminal remains open."
