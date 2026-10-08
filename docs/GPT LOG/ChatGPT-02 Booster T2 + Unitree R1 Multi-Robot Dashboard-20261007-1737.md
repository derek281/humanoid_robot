# 02 Booster T2 + Unitree R1 Multi-Robot Dashboard

**User:** Anonymous  
**Created:** 10/2/2026 20:05:43  
**Updated:** 10/3/2026 22:17:34  
**Exported:** 10/7/2026 17:37:25  
**Link:** [https://chatgpt.com/g/g-p-6abebd0fc6548191bbaa23711c72e955-12-booster/c/6ac07106-0794-83ee-9f22-dca6485a3f20](https://chatgpt.com/g/g-p-6abebd0fc6548191bbaa23711c72e955-12-booster/c/6ac07106-0794-83ee-9f22-dca6485a3f20)  

## Prompt:
10/2/2026, 8:05:46 PM

Continue my multi-robot dashboard development.

Project goal:\
Build one shared browser dashboard for:

- Booster T2
- Unitree R1

ASIMOV is excluded because it has its own custom dashboard.

Current workspaces:

- Booster T2: `~/robot_project/booster_t2`
- Unitree R1: `~/robot_project/unitree_r1`
- Current dashboard: `~/robot_project/booster_t2/dashboard`

Architecture:

- WinDevPC
- WSL2 Ubuntu 22.04
- ROS 2 Humble
- Browser frontend
- React + TypeScript + Vite
- FastAPI backend
- REST + WebSocket
- Robot-specific adapters behind a common dashboard API

Important rules:

- Do not modify factory robot software.
- Use only official high-level SDK APIs for robot motion/actions.
- No custom motion controller.
- No custom gait controller.
- No direct joint control.
- No LowCmd-style control.
- No custom safety replacement.
- Dashboard must not call SDK directly.
- AI must not call SDK directly.
- Commands must go through robot-specific adapters / supervised command layers.
- Booster and Unitree keep their own factory controllers.
- Common AI/perception/navigation layers can be developed later on the PC.

Current dashboard pages:

- Overview
- Teleop
- Motions
- Sensors
- Safety
- Perception
- Navigation
- Manipulation
- AI
- Replay
- Logs
- Settings

Current progress:

SECTION 36A — MULTI-ROBOT DASHBOARD FOUNDATION: PASS and committed.

Commit:\
`a1e6c75 section 36A. multi-robot dashboard foundation`

Current Booster branch:\
`feature/settings`

Section 36A added:

- common robot model
- RobotAdapter base class
- BoosterT2Adapter
- UnitreeR1Adapter placeholder
- robot registry
- `/api/robots`
- `/api/robots/active`
- frontend robot types
- frontend robot service
- RobotSelector component
- multi-robot branding
- backend tests

Current behavior:

- Booster T2 is active/default.
- Booster existing behavior is unchanged.
- Unitree R1 is registered.
- Unitree R1 has `integration_pending`.
- Unitree R1 is intentionally not selectable yet.
- RobotSelector exists but is not yet mounted into the visible top bar.
- Frontend production build passes.
- Full Booster backend regression passes.
- No low-level control was added.

Next task:

SECTION 36B — UNITREE R1 ADAPTER

Before implementing it, audit the existing Unitree R1 project and reuse its already-developed runtime / command / dashboard adapter layers instead of creating a second command path.

Important Unitree files already known:

- `~/robot_project/unitree_r1/src/unitree_r1/command_manager.py`
- `~/robot_project/unitree_r1/src/unitree_r1/arm_action_dashboard_adapter.py`
- `~/robot_project/unitree_r1/tests/test_command_manager.py`
- `~/robot_project/unitree_r1/tests/section83_arm_action_dashboard_adapter_test.py`

Continue exactly from Section 36B.

Workflow requirements:

- One development section at a time.
- Give terminal commands in exactly one Bash code block.
- Do not use `set -e`, `set -u`, or `pipefail`.
- Never use `exit`, `logout`, `exec`, `kill $$`, or anything that closes the interactive shell.
- On failure print `[FAIL]` and return control.
- Use clear section banners and `[PASS]`, `[FAIL]`, `[IMPLEMENTED — TEST LATER]`.
- Do not commit until I show PASS logs.
- After PASS, give section-specific git add/commit commands.
- Do not push unless I explicitly request it.
- Inspect local Unitree SDK/source before assuming APIs.
- Physical Unitree R1 is not connected yet, so software/unit/mock tests can PASS while real hardware execution remains TEST LATER.

Start with the Section 36B Unitree R1 adapter audit.

## Response:
10/2/2026, 8:05:53 PM · gpt-5-6-thinking

We’ll keep **Section 36B strictly as an audit first**. This does **not modify either repository** and does **not commit anything**. Its purpose is to map the existing Unitree R1 command/runtime/dashboard path against the `RobotAdapter` contract created in 36A, so we reuse that path rather than inventing another one. 

Run this entire block from your terminal:

```bash
cd /home/member1/robot_project/booster_t2

echo
echo "============================================================"
echo " BOOSTER T2 + UNITREE R1"
echo " SECTION 36B - UNITREE R1 ADAPTER"
echo " STEP 36B-01 - EXISTING UNITREE R1 COMMAND PATH AUDIT"
echo "============================================================"
echo

BOOSTER_ROOT="/home/member1/robot_project/booster_t2"
UNITREE_ROOT="/home/member1/robot_project/unitree_r1"

AUDIT_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. WORKSPACE PRESENCE"
echo "------------------------------------------------------------"

if [ -d "$BOOSTER_ROOT" ]; then
    echo "[PASS] Booster workspace exists: $BOOSTER_ROOT"
else
    echo "[FAIL] Booster workspace missing: $BOOSTER_ROOT"
    AUDIT_OK=false
fi

if [ -d "$UNITREE_ROOT" ]; then
    echo "[PASS] Unitree workspace exists: $UNITREE_ROOT"
else
    echo "[FAIL] Unitree workspace missing: $UNITREE_ROOT"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 2. GIT STATE - BOOSTER"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || AUDIT_OK=false

if [ -d "$BOOSTER_ROOT/.git" ]; then
    echo "Branch:"
    git branch --show-current
    echo
    echo "HEAD:"
    git log -1 --oneline
    echo
    echo "Status:"
    git status --short
else
    echo "[FAIL] Booster workspace is not a Git repository"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 3. GIT STATE - UNITREE R1"
echo "------------------------------------------------------------"

cd "$UNITREE_ROOT" || AUDIT_OK=false

if [ -d "$UNITREE_ROOT/.git" ]; then
    echo "Branch:"
    git branch --show-current
    echo
    echo "HEAD:"
    git log -1 --oneline
    echo
    echo "Status:"
    git status --short
else
    echo "[FAIL] Unitree workspace is not a Git repository"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 4. REQUIRED UNITREE FILES"
echo "------------------------------------------------------------"

UNITREE_FILES=(
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py"
    "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py"
    "$UNITREE_ROOT/tests/test_command_manager.py"
    "$UNITREE_ROOT/tests/section83_arm_action_dashboard_adapter_test.py"
)

for FILE in "${UNITREE_FILES[@]}"; do
    if [ -f "$FILE" ]; then
        echo "[PASS] $FILE"
    else
        echo "[FAIL] Missing: $FILE"
        AUDIT_OK=false
    fi
done

echo
echo "------------------------------------------------------------"
echo " 5. UNITREE PYTHON PACKAGE INVENTORY"
echo "------------------------------------------------------------"

find "$UNITREE_ROOT/src/unitree_r1" \
    -maxdepth 2 \
    -type f \
    -name "*.py" \
    -printf "%P\n" \
    2>/dev/null \
    | sort

echo
echo "------------------------------------------------------------"
echo " 6. UNITREE COMMAND / RUNTIME / ADAPTER FILE INVENTORY"
echo "------------------------------------------------------------"

find "$UNITREE_ROOT" \
    -type f \
    \( \
        -iname "*command*.py" \
        -o -iname "*adapter*.py" \
        -o -iname "*runtime*.py" \
        -o -iname "*dashboard*.py" \
        -o -iname "*supervisor*.py" \
        -o -iname "*service*.py" \
        -o -iname "*bridge*.py" \
    \) \
    2>/dev/null \
    | sort

echo
echo "------------------------------------------------------------"
echo " 7. COMMAND MANAGER - SOURCE"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/src/unitree_r1/command_manager.py" ]; then
    sed -n '1,320p' \
        "$UNITREE_ROOT/src/unitree_r1/command_manager.py"
else
    echo "[FAIL] command_manager.py unavailable"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 8. ARM ACTION DASHBOARD ADAPTER - SOURCE"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py" ]; then
    sed -n '1,360p' \
        "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py"
else
    echo "[FAIL] arm_action_dashboard_adapter.py unavailable"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 9. COMMAND MANAGER TEST - SOURCE"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/tests/test_command_manager.py" ]; then
    sed -n '1,360p' \
        "$UNITREE_ROOT/tests/test_command_manager.py"
else
    echo "[FAIL] test_command_manager.py unavailable"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 10. SECTION 83 DASHBOARD ADAPTER TEST - SOURCE"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/tests/section83_arm_action_dashboard_adapter_test.py" ]; then
    sed -n '1,420p' \
        "$UNITREE_ROOT/tests/section83_arm_action_dashboard_adapter_test.py"
else
    echo "[FAIL] section83_arm_action_dashboard_adapter_test.py unavailable"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 11. UNITREE COMMAND MANAGER SYMBOLS"
echo "------------------------------------------------------------"

grep -nE \
    '^(class |def |    def |async def |    async def )|Command|command|submit|dispatch|execute|action|Move|Stand|Damp|Stop|Wave|Shake|velocity|safety|supervis|mock|dry.run' \
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py" \
    2>/dev/null \
    | head -n 260

echo
echo "------------------------------------------------------------"
echo " 12. UNITREE DASHBOARD ADAPTER SYMBOLS"
echo "------------------------------------------------------------"

grep -nE \
    '^(class |def |    def |async def |    async def )|Command|command|manager|action|submit|dispatch|execute|status|health|available|mock|dry.run' \
    "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py" \
    2>/dev/null \
    | head -n 260

echo
echo "------------------------------------------------------------"
echo " 13. UNITREE SDK IMPORTS / HIGH-LEVEL API REFERENCES"
echo "------------------------------------------------------------"

grep -RniE \
    'unitree_sdk2|unitree_sdk2py|SportClient|MotionSwitcherClient|Humanoid|Client\(|Damp\(|Start\(|StandUp\(|ZeroTorque\(|StopMove\(|Move\(|SetVelocity\(|SpeedMode\(|WaveHand\(|ShakeHand\(' \
    "$UNITREE_ROOT/src" \
    "$UNITREE_ROOT/tests" \
    2>/dev/null \
    | head -n 320

echo
echo "------------------------------------------------------------"
echo " 14. CHECK FOR PROHIBITED LOW-LEVEL CONTROL REFERENCES"
echo "------------------------------------------------------------"

LOW_LEVEL_MATCHES="$(
    grep -RniE \
        'LowCmd|LowState|MotorCmd|motor_cmd|joint_cmd|joint_command|direct joint|torque control|custom gait|custom controller' \
        "$UNITREE_ROOT/src" \
        2>/dev/null \
        | head -n 200
)"

if [ -n "$LOW_LEVEL_MATCHES" ]; then
    echo "[AUDIT] Low-level-related strings found."
    echo "[AUDIT] Review only - presence does not automatically mean they are used by the dashboard path."
    echo
    printf '%s\n' "$LOW_LEVEL_MATCHES"
else
    echo "[PASS] No obvious prohibited low-level command references found under Unitree src/"
fi

echo
echo "------------------------------------------------------------"
echo " 15. UNITREE COMMAND PATH REFERENCES"
echo "------------------------------------------------------------"

grep -RniE \
    'CommandManager|command_manager|ArmActionDashboardAdapter|arm_action_dashboard_adapter' \
    "$UNITREE_ROOT/src" \
    "$UNITREE_ROOT/tests" \
    2>/dev/null \
    | head -n 320

echo
echo "------------------------------------------------------------"
echo " 16. UNITREE DASHBOARD / API / SERVER REFERENCES"
echo "------------------------------------------------------------"

grep -RniE \
    'FastAPI|APIRouter|WebSocket|uvicorn|/api/|dashboard|adapter|command_manager' \
    "$UNITREE_ROOT/src" \
    "$UNITREE_ROOT/tools" \
    "$UNITREE_ROOT/tests" \
    2>/dev/null \
    | head -n 360

echo
echo "------------------------------------------------------------"
echo " 17. SECTION 36A BOOSTER DASHBOARD ADAPTER FILES"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || AUDIT_OK=false

find "$BOOSTER_ROOT/dashboard" \
    -type f \
    \( \
        -iname "*adapter*.py" \
        -o -iname "*robot*.py" \
        -o -iname "*registry*.py" \
        -o -iname "*model*.py" \
    \) \
    2>/dev/null \
    | sort

echo
echo "------------------------------------------------------------"
echo " 18. ROBOTADAPTER / UNITREE PLACEHOLDER REFERENCES"
echo "------------------------------------------------------------"

grep -RniE \
    'class RobotAdapter|RobotAdapter|class UnitreeR1Adapter|UnitreeR1Adapter|integration_pending|BoosterT2Adapter|robot registry|RobotRegistry' \
    "$BOOSTER_ROOT/dashboard" \
    2>/dev/null \
    | head -n 360

echo
echo "------------------------------------------------------------"
echo " 19. SECTION 36A API ROUTES"
echo "------------------------------------------------------------"

grep -RniE \
    '/api/robots|robots/active|active_robot|set_active|select_robot' \
    "$BOOSTER_ROOT/dashboard" \
    2>/dev/null \
    | head -n 260

echo
echo "------------------------------------------------------------"
echo " 20. ROBOTADAPTER CONTRACT SOURCE CONTEXT"
echo "------------------------------------------------------------"

ADAPTER_FILES="$(
    grep -Rl \
        'class RobotAdapter' \
        "$BOOSTER_ROOT/dashboard" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$ADAPTER_FILES" ]; then
    while IFS= read -r FILE; do
        if [ -n "$FILE" ]; then
            echo
            echo "===== $FILE ====="
            sed -n '1,360p' "$FILE"
        fi
    done <<< "$ADAPTER_FILES"
else
    echo "[FAIL] Could not locate RobotAdapter class"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 21. UNITREE R1 PLACEHOLDER ADAPTER SOURCE CONTEXT"
echo "------------------------------------------------------------"

UNITREE_ADAPTER_FILES="$(
    grep -Rl \
        'class UnitreeR1Adapter' \
        "$BOOSTER_ROOT/dashboard" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$UNITREE_ADAPTER_FILES" ]; then
    while IFS= read -r FILE; do
        if [ -n "$FILE" ]; then
            echo
            echo "===== $FILE ====="
            sed -n '1,360p' "$FILE"
        fi
    done <<< "$UNITREE_ADAPTER_FILES"
else
    echo "[FAIL] Could not locate UnitreeR1Adapter placeholder"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 22. BOOSTER ADAPTER SOURCE CONTEXT"
echo "------------------------------------------------------------"

BOOSTER_ADAPTER_FILES="$(
    grep -Rl \
        'class BoosterT2Adapter' \
        "$BOOSTER_ROOT/dashboard" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$BOOSTER_ADAPTER_FILES" ]; then
    while IFS= read -r FILE; do
        if [ -n "$FILE" ]; then
            echo
            echo "===== $FILE ====="
            sed -n '1,420p' "$FILE"
        fi
    done <<< "$BOOSTER_ADAPTER_FILES"
else
    echo "[FAIL] Could not locate BoosterT2Adapter"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 23. UNITREE COMMAND MANAGER SOFTWARE TEST"
echo "------------------------------------------------------------"

cd "$UNITREE_ROOT" || AUDIT_OK=false

if command -v python3 >/dev/null 2>&1; then
    if python3 -m pytest -q tests/test_command_manager.py; then
        echo "[PASS] Unitree command_manager software test"
    else
        echo "[FAIL] Unitree command_manager software test"
        AUDIT_OK=false
    fi
else
    echo "[FAIL] python3 unavailable"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 24. UNITREE SECTION 83 DASHBOARD ADAPTER SOFTWARE TEST"
echo "------------------------------------------------------------"

if command -v python3 >/dev/null 2>&1; then
    if python3 -m pytest -q tests/section83_arm_action_dashboard_adapter_test.py; then
        echo "[PASS] Unitree Section 83 dashboard adapter software test"
    else
        echo "[FAIL] Unitree Section 83 dashboard adapter software test"
        AUDIT_OK=false
    fi
else
    echo "[FAIL] python3 unavailable"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 25. IMPORT CHECK - EXISTING UNITREE LAYERS"
echo "------------------------------------------------------------"

cd "$UNITREE_ROOT" || AUDIT_OK=false

if PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" python3 - <<'PY'
import inspect

from unitree_r1.command_manager import CommandManager
print("[PASS] Imported CommandManager")
print("CommandManager module:", inspect.getmodule(CommandManager).__name__)

try:
    from unitree_r1.arm_action_dashboard_adapter import ArmActionDashboardAdapter
    print("[PASS] Imported ArmActionDashboardAdapter")
    print(
        "ArmActionDashboardAdapter module:",
        inspect.getmodule(ArmActionDashboardAdapter).__name__,
    )
except ImportError as exc:
    print("[FAIL] Could not import ArmActionDashboardAdapter:", exc)
    raise
PY
then
    echo "[PASS] Existing Unitree command/dashboard layers import successfully"
else
    echo "[FAIL] Existing Unitree command/dashboard layer import check"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 26. FINAL AUDIT RESULT"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || true

if [ "$AUDIT_OK" = true ]; then
    echo
    echo "============================================================"
    echo " [PASS] SECTION 36B-01 - UNITREE R1 ADAPTER AUDIT"
    echo "============================================================"
    echo
    echo "Expected architectural direction:"
    echo
    echo " Browser / common dashboard API"
    echo "          |"
    echo "          v"
    echo " dashboard UnitreeR1Adapter"
    echo "          |"
    echo "          v"
    echo " existing Unitree dashboard/runtime adapter layer"
    echo "          |"
    echo "          v"
    echo " existing CommandManager / supervised command path"
    echo "          |"
    echo "          v"
    echo " official Unitree high-level SDK"
    echo "          |"
    echo "          v"
    echo " factory Unitree controller"
    echo
    echo "No second SDK command path should be created."
    echo "No direct SDK call should be added to the common dashboard."
    echo "No direct joint / LowCmd / custom gait control should be added."
    echo
    echo "[IMPLEMENTED - TEST LATER] Physical Unitree R1 execution"
else
    echo
    echo "============================================================"
    echo " [FAIL] SECTION 36B-01 - UNITREE R1 ADAPTER AUDIT"
    echo "============================================================"
    echo
    echo "Do not modify or commit Section 36B yet."
    echo "Review the FAIL output above."
fi

echo
echo "============================================================"
echo " END SECTION 36B-01 AUDIT"
echo "============================================================"
echo
```

The important output for me is especially **steps 7-16, 20-25, and the final PASS/FAIL**. Paste the full terminal result back here.

I’ll use that actual source to determine the exact 36B adapter boundary-particularly whether `UnitreeR1Adapter` should call `ArmActionDashboardAdapter`, `CommandManager`, or another already-existing higher-level runtime facade. **We will not guess that boundary and we will not create a second Unitree command path.**

No Git commit yet.

## Prompt:
10/2/2026, 8:07:40 PM

[Attachment: Pasted text(20261003-030734).txt]

## Response:
10/2/2026, 8:07:41 PM · gpt-5-6-thinking

I found two audit-script problems, not two Unitree architecture failures: the real class is `R1CommandManager`, and pytest is being broken by an unrelated auto-loaded ROS `launch_testing` plugin. The existing command path itself looks promising, so I’m tightening the audit rather than changing code.

> **Investigated Command Manager and Pytest plugin issues**
>
> 
>
> Worked for 15s

The audit result is useful even though it ended `[FAIL]`. The failures are **audit harness issues**, not evidence that the Unitree command architecture is wrong.

The key finding is that the actual command authority class is **`R1CommandManager`**, not `CommandManager`. It is explicitly described as the single application-level command authority, provides initialization/arming/session handling, exposes one named-command dispatcher, and supports high-level operations including `damp`, `start`, `move`, `set_velocity`, `stop_motion`, `wave_hand`, and `shake_hand`. `Pasted text.txt`

Also, `robot.py` already constructs `R1CommandManager` on top of `R1AuditedLocoClient`, while the SDK-facing implementation resides below that in `loco_client.py`. That is exactly the layering we want to preserve. `Pasted text.txt`

The existing `arm_action_dashboard_adapter.py`, however, appears to be primarily a **dashboard read/view adapter for arm-action health/history**, not the general locomotion command gateway: its public surface is `build_dashboard_view`, `load_dashboard_view`, and validation/status normalization. `Pasted text.txt`

The apparent low-level references also do **not** currently indicate prohibited low-level command output. The audit shows `LowState` is used for state reading, while the source explicitly reports `lowcmd_publisher: False` / `lowcmd_used: False`; the references to `rt/lowcmd` are largely documentation/negative declarations. `Pasted text.txt`

Finally, both pytest failures occur before test collection because an installed ROS `launch_testing` pytest plugin is incompatible with the active pytest/pluggy version. The tests themselves did not fail. `Pasted text.txt`

So the next move is **36B-02 - authoritative Unitree runtime boundary verification**, still audit-only. We’ll fix the test invocation, inspect `robot.py`, and determine whether the common dashboard should integrate through the existing robot facade rather than directly constructing `R1CommandManager`.

Run exactly this block:

```bash
cd /home/member1/robot_project/unitree_r1

echo
echo "============================================================"
echo " BOOSTER T2 + UNITREE R1"
echo " SECTION 36B - UNITREE R1 ADAPTER"
echo " STEP 36B-02 - AUTHORITATIVE RUNTIME BOUNDARY VERIFICATION"
echo "============================================================"
echo

UNITREE_ROOT="/home/member1/robot_project/unitree_r1"
BOOSTER_ROOT="/home/member1/robot_project/booster_t2"

AUDIT_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. UNITREE ROBOT FACADE - SOURCE"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/src/unitree_r1/robot.py" ]; then
    sed -n '1,280p' "$UNITREE_ROOT/src/unitree_r1/robot.py"
else
    echo "[FAIL] Missing robot.py"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 2. AUDITED LOCO CLIENT - SOURCE"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/src/unitree_r1/audited_loco_client.py" ]; then
    sed -n '1,430p' \
        "$UNITREE_ROOT/src/unitree_r1/audited_loco_client.py"
else
    echo "[FAIL] Missing audited_loco_client.py"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 3. SDK LOCO CLIENT - IMPORTANT SOURCE RANGES"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/src/unitree_r1/loco_client.py" ]; then
    echo
    echo "===== INITIALIZATION / SDK CLIENT ====="
    sed -n '1,190p' \
        "$UNITREE_ROOT/src/unitree_r1/loco_client.py"

    echo
    echo "===== HIGH-LEVEL COMMAND IMPLEMENTATION ====="
    sed -n '230,430p' \
        "$UNITREE_ROOT/src/unitree_r1/loco_client.py"

    echo
    echo "===== STATUS / LOWCMD DECLARATION ====="
    sed -n '430,500p' \
        "$UNITREE_ROOT/src/unitree_r1/loco_client.py"
else
    echo "[FAIL] Missing loco_client.py"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 4. COMMAND MANAGER - FULL PUBLIC CONTRACT"
echo "------------------------------------------------------------"

if [ -f "$UNITREE_ROOT/src/unitree_r1/command_manager.py" ]; then
    sed -n '1,540p' \
        "$UNITREE_ROOT/src/unitree_r1/command_manager.py"
else
    echo "[FAIL] Missing command_manager.py"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 5. ROBOT FACADE PUBLIC METHODS"
echo "------------------------------------------------------------"

grep -nE \
    '^class |^    def |^    @property|self\.command|self\.command_client|R1CommandManager|R1AuditedLocoClient' \
    "$UNITREE_ROOT/src/unitree_r1/robot.py" \
    2>/dev/null

echo
echo "------------------------------------------------------------"
echo " 6. COMMAND MANAGER PUBLIC METHODS"
echo "------------------------------------------------------------"

grep -nE \
    '^class |^    def |^    @property' \
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py" \
    2>/dev/null

echo
echo "------------------------------------------------------------"
echo " 7. AUDITED CLIENT PUBLIC METHODS"
echo "------------------------------------------------------------"

grep -nE \
    '^class |^    def |^    @property' \
    "$UNITREE_ROOT/src/unitree_r1/audited_loco_client.py" \
    2>/dev/null

echo
echo "------------------------------------------------------------"
echo " 8. DIRECT SDK OWNERSHIP CHECK"
echo "------------------------------------------------------------"

echo
echo "SDK2 imports under src/unitree_r1:"
grep -RniE \
    '^from unitree_sdk2py|^import unitree_sdk2py' \
    "$UNITREE_ROOT/src/unitree_r1" \
    --include='*.py' \
    2>/dev/null || true

echo
echo "Expected:"
echo "  SDK imports should remain in hardware/state client layers."
echo "  Common dashboard integration must not import SDK2 directly."

echo
echo "------------------------------------------------------------"
echo " 9. COMMAND CLIENT CONSTRUCTION CHECK"
echo "------------------------------------------------------------"

grep -RniE \
    'R1AuditedLocoClient\(|R1LocoClient\(|R1CommandManager\(' \
    "$UNITREE_ROOT/src/unitree_r1" \
    --include='*.py' \
    2>/dev/null || true

echo
echo "------------------------------------------------------------"
echo " 10. FACTORY / COMMAND CLIENT RELATIONSHIP"
echo "------------------------------------------------------------"

grep -RniE \
    'command_client|self\.command|self\.client|enable_commands|initialize\(|arm\(|safe_disarm|prepare_session|finalize_session' \
    "$UNITREE_ROOT/src/unitree_r1/robot.py" \
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py" \
    2>/dev/null \
    | head -n 320

echo
echo "------------------------------------------------------------"
echo " 11. ARM ACTION COMMAND-SIDE INVENTORY"
echo "------------------------------------------------------------"

find "$UNITREE_ROOT/src/unitree_r1" \
    -maxdepth 1 \
    -type f \
    \( \
        -iname '*arm*action*.py' \
        -o -iname '*arm*client*.py' \
        -o -iname '*arm*command*.py' \
        -o -iname '*arm*executor*.py' \
    \) \
    -printf '%f\n' \
    2>/dev/null \
    | sort

echo
echo "------------------------------------------------------------"
echo " 12. ARM ACTION ADAPTER ROLE CHECK"
echo "------------------------------------------------------------"

grep -nE \
    '^from |^import |^class |^def |^    def |request|execute|command|publish|client|load_|build_|validate_' \
    "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py" \
    2>/dev/null \
    | head -n 320

echo
echo "------------------------------------------------------------"
echo " 13. CORRECTED IMPORT CHECK"
echo "------------------------------------------------------------"

if PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 - <<'PY'
import inspect

from unitree_r1.command_manager import R1CommandManager

print("[PASS] Imported R1CommandManager")
print(
    "R1CommandManager module:",
    inspect.getmodule(R1CommandManager).__name__,
)

from unitree_r1.arm_action_dashboard_adapter import (
    build_dashboard_view,
    load_dashboard_view,
    validate_dashboard_view,
)

print("[PASS] Imported arm-action dashboard view functions")
print(
    "build_dashboard_view module:",
    inspect.getmodule(build_dashboard_view).__name__,
)

try:
    from unitree_r1.robot import R1Robot
    print("[PASS] Imported R1Robot")
    print(
        "R1Robot module:",
        inspect.getmodule(R1Robot).__name__,
    )
except ImportError as exc:
    print(
        "[AUDIT] R1Robot symbol not available under that exact name:",
        exc,
    )
PY
then
    echo "[PASS] Corrected Unitree import audit"
else
    echo "[FAIL] Corrected Unitree import audit"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 14. COMMAND MANAGER TEST - PYTEST PLUGIN ISOLATED"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -m pytest -q \
    "$UNITREE_ROOT/tests/test_command_manager.py"
then
    echo "[PASS] R1CommandManager software tests"
else
    echo "[FAIL] R1CommandManager software tests"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 15. SECTION 83 ARM DASHBOARD ADAPTER - DIRECT TEST"
echo "------------------------------------------------------------"

if PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 \
    "$UNITREE_ROOT/tests/section83_arm_action_dashboard_adapter_test.py"
then
    echo "[PASS] Section 83 arm-action dashboard adapter direct test"
else
    echo "[FAIL] Section 83 arm-action dashboard adapter direct test"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 16. SECTION 83 ARM DASHBOARD ADAPTER - PYTEST ISOLATED"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -m pytest -q \
    "$UNITREE_ROOT/tests/section83_arm_action_dashboard_adapter_test.py"
then
    echo "[PASS] Section 83 pytest-isolated test"
else
    echo "[AUDIT] Section 83 is possibly a standalone assertion script"
    echo "[AUDIT] Direct execution result above is authoritative for this audit"
fi

echo
echo "------------------------------------------------------------"
echo " 17. PROHIBITED COMMAND OUTPUT CHECK"
echo "------------------------------------------------------------"

LOWCMD_WRITERS="$(
    grep -RniE \
        'ChannelPublisher.*lowcmd|LOWCMD_TOPIC|rt/lowcmd.*Publisher|Publish\(.*LowCmd|Write\(.*LowCmd' \
        "$UNITREE_ROOT/src/unitree_r1" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$LOWCMD_WRITERS" ]; then
    echo "[FAIL] Potential LowCmd command writer found:"
    printf '%s\n' "$LOWCMD_WRITERS"
    AUDIT_OK=false
else
    echo "[PASS] No obvious LowCmd publisher/writer found"
fi

echo
echo "------------------------------------------------------------"
echo " 18. LOWSTATE READ-ONLY CHECK"
echo "------------------------------------------------------------"

grep -nE \
    'LOWSTATE_TOPIC|ChannelSubscriber|LowState_|lowcmd_used|lowcmd_publisher' \
    "$UNITREE_ROOT/src/unitree_r1/state_reader.py" \
    "$UNITREE_ROOT/src/unitree_r1/loco_client.py" \
    2>/dev/null \
    | head -n 160

echo
echo "------------------------------------------------------------"
echo " 19. BOOSTER UNITREE PLACEHOLDER - NO CHANGE CHECK"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || AUDIT_OK=false

git status --short

echo
echo "Current Unitree dashboard placeholder:"
sed -n '1,180p' \
    "$BOOSTER_ROOT/dashboard/backend/app/robots/unitree_r1.py"

echo
echo "------------------------------------------------------------"
echo " 20. FINAL 36B-02 AUDIT RESULT"
echo "------------------------------------------------------------"

if [ "$AUDIT_OK" = true ]; then
    echo
    echo "============================================================"
    echo " [PASS] SECTION 36B-02 - AUTHORITATIVE RUNTIME BOUNDARY"
    echo "============================================================"
    echo
    echo "Candidate command architecture:"
    echo
    echo " Common browser dashboard"
    echo "          |"
    echo "          v"
    echo " Booster dashboard UnitreeR1Adapter"
    echo "          |"
    echo "          v"
    echo " existing Unitree robot/runtime facade"
    echo "          |"
    echo "          v"
    echo " existing R1CommandManager"
    echo "          |"
    echo "          v"
    echo " existing R1AuditedLocoClient"
    echo "          |"
    echo "          v"
    echo " existing R1LocoClient"
    echo "          |"
    echo "          v"
    echo " official Unitree SDK2 high-level LocoClient"
    echo "          |"
    echo "          v"
    echo " factory Unitree controller"
    echo
    echo "Arm-action dashboard view remains a separate"
    echo "read/health integration surface unless source proves otherwise."
    echo
    echo "[IMPLEMENTED - TEST LATER] Physical Unitree R1 command execution"
else
    echo
    echo "============================================================"
    echo " [FAIL] SECTION 36B-02 - AUTHORITATIVE RUNTIME BOUNDARY"
    echo "============================================================"
    echo
    echo "Do not modify dashboard code."
    echo "Do not commit Section 36B."
fi

echo
echo "============================================================"
echo " END SECTION 36B-02"
echo "============================================================"
echo
```

A couple of important architectural conclusions are already solid:

- **Do not make `UnitreeR1Adapter` call SDK2.**
- **Do not make it instantiate `LocoClient` directly.**
- **Do not use `arm_action_dashboard_adapter.py` as the locomotion command interface.**
- The likely command chain is `UnitreeR1Adapter → existing Unitree robot/runtime facade → R1CommandManager → R1AuditedLocoClient → R1LocoClient → official high-level SDK`.
- `LowState` subscription is acceptable for telemetry; **LowCmd publishing remains forbidden**.

No files should be modified in this step, and **no Git commit yet**.

## Prompt:
10/2/2026, 8:09:14 PM

[Attachment: Pasted text(20261003-030905).txt]

## Response:
10/2/2026, 8:09:15 PM · gpt-5-6-thinking

The architecture is now clear, and the remaining `[FAIL]` is a **false positive from the audit grep**, not a real LowCmd writer.

`R1CommandManager` explicitly declares itself the single application-level command authority and states that it does **not** implement custom locomotion, custom balance, direct motor control, `rt/lowcmd`, or direct arm-joint control. Its `execute()` method is specifically intended for dashboard, ROS 2, teleoperation, and future AI callers. `Pasted text.txt` `Pasted text.txt`

The existing facade is also exactly what we need:

`R1Robot → R1CommandManager → R1AuditedLocoClient → R1LocoClient → official Unitree high-level SDK`

`R1Robot` creates both the audited client and the command manager and forwards its motion APIs into that manager. `Pasted text.txt`

The software tests are healthy: `R1CommandManager` passed **6/6**, and the Section 83 standalone arm dashboard test passed **16/16**. `Pasted text.txt`

The only reported LowCmd problem was this match:

`robot.py:33: - rt/lowcmd publisher`

That is documentation describing something the architecture does **not** contain. Meanwhile the actual state/client status reports `lowcmd_used: False` and `lowcmd_publisher: False`. `Pasted text.txt`

So we should **not start implementation until we get a clean audit PASS**, but this only needs a tiny corrected verification. No source changes yet.

Run this one block:

```bash
cd /home/member1/robot_project/unitree_r1

echo
echo "============================================================"
echo " BOOSTER T2 + UNITREE R1"
echo " SECTION 36B - UNITREE R1 ADAPTER"
echo " STEP 36B-02R - RUNTIME BOUNDARY AUDIT CORRECTION"
echo "============================================================"
echo

UNITREE_ROOT="/home/member1/robot_project/unitree_r1"
BOOSTER_ROOT="/home/member1/robot_project/booster_t2"

AUDIT_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. CONFIRM AUTHORITATIVE COMMAND ARCHITECTURE"
echo "------------------------------------------------------------"

if grep -q 'class R1Robot' \
    "$UNITREE_ROOT/src/unitree_r1/robot.py" \
    && grep -q 'R1AuditedLocoClient' \
    "$UNITREE_ROOT/src/unitree_r1/robot.py" \
    && grep -q 'R1CommandManager' \
    "$UNITREE_ROOT/src/unitree_r1/robot.py"
then
    echo "[PASS] R1Robot owns existing audited command stack"
else
    echo "[FAIL] R1Robot command ownership not confirmed"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 2. CONFIRM COMMAND MANAGER IS DASHBOARD AUTHORITY"
echo "------------------------------------------------------------"

if grep -q 'Single application-level command authority for Unitree R1' \
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py" \
    && grep -q 'dashboard backend' \
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py" \
    && grep -q 'Unified named-command dispatcher' \
    "$UNITREE_ROOT/src/unitree_r1/command_manager.py"
then
    echo "[PASS] R1CommandManager is existing application command authority"
else
    echo "[FAIL] R1CommandManager authority contract not confirmed"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 3. ACTUAL PYTHON LOWCMD IMPORT CHECK"
echo "------------------------------------------------------------"

LOWCMD_IMPORTS="$(
    grep -RniE \
        '^[[:space:]]*(from|import)[[:space:]].*(LowCmd|lowcmd)' \
        "$UNITREE_ROOT/src/unitree_r1" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$LOWCMD_IMPORTS" ]; then
    echo "[FAIL] LowCmd-related Python import found:"
    printf '%s\n' "$LOWCMD_IMPORTS"
    AUDIT_OK=false
else
    echo "[PASS] No LowCmd Python imports found"
fi

echo
echo "------------------------------------------------------------"
echo " 4. ACTUAL LOWCMD PUBLISHER CONSTRUCTION CHECK"
echo "------------------------------------------------------------"

LOWCMD_CONSTRUCTION="$(
    grep -RniE \
        'ChannelPublisher[[:space:]]*\([^)]*(lowcmd|LowCmd)|ChannelPublisher.*rt/lowcmd|LowCmd_[[:space:]]*\(' \
        "$UNITREE_ROOT/src/unitree_r1" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$LOWCMD_CONSTRUCTION" ]; then
    echo "[FAIL] Potential LowCmd publisher construction found:"
    printf '%s\n' "$LOWCMD_CONSTRUCTION"
    AUDIT_OK=false
else
    echo "[PASS] No LowCmd publisher construction found"
fi

echo
echo "------------------------------------------------------------"
echo " 5. ACTUAL LOWCMD WRITE/PUBLISH CHECK"
echo "------------------------------------------------------------"

LOWCMD_WRITES="$(
    grep -RniE \
        '\.(Write|write|Publish|publish)[[:space:]]*\([^)]*(lowcmd|LowCmd)' \
        "$UNITREE_ROOT/src/unitree_r1" \
        --include='*.py' \
        2>/dev/null
)"

if [ -n "$LOWCMD_WRITES" ]; then
    echo "[FAIL] Potential LowCmd write/publish call found:"
    printf '%s\n' "$LOWCMD_WRITES"
    AUDIT_OK=false
else
    echo "[PASS] No LowCmd write/publish calls found"
fi

echo
echo "------------------------------------------------------------"
echo " 6. LOWSTATE MUST REMAIN READ-ONLY"
echo "------------------------------------------------------------"

if grep -q 'ChannelSubscriber' \
    "$UNITREE_ROOT/src/unitree_r1/state_reader.py" \
    && grep -q 'LOWSTATE_TOPIC' \
    "$UNITREE_ROOT/src/unitree_r1/state_reader.py"
then
    echo "[PASS] LowState is used through subscriber path"
else
    echo "[FAIL] LowState subscriber path not confirmed"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 7. RUNTIME CAPABILITY DECLARATION"
echo "------------------------------------------------------------"

if grep -q '"custom_motion_controller": False' \
    "$UNITREE_ROOT/src/unitree_r1/loco_client.py" \
    && grep -q '"lowcmd_publisher": False' \
    "$UNITREE_ROOT/src/unitree_r1/loco_client.py"
then
    echo "[PASS] Runtime declares no custom motion controller and no LowCmd publisher"
else
    echo "[FAIL] Expected safe capability declarations missing"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 8. COMMAND MANAGER SOFTWARE TEST"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -m pytest -q \
    "$UNITREE_ROOT/tests/test_command_manager.py"
then
    echo "[PASS] R1CommandManager software tests"
else
    echo "[FAIL] R1CommandManager software tests"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 9. ARM DASHBOARD READ ADAPTER TEST"
echo "------------------------------------------------------------"

if PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 \
    "$UNITREE_ROOT/tests/section83_arm_action_dashboard_adapter_test.py"
then
    echo "[PASS] Existing arm-action dashboard read adapter"
else
    echo "[FAIL] Existing arm-action dashboard read adapter"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 10. IMPORT EXISTING UNITREE RUNTIME FACADE"
echo "------------------------------------------------------------"

if PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 - <<'PY'
from unitree_r1.robot import R1Robot
from unitree_r1.command_manager import R1CommandManager
from unitree_r1.audited_loco_client import R1AuditedLocoClient

print("[PASS] R1Robot import")
print("[PASS] R1CommandManager import")
print("[PASS] R1AuditedLocoClient import")

print()
print("Authoritative chain:")
print(
    "R1Robot -> R1CommandManager -> "
    "R1AuditedLocoClient -> official high-level SDK path"
)
PY
then
    echo "[PASS] Existing Unitree runtime stack imports"
else
    echo "[FAIL] Existing Unitree runtime stack import"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 11. ARM ACTION ADAPTER ROLE"
echo "------------------------------------------------------------"

if grep -q 'def build_dashboard_view' \
    "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py" \
    && grep -q 'def load_dashboard_view' \
    "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py" \
    && grep -q 'def validate_dashboard_view' \
    "$UNITREE_ROOT/src/unitree_r1/arm_action_dashboard_adapter.py"
then
    echo "[PASS] Arm action dashboard adapter confirmed as read/view surface"
else
    echo "[FAIL] Arm action dashboard adapter role not confirmed"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 12. BOOSTER DASHBOARD MUST STILL BE UNMODIFIED"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || AUDIT_OK=false

echo "Git status:"
git status --short

if git diff --quiet -- dashboard \
    && git diff --cached --quiet -- dashboard
then
    echo "[PASS] Dashboard tracked files remain unchanged"
else
    echo "[FAIL] Dashboard tracked files changed during audit"
    AUDIT_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 13. FINAL SECTION 36B AUDIT RESULT"
echo "------------------------------------------------------------"

if [ "$AUDIT_OK" = true ]; then
    echo
    echo "============================================================"
    echo " [PASS] SECTION 36B AUDIT - UNITREE R1 ADAPTER BOUNDARY"
    echo "============================================================"
    echo
    echo "Approved integration boundary:"
    echo
    echo " Browser"
    echo "   |"
    echo "   v"
    echo " Common FastAPI dashboard"
    echo "   |"
    echo "   v"
    echo " UnitreeR1Adapter"
    echo "   |"
    echo "   v"
    echo " existing R1Robot"
    echo "   |"
    echo "   v"
    echo " existing R1CommandManager"
    echo "   |"
    echo "   v"
    echo " existing R1AuditedLocoClient"
    echo "   |"
    echo "   v"
    echo " existing R1LocoClient"
    echo "   |"
    echo "   v"
    echo " official Unitree high-level SDK"
    echo "   |"
    echo "   v"
    echo " factory Unitree controller"
    echo
    echo "Rules confirmed:"
    echo "  [PASS] no second command manager"
    echo "  [PASS] no dashboard-to-SDK direct path"
    echo "  [PASS] no AI-to-SDK direct path"
    echo "  [PASS] no LowCmd writer"
    echo "  [PASS] no custom motion controller"
    echo "  [PASS] LowState read-only telemetry allowed"
    echo "  [PASS] existing arm dashboard adapter retained as read/view layer"
    echo
    echo "[IMPLEMENTED - TEST LATER] Physical Unitree R1 execution"
else
    echo
    echo "============================================================"
    echo " [FAIL] SECTION 36B AUDIT - UNITREE R1 ADAPTER BOUNDARY"
    echo "============================================================"
    echo
    echo "Do not implement the common Unitree adapter yet."
fi

echo
echo "============================================================"
echo " END SECTION 36B AUDIT"
echo "============================================================"
echo
```

If this gives the expected `[PASS] SECTION 36B AUDIT`, the next step will finally be the **36B implementation itself**: modifying the Booster dashboard's `UnitreeR1Adapter` so it reuses `R1Robot`/`R1CommandManager`, initially with commands disabled by default and hardware execution remaining `[IMPLEMENTED - TEST LATER]`.

Still **no commit** for this audit-only step.

## Prompt:
10/2/2026, 8:10:31 PM

[Attachment: Pasted text(20261003-031021).txt]

## Response:
10/2/2026, 8:10:36 PM · gpt-5-6-thinking

I checked the uploaded file. It contains the **36B-02R Bash audit script itself**, not the terminal output from running it. For example, it defines `AUDIT_OK=true` and the LowCmd checks rather than showing their results. `Pasted text.txt` `Pasted text.txt`

The bottom of the file also contains the conditional that *would print* `[PASS] SECTION 36B AUDIT - UNITREE R1 ADAPTER BOUNDARY`; it does not show that this PASS actually occurred. `Pasted text.txt`

So according to your workflow rule, **we cannot start implementation or commit yet**.

Please run that block in WSL. The result I need should end with either:

`[PASS] SECTION 36B AUDIT - UNITREE R1 ADAPTER BOUNDARY`

or

`[FAIL] SECTION 36B AUDIT - UNITREE R1 ADAPTER BOUNDARY`

Once you paste the **execution output**, if it passes I’ll move directly to the actual **Section 36B UnitreeR1Adapter implementation**, with no extra audit round unless the logs expose a real issue.

## Prompt:
10/2/2026, 8:12:40 PM

[Attachment: Pasted text(20261003-031235).txt]

## Response:
10/2/2026, 8:12:43 PM · gpt-5-6-thinking

The audit is a clean PASS. The verified boundary is now locked: `UnitreeR1Adapter → R1Robot → R1CommandManager → audited/high-level Unitree client`; no LowCmd, no custom controller, and physical execution stays TEST LATER. 

For the first implementation step, I’m keeping the adapter **lazy and command-disabled by default** so dashboard imports/tests cannot accidentally initialize hardware or send motion.

> **Implementing the adapter**
>
> I’m ready to add the Unitree R1 adapter with lazy SDK loading, explicit capability metadata, safe unavailable-status handling, and focused tests. I’ll preserve current behavior until runtime integration is requested.
>
> **Implemented the adapter**
>
> 
>
> **Writing the adapter**
>
> I’m adding a lazy, testable adapter that reports capabilities without requiring hardware, loads the runtime only when requested, and keeps command execution disabled by default until explicitly enabled.
>
> Worked for 37s

Run this as **Section 36B-03 - Unitree R1 adapter implementation**. It modifies only the Booster dashboard adapter/test layer; it does not touch Unitree factory/runtime code and does not enable physical commands.

```bash
cd /home/member1/robot_project/booster_t2

echo
echo "============================================================"
echo " BOOSTER T2 + UNITREE R1"
echo " SECTION 36B - UNITREE R1 ADAPTER"
echo " STEP 36B-03 - COMMON DASHBOARD UNITREE ADAPTER IMPLEMENTATION"
echo "============================================================"
echo

BOOSTER_ROOT="/home/member1/robot_project/booster_t2"
UNITREE_ROOT="/home/member1/robot_project/unitree_r1"
BACKEND="$BOOSTER_ROOT/dashboard/backend"

SECTION_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. PRE-IMPLEMENTATION CHECK"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || SECTION_OK=false

echo "Branch:"
git branch --show-current

echo
echo "Status:"
git status --short

if [ -f "$BACKEND/app/robots/unitree_r1.py" ]; then
    echo "[PASS] Existing UnitreeR1Adapter found"
else
    echo "[FAIL] UnitreeR1Adapter file missing"
    SECTION_OK=false
fi

if [ -f "$UNITREE_ROOT/src/unitree_r1/robot.py" ] \
    && [ -f "$UNITREE_ROOT/src/unitree_r1/command_manager.py" ]
then
    echo "[PASS] Existing Unitree runtime facade available"
else
    echo "[FAIL] Existing Unitree runtime facade unavailable"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 2. IMPLEMENT UNITREE R1 COMMON DASHBOARD ADAPTER"
echo "------------------------------------------------------------"

if [ "$SECTION_OK" = true ]; then

cat > "$BACKEND/app/robots/unitree_r1.py" <<'PY'
"""Unitree R1 common-dashboard adapter.

This adapter is the boundary between the shared browser dashboard and the
already-developed Unitree R1 application runtime.

Approved command path:

    common dashboard
        -> UnitreeR1Adapter
        -> existing R1Robot
        -> existing R1CommandManager
        -> existing R1AuditedLocoClient
        -> existing R1LocoClient
        -> official Unitree high-level SDK
        -> Unitree factory controller

Important:

* No Unitree SDK is imported directly by the common dashboard adapter.
* No custom motion controller is implemented here.
* No custom gait controller is implemented here.
* No direct joint command path is implemented here.
* No LowCmd path is implemented here.
* Runtime creation is lazy.
* Command execution is disabled by default.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
import sys
from typing import Any, Callable

from app.models.robots import (
    RobotCapabilitySummary,
    RobotDescriptor,
)
from app.robots.base import RobotAdapter

UNITREE_R1_WORKSPACE = Path(
    "/home/member1/robot_project/unitree_r1"
)

UNITREE_R1_SOURCE = (
    UNITREE_R1_WORKSPACE
    / "src"
)

class UnitreeR1Adapter(RobotAdapter):
    """Shared-dashboard boundary for the Unitree R1 runtime."""

    def __init__(
        self,
        *,
        runtime_factory: Callable[..., Any] | None = None,
        command_execution_enabled: bool = False,
    ) -> None:
        self._runtime_factory = runtime_factory
        self._runtime = None

        # Safety invariant:
        #
        # The registry creates this adapter with the default False value.
        # Merely selecting/loading the dashboard therefore cannot authorize
        # physical Unitree commands.
        self._command_execution_enabled = bool(
            command_execution_enabled
        )

    @property
    def descriptor(self) -> RobotDescriptor:
        return RobotDescriptor(
            id="unitree_r1",
            name="Unitree R1",
            manufacturer="Unitree Robotics",
            model="R1",
            workspace=str(
                UNITREE_R1_WORKSPACE
            ),
            adapter="UnitreeR1Adapter",

            # Keep selection disabled during Section 36B.
            #
            # The runtime boundary is implemented here, but activation in the
            # shared selector/API is a separate integration step.
            integration_state="integration_pending",

            capabilities=RobotCapabilitySummary(
                telemetry=True,
                teleop=True,
                motions=True,
                sensors=True,
                perception=False,
                navigation=False,
                manipulation=False,
                audio=False,
                ai=False,
            ),
        )

    @property
    def command_execution_enabled(self) -> bool:
        return self._command_execution_enabled

    @property
    def runtime_loaded(self) -> bool:
        return self._runtime is not None

    def _load_runtime_factory(
        self,
    ) -> Callable[..., Any]:
        """Resolve the existing Unitree R1 facade lazily.

        Import resolution happens only when the runtime is explicitly needed.
        Dashboard startup and robot-registry enumeration therefore do not
        initialize Unitree DDS/SDK resources.
        """

        if self._runtime_factory is not None:
            return self._runtime_factory

        source_path = str(
            UNITREE_R1_SOURCE
        )

        if source_path not in sys.path:
            sys.path.insert(
                0,
                source_path,
            )

        module = import_module(
            "unitree_r1.robot"
        )

        runtime_class = getattr(
            module,
            "R1Robot",
        )

        self._runtime_factory = runtime_class

        return runtime_class

    def get_runtime(
        self,
    ) -> Any:
        """Return the existing R1Robot facade, creating it lazily."""

        if self._runtime is None:
            runtime_factory = (
                self._load_runtime_factory()
            )

            self._runtime = runtime_factory(
                enable_commands=(
                    self._command_execution_enabled
                )
            )

        return self._runtime

    def get_runtime_status(
        self,
    ) -> dict[str, Any]:
        """Return dashboard-facing Unitree adapter status.

        This method deliberately does not instantiate R1Robot just to answer
        registry/status requests.
        """

        status: dict[str, Any] = {
            "robot_id": "unitree_r1",
            "adapter": "UnitreeR1Adapter",
            "runtime_boundary": "R1Robot",
            "runtime_loaded": self.runtime_loaded,
            "command_execution_enabled": (
                self.command_execution_enabled
            ),
            "hardware_tested": False,
            "physical_execution": "test_later",
        }

        if not self.runtime_loaded:
            status["runtime_status"] = (
                "not_loaded"
            )
            return status

        runtime = self._runtime

        get_system_status = getattr(
            runtime,
            "get_system_status",
            None,
        )

        if callable(
            get_system_status
        ):
            status["runtime_status"] = (
                "loaded"
            )
            status["system"] = (
                get_system_status()
            )
        else:
            status["runtime_status"] = (
                "loaded"
            )

        return status

    def execute_command(
        self,
        command: str,
        **kwargs: Any,
    ) -> Any:
        """Dispatch through the existing R1CommandManager.

        There is intentionally no SDK call in this method.

        Commands are rejected before runtime creation unless this adapter was
        explicitly constructed with command_execution_enabled=True.
        """

        if not self.command_execution_enabled:
            raise PermissionError(
                "Unitree R1 dashboard command execution "
                "is disabled"
            )

        runtime = self.get_runtime()

        command_manager = getattr(
            runtime,
            "command",
            None,
        )

        if command_manager is None:
            raise RuntimeError(
                "Unitree R1 runtime does not expose "
                "R1CommandManager through runtime.command"
            )

        execute = getattr(
            command_manager,
            "execute",
            None,
        )

        if not callable(
            execute
        ):
            raise RuntimeError(
                "Unitree R1 command manager does not expose "
                "the expected execute() dispatcher"
            )

        return execute(
            command,
            **kwargs,
        )
PY

    echo "[PASS] UnitreeR1Adapter implementation written"
else
    echo "[FAIL] Pre-implementation checks failed"
fi

echo
echo "------------------------------------------------------------"
echo " 3. ADD SOFTWARE-ONLY ADAPTER TESTS"
echo "------------------------------------------------------------"

if [ "$SECTION_OK" = true ]; then

cat > "$BACKEND/tests/test_unitree_r1_adapter.py" <<'PY'
"""Section 36B Unitree R1 common-dashboard adapter tests."""

from app.robots.unitree_r1 import (
    UnitreeR1Adapter,
)

class FakeCommandManager:
    def __init__(self):
        self.calls = []

    def execute(
        self,
        command,
        **kwargs,
    ):
        self.calls.append(
            (
                command,
                kwargs,
            )
        )

        return {
            "accepted": True,
            "command": command,
            "kwargs": kwargs,
        }

class FakeRuntime:
    def __init__(
        self,
        *,
        enable_commands=False,
    ):
        self.enable_commands = (
            bool(
                enable_commands
            )
        )
        self.command = (
            FakeCommandManager()
        )

    def get_system_status(self):
        return {
            "fake_runtime": True,
            "enable_commands": (
                self.enable_commands
            ),
        }

class RuntimeFactory:
    def __init__(self):
        self.calls = []
        self.instances = []

    def __call__(
        self,
        *,
        enable_commands=False,
    ):
        self.calls.append(
            {
                "enable_commands": (
                    enable_commands
                )
            }
        )

        runtime = FakeRuntime(
            enable_commands=(
                enable_commands
            )
        )

        self.instances.append(
            runtime
        )

        return runtime

def test_descriptor_preserves_pending_selection_state():
    adapter = UnitreeR1Adapter()

    descriptor = adapter.descriptor

    assert descriptor.id == "unitree_r1"
    assert descriptor.adapter == "UnitreeR1Adapter"

    # Section 36B implements the runtime boundary but does not yet make
    # Unitree selectable in the shared dashboard.
    assert (
        descriptor.integration_state
        == "integration_pending"
    )

def test_descriptor_reports_implemented_runtime_capabilities():
    adapter = UnitreeR1Adapter()

    capabilities = (
        adapter.descriptor.capabilities
    )

    assert capabilities.telemetry is True
    assert capabilities.teleop is True
    assert capabilities.motions is True
    assert capabilities.sensors is True

    assert capabilities.perception is False
    assert capabilities.navigation is False
    assert capabilities.manipulation is False
    assert capabilities.audio is False
    assert capabilities.ai is False

def test_runtime_is_lazy():
    factory = RuntimeFactory()

    adapter = UnitreeR1Adapter(
        runtime_factory=factory,
    )

    assert adapter.runtime_loaded is False
    assert factory.calls == []

    status = adapter.get_runtime_status()

    assert status["runtime_loaded"] is False
    assert status["runtime_status"] == "not_loaded"

    # Merely requesting dashboard status must not create hardware runtime.
    assert factory.calls == []

def test_commands_disabled_by_default_without_runtime_creation():
    factory = RuntimeFactory()

    adapter = UnitreeR1Adapter(
        runtime_factory=factory,
    )

    try:
        adapter.execute_command(
            "start"
        )
    except PermissionError as exc:
        assert (
            "command execution is disabled"
            in str(exc)
        )
    else:
        raise AssertionError(
            "disabled Unitree command was not rejected"
        )

    # Safety property:
    # rejected commands must not even instantiate the Unitree runtime.
    assert factory.calls == []
    assert adapter.runtime_loaded is False

def test_enabled_adapter_uses_existing_runtime_command_dispatcher():
    factory = RuntimeFactory()

    adapter = UnitreeR1Adapter(
        runtime_factory=factory,
        command_execution_enabled=True,
    )

    result = adapter.execute_command(
        "move",
        vx=0.1,
        vy=0.0,
        omega=0.0,
    )

    assert result["accepted"] is True
    assert result["command"] == "move"

    assert len(
        factory.calls
    ) == 1

    assert (
        factory.calls[0][
            "enable_commands"
        ]
        is True
    )

    runtime = (
        factory.instances[0]
    )

    assert runtime.command.calls == [
        (
            "move",
            {
                "vx": 0.1,
                "vy": 0.0,
                "omega": 0.0,
            },
        )
    ]

def test_runtime_is_reused_after_first_creation():
    factory = RuntimeFactory()

    adapter = UnitreeR1Adapter(
        runtime_factory=factory,
        command_execution_enabled=True,
    )

    adapter.execute_command(
        "start"
    )

    adapter.execute_command(
        "wave_hand",
        continuous=False,
    )

    assert len(
        factory.calls
    ) == 1

    assert len(
        factory.instances
    ) == 1

    assert (
        factory.instances[0]
        .command.calls
    ) == [
        (
            "start",
            {},
        ),
        (
            "wave_hand",
            {
                "continuous": False,
            },
        ),
    ]

def test_loaded_runtime_status_uses_existing_facade():
    factory = RuntimeFactory()

    adapter = UnitreeR1Adapter(
        runtime_factory=factory,
        command_execution_enabled=True,
    )

    adapter.get_runtime()

    status = (
        adapter.get_runtime_status()
    )

    assert status["runtime_loaded"] is True
    assert status["runtime_status"] == "loaded"

    assert status[
        "command_execution_enabled"
    ] is True

    assert status["system"] == {
        "fake_runtime": True,
        "enable_commands": True,
    }

def test_physical_execution_remains_test_later():
    adapter = UnitreeR1Adapter()

    status = (
        adapter.get_runtime_status()
    )

    assert status[
        "hardware_tested"
    ] is False

    assert status[
        "physical_execution"
    ] == "test_later"
PY

    echo "[PASS] Unitree adapter software tests written"
else
    echo "[FAIL] Tests not written because implementation precheck failed"
fi

echo
echo "------------------------------------------------------------"
echo " 4. PYTHON SYNTAX CHECK"
echo "------------------------------------------------------------"

cd "$BACKEND" || SECTION_OK=false

if python3 -m py_compile \
    app/robots/unitree_r1.py \
    tests/test_unitree_r1_adapter.py
then
    echo "[PASS] Unitree dashboard adapter syntax"
else
    echo "[FAIL] Unitree dashboard adapter syntax"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 5. VERIFY COMMON ADAPTER DOES NOT IMPORT UNITREE SDK"
echo "------------------------------------------------------------"

SDK_IMPORTS="$(
    grep -nE \
        'unitree_sdk2|unitree_sdk2py|LocoClient|LowCmd|MotorCmd' \
        "$BACKEND/app/robots/unitree_r1.py" \
        2>/dev/null
)"

if [ -n "$SDK_IMPORTS" ]; then
    echo "[AUDIT] Matches found:"
    printf '%s\n' "$SDK_IMPORTS"

    CODE_SDK_IMPORTS="$(
        grep -nE \
            '^[[:space:]]*(from|import)[[:space:]].*(unitree_sdk2|unitree_sdk2py|LocoClient|LowCmd|MotorCmd)' \
            "$BACKEND/app/robots/unitree_r1.py" \
            2>/dev/null
    )"

    if [ -n "$CODE_SDK_IMPORTS" ]; then
        echo "[FAIL] Direct Unitree SDK import found in common adapter"
        printf '%s\n' "$CODE_SDK_IMPORTS"
        SECTION_OK=false
    else
        echo "[PASS] Matches are documentation only; no direct SDK imports"
    fi
else
    echo "[PASS] No Unitree SDK references in common adapter"
fi

echo
echo "------------------------------------------------------------"
echo " 6. UNITREE ADAPTER SOFTWARE TEST"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python3 -m pytest -q \
    tests/test_unitree_r1_adapter.py
then
    echo "[PASS] Section 36B Unitree adapter software tests"
else
    echo "[FAIL] Section 36B Unitree adapter software tests"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 7. MULTI-ROBOT REGISTRY REGRESSION"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python3 -m pytest -q \
    tests/test_robots.py
then
    echo "[PASS] Multi-robot registry/API regression"
else
    echo "[FAIL] Multi-robot registry/API regression"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 8. FULL BOOSTER DASHBOARD BACKEND REGRESSION"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python3 -m pytest -q tests
then
    echo "[PASS] Full dashboard backend regression"
else
    echo "[FAIL] Full dashboard backend regression"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 9. VERIFY REAL UNITREE COMMAND MANAGER STILL PASSES"
echo "------------------------------------------------------------"

cd "$UNITREE_ROOT" || SECTION_OK=false

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -m pytest -q \
    tests/test_command_manager.py
then
    echo "[PASS] Existing R1CommandManager regression"
else
    echo "[FAIL] Existing R1CommandManager regression"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 10. STATIC REAL-RUNTIME IMPORT BOUNDARY CHECK"
echo "------------------------------------------------------------"

if PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 - <<'PY'
from unitree_r1.robot import R1Robot
from unitree_r1.command_manager import R1CommandManager
from unitree_r1.audited_loco_client import R1AuditedLocoClient

print("[PASS] R1Robot")
print("[PASS] R1CommandManager")
print("[PASS] R1AuditedLocoClient")

print()
print(
    "Verified runtime boundary: "
    "R1Robot -> R1CommandManager -> "
    "R1AuditedLocoClient"
)
PY
then
    echo "[PASS] Real Unitree runtime boundary imports"
else
    echo "[FAIL] Real Unitree runtime boundary imports"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 11. SOURCE POLICY AUDIT"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || SECTION_OK=false

if grep -q 'runtime.command' \
    "$BACKEND/app/robots/unitree_r1.py" \
    && grep -q 'command_manager.*execute\|execute(' \
    "$BACKEND/app/robots/unitree_r1.py"
then
    echo "[PASS] Adapter delegates through existing Unitree command manager"
else
    echo "[FAIL] Expected Unitree command-manager delegation missing"
    SECTION_OK=false
fi

if grep -q 'command_execution_enabled: bool = False' \
    "$BACKEND/app/robots/unitree_r1.py"
then
    echo "[PASS] Physical command execution defaults OFF"
else
    echo "[FAIL] Physical command execution does not default OFF"
    SECTION_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 12. GIT DIFF - REVIEW ONLY"
echo "------------------------------------------------------------"

git status --short

echo
git diff -- \
    dashboard/backend/app/robots/unitree_r1.py \
    dashboard/backend/tests/test_unitree_r1_adapter.py

echo
echo "------------------------------------------------------------"
echo " 13. FINAL SECTION 36B-03 RESULT"
echo "------------------------------------------------------------"

if [ "$SECTION_OK" = true ]; then
    echo
    echo "============================================================"
    echo " [PASS] SECTION 36B-03 - UNITREE R1 ADAPTER IMPLEMENTATION"
    echo "============================================================"
    echo
    echo "Implemented:"
    echo "  [PASS] common UnitreeR1Adapter runtime boundary"
    echo "  [PASS] lazy R1Robot loading"
    echo "  [PASS] existing R1CommandManager reused"
    echo "  [PASS] existing audited Unitree command path reused"
    echo "  [PASS] commands disabled by default"
    echo "  [PASS] no dashboard-to-SDK direct import"
    echo "  [PASS] no LowCmd path"
    echo "  [PASS] no custom motion/gait controller"
    echo "  [PASS] Unitree remains integration_pending/select-disabled"
    echo
    echo "[IMPLEMENTED - TEST LATER] Physical Unitree R1 execution"
    echo
    echo "DO NOT COMMIT YET."
    echo "Show this PASS log first."
else
    echo
    echo "============================================================"
    echo " [FAIL] SECTION 36B-03 - UNITREE R1 ADAPTER IMPLEMENTATION"
    echo "============================================================"
    echo
    echo "Do not commit."
    echo "Keep the terminal open and return the FAIL output."
fi

echo
echo "============================================================"
echo " END SECTION 36B-03"
echo "============================================================"
echo
```

A couple of deliberate choices here: Unitree stays `integration_pending` for now, so **36B does not silently enable RobotSelector selection**, and the registry-created adapter keeps command execution OFF. The verified Unitree tests already proved the command manager and arm dashboard layer are healthy, including 6/6 command-manager tests and 16/16 arm-dashboard checks. `Pasted text.txt`

If this ends with `[PASS] SECTION 36B-03`, send me that output. **No commit yet**, per your workflow.

## Prompt:
10/2/2026, 8:15:21 PM

[Attachment: Pasted text(20261003-031513).txt]

## Response:
10/2/2026, 8:15:25 PM · gpt-5-6-thinking

I’m checking the tail of the run now. The tests shown so far are passing, but your log also contains `less` pager output and shell quoting errors during the diff review, so I want to verify whether the section actually reached its final PASS or got interrupted there.

> **Verified final implementation pass/fail status**
>
> 
>
> **Searching file markers and tail content**
>
>
> **Searched file markers and tail content**
>
> 
>
> Worked for 33s

The implementation itself looks good, but **Section 36B-03 did not complete cleanly**.

The important tests that actually ran all passed:

- Unitree adapter software tests: PASS. `Pasted text.txt`
- Multi-robot registry regression: PASS. `Pasted text.txt`
- Full Booster backend regression: PASS. `Pasted text.txt`
- Existing Unitree `R1CommandManager`: 6/6 PASS. `Pasted text.txt`
- Real runtime boundary imports: PASS. `Pasted text.txt`
- Command delegation and command-default-OFF policy: PASS. `Pasted text.txt`

The problem happened during `git diff`: Git invoked `less`, the terminal got trapped in pager/help output, and the shell produced quoting errors. `Pasted text.txt` The log never shows the **executed** final `[PASS] SECTION 36B-03`; it only contains the script line that would print it.

So do **not commit yet**. Run this short verification-only block. It disables Git paging and does not modify files:

```bash
cd /home/member1/robot_project/booster_t2

echo
echo "============================================================"
echo " SECTION 36B-03 - FINAL VERIFICATION"
echo "============================================================"
echo

BOOSTER_ROOT="/home/member1/robot_project/booster_t2"
UNITREE_ROOT="/home/member1/robot_project/unitree_r1"
BACKEND="$BOOSTER_ROOT/dashboard/backend"

VERIFY_OK=true

export GIT_PAGER=cat
export PAGER=cat

echo
echo "------------------------------------------------------------"
echo " 1. GIT STATUS"
echo "------------------------------------------------------------"

git status --short

echo
echo "------------------------------------------------------------"
echo " 2. PYTHON SYNTAX"
echo "------------------------------------------------------------"

cd "$BACKEND" || VERIFY_OK=false

if python3 -m py_compile \
    app/robots/unitree_r1.py \
    tests/test_unitree_r1_adapter.py
then
    echo "[PASS] Python syntax"
else
    echo "[FAIL] Python syntax"
    VERIFY_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 3. UNITREE ADAPTER TEST"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python3 -m pytest -q \
    tests/test_unitree_r1_adapter.py
then
    echo "[PASS] Unitree adapter tests"
else
    echo "[FAIL] Unitree adapter tests"
    VERIFY_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 4. MULTI-ROBOT REGRESSION"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python3 -m pytest -q \
    tests/test_robots.py
then
    echo "[PASS] Multi-robot regression"
else
    echo "[FAIL] Multi-robot regression"
    VERIFY_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 5. FULL BACKEND REGRESSION"
echo "------------------------------------------------------------"

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    python3 -m pytest -q tests
then
    echo "[PASS] Full backend regression"
else
    echo "[FAIL] Full backend regression"
    VERIFY_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 6. REAL UNITREE COMMAND MANAGER REGRESSION"
echo "------------------------------------------------------------"

cd "$UNITREE_ROOT" || VERIFY_OK=false

if PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
    PYTHONPATH="$UNITREE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -m pytest -q \
    tests/test_command_manager.py
then
    echo "[PASS] Existing R1CommandManager regression"
else
    echo "[FAIL] Existing R1CommandManager regression"
    VERIFY_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 7. POLICY CHECKS"
echo "------------------------------------------------------------"

cd "$BOOSTER_ROOT" || VERIFY_OK=false

if grep -q 'command_execution_enabled: bool = False' \
    "$BACKEND/app/robots/unitree_r1.py"
then
    echo "[PASS] Commands default OFF"
else
    echo "[FAIL] Commands do not default OFF"
    VERIFY_OK=false
fi

if grep -q 'runtime.command' \
    "$BACKEND/app/robots/unitree_r1.py"
then
    echo "[PASS] Existing R1CommandManager path reused"
else
    echo "[FAIL] Existing command-manager path not found"
    VERIFY_OK=false
fi

DIRECT_SDK_IMPORTS="$(
    grep -nE \
        '^[[:space:]]*(from|import)[[:space:]].*(unitree_sdk2|unitree_sdk2py|LowCmd|MotorCmd)' \
        "$BACKEND/app/robots/unitree_r1.py" \
        2>/dev/null
)"

if [ -z "$DIRECT_SDK_IMPORTS" ]; then
    echo "[PASS] No direct SDK/LowCmd import"
else
    echo "[FAIL] Direct SDK/LowCmd import found"
    printf '%s\n' "$DIRECT_SDK_IMPORTS"
    VERIFY_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 8. COMPACT DIFF SUMMARY"
echo "------------------------------------------------------------"

git --no-pager diff --stat -- \
    dashboard/backend/app/robots/unitree_r1.py \
    dashboard/backend/tests/test_unitree_r1_adapter.py

echo
echo "Changed files:"
git status --short -- \
    dashboard/backend/app/robots/unitree_r1.py \
    dashboard/backend/tests/test_unitree_r1_adapter.py

echo
echo "------------------------------------------------------------"
echo " 9. FINAL RESULT"
echo "------------------------------------------------------------"

if [ "$VERIFY_OK" = true ]; then
    echo
    echo "============================================================"
    echo " [PASS] SECTION 36B-03 - UNITREE R1 ADAPTER IMPLEMENTATION"
    echo "============================================================"
    echo
    echo " [PASS] common UnitreeR1Adapter runtime boundary"
    echo " [PASS] lazy R1Robot loading"
    echo " [PASS] existing R1CommandManager reused"
    echo " [PASS] command execution defaults OFF"
    echo " [PASS] no direct SDK path"
    echo " [PASS] no LowCmd path"
    echo " [PASS] Booster regressions pass"
    echo
    echo "[IMPLEMENTED - TEST LATER] Physical Unitree R1 execution"
else
    echo
    echo "============================================================"
    echo " [FAIL] SECTION 36B-03 - UNITREE R1 ADAPTER IMPLEMENTATION"
    echo "============================================================"
    echo
    echo "Do not commit."
fi

echo
echo "============================================================"
echo " END SECTION 36B-03 FINAL VERIFICATION"
echo "============================================================"
echo
```

If that prints the final PASS, I’ll give you the **Section 36B-03-specific `git add` + commit commands** next. No push.

## Prompt:
10/2/2026, 8:18:19 PM

[Attachment: Pasted text(20261003-031816).txt]

## Response:
10/2/2026, 8:18:20 PM · gpt-5-6-thinking

Section **36B-03 passed cleanly**. The final verification confirms syntax, adapter tests, multi-robot regression, full backend regression, Unitree command-manager regression, command-default-OFF, no direct SDK/LowCmd import, and the final section PASS. `Pasted text.txt` `Pasted text.txt` `Pasted text.txt` `Pasted text.txt`

There are also two stray untracked files in the repo status:

- `"PASS log first.\""`
- `"ting R1CommandManager reused\""`

Those clearly came from the earlier broken terminal paste and should **not** be committed. `Pasted text.txt`

Run this Git step now:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " SECTION 36B-03 - GIT COMMIT"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. CURRENT STATUS"
echo "------------------------------------------------------------"

git status --short

echo
echo "------------------------------------------------------------"
echo " 2. REMOVE STRAY TERMINAL ARTIFACTS"
echo "------------------------------------------------------------"

rm -f -- \
  'PASS log first.\"' \
  'ting R1CommandManager reused\"'

echo
echo "Status after cleanup:"
git status --short

echo
echo "------------------------------------------------------------"
echo " 3. REVIEW INTENDED DIFF"
echo "------------------------------------------------------------"

git --no-pager diff -- \
  dashboard/backend/app/robots/unitree_r1.py \
  dashboard/backend/tests/test_unitree_r1_adapter.py

echo
echo "------------------------------------------------------------"
echo " 4. STAGE SECTION 36B-03"
echo "------------------------------------------------------------"

git add \
  dashboard/backend/app/robots/unitree_r1.py \
  dashboard/backend/tests/test_unitree_r1_adapter.py

echo
echo "Staged files:"
git diff --cached --name-only

echo
echo "------------------------------------------------------------"
echo " 5. COMMIT"
echo "------------------------------------------------------------"

git commit -m "section 36B-03. Unitree R1 dashboard adapter"

echo
echo "------------------------------------------------------------"
echo " 6. VERIFY COMMIT"
echo "------------------------------------------------------------"

git status --short
git log -1 --oneline

echo
echo "============================================================"
echo " SECTION 36B-03 COMMIT COMPLETE"
echo "============================================================"
echo
```

Do **not push**. After you show me the commit output, we can continue to the next Section 36B step.

## Prompt:
10/2/2026, 8:18:55 PM

I will develop the dashboard by codex.
I will no develop at a once.
I will develop stage by stage
I will designed the development stage.
and develop stage one by one

give me stage list first

## Response:
10/2/2026, 8:19:03 PM · gpt-5-6-thinking

Yes. For Codex, I recommend treating the dashboard as a **separate staged product**, where each stage has one clear objective, tests, and Git commit. We should **not ask Codex to build the whole dashboard at once**.

For your shared **Booster T2 + Unitree R1 dashboard**, I would use this development roadmap:

| Stage | Development stage | Main result |
|---|---|---|
| **01** | Dashboard requirements & architecture lock | Final architecture, pages, robot abstraction, safety rules |
| **02** | Frontend design system | Colors, typography, spacing, cards, buttons, status colors |
| **03** | Application shell | Sidebar, top bar, content area, responsive layout |
| **04** | Multi-robot selector | Booster T2 / Unitree R1 switching framework |
| **05** | Common frontend data model | Shared TS types for robot state, health, commands |
| **06** | Common backend API model | Standard FastAPI response/request contracts |
| **07** | Robot adapter framework | Common `RobotAdapter` interface and registry |
| **08** | Booster T2 adapter integration | Connect existing Booster backend/runtime |
| **09** | Unitree R1 adapter integration | Connect `R1Robot → R1CommandManager` path |
| **10** | Dashboard connection manager | Online/offline/reconnecting/error state handling |
| **11** | Global health/status system | Robot/PC/network/runtime health model |
| **12** | Overview page | Overall robot state and high-level health |
| **13** | Teleop page - UI | Joystick/buttons/speed controls, UI only first |
| **14** | Teleop page - backend bridge | Safe adapter-based movement command routing |
| **15** | Motions page - UI | Built-in motion/action catalogue |
| **16** | Motions page - execution bridge | Execute official Booster/Unitree built-in actions |
| **17** | Sensors page framework | Common sensor cards/status architecture |
| **18** | IMU / joint-state visualization | Orientation, joint values, freshness |
| **19** | Camera visualization | RGB/depth/camera state |
| **20** | LiDAR visualization | Scan/point-cloud/status view where supported |
| **21** | Audio visualization | Microphone/speaker state where supported |
| **22** | Safety page | E-stop/status/faults/command-authority visibility |
| **23** | Perception page shell | Detection/tracking/scene UI framework |
| **24** | Object detection UI | Camera detections, classes, confidence, tracking |
| **25** | Navigation page shell | Map/pose/goal/navigation status |
| **26** | SLAM/map visualization | Robot pose, map, trajectory, localization |
| **27** | Navigation command integration | Goal/stop/cancel through supported high-level APIs |
| **28** | Manipulation page shell | Arm/task/action UI |
| **29** | Booster manipulation integration | Existing Booster high-level manipulation path |
| **30** | Unitree arm-action integration | Existing Unitree arm-action/runtime path |
| **31** | AI page shell | AI status, conversation, task interface |
| **32** | AI service architecture | AI backend separated from robot command authority |
| **33** | AI perception integration | AI consumes perception/state context |
| **34** | AI task planner integration | Planner → validated robot adapter requests |
| **35** | Voice interaction | ASR/TTS/conversation interface where available |
| **36** | Logs page | Runtime, command, fault, adapter and API logs |
| **37** | Replay page | Recorded sessions, telemetry playback |
| **38** | Settings page | Robot-independent dashboard configuration |
| **39** | Robot-specific settings | Booster/Unitree configuration panels |
| **40** | WebSocket live telemetry | Real-time shared streaming architecture |
| **41** | Performance optimization | Rendering rate, throttling, caching, payload size |
| **42** | Error/recovery UX | Connection loss, stale telemetry, backend failure UX |
| **43** | Permissions & command protection | Prevent accidental/unauthorized commands |
| **44** | Full responsive UI cleanup | Harmonize all pages and screen sizes |
| **45** | End-to-end mock testing | Full dashboard without physical robots |
| **46** | Booster T2 hardware acceptance | Physical Booster dashboard validation |
| **47** | Unitree R1 hardware acceptance | Physical R1 dashboard validation |
| **48** | Multi-robot switching acceptance | Switch robots without state/command leakage |
| **49** | Production build & deployment | Final frontend/backend runtime packaging |
| **50** | Dashboard v1.0 acceptance | Final regression, documentation, tagged release |

### Important development order

I would **not** build page-by-page immediately. The first part should establish the infrastructure:

**Stages 01-11**
→ foundation

**Stages 12-22**
→ basic robot monitoring/control

**Stages 23-30**
→ perception/navigation/manipulation

**Stages 31-35**
→ AI

**Stages 36-44**
→ operations and polish

**Stages 45-50**
→ acceptance and deployment

The control architecture should stay:

```text
Browser UI
    │
    ▼
Common Dashboard API
    │
    ▼
RobotAdapter
    │
    ├───────────────┐
    ▼               ▼
BoosterT2Adapter    UnitreeR1Adapter
    │               │
existing Booster    existing R1Robot
command layer       │
                    ▼
               R1CommandManager
                    │
                    ▼
             official high-level SDK
```

So Codex must **never** introduce:

```text
Browser → SDK directly               NO
AI → SDK directly                    NO
Dashboard → joint commands           NO
Dashboard → LowCmd                   NO
Custom locomotion controller         NO
Custom gait controller               NO
Replacement safety controller        NO
```

For each stage, I suggest we follow exactly this cycle:

```text
1. I give you the stage specification
        ↓
2. You give that specification to Codex
        ↓
3. Codex modifies only that stage's files
        ↓
4. Build / test
        ↓
5. You send me the result
        ↓
6. We inspect and fix it
        ↓
7. PASS
        ↓
8. Git commit
        ↓
9. Move to next stage
```

Given what we have already developed, **Stages 01, 04, 07, 08 and much of 09 already have foundation work**, so we should not blindly recreate them. We can audit the current code against this new 50-stage roadmap and mark each one as **DONE / PARTIAL / NOT STARTED** before giving Codex Stage 01.

## Prompt:
10/2/2026, 8:21:19 PM

start stage 01, give me prompt to claude. cosidering already developed

## Response:
10/2/2026, 8:21:26 PM · gpt-5-6-thinking

Yes. Since a lot of the foundation already exists, **Stage 01 should be an audit-and-lock stage, not a rebuild stage**.

The goal is to make Claude inspect the current Booster T2 dashboard and Unitree R1 integration, identify what is already implemented, and produce the final dashboard architecture/requirements baseline without duplicating existing work.

Use this prompt with Claude:

**document: Stage 01 - Dashboard Requirements and Architecture Lock**

You are working on an existing robotics dashboard project. Do NOT rebuild the project from scratch.

# PROJECT

We are developing one shared web dashboard for:

- Booster T2
- Unitree R1

ASIMOV is excluded because it has its own separate dashboard.

Development environment:

- WSL2 Ubuntu 22.04
- Booster workspace:
  `/home/member1/robot_project/booster_t2`
- Unitree R1 workspace:
  `/home/member1/robot_project/unitree_r1`
- Shared dashboard:
  `/home/member1/robot_project/booster_t2/dashboard`

Dashboard stack:

- React
- TypeScript
- Vite
- FastAPI
- REST
- WebSocket where appropriate

# IMPORTANT

This project is already partially developed.

Do NOT assume that Stage 01 starts from an empty repository.

Before changing anything, inspect the existing source tree and determine what is already implemented.

Some existing work already includes:

- multi-robot dashboard foundation
- robot abstraction
- robot registry
- Booster T2 adapter
- Unitree R1 adapter foundation
- robot descriptors
- robot capability model
- `/api/robots`
- `/api/robots/active`
- frontend robot models/services
- RobotSelector foundation
- common dashboard backend structure
- existing Booster dashboard backend
- existing Unitree R1 runtime stack

The Unitree R1 command architecture has already been verified as:

Browser/dashboard
→ UnitreeR1Adapter
→ existing R1Robot
→ existing R1CommandManager
→ existing R1AuditedLocoClient
→ existing R1LocoClient
→ official Unitree high-level SDK
→ Unitree factory controller

Do NOT create another Unitree command manager.

Do NOT create another Unitree locomotion layer.

Do NOT directly import Unitree SDK2 from the common dashboard layer.

# STAGE 01

## DASHBOARD REQUIREMENTS AND ARCHITECTURE LOCK

The purpose of this stage is to inspect the existing project and establish the authoritative architecture and development requirements for all following dashboard stages.

This stage should mostly be:

- audit
- documentation
- architecture normalization
- gap identification
- requirements lock

It should NOT implement major new dashboard functionality.

# STEP 1 - INSPECT THE EXISTING PROJECT

Inspect at minimum:

`/home/member1/robot_project/booster_t2/dashboard`

Especially inspect:

- backend structure
- frontend structure
- API routes
- robot models
- robot registry
- adapter classes
- Booster adapter
- Unitree adapter
- frontend robot services
- RobotSelector
- layout/navigation
- existing pages
- tests
- configuration files

Also inspect relevant Unitree R1 files under:

`/home/member1/robot_project/unitree_r1/src/unitree_r1`

Especially:

- `robot.py`
- `command_manager.py`
- `audited_loco_client.py`
- `loco_client.py`
- `state_reader.py`
- `arm_action_dashboard_adapter.py`

Do not modify Unitree runtime architecture during Stage 01.

# STEP 2 - CLASSIFY CURRENT IMPLEMENTATION

For each major dashboard subsystem, classify it as:

- DONE
- PARTIAL
- NOT STARTED
- NEEDS REFACTOR

At minimum classify:

1. application shell
2. frontend design system
3. sidebar/navigation
4. top bar/header
5. robot selector
6. robot registry
7. common Robot model
8. RobotAdapter abstraction
9. BoosterT2Adapter
10. UnitreeR1Adapter
11. REST API
12. WebSocket infrastructure
13. telemetry model
14. command model
15. health/status model
16. connection management
17. Overview page
18. Teleop page
19. Motions page
20. Sensors page
21. Safety page
22. Perception page
23. Navigation page
24. Manipulation page
25. AI page
26. Replay page
27. Logs page
28. Settings page
29. backend tests
30. frontend tests
31. build/deployment structure

Do not guess.

Determine status from actual source code.

# STEP 3 - LOCK THE DASHBOARD PAGE STRUCTURE

The shared dashboard should ultimately contain these main pages:

- Overview
- Teleop
- Motions
- Sensors
- Safety
- Perception
- Navigation
- Manipulation
- AI
- Replay
- Logs
- Settings

Do not add extra primary pages unless the existing project clearly requires them.

Robot-specific functionality should appear conditionally based on robot capabilities rather than creating completely separate dashboards.

# STEP 4 - LOCK THE SOFTWARE ARCHITECTURE

The required architecture is:

Browser UI
→ common frontend services
→ common FastAPI dashboard backend
→ RobotRegistry
→ RobotAdapter
→ robot-specific adapter
→ existing robot application/runtime layer
→ official vendor high-level SDK
→ vendor factory controller

For Booster T2:

Browser
→ FastAPI dashboard
→ BoosterT2Adapter
→ existing Booster application/runtime services
→ official Booster high-level SDK/interfaces
→ Booster factory controller

For Unitree R1:

Browser
→ FastAPI dashboard
→ UnitreeR1Adapter
→ existing R1Robot
→ existing R1CommandManager
→ existing R1AuditedLocoClient
→ existing R1LocoClient
→ official Unitree SDK2 high-level API
→ Unitree factory controller

# STEP 5 - LOCK SAFETY AND CONTROL RULES

These rules are mandatory.

The dashboard must NOT:

- implement a custom motion controller
- implement a custom gait controller
- implement custom balance control
- directly control motors
- directly control joints
- publish Unitree LowCmd
- create a LowCmd control path
- bypass official high-level SDK APIs
- bypass vendor factory controllers
- replace vendor safety systems
- allow frontend code to talk directly to robot SDKs
- allow AI code to directly invoke vendor SDKs
- duplicate an existing command authority
- silently enable physical commands at dashboard startup

The common dashboard layer must never directly import:

- Unitree `unitree_sdk2py`
- Unitree `LowCmd`
- motor command APIs
- direct joint control APIs

Read-only state such as Unitree LowState may be consumed by the existing runtime/state reader.

# STEP 6 - COMMAND AUTHORITY RULE

There must be exactly one application-level command authority per robot.

For Unitree R1, use the already existing:

`R1CommandManager`

Do not introduce:

- DashboardCommandManager
- UnitreeDashboardController
- secondary motion manager
- duplicate command dispatcher

The dashboard adapter should delegate to the existing command layer.

The same principle applies to Booster T2: use the existing high-level application/runtime command path.

# STEP 7 - AI ARCHITECTURE RULE

AI will be implemented later.

Lock the architecture now as:

AI
→ task/action request
→ dashboard/application validation layer
→ RobotAdapter
→ existing robot command authority
→ vendor high-level SDK
→ factory controller

AI must never directly invoke:

- SDK calls
- low-level DDS command topics
- motors
- joints
- LowCmd
- robot-specific transport

# STEP 8 - TELEMETRY ARCHITECTURE

Prefer a common robot-neutral telemetry model where practical.

Common categories should eventually support:

- robot connection
- runtime state
- command state
- joints
- IMU
- battery/power
- compute
- temperatures
- network
- camera
- lidar
- audio
- perception
- localization
- navigation
- manipulation
- safety/faults

Robot-specific data may exist, but it should be exposed through clearly named extension structures rather than polluting all common models.

# STEP 9 - ROBOT CAPABILITY MODEL

Dashboard pages and controls should use capability-based behavior.

Example capability areas:

- telemetry
- teleop
- motions
- sensors
- perception
- navigation
- manipulation
- audio
- AI

Unsupported functions should not cause errors.

The UI should show appropriate states such as:

- available
- unavailable
- unsupported
- offline
- integration pending
- test later

Do not fake functionality.

# STEP 10 - CONNECTION STATES

Define a common connection-state model for future stages.

At minimum support concepts such as:

- offline
- connecting
- connected
- reconnecting
- degraded
- stale
- error

Do not implement the complete connection manager unless small changes are necessary for the Stage 01 architecture.

# STEP 11 - UI DESIGN PRINCIPLES

Lock these principles:

- professional robotics control-dashboard appearance
- clear hierarchy
- consistent spacing
- consistent cards
- consistent status indicators
- restrained use of color
- avoid page-specific unrelated styling
- reusable components
- responsive layout
- desktop-first
- dark/light strategy should follow existing implementation rather than creating a new theme system unnecessarily
- avoid decorative animation that reduces usability
- safety/fault states must be visually obvious
- robot identity must always be visible
- active robot must always be clear

Do not redesign every page in Stage 01.

# STEP 12 - DEVELOPMENT STRATEGY

Future development will be performed stage-by-stage.

Do not attempt to implement future stages during Stage 01.

The planned roadmap is approximately:

01 Requirements & architecture lock
02 Frontend design system
03 Application shell
04 Multi-robot selector
05 Common frontend data model
06 Common backend API model
07 Robot adapter framework
08 Booster T2 integration
09 Unitree R1 integration
10 Connection manager
11 Health/status system
12 Overview
13 Teleop UI
14 Teleop backend
15 Motions UI
16 Motion execution
17 Sensors framework
18 IMU/joints
19 Camera
20 LiDAR
21 Audio
22 Safety
23 Perception shell
24 Object detection
25 Navigation shell
26 SLAM/map
27 Navigation integration
28 Manipulation shell
29 Booster manipulation
30 Unitree manipulation
31 AI shell
32 AI architecture
33 AI perception
34 AI planner
35 Voice
36 Logs
37 Replay
38 Settings
39 Robot-specific settings
40 WebSocket telemetry
41 Performance
42 Error/recovery UX
43 Permissions/command protection
44 UI harmonization
45 End-to-end mock testing
46 Booster hardware acceptance
47 Unitree hardware acceptance
48 Multi-robot switching acceptance
49 Deployment
50 Dashboard v1.0 acceptance

Some early stages may already be partially or fully implemented.

Do not recreate them.

Stage 01 must identify that status so later stages can adapt accordingly.

# STEP 13 - REQUIRED STAGE 01 DOCUMENTATION

Create a Stage 01 architecture document inside the Booster project.

Use an appropriate existing documentation directory if one already exists.

Prefer something like:

`docs/dashboard/stage01_dashboard_architecture.md`

but inspect the existing documentation structure first and use the project's established convention.

The document must contain:

## 1. Purpose

What the shared dashboard is for.

## 2. Supported robots

- Booster T2
- Unitree R1
- ASIMOV explicitly excluded

## 3. Existing implementation inventory

What already exists.

## 4. Current implementation status matrix

DONE / PARTIAL / NOT STARTED / NEEDS REFACTOR.

## 5. Final architecture

Frontend → backend → adapter → existing runtime → official SDK → factory controller.

## 6. Robot-specific command paths

Booster and Unitree separately.

## 7. Safety/control rules

Including prohibited low-level control.

## 8. Telemetry architecture

## 9. Robot capability model

## 10. Page structure

## 11. Connection-state model

## 12. AI integration boundary

## 13. Stage dependency rules

## 14. Known gaps

## 15. Stage 02 entry criteria

# STEP 14 - OPTIONAL SMALL SOURCE CHANGES

Only make source-code changes if they are necessary to correct an architectural inconsistency discovered during the audit.

Examples of acceptable Stage 01 changes:

- comments
- naming cleanup
- architecture documentation
- missing type annotations
- clear capability metadata correction
- obvious small structural inconsistency

Do NOT implement new dashboard pages or major features.

If the current code already satisfies the architecture, do not change it merely to produce a diff.

# STEP 15 - TESTING

Do not break existing functionality.

Run the existing relevant backend tests.

At minimum inspect and run whichever already exist for:

- robot registry
- robot adapters
- Unitree adapter
- API
- dashboard backend

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

where appropriate because the environment may contain ROS pytest plugins incompatible with the local pytest version.

If the frontend already has build/test commands, run the existing non-destructive frontend validation/build as appropriate.

Do not install new packages unless absolutely required.

This machine may use offline dependencies.

# STEP 16 - GIT RULES

Do not commit automatically.

Do not push.

At the end show:

- `git status --short`
- changed files
- concise diff/stat
- tests run
- test results

Wait for review before commit.

Do not modify unrelated files.

# STEP 17 - FINAL OUTPUT FORMAT

At the end, report:

1. Stage 01 result:
   - PASS
   - PARTIAL
   - FAIL

2. Existing features found

3. Architecture inconsistencies found

4. Files created

5. Files modified

6. Tests executed

7. Test results

8. Items intentionally deferred to later stages

9. Stage 02 readiness

10. Exact Git status

# IMPORTANT FINAL RULE

This is an audit-and-lock stage.

Do not use Stage 01 as an excuse to rebuild the dashboard.

Preserve existing working implementation.

Prefer:

inspect → understand → document → normalize → test

over:

delete → rewrite → redesign.

Begin by inspecting the existing source tree before making any modifications.

The key thing here is that Claude is being told **not to recreate Stages 04/07/08/09**, because parts of those already exist. Stage 01 should tell us exactly what is DONE versus PARTIAL before we let Claude touch the UI heavily.

After Claude finishes Stage 01, send me its output plus `git status --short`. I’ll review it before we move to Stage 02.

## Prompt:
10/2/2026, 8:23:48 PM

After Claude finishes Stage 01, send me its output plus `git status --short`. I’ll review it before we move to Stage 02. &#x20;

tell me how to do this, in more details

## Response:
10/2/2026, 8:23:54 PM · gpt-5-6-thinking

Sure. After Claude finishes Stage 01, I want **three things** from you:

1. Claude’s final report/output  
2. The Stage 01 architecture document Claude created  
3. Your current Git status

The easiest way is this.

First, let Claude finish the Stage 01 prompt completely. Do not interrupt it halfway unless it clearly starts doing something outside Stage 01.

When Claude is done, in your WSL terminal run:

```bash
cd /home/member1/robot_project/booster_t2

echo
echo "============================================================"
echo " STAGE 01 — REVIEW PACKAGE"
echo "============================================================"
echo

export GIT_PAGER=cat
export PAGER=cat

echo
echo "------------------------------------------------------------"
echo " 1. GIT STATUS"
echo "------------------------------------------------------------"

git status --short

echo
echo "------------------------------------------------------------"
echo " 2. CHANGED FILES"
echo "------------------------------------------------------------"

git diff --name-only

echo
echo "------------------------------------------------------------"
echo " 3. DIFF SUMMARY"
echo "------------------------------------------------------------"

git --no-pager diff --stat

echo
echo "------------------------------------------------------------"
echo " 4. RECENT STAGE 01 DOCUMENTS"
echo "------------------------------------------------------------"

find docs dashboard -type f \
  \( -iname '*stage01*' \
  -o -iname '*stage_01*' \
  -o -iname '*architecture*' \
  -o -iname '*dashboard*architecture*' \) \
  2>/dev/null | sort

echo
echo "============================================================"
echo " END STAGE 01 — REVIEW PACKAGE"
echo "============================================================"
echo
```

Then send me the output.

If Claude created something like:

```text
docs/dashboard/stage01_dashboard_architecture.md
```

also run this:

```bash
cd /home/member1/robot_project/booster_t2

export PAGER=cat

echo
echo "============================================================"
echo " STAGE 01 ARCHITECTURE DOCUMENT"
echo "============================================================"
echo

cat docs/dashboard/stage01_dashboard_architecture.md

echo
echo "============================================================"
echo " END STAGE 01 ARCHITECTURE DOCUMENT"
echo "============================================================"
echo
```

If Claude used a different filename, replace the path with the real one.

Then send me that output too.

For Claude’s own final response, you have two easy options.

**Option A — copy/paste Claude’s final message here.**  
That is usually enough.

**Option B — save Claude’s report into a text file** if it is very long, for example:

```bash
nano /tmp/stage01_claude_report.txt
```

Paste Claude’s final report into that file, save it, then upload the file here.

What I’ll review is not just whether Claude says “PASS.” I’ll check:

- whether it correctly recognized existing work instead of recreating it
- whether it preserved the Booster/Unitree architecture
- whether it accidentally introduced duplicate adapters or command managers
- whether it kept Unitree on `R1Robot → R1CommandManager`
- whether it avoided direct SDK and LowCmd paths
- whether the implementation-status matrix makes sense
- whether Stage 02 entry criteria are reasonable
- whether unrelated files changed
- whether the tests actually passed
- whether anything should be fixed before committing

Do **not commit Stage 01 yet**. Wait until I review the output.

So your Stage 01 workflow should be:

```text
Give Stage 01 prompt to Claude
        ↓
Claude inspects current project
        ↓
Claude makes only Stage 01 changes
        ↓
Claude runs tests
        ↓
Claude gives final report
        ↓
You run git status/diff commands
        ↓
You send me:
  1. Claude final report
  2. Stage 01 architecture document
  3. git status + diff summary
        ↓
I review
        ↓
If PASS:
  Git commit Stage 01
        ↓
Start Stage 02
```

One more useful instruction you can give Claude at the very end of its task is:

**document: Claude Stage 01 Final Handoff**

Before finishing, do not commit or push.

Your final response must contain:

1. Stage 01 result: PASS / PARTIAL / FAIL
2. Files created
3. Files modified
4. Tests executed
5. Test results
6. Existing features discovered
7. Architecture inconsistencies found
8. Items deferred to later stages
9. Stage 02 readiness
10. Exact commands I should run to review the result

Do not perform any Stage 02 development.

That makes the handoff much cleaner.

## Prompt:
10/3/2026, 12:12:38 AM

Written for: whoever implements stages 02–50 (you or a coding agent), as the reference to check before each stage.

Stage 01 is committed as `b36f10a` on a new branch, `feature/shared-dashboard`. I branched from the tip of `feature/settings`, which includes the 36A and 36B-03 multi-robot commits that landed while this session was running. The main output is stage01_dashboard_architecture.md, with all 15 sections you asked for. I put it in `dashboard/docs/` next to the existing ARCHITECTURE.md, because that's where the dashboard's docs already live.

**What the audit found**

- **The Unitree adapter would crash against the real robot code.** `UnitreeR1Adapter` creates `R1Robot` without the required `network_interface` argument, so the real call raises a `TypeError`. `R1Robot` would also start DDS inside the dashboard process by default. The 8 adapter tests pass only because their fake runtime has a different signature. Nothing calls this path yet, since R1 can't be selected. I left it unfixed and marked it as known gap G1, assigned to Stage 09.
- **The multi-robot layer is a shell.** Choosing the active robot changes nothing; every page and service is Booster-only. `BoosterT2Adapter` only returns a description, and Booster requests go around it. `RobotSelector` exists but isn't shown anywhere, and the top bar hard-codes "Booster T2".
- **The telemetry model has no robot id.** It is shaped around Booster's ROS topics and doesn't say which robot the data is from.
- **On R1, STOP only works in an armed session.** `stop_motion` passes the same enabled/initialized/armed check as every other command. Its command dispatcher also exposes `zero_torque`, `damp` and `stand_to_lie`, which take away the robot's support while it stands. These need protection before any UI exposes them.
- **Booster runs two copies of its command layer.** The bridge node and the teleop node each create their own `BoosterT2Wrapper`, and neither is connected to the robot yet. Once execution is connected, only one process may own it.
- **The Unitree runtime is clean.** It has no low-level command (`LowCmd`) path; the only mentions are docstrings saying it doesn't do that. The dashboard backend imports no robot SDK.

**Two rules I locked that you may want to change**

- **No physical execution before Stage 43.** Stages 14, 16, 29 and 30 build their execution paths in dry-run or mock only. Physical execution waits for command protection (Stage 43) and that robot's hardware acceptance (Stage 46 or 47).
- **The sidebar always shows all 12 pages.** A page the active robot doesn't support shows an "unsupported" state rather than disappearing.

**Small source changes**

- **New test:** `test_architecture_rules.py` fails if anything under `app/` imports a robot SDK, uses `LowCmd`/`MotorCmd`, or names a low-level command topic.
- **Comments:** one in `unitree_r1.py` marking gap G1 where the runtime is created, and one in `base.py` pointing to the new doc.
- **README:** the status table was out of date (it listed several existing pages as placeholders), and the test count was wrong.

Nothing in `unitree_r1` was touched. Backend tests: 98 pass (the original 95 plus 3 new guard tests). Frontend: no files changed; its 80 tests and the typecheck passed during the audit.

Stage 02 can start once you've reviewed the status matrix (section 4) and the known gaps (section 14). Its scope is the design system only, including fixing the robot selector's stylesheet, which uses colour variables that don't exist and so looks wrong in the light theme.

## Response:
10/3/2026, 12:12:44 AM · gpt-5-6-thinking

Stage 01 looks **good enough to accept as PASS**.

The important part is that Claude did what Stage 01 was supposed to do: it **audited the existing dashboard instead of rebuilding it**, preserved the current Booster/Unitree architecture, found real integration gaps, added architecture guard tests, and committed the documentation on a dedicated branch.

The findings are also meaningful, not cosmetic. The Unitree constructor mismatch is a real Stage 09 issue, the active-robot mechanism is currently mostly declarative, the telemetry model is still Booster-shaped, and the Booster command ownership needs to be resolved before physical execution. Those are exactly the kinds of things Stage 01 needed to surface. 

I would keep both architecture rules Claude proposed:

- **No physical execution before Stage 43** is the safer development sequence. Build and test the paths in mock/dry-run first, then add command protection, then hardware acceptance.
- **Keep all 12 sidebar pages visible** and show an explicit `Unsupported` state. That gives the dashboard a stable information architecture across robots and avoids the UI jumping around when the selected robot changes.

I would also add one rule to the architecture baseline before Stage 02:

> **Robot-specific styling must never bypass the shared design system.**  
> Booster and Unitree may have robot-specific content, capabilities, icons, or status data, but page layout, spacing, typography, cards, buttons, status chips, forms, tables, and interaction states must come from the shared design system.

That will matter a lot once Claude starts touching the UI.

The Stage 01 commit is therefore your baseline:

```text
branch: feature/shared-dashboard
commit: b36f10a
stage: 01 - Requirements & Architecture Lock
status: PASS
```

Now we can start **Stage 02 - Frontend Design System**.

Use this prompt with Claude:

**document: Stage 02 - Frontend Design System**

You are continuing an existing staged robotics dashboard project.

Stage 01 is complete and committed.

Branch:

`feature/shared-dashboard`

Stage 01 commit:

`b36f10a`

Before doing anything, read:

`/home/member1/robot_project/booster_t2/dashboard/docs/stage01_dashboard_architecture.md`

Treat that document as the authoritative architecture baseline.

Do NOT rebuild the dashboard.

Do NOT implement future stages.

# PROJECT

Shared dashboard for:

- Booster T2
- Unitree R1

ASIMOV is excluded.

Workspace:

`/home/member1/robot_project/booster_t2`

Dashboard:

`/home/member1/robot_project/booster_t2/dashboard`

Frontend:

React + TypeScript + Vite

Backend:

FastAPI

# STAGE 02

## FRONTEND DESIGN SYSTEM

The purpose of Stage 02 is to create or normalize the shared frontend visual design system that all later dashboard pages will use.

This stage is about:

- colors
- typography
- spacing
- radii
- borders
- shadows
- surfaces
- status colors
- buttons
- inputs
- cards
- badges/chips
- section titles
- reusable layout primitives
- light/dark consistency

This stage is NOT about implementing dashboard features.

Do not add robot control functionality.

Do not add new backend APIs.

Do not modify robot runtime code.

# IMPORTANT EXISTING CONTEXT

Stage 01 found:

- RobotSelector already exists
- RobotSelector is not yet mounted in the visible application shell
- its stylesheet references color variables that do not exist
- this causes incorrect appearance in light theme
- several dashboard pages already exist
- application shell already exists
- existing styles must be inspected before modification
- Stage 03 will handle application-shell structure
- Stage 04 will handle multi-robot selector behavior/integration

Therefore:

Do NOT mount or behaviorally integrate RobotSelector in Stage 02.

Only normalize its visual styling to the shared design system.

# STEP 1 - INSPECT CURRENT FRONTEND

Before editing, inspect:

- frontend source tree
- global CSS
- theme files
- existing CSS variables
- App-level styles
- page styles
- shared components
- buttons
- forms
- cards
- status indicators
- sidebar styles
- header/top bar styles
- RobotSelector styles
- tables
- modals/dialogs if present
- responsive rules
- existing dark/light support

Identify duplicated or contradictory visual constants.

Do not assume filenames.

Inspect actual source.

# STEP 2 - DEFINE SHARED DESIGN TOKENS

Establish a coherent shared token system using the project's existing styling approach.

Prefer CSS custom properties if that is already how the application is structured.

At minimum define or normalize tokens for:

## Colors

- page background
- panel background
- elevated surface
- secondary surface
- borders
- stronger borders
- primary text
- secondary text
- muted text
- accent
- accent-hover
- focus
- success
- warning
- error
- info
- disabled

## Robot/system state colors

Provide consistent semantic tokens for:

- connected
- connecting
- reconnecting
- degraded
- stale
- offline
- error
- unsupported
- integration pending

These colors must remain visually distinguishable in both light and dark themes.

## Typography

Normalize:

- font family
- page title
- section title
- card title
- body
- small text
- metadata
- monospace/numeric displays if used

## Spacing

Create a consistent spacing scale.

For example conceptually:

- xs
- sm
- md
- lg
- xl
- 2xl

Follow existing project conventions where possible.

## Geometry

Normalize:

- border radii
- control heights
- card padding
- section gaps
- grid gaps

## Effects

Normalize:

- shadows
- hover transitions
- focus rings

Avoid excessive animation.

# STEP 3 - LIGHT/DARK THEME NORMALIZATION

Inspect how theme switching currently works.

Do not replace the theme architecture unless it is clearly broken.

Ensure all design tokens have valid values for both:

- light theme
- dark theme

No component should reference an undefined CSS variable.

Specifically fix the RobotSelector stylesheet problem discovered in Stage 01.

Search for other undefined theme variables too.

# STEP 4 - SHARED PRIMITIVES

Identify which visual patterns already repeat across the dashboard.

Where useful, normalize or create reusable primitives for things such as:

- cards/panels
- status badges
- buttons
- icon buttons
- text inputs
- selects
- section headers
- empty states
- unsupported states
- connection indicators

Do not over-engineer a large component framework.

Only create shared primitives when there is clear reuse.

# STEP 5 - STATUS VISUAL LANGUAGE

Create one consistent visual language for robot/system state.

Examples:

Connected:
- success semantics

Connecting:
- info semantics

Reconnecting:
- info/warning semantics depending on current design

Degraded:
- warning semantics

Stale:
- warning semantics

Offline:
- muted/offline semantics

Error:
- error semantics

Unsupported:
- neutral/muted semantics

Integration pending:
- info/secondary semantics

The same semantic state must not use unrelated colors on different pages.

# STEP 6 - ROBOT IDENTITY VISUALS

The dashboard supports Booster T2 and Unitree R1.

Robot-specific identity may use:

- robot name
- model
- icon/image where available
- capability information

But do NOT create separate color systems for each robot.

The shared dashboard must visually remain one product.

Do not hard-code an entirely different style for Unitree versus Booster.

# STEP 7 - EXISTING PAGE NORMALIZATION

Do NOT redesign every page.

Only make minimal changes needed so existing pages use the new shared tokens/primitives.

Good Stage 02 changes include:

- replacing hard-coded duplicate colors
- replacing undefined CSS variables
- using shared card styles
- using shared status styles
- normalizing inconsistent spacing
- normalizing button styles

Bad Stage 02 changes include:

- rewriting Overview
- implementing Teleop
- changing navigation behavior
- adding new page functionality
- wiring robot selection
- implementing backend APIs

# STEP 8 - ROBOTSELECTOR STYLE FIX

RobotSelector currently references undefined color variables according to Stage 01.

Fix this.

Requirements:

- works in light theme
- works in dark theme
- uses shared design tokens
- selected state is obvious
- disabled/integration-pending robot state is obvious
- hover/focus states are visible
- does not visually imply that unavailable robots are selectable

Do NOT change its behavioral integration yet.

That belongs to Stage 04.

# STEP 9 - ACCESSIBILITY BASICS

Ensure:

- reasonable contrast
- visible keyboard focus
- disabled controls are visually distinct
- status meaning is not communicated only by color
- interactive controls retain readable labels

Do not perform a full accessibility certification in this stage.

# STEP 10 - RESPONSIVE PRINCIPLES

Stage 02 should ensure shared primitives behave sensibly at reduced widths.

Do not perform the final responsive dashboard pass.

That belongs to Stage 44.

Avoid introducing fixed dimensions that break smaller desktop/laptop screens.

# STEP 11 - ARCHITECTURE RULE

Robot-specific styling must never bypass the shared design system.

Booster and Unitree may have robot-specific:

- content
- capabilities
- icons
- state data

But these must use shared:

- typography
- spacing
- cards
- buttons
- forms
- status styles
- layout primitives

# STEP 12 - DO NOT TOUCH CONTROL ARCHITECTURE

Stage 02 must not change:

- Booster command handling
- Unitree R1 runtime
- R1CommandManager
- Unitree SDK usage
- robot adapter execution logic
- telemetry transport
- safety logic
- command authority

No physical robot command code should be added.

# STEP 13 - TESTING

After modifications run existing frontend validation.

At minimum run the existing project equivalents of:

- frontend tests
- TypeScript typecheck
- production build

Do not invent commands without first inspecting package.json.

Use the project's actual scripts.

Also run relevant backend architecture guard tests if frontend changes could affect shared configuration.

Do not install new packages unless absolutely necessary.

Prefer the existing dependency set.

# STEP 14 - DESIGN-SYSTEM DOCUMENTATION

Create or update a design-system document under the existing dashboard documentation directory.

Preferred path:

`dashboard/docs/DESIGN_SYSTEM.md`

unless an equivalent document already exists.

Document at minimum:

1. Design principles
2. Theme strategy
3. Color tokens
4. Semantic status tokens
5. Typography
6. Spacing scale
7. Radii
8. Borders
9. Surfaces
10. Buttons
11. Inputs
12. Cards
13. Status indicators
14. Unsupported state
15. Integration-pending state
16. Focus/accessibility behavior
17. Rules for robot-specific UI
18. Rules future stages must follow

# STEP 15 - STAGE 02 BOUNDARY

Do NOT perform:

Stage 03 - application shell restructuring

Stage 04 - robot selector functional integration

Stage 05 - frontend robot data model redesign

Stage 06 - backend API redesign

Stage 10 - connection manager

Stage 12+ - page feature implementation

Only Stage 02.

# STEP 16 - GIT RULES

Do NOT commit automatically.

Do NOT push.

At the end show:

- git status --short
- changed files
- git diff --stat
- tests executed
- results

Do not modify unrelated files.

# STEP 17 - FINAL REPORT

Return:

1. Stage 02 result:
   - PASS
   - PARTIAL
   - FAIL

2. Existing styling architecture found

3. Design tokens added/normalized

4. Shared components/primitives created or modified

5. RobotSelector styling changes

6. Light-theme fixes

7. Dark-theme fixes

8. Accessibility changes

9. Files created

10. Files modified

11. Tests executed

12. Test results

13. Items deferred to Stage 03+

14. Stage 03 readiness

15. Exact git status

Do not start Stage 03.

# FINAL PRINCIPLE

Do not redesign the whole dashboard.

Normalize the system first.

The goal of Stage 02 is that every later stage has one coherent visual language to build upon.

One thing I would do differently from Stage 01: **do not let Claude commit Stage 02 itself**. Have it stop after tests and `git status`. Then send me the report first. That makes it easier to catch design-system changes that are technically valid but would make later stages awkward.

## Prompt:
10/3/2026, 12:23:45 AM

Written for: whoever builds stages 03 onward. They should use the new stage02_design_system.md as the styling reference.

Stage 02 is committed as `871e7db` on `feature/shared-dashboard`. The design system already existed (CSS variables with dark and light themes), so I normalised it rather than replacing it. Frontend tests (88) and backend tests (98) pass, the typecheck is clean, and the production build works.

**Your brief was cut off.** It ends mid-sentence at "These colors must remain", so I didn't see anything after the state-colours list. For the rest I followed the Stage 02 scope locked in Stage 01 §15. If the missing part asked for something else, paste it and I'll adjust.

**What the audit found**

- **Three colour variables were never defined:** `--bg-card` and `--text-primary` in the robot selector, and `--space-6` in navigation, which only worked through a fallback value.
- **Shared button rules were scattered.** The disabled-button rule was duplicated in two page stylesheets, and the accent button style lived in the Motions stylesheet. Five pages also have their own button styles.
- **Overlays were unreadable in the light theme.** Labels on the camera, map and depth views used the normal text colour, so they showed dark text on a dark overlay.
- **There was no shared input style.**

**What changed**

- **Tokens:** state colours for connected, connecting, reconnecting, degraded, stale, offline, error, available, dry run, unavailable, unsupported, integration pending and test later. Also a new indigo "pending" colour for integration pending (contrast checked in both themes), plus focus, disabled and overlay tokens, a popover shadow, and missing spacing, radius and type-size steps.
- **Shared styles:** all button variants now live in one place, with new `--primary`, `--danger` and `--block` variants. There are also shared input, select and slider styles, a chip, and layout helpers (`.stack`, `.cluster`, `.grid-auto`).
- **Page stylesheets:** their remaining raw colours and exact-value sizes now use tokens. Layouts are untouched.
- **Robot selector:** styling only. It uses the shared select style and the new state colours, and is still not mounted. This closes Stage 01 gap G10.
- **New pieces for later stages:** `CapabilityStateBadge` shows the Stage 01 capability states, and `types/uiStates.ts` holds the locked connection and capability state lists.
- **Guard test:** it fails on undefined colour variables, colours written outside the token file, a light theme that drifts from the dark one, or state colours that disagree with the status mapping.

**Decision for you:** offline uses the same red as error, with the text label telling them apart. I chose that because the existing pages already show a disconnected link in red. If you'd rather have offline in grey, it's a one-line change in each of two files.

**Visible changes to existing pages are small:**

- overlay text is now readable in the light theme;
- the navigation pose gap went from 28px to 24px;
- the Settings theme dropdown no longer has a blue border;
- disabled buttons no longer highlight on hover.

**Not checked:** there's no headless browser on this machine, so I haven't looked at the pages myself. Worth a quick look in both themes, especially Teleop, Navigation and Settings.

**Left for Stage 44 (now gap G20):** the per-page button styles, a duplicated IMU table style, and the mix of breakpoints across pages.

## Response:
10/3/2026, 12:23:54 AM · gpt-5-6-thinking

> **Reviewing the stage**
>
> I’m treating Claude’s Stage 02 as complete: diagnostics and capability-state structure look aligned. The only concern is whether the prompt was truncated. If not, proceed to Stage 03, focusing on focused-channel UI integration.
>
> **Reviewed the stage**
>
> 
>
> Worked for 13s

Stage 02 is in good shape and I’d accept it as **PASS**.

One design decision I would change before moving far ahead: **Offline should not use the same red as Error.** Error means a fault requiring attention; Offline may simply mean the robot is intentionally disconnected. I’d use a neutral/muted grey for Offline, keep red for Error, amber for Degraded/Stale, and blue/indigo for Connecting/Pending. That distinction will matter a lot once the dashboard is used operationally.

The additions of `CapabilityStateBadge` and `types/uiStates.ts` are slightly ahead of the original Stage 02 boundary, but they’re reasonable because they support the design system rather than implementing robot behavior.

Your baseline is now:

```text
Branch:  feature/shared-dashboard
Stage 01: b36f10a
Stage 02: 871e7db
Status: PASS
```

Now move to **Stage 03 - Application Shell**. The key rule is: **do not rebuild the shell**. Claude should inspect the existing sidebar/header/layout first and normalize it around the design system created in Stage 02.

Use this prompt:

**document: Stage 03 - Application Shell**

You are continuing an existing staged robotics dashboard project.

Stages 01 and 02 are complete.

Branch:

`feature/shared-dashboard`

Relevant commits:

- Stage 01: `b36f10a`
- Stage 02: `871e7db`

Before making any changes, read:

`/home/member1/robot_project/booster_t2/dashboard/docs/stage01_dashboard_architecture.md`

and:

`/home/member1/robot_project/booster_t2/dashboard/docs/stage02_design_system.md`

Treat both documents as authoritative.

Do NOT rebuild the dashboard.

Do NOT start Stage 04 or later functionality.

# PROJECT

Shared dashboard for:

- Booster T2
- Unitree R1

ASIMOV is excluded.

Workspace:

`/home/member1/robot_project/booster_t2`

Dashboard:

`/home/member1/robot_project/booster_t2/dashboard`

Frontend stack:

- React
- TypeScript
- Vite

Backend:

- FastAPI

# STAGE 03

## APPLICATION SHELL

The purpose of Stage 03 is to normalize and complete the shared application shell.

The application shell means:

- global page frame
- sidebar
- top bar/header
- content viewport
- page title area
- active navigation presentation
- responsive shell behavior
- robot identity area placeholder/location
- global status area placeholder/location
- consistent use of the Stage 02 design system

This stage is structural UI work.

It is NOT robot integration work.

# IMPORTANT EXISTING CONTEXT

Stage 01 found:

- application shell already exists
- sidebar already exists
- top bar/header already exists
- main pages already exist
- RobotSelector already exists but is NOT mounted
- top bar currently hard-codes Booster T2
- selecting a robot is not yet functionally integrated
- all pages are still effectively Booster-oriented

Stage 02 established:

- shared design tokens
- light/dark tokens
- shared buttons
- shared inputs
- shared selects
- shared status colours
- shared layout helpers
- CapabilityStateBadge
- ui state types
- RobotSelector styling normalization

Do not duplicate these.

# PRE-STAGE CORRECTION

Stage 02 currently maps Offline to the same red used by Error.

Before broader shell work, change Offline to a neutral/muted semantic colour distinct from Error.

Requirements:

- Error remains red.
- Offline becomes neutral/muted grey.
- Offline remains readable in dark and light themes.
- Existing status labels still communicate state textually.
- Update any design-system documentation or guard mapping necessary.
- Keep this change minimal.

Do not redesign the entire status palette.

# STEP 1 - INSPECT THE CURRENT SHELL

Before editing anything, inspect the actual frontend implementation.

Find and inspect:

- root app component
- route structure
- sidebar
- navigation configuration
- header/top bar
- page wrapper/layout
- page title rendering
- content container
- theme toggle location
- current robot identity rendering
- current connection/status rendering
- responsive shell styles
- shared layout CSS
- any layout-specific hooks/context

Do not assume component names.

Report what already exists before deciding what to change.

# STEP 2 - PRESERVE THE 12-PAGE NAVIGATION MODEL

The primary dashboard navigation must contain these 12 pages:

1. Overview
2. Teleop
3. Motions
4. Sensors
5. Safety
6. Perception
7. Navigation
8. Manipulation
9. AI
10. Replay
11. Logs
12. Settings

Do not add new primary pages.

Do not remove existing primary pages.

The sidebar must remain structurally stable when the selected robot changes.

Unsupported robot capabilities will later display an Unsupported state inside the page rather than removing the navigation item.

Do not implement capability behavior yet.

# STEP 3 - NORMALIZE THE SIDEBAR

The sidebar should provide:

- product identity
- clear page navigation
- clear active-page indication
- consistent icon/text alignment if icons already exist
- consistent spacing
- consistent hover/focus states
- collapsed behavior only if the project already supports it
- sensible behavior on smaller desktop/laptop widths

Do not introduce a complicated new sidebar system.

Do not add dependencies solely for the sidebar.

Use the Stage 02 design system.

# STEP 4 - NORMALIZE THE TOP BAR

The current top bar hard-codes Booster T2.

Remove hard-coded robot-specific presentation from the shell where practical.

However:

DO NOT functionally integrate RobotSelector yet.

That belongs to Stage 04.

Stage 03 should instead establish a clean shell region where active robot identity can later be rendered.

The top bar should conceptually have areas for:

- page identity/title
- active robot identity
- robot/system status
- theme/global controls

Use existing functionality where available.

If active robot data is not yet wired, use the current state source or a neutral structural placeholder.

Do not fake Unitree connectivity.

Do not add robot switching behavior.

# STEP 5 - ROBOT IDENTITY AREA

The active robot must eventually always be visually clear.

Stage 03 should prepare the shell for this.

The area should eventually support:

- robot name
- model
- connection/status badge
- optional icon/image
- selector in Stage 04

But Stage 03 must not perform actual robot selection wiring.

Avoid hard-coding Booster-specific text into reusable shell components.

# STEP 6 - PAGE HEADER STANDARDIZATION

Normalize page headings.

Each page should have a consistent shell-level presentation for:

- title
- optional subtitle/description
- optional right-side page actions

Do not manually reproduce unrelated heading layouts on every page if a shared shell/page-header primitive is appropriate.

Do not rewrite page content.

# STEP 7 - CONTENT AREA

Normalize the main content container.

Requirements:

- consistent maximum usable width strategy
- consistent page padding
- consistent vertical spacing
- no accidental horizontal overflow
- sensible behavior on laptop-sized screens
- preserve dense robotics-dashboard usability

Do not impose a narrow marketing-site layout.

This is an operator dashboard.

# STEP 8 - RESPONSIVE SHELL BEHAVIOR

Stage 03 should improve shell-level responsive behavior only.

Focus on:

- sidebar/content relationship
- top bar wrapping
- page padding
- title/status layout
- laptop widths

Do not perform final mobile/responsive cleanup.

Stage 44 remains responsible for full responsive harmonization.

# STEP 9 - SHELL-LEVEL STATUS AREA

The shell may expose high-level status such as:

- connected
- connecting
- reconnecting
- degraded
- stale
- offline
- error

But Stage 03 must not create a new connection manager.

Use only existing state if available.

If the architecture does not yet provide reliable robot-neutral connection state, create the visual slot/component structure but do not fabricate status data.

Stage 10 will implement the connection manager.

# STEP 10 - THEME CONTROL

Preserve the existing theme mechanism.

Ensure the theme control fits naturally into the shared shell.

Do not redesign theme architecture.

Do not introduce another theme context if one already exists.

Verify:

- dark theme
- light theme
- shell colors
- sidebar
- top bar
- focus styles

# STEP 11 - DO NOT MOUNT ROBOTSELECTOR YET

RobotSelector behavior and integration belongs to Stage 04.

Stage 03 may:

- reserve its future location
- make the shell ready to host it
- remove hard-coded assumptions that would block it

Stage 03 must NOT:

- mount it as an active control
- connect it to `/api/robots/active`
- switch robots
- change active robot state
- enable Unitree selection

# STEP 12 - DO NOT CHANGE ROBOT ARCHITECTURE

Do not modify:

- BoosterT2Adapter execution behavior
- UnitreeR1Adapter execution behavior
- R1Robot
- R1CommandManager
- Booster runtime ownership
- telemetry APIs
- command APIs
- robot SDK integration
- physical command rules

Do not touch `/home/member1/robot_project/unitree_r1`.

# STEP 13 - NO PHYSICAL EXECUTION

The architecture lock remains:

No physical execution before Stage 43 command protection and the relevant robot hardware acceptance stage.

Do not add any robot command path.

# STEP 14 - CODE QUALITY

Prefer:

- small shared shell components
- existing project conventions
- semantic class names
- existing design tokens
- TypeScript types
- simple composition

Avoid:

- giant App component rewrites
- unnecessary global state
- duplicate layout components
- inline hard-coded colours
- inline magic spacing values
- new dependencies unless absolutely necessary

# STEP 15 - VISUAL CHECK TARGETS

Because Stage 02 could not use a headless browser, pay particular attention to visual correctness.

If browser tooling is unavailable, perform static inspection and tests.

Especially check shell behavior around:

- Overview
- Teleop
- Navigation
- Settings

Check both:

- dark theme
- light theme

Do not claim visual verification if no browser rendering was actually performed.

# STEP 16 - TESTING

Inspect `package.json` and use the project's real commands.

Run at minimum:

- frontend tests
- TypeScript typecheck
- production build

Also run any specific shell/component tests added in Stage 03.

If backend files are not changed, backend tests are not necessarily required, but the architecture guard tests may be run as a regression check.

Do not install new packages unless required.

# STEP 17 - ADD OR UPDATE TESTS

Add focused tests for shell behavior where useful.

At minimum consider validating:

- all 12 navigation entries exist
- active navigation state renders correctly
- shell no longer hard-codes Booster T2 in reusable layout
- page title renders correctly
- theme/global controls remain present
- shell can accept future robot identity content without robot-specific assumptions

Do not create brittle snapshot tests for every pixel/class.

# STEP 18 - DOCUMENTATION

Create:

`dashboard/docs/stage03_application_shell.md`

Document:

1. Existing shell architecture found
2. Changes made
3. Shell component hierarchy
4. Sidebar structure
5. Top-bar structure
6. Page-header structure
7. Content-layout rules
8. Responsive shell rules
9. Theme behavior
10. Robot identity slot
11. Status slot
12. What is intentionally deferred to Stage 04
13. What is intentionally deferred to Stage 10
14. Rules later stages must preserve

# STEP 19 - STAGE BOUNDARY

Do NOT implement:

- Stage 04 robot selector functionality
- Stage 05 frontend data model redesign
- Stage 06 backend API redesign
- Stage 10 connection manager
- Stage 11 health/status architecture
- page-specific feature work
- robot command integration

Only Stage 03.

# STEP 20 - GIT RULES

Do NOT commit automatically.

Do NOT push.

At completion show:

- `git status --short`
- changed files
- `git diff --stat`
- tests executed
- test results

Wait for review.

# STEP 21 - FINAL REPORT

Return:

1. Stage 03 result:
   - PASS
   - PARTIAL
   - FAIL

2. Existing shell architecture found

3. Offline/error semantic colour correction

4. Sidebar changes

5. Top-bar changes

6. Page-header changes

7. Content-layout changes

8. Responsive changes

9. Theme behavior

10. Robot identity slot implementation

11. Status slot implementation

12. Files created

13. Files modified

14. Tests executed

15. Test results

16. Items deferred to Stage 04+

17. Stage 04 readiness

18. Exact Git status

Do not start Stage 04.

# FINAL PRINCIPLE

Do not rebuild the application shell.

Inspect it, remove robot-specific assumptions from reusable layout, normalize it around the Stage 02 design system, and make it ready for Stage 04 multi-robot selection.

One process change for the next stages: have Claude **stop before committing**. Send me the report and Git status first; after review, then commit. That will make the stage boundaries much cleaner.

## Prompt:
10/3/2026, 12:35:39 AM

Written for: whoever builds Stage 04 onward. [stage03_application_shell.md]\(dashboard/docs/stage03_application_shell.md) is the shell reference.\
\
Stage 03 is done on \`feature/shared-dashboard\`, in two commits. All 99 frontend tests pass, and the typecheck and production build are clean.\
\
\*\*Your brief was cut off again\*\*, this time at "Step 1 — inspect … navigation configuration". I worked from the shell parts you listed, the stage docs and what the code needed. If the missing part asked for more, paste it and I'll add it.\
\
\*\*Offline correction (\`ed54f43\`)\*\*\
\- Offline is now muted grey. Error stays red.\
\- Light-theme grey text on the inset panels came out at 4.2:1, under the 4.5:1 needed for small text. I darkened the light-theme grey slightly (\`#6e7781\` → \`#646d78\`), which also affects "unknown" and "unavailable" labels in that theme.\
\- I left a backend link that has \*dropped\* (\`DISCONNECTED\`) red. If you want that grey too, it's a one-line change.\
\
\*\*Shell (\`9795520\`)\*\*\
\- \*\*Top bar:\*\* four regions in a fixed order: brand, active robot, global status, clock. The brand now reads "Control Center · Humanoid robots" instead of "Booster T2".\
\- \*\*Active robot area:\*\* shows the robot the backend config reports, or a faint "Unknown" until that loads. The backend still reports only Booster, so it currently shows "Booster T2 · T2 · 31 DoF". Stage 04 mounts the selector in this spot.\
\- \*\*Page title area:\*\* all twelve pages now use the shared \`PageHeader\`, which has slots for badges, page tools and a stacked layout. Eight hand-written headers and eight copies of the same header CSS are gone. On Overview, the MOCK label moved beside the title, as on Teleop.\
\- \*\*Content area:\*\* each page now starts scrolled to the top and sets its own browser tab title. A skip-to-content link was added for keyboard users.\
\- \*\*Sidebar:\*\* it now collapses automatically below 1100px until you toggle it, then remembers your choice. Before, it saved its state on first load, so the automatic collapse only ever applied once. The saved setting moved to a new key, so the sidebar's remembered state resets once.\
\- \*\*Tests:\*\* they lock the twelve-page order and check the top-bar regions, that the brand names no robot, the single active sidebar link, and the page header slots.\
\
\*\*Not changed:\*\* the content of the global status area (still Booster/ROS-specific until Stages 10–11), the selector's behaviour (Stage 04), and page bodies. Twelve "Booster T2" strings remain inside page content, such as subtitles.\
\
\*\*Not checked visually:\*\* there's still no headless browser here. Worth a look at the new top bar and at the Teleop and Overview headers in both themes.

## Response:
10/3/2026, 12:35:45 AM · gpt-5-6-thinking

Stage 03 looks **PASS**. The separation you now have is clean: shell structure is normalized, robot identity has a dedicated slot, all 12 pages use the shared `PageHeader`, and the selector behavior is correctly deferred.

I would **keep `DISCONNECTED` red** for the backend link. That is different from “robot offline”: a dropped backend/ROS link is an operational fault, while a deliberately offline robot is a neutral state.

Your baseline is now:

```text
Branch: feature/shared-dashboard

Stage 01: b36f10a  - architecture lock
Stage 02: 871e7db  - design system
Stage 03a: ed54f43 - offline semantic correction
Stage 03b: 9795520 - application shell

Stage 03 status: PASS
```

Because Claude reports the prompt being cut off twice, I’m making Stage 04 more compact while keeping the important constraints explicit.

**document: Stage 04 - Multi-Robot Selector**

You are continuing the staged Booster T2 + Unitree R1 shared dashboard.

Branch:

`feature/shared-dashboard`

Completed stages:

- Stage 01 architecture lock
- Stage 02 design system
- Stage 03 application shell

Before changing code, read:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage02_design_system.md`
- `dashboard/docs/stage03_application_shell.md`

Treat them as authoritative.

Do not rebuild existing work.

# STAGE 04 - MULTI-ROBOT SELECTOR

The goal is to make the existing RobotSelector visible and functional in the Stage 03 active-robot top-bar slot.

This stage owns:

- loading registered robots
- showing Booster T2 and Unitree R1
- showing the current active robot
- changing the active robot through the existing common API
- selector loading/error states
- disabled/integration-pending behavior
- keeping the shell synchronized with the active robot

This stage does NOT make the rest of the dashboard robot-aware.

That work belongs to later stages.

# CURRENT ARCHITECTURE

The common dashboard already has:

- Robot model
- RobotCapabilitySummary
- RobotAdapter
- robot registry
- BoosterT2Adapter
- UnitreeR1Adapter
- `/api/robots`
- `/api/robots/active`
- frontend robot types/services
- RobotSelector component
- active-robot slot in the Stage 03 top bar

Stage 01 found the multi-robot layer is still mostly a shell.

Stage 03 intentionally did not mount RobotSelector.

Inspect the actual current implementation before modifying it.

# CRITICAL SAFETY / RUNTIME RULE

Unitree R1 currently has known gap G1.

The existing Unitree adapter cannot safely initialize the real Unitree runtime yet because:

- `R1Robot` requires a `network_interface`
- the current adapter does not supply it
- real runtime initialization may start DDS in the dashboard process

That is a Stage 09 problem.

Therefore Stage 04 MUST NOT instantiate Unitree runtime.

Selecting or displaying Unitree must remain metadata/UI only.

No robot SDK calls.

No physical execution.

# STEP 1 - AUDIT EXISTING SELECTOR AND API

Inspect:

- RobotSelector
- frontend robot service
- frontend robot types
- robot registry
- `/api/robots`
- `/api/robots/active`
- active-robot backend state
- Stage 03 top-bar robot slot
- relevant tests

Determine:

- how active robot is currently stored
- whether POST/PUT/PATCH already exists for changing it
- whether active state survives requests
- whether unsupported/integration-pending robots are currently blocked

Do not invent a parallel state system if one already exists.

# STEP 2 - ROBOT LIST

The selector must render robot information from the common robot API.

Expected robots:

- Booster T2
- Unitree R1

Do not hard-code the visible robot list in the component if the API already supplies it.

Each option should be able to express:

- name
- model
- current active state
- integration state
- availability/selectability

# STEP 3 - MOUNT ROBOTSELECTOR

Mount the existing RobotSelector in the active-robot area created in Stage 03.

Do not create a second selector.

The top bar should remain structurally:

- brand
- active robot / selector
- global status
- clock

Preserve Stage 03 layout.

# STEP 4 - ACTIVE ROBOT SYNCHRONIZATION

The selector and top-bar identity must show the same active robot.

On initial load:

1. load robot list
2. load active robot
3. render correct selected robot

When active robot changes:

1. send request through the existing common robot service
2. update active robot state
3. update the shell identity
4. avoid a full page reload

Do not create page-level active-robot copies.

Prefer one frontend source of truth.

# STEP 5 - UNITREE SELECTION POLICY

Inspect the current `integration_state` and backend rules.

If Unitree is still marked:

`integration_pending`

then it must NOT behave like a fully operational robot.

Preferred behavior:

- visible in selector
- visibly marked Integration Pending
- not selectable if backend currently prohibits selection

Do not simply enable Unitree to make the selector look functional.

Stage 09 resolves Unitree runtime integration.

If the current API already rejects Unitree selection, preserve that rule and show the state clearly in the UI.

# STEP 6 - BOOSTER BEHAVIOR

Booster T2 remains the usable/default active robot.

Selecting Booster must:

- work through the common API
- update active identity
- not change existing page functionality
- not initialize a new Booster runtime
- not duplicate command ownership

# STEP 7 - LOADING AND ERROR STATES

Handle:

- robot list loading
- active robot loading
- API failure
- empty robot list
- invalid active robot
- failed active-robot update

Use the Stage 02 design system.

Do not silently hide failures.

Do not fabricate robot state.

# STEP 8 - STATE OWNERSHIP

Do not scatter active robot state across components.

Inspect the existing frontend architecture and choose the smallest appropriate shared mechanism.

Use an existing context/store if one already fits.

If none exists, introduce only the minimal shared state needed for:

- robot list
- active robot
- loading
- error
- refresh/change action

Do not introduce Redux/Zustand/etc. solely for Stage 04.

# STEP 9 - DO NOT MAKE PAGES ROBOT-AWARE YET

This is very important.

After Stage 04:

- Overview may still show Booster data
- Teleop may still show Booster data
- Sensors may still show Booster data
- other page services may still be Booster-specific

Do NOT fix that here.

Stage 04 only owns robot selection state and shell presentation.

Stage 05+ will make frontend/backend data flows robot-neutral.

Document this clearly so the UI does not imply that choosing a robot has already switched every page.

# STEP 10 - USER EXPECTATION

If Unitree cannot be selected yet, make that obvious.

If the selector allows only Booster currently, communicate why using:

- Integration Pending
- Unsupported
- Unavailable

as appropriate.

Do not present a disabled option with no explanation.

# STEP 11 - NO CONTROL CHANGES

Do not modify:

- Unitree R1 command manager
- Unitree runtime
- Booster command layer
- robot SDKs
- command routing
- physical execution
- safety systems

Do not touch:

`/home/member1/robot_project/unitree_r1`

unless only reading files for audit purposes.

# STEP 12 - TESTS

Run the project’s real existing commands.

Add focused tests for at least:

- selector is mounted in top bar
- registered robots render from API/model data
- Booster is shown as active initially
- active robot identity matches selector state
- integration-pending robot is visibly marked
- unavailable robot cannot be selected
- successful active-robot update changes shared state
- failed update preserves previous active robot
- no robot SDK/runtime initialization occurs during selector use

Keep tests behavior-focused.

Do not create brittle visual snapshots.

Run:

- frontend tests
- typecheck
- production build
- relevant backend robot API tests

Run backend architecture guard tests as well.

# STEP 13 - DOCUMENTATION

Create:

`dashboard/docs/stage04_multi_robot_selector.md`

Document:

1. existing selector architecture
2. robot API used
3. active robot state ownership
4. selector lifecycle
5. top-bar integration
6. loading/error behavior
7. Booster behavior
8. Unitree integration-pending behavior
9. why page bodies are still Booster-specific
10. what Stage 05 must solve
11. safety/runtime boundary

# STEP 14 - KNOWN GAP TRACKING

Do not close G1.

Keep the Unitree runtime-constructor/network-interface problem assigned to Stage 09.

If Stage 04 exposes additional architectural gaps, add them to the appropriate dashboard documentation rather than silently working around them.

# STEP 15 - GIT

Do NOT commit.

Do NOT push.

At the end provide:

- `git status --short`
- changed files
- `git diff --stat`
- tests run
- results

Wait for review.

# FINAL REPORT

Report:

1. Stage 04 result: PASS / PARTIAL / FAIL
2. Existing multi-robot implementation found
3. RobotSelector changes
4. Top-bar integration
5. Active robot state architecture
6. Backend API changes, if any
7. Booster behavior
8. Unitree integration-pending behavior
9. Loading/error behavior
10. Tests added
11. Tests/results
12. Files created
13. Files modified
14. Known gaps remaining
15. Stage 05 readiness
16. Exact git status

Do not start Stage 05.

The success criterion for Stage 04 is:

The dashboard has one clear, tested active-robot selection mechanism in the shell, while robot-specific page data and command execution remain untouched.

One thing to watch when Claude reports back: **Stage 04 should not claim that the dashboard is now truly “switched to Unitree.”** At this stage we're switching the dashboard's **active robot identity/state**, not yet all telemetry, pages, services, and runtime paths. That distinction is important.

## Prompt:
10/3/2026, 5:33:33 AM

Stage 05 is committed locally as `ad03236`, but the push failed: this repository has no remote called `origin`.

**Commit**
- Branch: `feature/shared-dashboard`
- Message: "stage 05. add robot-scoped data identity and command isolation", plus the Co-Authored-By line
- Contents: 62 files, the 48 modified and the 14 new Stage 05 files (`1908 insertions(+), 111 deletions(-)`).
- The two strategy documents are not in the commit and are still untracked:
  - `dashboard/docs/Intelligent robot-strategy.pdf`
  - `dashboard/docs/Strategy Intelligent Robot Education and Development.doc`
- Nothing else is left uncommitted.

**Push**
- `git push origin feature/shared-dashboard` failed with `fatal: 'origin' does not appear to be a git repository`.
- Because of that, `origin/feature/shared-dashboard` doesn't exist and there was no remote commit to compare against. Local HEAD is `ad0323627ce375d8a8efda80f1d3eb1ca5a8779b`.
- I tried to list the configured remotes, but the permission check blocked that command, so I've stopped there.

To push, check your remotes with `git remote -v`. If the remote has a different name, push to that; if there's none, add one with `git remote add origin <url>`. Then run `git push -u origin feature/shared-dashboard`. I can run the push once the remote is set up.

I have not started Stage 06.

## Response:
10/3/2026, 5:33:36 AM · gpt-5-6-thinking

Good - Stage 05 is locally committed, and the push failure is just a Git remote configuration issue, not a Stage 05 code failure.

Because you asked to develop stage-by-stage, I would **not start Stage 06 yet** until you verify the remote situation and decide whether this repo should actually push somewhere.

Run this first:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 05 - REMOTE / COMMIT VERIFICATION"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. CURRENT BRANCH"
echo "------------------------------------------------------------"

git branch --show-current

echo
echo "------------------------------------------------------------"
echo " 2. LOCAL HEAD"
echo "------------------------------------------------------------"

git log -1 --oneline
git rev-parse HEAD

echo
echo "------------------------------------------------------------"
echo " 3. WORKTREE STATUS"
echo "------------------------------------------------------------"

git status --short

echo
echo "------------------------------------------------------------"
echo " 4. CONFIGURED REMOTES"
echo "------------------------------------------------------------"

git remote -v

echo
echo "------------------------------------------------------------"
echo " 5. BRANCH TRACKING INFO"
echo "------------------------------------------------------------"

git branch -vv

echo
echo "------------------------------------------------------------"
echo " 6. UNTRACKED STRATEGY DOCUMENTS"
echo "------------------------------------------------------------"

git status --short -- \
  "dashboard/docs/Intelligent robot-strategy.pdf" \
  "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

echo
echo "============================================================"
echo " END STAGE 05 REMOTE VERIFICATION"
echo "============================================================"
echo
```

Then interpret it like this:

- If `git remote -v` shows a remote with a different name, for example `gitea`, `server`, or `upstream`, push with that name.
- If there is **no remote at all**, add the correct repository URL first.
- If `origin` exists but points to the wrong URL, fix it with `git remote set-url origin <correct-url>`.
- Keep the two strategy documents untracked unless you intentionally want them versioned. They are unrelated to Stage 05.

If the correct remote is, for example, `gitea`, use:

```bash
cd /home/member1/robot_project/booster_t2

git push -u gitea feature/shared-dashboard

git log -1 --oneline
git branch -vv
git status --short
```

If you confirm there should be an `origin` but none exists:

```bash
cd /home/member1/robot_project/booster_t2

git remote add origin <CORRECT_REPOSITORY_URL>

git remote -v

git push -u origin feature/shared-dashboard

git log -1 --oneline
git branch -vv
git status --short
```

Do **not** guess the repository URL. Use the actual Gitea/Git server URL for this Booster T2 repository.

Your Stage 05 baseline is:

```text
Branch: feature/shared-dashboard
Commit: ad0323627ce375d8a8efda80f1d3eb1ca5a8779b
Short:  ad03236
Status: locally committed
Push:   not completed
```

Once the remote is sorted, Stage 06 should start from this exact commit.

## Prompt:
10/3/2026, 5:34:21 AM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 05 — REMOTE / COMMIT VERIFICATION"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. CURRENT BRANCH"
echo "------------------------------------------------------------"

git branch --show-current

echo
echo "------------------------------------------------------------"
echo " 2. LOCAL HEAD"
echo "------------------------------------------------------------"

git log -1 --oneline
git rev-parse HEAD

echo
echo "------------------------------------------------------------"
echo " 3. WORKTREE STATUS"
echo "------------------------------------------------------------"

git status --short

echo
echo "------------------------------------------------------------"
echo " 4. CONFIGURED REMOTES"
echo "------------------------------------------------------------"

echo "============================================================"ent.doc"

============================================================
 STAGE 05 — REMOTE / COMMIT VERIFICATION
============================================================

------------------------------------------------------------
 1. CURRENT BRANCH
------------------------------------------------------------
feature/shared-dashboard

------------------------------------------------------------
 2. LOCAL HEAD
------------------------------------------------------------
ad03236 (HEAD -> feature/shared-dashboard) stage 05. add robot-scoped data identity and command isolation
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b

------------------------------------------------------------
 3. WORKTREE STATUS
------------------------------------------------------------
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

------------------------------------------------------------
 4. CONFIGURED REMOTES
------------------------------------------------------------

------------------------------------------------------------
 5. BRANCH TRACKING INFO
------------------------------------------------------------
  dev1                     748a0d9 section 35. ros2 teleop
  feature/ai               e8b5c0b dashboard ai stage B: AI page in the mockup layout
  feature/dashboard        e0b5e02 dashboard teleop: larger cameras, current command beside keyboard
  feature/manipulation     047e0a2 dashboard manipulation: closer to the mockup, custom grasp dry run
  feature/motions          88ef7e2 dashboard motions stage C: match the motions mockup layout
  feature/navigation       5a60c48 dashboard navigation: navigation page in the mockup layout
  feature/perception       d786a66 dashboard perception: perception page in the mockup layout
  feature/sensors          2c7eef6 dashboard sensors stage B: sensors page
  feature/settings         c5f5b72 section 36B-03. Unitree R1 dashboard adapter
* feature/shared-dashboard ad03236 stage 05. add robot-scoped data identity and command isolation
  feature/speed-limits     8795ceb speed limits stage 3: dashboard limits match the teleop core
  main                     f4fbdbf Section 05 — inspect high-level SDK APIs and establish the PC ↔ Booster T2 network connection.

------------------------------------------------------------
 6. UNTRACKED STRATEGY DOCUMENTS
------------------------------------------------------------
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

============================================================
 END STAGE 05 REMOTE VERIFICATION
============================================================

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ 

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

git remote add origin <CORRECT_REPOSITORY_URL>

git remote -v

git push -u origin feature/shared-dashboard

git log -1 --oneline
git branch -vv
git status --short
bash: syntax error near unexpected token `newline'
fatal: 'origin' does not appear to be a git repository
fatal: Could not read from remote repository.

Please make sure you have the correct access rights
and the repository exists.
ad03236 (HEAD -> feature/shared-dashboard) stage 05. add robot-scoped data identity and command isolation
  dev1                     748a0d9 section 35. ros2 teleop
  feature/ai               e8b5c0b dashboard ai stage B: AI page in the mockup layout
  feature/dashboard        e0b5e02 dashboard teleop: larger cameras, current command beside keyboard
  feature/manipulation     047e0a2 dashboard manipulation: closer to the mockup, custom grasp dry run
  feature/motions          88ef7e2 dashboard motions stage C: match the motions mockup layout
  feature/navigation       5a60c48 dashboard navigation: navigation page in the mockup layout
  feature/perception       d786a66 dashboard perception: perception page in the mockup layout
  feature/sensors          2c7eef6 dashboard sensors stage B: sensors page
  feature/settings         c5f5b72 section 36B-03. Unitree R1 dashboard adapter
* feature/shared-dashboard ad03236 stage 05. add robot-scoped data identity and command isolation
  feature/speed-limits     8795ceb speed limits stage 3: dashboard limits match the teleop core
  main                     f4fbdbf Section 05 — inspect high-level SDK APIs and establish the PC ↔ Booster T2 network connection.
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"
member1@DESKTOP-IOVG473:~/robot_project/booster_t2$

## Response:
10/3/2026, 5:34:37 AM · gpt-5-6-thinking

Your Git repository is fine. The problem is just this command:

```bash
git remote add origin <CORRECT_REPOSITORY_URL>
```

`<CORRECT_REPOSITORY_URL>` was a placeholder, not something to type literally. Bash interprets `<` as input redirection, which caused:

```text
bash: syntax error near unexpected token `newline'
```

And because `origin` was never added, the following push naturally failed.

Right now we know:

```text
Branch : feature/shared-dashboard
HEAD   : ad03236
Remote : NONE
Stage 05 commit: SAFE locally
```

The two strategy documents are still merely untracked and were not included in Stage 05.

Before guessing a URL, let's find the Git server/repository pattern already used by your other robot projects. Run this **single block**:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " BOOSTER T2 - DISCOVER GIT REMOTE"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. BOOSTER CURRENT REMOTES"
echo "------------------------------------------------------------"

git remote -v

echo
echo "------------------------------------------------------------"
echo " 2. BOOSTER .GIT CONFIG"
echo "------------------------------------------------------------"

git config --local --list | grep -E 'remote\.|branch\.' || true

echo
echo "------------------------------------------------------------"
echo " 3. OTHER ROBOT PROJECT REMOTES"
echo "------------------------------------------------------------"

for repo in \
  /home/member1/robot_project/humanoid_robot \
  /home/member1/robot_project/unitree_r1
do
    echo
    echo "Repository: $repo"

    if [ -d "$repo/.git" ]; then
        git -C "$repo" remote -v
    else
        echo "[INFO] No Git repository at $repo"
    fi
done

echo
echo "------------------------------------------------------------"
echo " 4. SEARCH NEARBY ROBOT REPOSITORY REMOTES"
echo "------------------------------------------------------------"

find /home/member1/robot_project \
  -maxdepth 3 \
  -type d \
  -name .git \
  2>/dev/null |
while read -r gitdir
do
    repo="${gitdir%/.git}"

    remotes="$(git -C "$repo" remote -v 2>/dev/null)"

    if [ -n "$remotes" ]; then
        echo
        echo "Repository: $repo"
        printf '%s\n' "$remotes"
    fi
done

echo
echo "------------------------------------------------------------"
echo " 5. CURRENT STAGE 05 STATE"
echo "------------------------------------------------------------"

cd /home/member1/robot_project/booster_t2

git log -1 --oneline
git status --short

echo
echo "============================================================"
echo " END REMOTE DISCOVERY"
echo "============================================================"
echo
```

### What we're looking for

Ideally another repository will show something like:

```text
origin  http://SERVER:3000/RobotDevelopmentTeam/some_repo.git (fetch)
origin  http://SERVER:3000/RobotDevelopmentTeam/some_repo.git (push)
```

Then we'll know the actual Gitea server and naming convention.

For example, **only if** you discover that the Booster repository URL really is:

```text
http://SERVER:3000/RobotDevelopmentTeam/booster_t2.git
```

then the correct commands would be:

```bash
cd /home/member1/robot_project/booster_t2

git remote add origin http://SERVER:3000/RobotDevelopmentTeam/booster_t2.git

git remote -v

git push -u origin feature/shared-dashboard

git branch -vv
git log -1 --oneline
git status --short
```

But **don't run that second block with `SERVER` literally**. First run the discovery block and send me the output. Then I can give you the exact `git remote add origin ...` command without guessing.

Also, don't delete or add these yet:

```text
dashboard/docs/Intelligent robot-strategy.pdf
dashboard/docs/Strategy Intelligent Robot Education and Development.doc
```

They are safely outside the Stage 05 commit.

## Prompt:
10/3/2026, 5:35:27 AM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " BOOSTER T2 — DISCOVER GIT REMOTE"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. BOOSTER CURRENT REMOTES"
echo "------------------------------------------------------------"

git remote -v

echo
echo "------------------------------------------------------------"
echo " 2. BOOSTER .GIT CONFIG"
echo "------------------------------------------------------------"

git config --local --list | grep -E 'remote\.|branch\.' || true

echo
echo "------------------------------------------------------------"
echo " 3. OTHER ROBOT PROJECT REMOTES"
echo "------------------------------------------------------------"

for repo in \
  /home/member1/robot_project/humanoid_robot \
  /home/member1/robot_project/unitree_r1
do
    echo
    echo "Repository: $repo"

    if [ -d "$repo/.git" ]; then
echo "============================================================"

============================================================
 BOOSTER T2 — DISCOVER GIT REMOTE
============================================================

------------------------------------------------------------
 1. BOOSTER CURRENT REMOTES
------------------------------------------------------------

------------------------------------------------------------
 2. BOOSTER .GIT CONFIG
------------------------------------------------------------

------------------------------------------------------------
 3. OTHER ROBOT PROJECT REMOTES
------------------------------------------------------------

Repository: /home/member1/robot_project/humanoid_robot
origin  http://172.20.1.97:3000/CTO/humanoid_robot.git (fetch)
origin  http://172.20.1.97:3000/CTO/humanoid_robot.git (push)

Repository: /home/member1/robot_project/unitree_r1
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/unitree_r1.git (fetch)
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/unitree_r1.git (push)

------------------------------------------------------------
 4. SEARCH NEARBY ROBOT REPOSITORY REMOTES
------------------------------------------------------------

Repository: /home/member1/robot_project/unitree_r1
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/unitree_r1.git (fetch)
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/unitree_r1.git (push)

Repository: /home/member1/robot_project/humanoid_robot
origin  http://172.20.1.97:3000/CTO/humanoid_robot.git (fetch)
origin  http://172.20.1.97:3000/CTO/humanoid_robot.git (push)

Repository: /home/member1/robot_project/unitree_r1_backup_before_cleanup
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/unitree_r1.git (fetch)
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/unitree_r1.git (push)

Repository: /home/member1/robot_project/mobile_robot
origin  http://172.19.0.1:3000/RobotDevelopmentTeam/mobile_robot.git (fetch)
origin  http://172.19.0.1:3000/RobotDevelopmentTeam/mobile_robot.git (push)

------------------------------------------------------------
 5. CURRENT STAGE 05 STATE
------------------------------------------------------------
ad03236 (HEAD -> feature/shared-dashboard) stage 05. add robot-scoped data identity and command isolation
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

============================================================
 END REMOTE DISCOVERY
============================================================

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$

## Response:
10/3/2026, 5:35:35 AM · gpt-5-6-thinking

Good - now we have enough information to set the Booster remote consistently with your other RobotDevelopmentTeam projects.

Based on your Unitree R1 repository, the expected Booster T2 remote should be:

```text
http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
```

Run this:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " BOOSTER T2 - CONFIGURE REMOTE AND PUSH STAGE 05"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. VERIFY CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -1 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. CONFIGURE ORIGIN"
echo "------------------------------------------------------------"

if git remote | grep -qx origin; then
    git remote set-url origin \
        http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
    echo "[PASS] Existing origin URL updated"
else
    git remote add origin \
        http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
    echo "[PASS] origin added"
fi

echo
echo "Configured remotes:"
git remote -v

echo
echo "------------------------------------------------------------"
echo " 3. CHECK REMOTE REPOSITORY"
echo "------------------------------------------------------------"

if git ls-remote origin >/tmp/booster_t2_remote_check.txt 2>/tmp/booster_t2_remote_error.txt; then
    echo "[PASS] Booster T2 remote is reachable"
    cat /tmp/booster_t2_remote_check.txt | head -20
else
    echo "[FAIL] Booster T2 remote could not be accessed"
    cat /tmp/booster_t2_remote_error.txt
fi

echo
echo "------------------------------------------------------------"
echo " 4. PUSH FEATURE BRANCH"
echo "------------------------------------------------------------"

if git ls-remote origin >/dev/null 2>&1; then
    if git push -u origin feature/shared-dashboard; then
        echo "[PASS] feature/shared-dashboard pushed"
    else
        echo "[FAIL] Push failed"
    fi
else
    echo "[FAIL] Push skipped because remote is not reachable"
fi

echo
echo "------------------------------------------------------------"
echo " 5. VERIFY LOCAL / REMOTE BRANCH"
echo "------------------------------------------------------------"

git fetch origin 2>/dev/null || true

echo
echo "Local HEAD:"
git rev-parse HEAD

echo
echo "Tracking information:"
git branch -vv

echo
echo "Remote feature/shared-dashboard:"
git rev-parse origin/feature/shared-dashboard 2>/dev/null || \
    echo "[INFO] Remote branch not available"

echo
echo "------------------------------------------------------------"
echo " 6. FINAL WORKTREE STATUS"
echo "------------------------------------------------------------"

git status --short

echo
echo "============================================================"
echo " END BOOSTER T2 REMOTE / PUSH"
echo "============================================================"
echo
```

### Expected successful result

You want these two hashes to match:

```text
Local HEAD:
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b

Remote feature/shared-dashboard:
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b
```

And `git branch -vv` should show something like:

```text
* feature/shared-dashboard ad03236 [origin/feature/shared-dashboard] stage 05...
```

The two strategy documents should **still remain untracked**:

```text
?? dashboard/docs/Intelligent robot-strategy.pdf
?? dashboard/docs/Strategy Intelligent Robot Education and Development.doc
```

That's fine; don't add them to this Stage 05 commit.

If the command reports something like:

```text
repository not found
```

then the URL pattern is correct, but the `booster_t2` repository has not yet been created on the Gitea server. In that case, create `RobotDevelopmentTeam/booster_t2` in Gitea first, then rerun the same block.

Once this push passes, Stage 05 is fully closed and we can start **Stage 06 - Common Backend API Model**.

## Prompt:
10/3/2026, 5:36:08 AM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " BOOSTER T2 — CONFIGURE REMOTE AND PUSH STAGE 05"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. VERIFY CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -1 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. CONFIGURE ORIGIN"
echo "------------------------------------------------------------"

if git remote | grep -qx origin; then
    git remote set-url origin \
        http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
    echo "[PASS] Existing origin URL updated"
else
    git remote add origin \
        http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
    echo "[PASS] origin added"
fi

echo
echo "Configured remotes:"
echo "============================================================"oster_t2_remote_error.txt; then

============================================================
 BOOSTER T2 — CONFIGURE REMOTE AND PUSH STAGE 05
============================================================

------------------------------------------------------------
 1. VERIFY CURRENT STATE
------------------------------------------------------------
feature/shared-dashboard
ad03236 (HEAD -> feature/shared-dashboard) stage 05. add robot-scoped data identity and command isolation
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

------------------------------------------------------------
 2. CONFIGURE ORIGIN
------------------------------------------------------------
[PASS] origin added

Configured remotes:
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git (fetch)
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git (push)

------------------------------------------------------------
 3. CHECK REMOTE REPOSITORY
------------------------------------------------------------
[FAIL] Booster T2 remote could not be accessed
remote: Repository not found
fatal: repository 'http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git/' not found

------------------------------------------------------------
 4. PUSH FEATURE BRANCH
------------------------------------------------------------
[FAIL] Push skipped because remote is not reachable

------------------------------------------------------------
 5. VERIFY LOCAL / REMOTE BRANCH
------------------------------------------------------------

Local HEAD:
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b

Tracking information:
  dev1                     748a0d9 section 35. ros2 teleop
  feature/ai               e8b5c0b dashboard ai stage B: AI page in the mockup layout
  feature/dashboard        e0b5e02 dashboard teleop: larger cameras, current command beside keyboard
  feature/manipulation     047e0a2 dashboard manipulation: closer to the mockup, custom grasp dry run
  feature/motions          88ef7e2 dashboard motions stage C: match the motions mockup layout
  feature/navigation       5a60c48 dashboard navigation: navigation page in the mockup layout
  feature/perception       d786a66 dashboard perception: perception page in the mockup layout
  feature/sensors          2c7eef6 dashboard sensors stage B: sensors page
  feature/settings         c5f5b72 section 36B-03. Unitree R1 dashboard adapter
* feature/shared-dashboard ad03236 stage 05. add robot-scoped data identity and command isolation
  feature/speed-limits     8795ceb speed limits stage 3: dashboard limits match the teleop core
  main                     f4fbdbf Section 05 — inspect high-level SDK APIs and establish the PC ↔ Booster T2 network connection.

Remote feature/shared-dashboard:
origin/feature/shared-dashboard
[INFO] Remote branch not available

------------------------------------------------------------
 6. FINAL WORKTREE STATUS
------------------------------------------------------------
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

============================================================
 END BOOSTER T2 REMOTE / PUSH
============================================================

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$

## Response:
10/3/2026, 5:36:23 AM · gpt-5-6-thinking

This confirms the diagnosis exactly:

- Local Git repo: healthy
- Branch: `feature/shared-dashboard`
- Stage 05 commit: `ad03236`
- `origin`: now configured correctly
- Gitea server: reachable
- Problem: **`RobotDevelopmentTeam/booster_t2` does not exist on Gitea yet**
- Your local work is safe

The key error is:

```text
remote: Repository not found
fatal: repository 'http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git/' not found
```

### 1. Create the Booster repository in Gitea

In your browser open:

```text
http://172.20.1.97:3000
```

Log in, then go to the organization:

```text
RobotDevelopmentTeam
```

Create a new repository with exactly:

```text
Repository name:
booster_t2
```

I recommend:

```text
Owner:
RobotDevelopmentTeam

Repository:
booster_t2

Visibility:
Private
```

Very important: because your local repository already has substantial Git history, create the Gitea repo **empty**.

Do **not** initialize it with:

```text
README
.gitignore
LICENSE
```

Otherwise Gitea will create an unrelated initial commit and unnecessarily complicate the first push.

### 2. Do not add `origin` again

You already successfully created:

```text
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
```

So after creating the repository in Gitea, run this single block:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 05 - PUSH AFTER GITEA REPOSITORY CREATION"
echo "============================================================"
echo

PUSH_OK=true

echo "------------------------------------------------------------"
echo " 1. VERIFY LOCAL STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -1 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. VERIFY ORIGIN"
echo "------------------------------------------------------------"

git remote -v

echo
echo "------------------------------------------------------------"
echo " 3. VERIFY REMOTE REPOSITORY"
echo "------------------------------------------------------------"

if git ls-remote origin >/tmp/booster_t2_remote_refs.txt 2>/tmp/booster_t2_remote_error.txt; then
    echo "[PASS] Gitea Booster T2 repository is reachable"

    if [ -s /tmp/booster_t2_remote_refs.txt ]; then
        echo "[INFO] Remote already contains refs:"
        head -20 /tmp/booster_t2_remote_refs.txt
    else
        echo "[PASS] Remote repository exists and is empty"
    fi
else
    echo "[FAIL] Remote repository is still unavailable"
    cat /tmp/booster_t2_remote_error.txt
    PUSH_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 4. PUSH FEATURE/SHARED-DASHBOARD"
echo "------------------------------------------------------------"

if [ "$PUSH_OK" = true ]; then
    if git push -u origin feature/shared-dashboard; then
        echo "[PASS] feature/shared-dashboard pushed"
    else
        echo "[FAIL] Branch push failed"
        PUSH_OK=false
    fi
else
    echo "[FAIL] Push skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 5. VERIFY LOCAL / REMOTE COMMIT"
echo "------------------------------------------------------------"

if [ "$PUSH_OK" = true ]; then
    git fetch origin

    LOCAL_HEAD="$(git rev-parse HEAD)"
    REMOTE_HEAD="$(git rev-parse origin/feature/shared-dashboard 2>/dev/null)"

    echo "Local : $LOCAL_HEAD"
    echo "Remote: $REMOTE_HEAD"

    if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "[PASS] Local and remote Stage 05 commits match"
    else
        echo "[FAIL] Local and remote commits do not match"
        PUSH_OK=false
    fi
fi

echo
echo "------------------------------------------------------------"
echo " 6. TRACKING"
echo "------------------------------------------------------------"

git branch -vv

echo
echo "------------------------------------------------------------"
echo " 7. FINAL STATUS"
echo "------------------------------------------------------------"

git status --short

echo
if [ "$PUSH_OK" = true ]; then
    echo "============================================================"
    echo " [PASS] STAGE 05 - COMMITTED AND PUSHED"
    echo "============================================================"
    echo
    echo "Commit:"
    git log -1 --oneline
else
    echo "============================================================"
    echo " [FAIL] STAGE 05 - REMOTE PUSH NOT COMPLETE"
    echo "============================================================"
fi

echo
echo "============================================================"
echo " END STAGE 05 PUSH VERIFICATION"
echo "============================================================"
echo
```

A successful result should show the same commit on both sides:

```text
Local :
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b

Remote:
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b

[PASS] Local and remote Stage 05 commits match
```

And the branch should look approximately like:

```text
* feature/shared-dashboard ad03236 [origin/feature/shared-dashboard] stage 05...
```

The two strategy documents should continue appearing as:

```text
?? dashboard/docs/Intelligent robot-strategy.pdf
?? dashboard/docs/Strategy Intelligent Robot Education and Development.doc
```

Leave those alone for now.

Once you get the final **`[PASS] STAGE 05 - COMMITTED AND PUSHED`**, Stage 05 is completely closed and we can move directly to **Stage 06 - Common Backend API Model**.

## Prompt:
10/3/2026, 5:44:43 AM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 05 — PUSH AFTER GITEA REPOSITORY CREATION"
echo "============================================================"
echo

PUSH_OK=true

echo "------------------------------------------------------------"
echo " 1. VERIFY LOCAL STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -1 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. VERIFY ORIGIN"
echo "------------------------------------------------------------"

git remote -v

echo
echo "------------------------------------------------------------"
echo " 3. VERIFY REMOTE REPOSITORY"
echo "============================================================"==="/null)"ote_error.txt; then

============================================================
 STAGE 05 — PUSH AFTER GITEA REPOSITORY CREATION
============================================================

------------------------------------------------------------
 1. VERIFY LOCAL STATE
------------------------------------------------------------
feature/shared-dashboard
ad03236 (HEAD -> feature/shared-dashboard, origin/feature/shared-dashboard) stage 05. add robot-scoped data identity and command isolation
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

------------------------------------------------------------
 2. VERIFY ORIGIN
------------------------------------------------------------
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git (fetch)
origin  http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git (push)

------------------------------------------------------------
 3. VERIFY REMOTE REPOSITORY
------------------------------------------------------------
[PASS] Gitea Booster T2 repository is reachable
[INFO] Remote already contains refs:
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b        HEAD
ad0323627ce375d8a8efda80f1d3eb1ca5a8779b        refs/heads/feature/shared-dashboard

------------------------------------------------------------
 4. PUSH FEATURE/SHARED-DASHBOARD
------------------------------------------------------------
Branch 'feature/shared-dashboard' set up to track remote branch 'feature/shared-dashboard' from 'origin'.
Everything up-to-date
[PASS] feature/shared-dashboard pushed

------------------------------------------------------------
 5. VERIFY LOCAL / REMOTE COMMIT
------------------------------------------------------------
Local : ad0323627ce375d8a8efda80f1d3eb1ca5a8779b
Remote: ad0323627ce375d8a8efda80f1d3eb1ca5a8779b
[PASS] Local and remote Stage 05 commits match

------------------------------------------------------------
 6. TRACKING
------------------------------------------------------------
  dev1                     748a0d9 section 35. ros2 teleop
  feature/ai               e8b5c0b dashboard ai stage B: AI page in the mockup layout
  feature/dashboard        e0b5e02 dashboard teleop: larger cameras, current command beside keyboard
  feature/manipulation     047e0a2 dashboard manipulation: closer to the mockup, custom grasp dry run
  feature/motions          88ef7e2 dashboard motions stage C: match the motions mockup layout
  feature/navigation       5a60c48 dashboard navigation: navigation page in the mockup layout
  feature/perception       d786a66 dashboard perception: perception page in the mockup layout
  feature/sensors          2c7eef6 dashboard sensors stage B: sensors page
  feature/settings         c5f5b72 section 36B-03. Unitree R1 dashboard adapter
* feature/shared-dashboard ad03236 [origin/feature/shared-dashboard] stage 05. add robot-scoped data identity and command isolation
  feature/speed-limits     8795ceb speed limits stage 3: dashboard limits match the teleop core
  main                     f4fbdbf Section 05 — inspect high-level SDK APIs and establish the PC ↔ Booster T2 network connection.

------------------------------------------------------------
 7. FINAL STATUS
------------------------------------------------------------
?? "dashboard/docs/Intelligent robot-strategy.pdf"
?? "dashboard/docs/Strategy Intelligent Robot Education and Development.doc"

============================================================
 [PASS] STAGE 05 — COMMITTED AND PUSHED
============================================================

Commit:
ad03236 (HEAD -> feature/shared-dashboard, origin/feature/shared-dashboard) stage 05. add robot-scoped data identity and command isolation

============================================================
 END STAGE 05 PUSH VERIFICATION
============================================================

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 05 — PUSH AFTER GITEA REPOSITORY CREATION"
echo "============================================================"
echo

PUSH_OK=true

echo "------------------------------------------------------------"
echo " 1. VERIFY LOCAL STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -1 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. VERIFY ORIGIN"
echo "------------------------------------------------------------"

git remote -v

echo
echo "------------------------------------------------------------"
echo " 3. VERIFY REMOTE REPOSITORY"
echo "============================================================"==="/null)"ote_error.txt; then

## Response:
10/3/2026, 5:44:47 AM · gpt-5-6-thinking

Stage 05 is fully closed now.

Your local and remote commits match exactly at `ad0323627ce375d8a8efda80f1d3eb1ca5a8779b`, and `feature/shared-dashboard` is tracking `origin/feature/shared-dashboard`. The two strategy documents remain untracked and safely outside the stage commit.

The repeated Stage 05 command at the end of your paste is harmless; you do not need to run it again.

Now start **Stage 06 - Common Backend API Model**.

Use this prompt with Claude:

**document: Stage 06 - Common Backend API Model**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation

Stage 05 commit:

`ad0323627ce375d8a8efda80f1d3eb1ca5a8779b`

Before changing anything, read the existing dashboard stage documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage02_design_system.md`
- `dashboard/docs/stage03_application_shell.md`
- Stage 04 documentation
- Stage 05 documentation

Also inspect the actual code before making assumptions.

Do NOT rebuild existing work.

Do NOT start Stage 07 or later work.

# STAGE 06

## COMMON BACKEND API MODEL

The purpose of Stage 06 is to establish a consistent, robot-scoped backend API contract for the shared dashboard.

The dashboard must support multiple robot implementations without exposing robot-specific backend details directly to frontend pages.

Stage 05 established frontend robot identity and command isolation.

Stage 06 establishes the corresponding backend contract.

This stage is primarily about:

- API structure
- request/response models
- robot identity
- common envelopes
- common error semantics
- capability-aware API behavior
- robot-scoped reads and commands
- compatibility with existing Booster functionality

It is NOT about implementing new robot features.

# CORE ARCHITECTURE

The required path is:

Browser
→ frontend service layer
→ common FastAPI API
→ robot registry
→ RobotAdapter
→ robot-specific runtime/application layer
→ official high-level vendor interfaces

The frontend must not depend directly on:

- Booster ROS topic names
- Unitree DDS internals
- vendor SDK classes
- LowCmd
- direct motor/joint command structures

# STEP 1 - AUDIT EXISTING BACKEND API

Inspect the actual FastAPI backend.

Find and document:

- all current `/api/...` routes
- request models
- response models
- telemetry endpoints
- command endpoints
- robot registry endpoints
- active robot endpoints
- websocket endpoints
- error response patterns
- HTTP status usage
- direct Booster-specific routes
- any Unitree-specific routes
- duplicate response shapes
- implicit robot assumptions

Do not immediately rename or delete existing routes.

First understand compatibility requirements.

# STEP 2 - DEFINE ROBOT-SCOPED API IDENTITY

Every robot-scoped backend response must be attributable to a robot.

Use a clear canonical robot id such as:

- `booster_t2`
- `unitree_r1`

Robot identity should not be inferred only from current frontend selection.

Responses involving robot state should include robot identity explicitly where practical.

At minimum common robot-scoped models should be able to carry:

- `robot_id`
- timestamp/freshness metadata where applicable
- state/data payload
- status/error metadata where applicable

Do not force one giant universal response object on unrelated APIs.

# STEP 3 - COMMON API CONVENTIONS

Define common conventions for:

## Success

A successful API response should use predictable fields.

Where appropriate, use concepts such as:

- `ok`
- `robot_id`
- `data`
- `timestamp`

Follow existing project conventions where possible.

Do not unnecessarily wrap every trivial endpoint if that would make the current API worse.

The goal is consistency, not bureaucracy.

## Errors

Define a predictable error model.

At minimum support concepts such as:

- error code
- human-readable message
- robot id where relevant
- optional details
- retryable/non-retryable indication where useful

Examples of error classes:

- robot not found
- robot unavailable
- robot integration pending
- unsupported capability
- command disabled
- invalid request
- backend/runtime unavailable
- stale/unavailable telemetry

Use appropriate HTTP status codes.

Do not return HTTP 200 for clear failures unless compatibility requires it and is documented.

# STEP 4 - ROBOT LOOKUP MODEL

Centralize robot resolution.

Avoid repeated code such as:

- manually checking robot ids in every route
- hard-coding Booster T2 in individual endpoints
- manually importing individual adapters in route modules

Prefer one common helper/service around the existing RobotRegistry.

It should safely resolve:

`robot_id → RobotAdapter`

and return a consistent API error when unknown.

Do not instantiate robot hardware runtime merely to resolve metadata.

# STEP 5 - ACTIVE ROBOT VS EXPLICIT ROBOT

The architecture must support both:

1. active robot convenience behavior
2. explicit robot-scoped API behavior

The backend must not become dependent solely on a mutable global active robot.

For data and commands that can be safely explicit, prefer API forms that identify the robot.

For example, conceptually:

`/api/robots/{robot_id}/...`

The exact route design must follow the existing codebase and compatibility needs.

Do not blindly rename every existing endpoint.

Where compatibility is needed, existing Booster routes may temporarily remain as legacy aliases.

Document any aliases clearly.

# STEP 6 - COMMON CAPABILITY CHECK

Create or normalize one common mechanism for capability validation.

Before a robot-specific operation executes, the backend should be able to determine whether the selected robot supports the required capability.

Examples:

- telemetry
- teleop
- motions
- sensors
- perception
- navigation
- manipulation
- audio
- AI

Unsupported operations should produce a predictable common error.

Do not fake capability support.

Do not automatically enable Unitree functions that remain integration-pending.

# STEP 7 - READ API MODEL

Establish common patterns for read-only robot data.

Examples include:

- descriptor
- status
- telemetry
- sensors
- runtime status
- health
- capabilities

Do NOT implement every Stage 12-30 endpoint now.

Only create/normalize the shared API model and migrate existing relevant endpoints where reasonable.

Avoid duplicating robot-specific internals into the public API.

# STEP 8 - COMMAND API MODEL

Define a common command request/response contract.

Important:

Stage 06 does NOT enable physical execution.

Command API models should support future commands through the robot adapter, but existing safety rules remain.

A common command request may need concepts such as:

- robot id
- command/action name
- parameters
- request id
- dry-run state where applicable

A command result may need:

- accepted/rejected
- robot id
- command
- reason/status
- request id
- execution mode

Use the existing architecture rather than inventing a parallel command dispatcher.

Do not make the common API aware of vendor SDK method names beyond adapter abstractions.

# STEP 9 - UNITREE SAFETY BOUNDARY

Known Stage 01 gap G1 remains unresolved until Stage 09.

Therefore:

- do not instantiate the real Unitree runtime during API enumeration
- do not start Unitree DDS from general API requests
- do not enable Unitree physical commands
- do not change `R1CommandManager`
- do not modify Unitree SDK code
- do not touch LowCmd
- do not directly import `unitree_sdk2py`

Metadata/status routes must remain safe even when the physical R1 is absent.

# STEP 10 - BOOSTER COMPATIBILITY

Existing Booster dashboard functionality must continue to work.

Do not break working frontend pages merely to make routes aesthetically cleaner.

If existing Booster APIs cannot all be migrated safely in Stage 06:

- preserve them
- document them as compatibility/legacy paths
- provide common wrappers/helpers where appropriate
- defer page migration to the correct later stage

No duplicated command authority.

# STEP 11 - TELEMETRY IDENTITY

Stage 05 established robot-scoped frontend data identity.

Ensure backend telemetry and status responses have a clear source identity.

Do not allow a telemetry payload from Booster to be mistaken for Unitree data.

Where existing response models are shared, add robot identity in a backwards-compatible way when practical.

Do not implement Stage 40 WebSocket redesign here.

# STEP 12 - TIMESTAMP / FRESHNESS CONVENTIONS

Define consistent conventions for live data metadata.

Where appropriate, normalize:

- timestamp
- source timestamp
- received timestamp
- age
- stale flag

Do not overcomplicate simple configuration endpoints.

Document whether timestamps are:

- Unix seconds
- Unix milliseconds
- ISO-8601

Use one convention consistently for newly normalized shared API models.

# STEP 13 - WEBSOCKET BOUNDARY

Inspect current WebSocket usage.

Stage 06 may define its API/message contract but must NOT perform the Stage 40 live-telemetry architecture rewrite.

If current WebSocket messages are Booster-specific, document that as a later migration item.

Do not duplicate streaming infrastructure.

# STEP 14 - PYDANTIC MODELS

Use FastAPI/Pydantic models consistently where the project already does.

Avoid raw untyped dictionaries for newly defined public API contracts unless justified.

Prefer explicit models for:

- common API errors
- robot status
- robot-scoped response metadata
- command requests/results

Do not create dozens of premature models for features not yet implemented.

# STEP 15 - VERSIONING / COMPATIBILITY

Do not introduce `/v2` or a completely new API namespace unless there is a demonstrated need.

Prefer incremental normalization.

Document:

- canonical new common routes
- temporary legacy aliases
- which routes later stages should stop using

# STEP 16 - TESTS

Add focused backend tests for the common API contract.

At minimum verify:

- valid robot lookup
- unknown robot error
- integration-pending robot handling
- unsupported capability handling
- Booster metadata/status still works
- Unitree metadata routes do not instantiate runtime
- robot id appears in robot-scoped responses
- command requests remain isolated to target robot
- no cross-robot command leakage
- common error shape is consistent
- architecture guard still blocks SDK/LowCmd imports

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

where appropriate.

Run the full backend test suite afterward.

# STEP 17 - FRONTEND REGRESSION

Because Stage 06 changes backend contracts, run frontend tests/typecheck/build to ensure no accidental breakage.

Do not refactor frontend pages beyond minimal compatibility adjustments necessary for Stage 06.

Do not start Stage 07 work.

# STEP 18 - DOCUMENTATION

Create:

`dashboard/docs/stage06_common_backend_api.md`

Document:

1. API design goals
2. existing API inventory
3. canonical robot id rules
4. robot-scoped route strategy
5. active robot vs explicit robot rules
6. common success model
7. common error model
8. capability validation
9. read API conventions
10. command API conventions
11. telemetry identity
12. timestamp/freshness conventions
13. legacy/compatibility routes
14. WebSocket boundary
15. Unitree safety boundary
16. Booster compatibility
17. known gaps
18. Stage 07 entry criteria

# STEP 19 - DO NOT IMPLEMENT FUTURE STAGES

Do not perform:

- Stage 07 robot adapter redesign
- Stage 08 Booster integration rewrite
- Stage 09 Unitree runtime fix
- Stage 10 connection manager
- Stage 11 health/status system
- page implementation
- physical robot execution
- WebSocket Stage 40 rewrite

Only Stage 06.

# STEP 20 - GIT RULES

Do NOT commit.

Do NOT push.

At completion show:

- `git status --short`
- changed files
- `git diff --stat`
- tests executed
- results

Do not add or modify these unrelated untracked strategy files:

- `dashboard/docs/Intelligent robot-strategy.pdf`
- `dashboard/docs/Strategy Intelligent Robot Education and Development.doc`

Leave them untouched and untracked.

# FINAL REPORT

Return:

1. Stage 06 result: PASS / PARTIAL / FAIL
2. Existing backend API architecture found
3. Common models created/changed
4. Canonical robot-scoped API structure
5. Error model
6. Capability-check strategy
7. Telemetry identity changes
8. Command request/result model
9. Legacy compatibility retained
10. Unitree safety behavior
11. Booster compatibility
12. Files created
13. Files modified
14. Tests added
15. Tests executed/results
16. Known gaps
17. Stage 07 readiness
18. Exact `git status --short`

Do not start Stage 07.

# SUCCESS CRITERION

Stage 06 is complete when the backend has a clear, tested, robot-scoped common API contract that later stages can build on without frontend pages needing to know Booster- or Unitree-specific backend internals.

No physical robot behavior should change.

When Claude finishes Stage 06, send me its report **before committing**. Also include its `git status --short` and `git diff --stat`; I’ll check that the API normalization did not accidentally expand into Stage 07/08/09 work.

## Prompt:
10/3/2026, 6:12:14 AM

[Attachment: Pasted text(20261003-131159).txt]

## Response:
10/3/2026, 6:12:15 AM · gpt-5-6-thinking

Stage 06 looks **PASS and ready to commit**.

The implementation stayed inside the intended boundary: it introduced a robot-scoped common API, centralized error handling and capability checks, preserved Booster compatibility, kept Unitree runtime unloaded, and did not start Stage 07. The new canonical routes are explicitly robot-scoped, while legacy routes remain available for compatibility. `Pasted text.txt`

The most important safety result is also correct: Unitree metadata/refused-command requests do not instantiate `R1Robot`, start DDS, import the vendor SDK, or route anything into the Booster feed. Gap G1 remains correctly deferred to Stage 09. `Pasted text.txt`

The test coverage is strong: full backend `198 passed`, frontend `153 passed`, TypeScript clean, production build successful, and backend static checks clean. `Pasted text.txt`

I also agree with these Stage 06 design decisions:

- `active` may be used for reads, but **commands require an explicit robot ID**. That prevents a browser-tab race from sending a command to a different robot than the operator intended. `Pasted text.txt`
- Refused commands should use a proper error response instead of `2xx + accepted:false`. `Pasted text.txt`
- Existing Booster routes should remain deprecated compatibility aliases until their consuming pages migrate stage-by-stage. `Pasted text.txt`
- `G28`-path ownership still living in services rather than adapters-is exactly the kind of issue Stage 07 should address rather than Stage 06. `Pasted text.txt`

One thing to keep visible for later: `G29` matters. A STOP sent to the previously active robot after switching is currently rejected. Do **not** “fix” that casually in Stage 07; it belongs with connection/command-protection semantics in Stages 10/43 as documented. `Pasted text.txt`

The separate `3a09810 "robot document"` commit is not part of Stage 06, so don't amend or squash it into this stage unless you intentionally want to rewrite history. Claude correctly left those files alone. `Pasted text.txt`

You can now commit Stage 06. Use this:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 06 - COMMIT COMMON BACKEND API MODEL"
echo "============================================================"
echo

STAGE06_OK=true

echo "------------------------------------------------------------"
echo " 1. VERIFY BRANCH / STATUS"
echo "------------------------------------------------------------"

git branch --show-current
git log -3 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. REVIEW STAGE 06 DIFF SUMMARY"
echo "------------------------------------------------------------"

git --no-pager diff --stat

echo
echo "------------------------------------------------------------"
echo " 3. STAGE ONLY STAGE 06 FILES"
echo "------------------------------------------------------------"

git add \
  dashboard/README.md \
  dashboard/backend/app/api/motions.py \
  dashboard/backend/app/api/robots.py \
  dashboard/backend/app/api/router.py \
  dashboard/backend/app/api/status.py \
  dashboard/backend/app/api/teleop.py \
  dashboard/backend/app/local_only.py \
  dashboard/backend/app/main.py \
  dashboard/backend/app/models/api.py \
  dashboard/backend/app/models/motions.py \
  dashboard/backend/app/models/robots.py \
  dashboard/backend/app/robots/registry.py \
  dashboard/backend/app/services/command_guard.py \
  dashboard/backend/app/services/container.py \
  dashboard/backend/app/services/motion_service.py \
  dashboard/backend/app/services/status_service.py \
  dashboard/backend/app/services/teleop_service.py \
  dashboard/backend/tests/conftest.py \
  dashboard/backend/tests/test_api.py \
  dashboard/backend/tests/test_architecture_rules.py \
  dashboard/backend/tests/test_command_target_guard.py \
  dashboard/backend/tests/test_identity_contract.py \
  dashboard/backend/tests/test_motions.py \
  dashboard/backend/tests/test_robot_selection.py \
  dashboard/backend/tests/test_robots.py \
  dashboard/docs/stage01_dashboard_architecture.md \
  dashboard/frontend/src/services/apiClient.ts \
  dashboard/frontend/src/test/fixtures/motion_record_damping.json \
  dashboard/frontend/src/types/api.ts \
  dashboard/frontend/src/types/motions.ts \
  dashboard/frontend/src/types/robots.ts \
  dashboard/backend/app/api/errors.py \
  dashboard/backend/app/api/robot_scoped.py \
  dashboard/backend/app/models/common.py \
  dashboard/backend/app/models/robot_api.py \
  dashboard/backend/app/robots/capabilities.py \
  dashboard/backend/app/services/errors.py \
  dashboard/backend/app/services/robot_scope.py \
  dashboard/backend/tests/test_common_api.py \
  dashboard/docs/stage06_common_backend_api.md \
  dashboard/frontend/src/services/apiClient.test.ts \
  dashboard/frontend/src/types/common.ts

echo
echo "Staged files:"
git diff --cached --name-only

echo
echo "------------------------------------------------------------"
echo " 4. VERIFY NO UNINTENDED FILES ARE STAGED"
echo "------------------------------------------------------------"

UNEXPECTED="$(
  git diff --cached --name-only |
  grep -E \
    'Intelligent robot-strategy\.pdf|Strategy Intelligent Robot Education and Development\.doc' \
    || true
)"

if [ -n "$UNEXPECTED" ]; then
    echo "[FAIL] Strategy documents were unexpectedly staged:"
    printf '%s\n' "$UNEXPECTED"
    STAGE06_OK=false
else
    echo "[PASS] No unrelated strategy documents staged"
fi

echo
echo "------------------------------------------------------------"
echo " 5. COMMIT"
echo "------------------------------------------------------------"

if [ "$STAGE06_OK" = true ]; then
    if git commit -m "stage 06. add common robot-scoped backend API model"; then
        echo "[PASS] Stage 06 committed"
    else
        echo "[FAIL] Stage 06 commit failed"
        STAGE06_OK=false
    fi
else
    echo "[FAIL] Commit skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 6. VERIFY COMMIT"
echo "------------------------------------------------------------"

git log -3 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 7. PUSH CURRENT BRANCH"
echo "------------------------------------------------------------"

if [ "$STAGE06_OK" = true ]; then
    if git push origin feature/shared-dashboard; then
        echo "[PASS] Stage 06 pushed"
    else
        echo "[FAIL] Stage 06 push failed"
        STAGE06_OK=false
    fi
else
    echo "[FAIL] Push skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 8. VERIFY REMOTE COMMIT"
echo "------------------------------------------------------------"

if [ "$STAGE06_OK" = true ]; then
    git fetch origin

    LOCAL_HEAD="$(git rev-parse HEAD)"
    REMOTE_HEAD="$(git rev-parse origin/feature/shared-dashboard 2>/dev/null)"

    echo "Local : $LOCAL_HEAD"
    echo "Remote: $REMOTE_HEAD"

    if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "[PASS] Local and remote Stage 06 commits match"
    else
        echo "[FAIL] Local and remote commits differ"
        STAGE06_OK=false
    fi
fi

echo
if [ "$STAGE06_OK" = true ]; then
    echo "============================================================"
    echo " [PASS] STAGE 06 - COMMITTED AND PUSHED"
    echo "============================================================"
else
    echo "============================================================"
    echo " [FAIL] STAGE 06 - GIT WORKFLOW INCOMPLETE"
    echo "============================================================"
fi

echo
echo "Final status:"
git status --short
echo
```

After that passes, the next stage is **Stage 07 - Robot Adapter Framework normalization**. The main target there should be moving the path/capability ownership currently sitting in services (`G28`) into the adapter boundary-without rewriting the working Booster or Unitree integrations.

## Prompt:
10/3/2026, 6:17:44 AM

give me the prompt of Stage 07 — Robot Adapter Framework normalization

## Response:
10/3/2026, 6:17:47 AM · gpt-5-6-thinking

Use this as the Stage 07 prompt for Claude/Codex.

**document: Stage 07 - Robot Adapter Framework Normalization**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation
- Stage 06 - common robot-scoped backend API model

Before changing anything, read the existing stage documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage02_design_system.md`
- `dashboard/docs/stage03_application_shell.md`
- Stage 04 documentation
- Stage 05 documentation
- `dashboard/docs/stage06_common_backend_api.md`

Inspect the actual current source before making assumptions.

Do NOT rebuild the dashboard.

Do NOT start Stage 08 or Stage 09 work.

# STAGE 07

## ROBOT ADAPTER FRAMEWORK NORMALIZATION

The purpose of Stage 07 is to make the RobotAdapter layer the authoritative boundary for robot-specific capability ownership, path ownership, metadata, status access, and future feature routing.

Stage 06 identified an important remaining gap:

G28:
Path ownership currently sits in common services rather than in robot adapters.

Stage 07 should close or substantially resolve that gap.

The target architecture is:

Browser
→ common frontend services
→ common FastAPI backend
→ RobotRegistry
→ RobotAdapter
→ robot-specific runtime/application layer
→ vendor high-level interfaces

The common backend should not need to know which concrete robot implementation owns which internal service path.

# CORE PRINCIPLE

Robot-specific decisions belong behind RobotAdapter.

The common backend may understand concepts like:

- telemetry
- teleop
- motions
- sensors
- perception
- navigation
- manipulation
- audio
- AI

But it should not know implementation details such as:

- Booster ROS topic/service names
- Unitree DDS transport details
- R1Robot construction rules
- vendor SDK client classes
- robot-specific runtime file layouts

# STEP 1 - AUDIT THE CURRENT ADAPTER FRAMEWORK

Inspect:

- `RobotAdapter`
- `BoosterT2Adapter`
- `UnitreeR1Adapter`
- RobotRegistry
- capability helpers
- Stage 06 `RobotScope`
- Stage 06 common API routes
- status service
- teleop service
- motion service
- command guard
- container/service wiring
- tests around adapter selection and path ownership

Identify:

- which robot-specific decisions are still made in common services
- which adapter methods already exist
- which adapter methods are placeholders
- where runtime construction occurs
- which paths can be normalized without implementing later stages

Do not change code before understanding the current boundary.

# STEP 2 - DEFINE THE NORMALIZED ROBOTADAPTER CONTRACT

Normalize the abstract adapter interface.

The adapter should expose only stable, robot-facing operations needed by the common backend.

At minimum evaluate whether the common adapter needs contracts for:

## Identity / metadata

- descriptor
- robot id
- display name
- model
- integration state

## Capabilities

- capability support
- capability state
- path/feature availability

## Runtime/status

- lightweight status
- runtime availability
- connection/runtime summary

## Read operations

Conceptually:

- telemetry
- teleop status
- motion catalog
- motion log

Do not implement unrelated feature areas prematurely.

## Command operations

Conceptually:

- teleop command handling
- deadman
- stop
- motion request

But do not create one giant generic vendor command dispatcher.

The adapter should delegate into existing robot-specific application/runtime layers.

# STEP 3 - DO NOT OVER-GENERALIZE

Avoid creating a huge abstraction with dozens of unused methods for future stages.

Only add methods required by:

- current common API
- Stage 06 routes
- known near-term Stage 08/09 integrations

Prefer small cohesive methods over a speculative universal interface.

It is acceptable for unsupported features to return a defined unsupported/unavailable result.

# STEP 4 - MOVE PATH OWNERSHIP INTO ADAPTERS

This is the primary Stage 07 objective.

Today, Stage 06 has common services deciding whether a particular robot owns a particular path.

Refactor this so the adapter answers questions such as:

- can this robot provide telemetry?
- can this robot provide teleop status?
- can this robot execute teleop?
- can this robot provide motion catalog?
- can this robot accept motion requests?

The common service layer should ask the adapter instead of hard-coding Booster/Unitree ownership.

Do not let a Booster service accidentally serve Unitree requests.

Do not let a Unitree request fall through into Booster logic.

# STEP 5 - CAPABILITY OWNERSHIP

Stage 06 introduced common capability checks.

Stage 07 should align the capability system with adapter ownership.

The adapter should be the robot-specific source for capability support/state.

Avoid maintaining separate contradictory capability truth in:

- descriptor
- registry
- service path ownership tables
- frontend assumptions

Where possible, derive common capability responses from the adapter.

If the Stage 01 descriptor's true/false fields must remain for compatibility, keep them but document how they relate to richer support states.

# STEP 6 - NORMALIZE ADAPTER RESULT TYPES

Where useful, define small typed adapter results rather than returning loosely structured dictionaries.

Examples may include:

- adapter status result
- adapter telemetry result
- adapter command result
- adapter availability result

Use existing Stage 06 common models where appropriate.

Do not duplicate equivalent types in multiple layers.

Keep vendor-specific data inside robot-specific extension payloads when required.

# STEP 7 - BOOSTER T2 ADAPTER

Booster currently has more working dashboard functionality than Unitree.

Stage 07 should move existing Booster path ownership behind `BoosterT2Adapter`.

Do NOT rewrite Booster functionality.

Do NOT change physical behavior.

Do NOT create a new Booster command manager.

Do NOT connect new hardware execution.

The adapter should delegate to existing Booster services/runtime.

Preserve current compatibility.

# STEP 8 - UNITREE R1 ADAPTER

Unitree remains integration-pending.

Known G1 remains open until Stage 09:

- real `R1Robot` requires `network_interface`
- current adapter construction path is not ready
- creating the runtime may start DDS

Stage 07 MUST NOT solve this by guessing.

Therefore Unitree adapter normalization should support:

- metadata
- descriptor
- capabilities
- safe status
- explicit unavailable/integration-pending behavior
- clear ownership declarations

without loading real runtime.

Do not instantiate `R1Robot`.

Do not start DDS.

Do not import Unitree SDK2 in common dashboard code.

Do not enable commands.

# STEP 9 - RUNTIME LAZINESS

Preserve lazy runtime behavior.

Metadata and capability queries must never require physical robot runtime initialization.

An adapter should be able to answer:

- descriptor
- integration state
- capability state

without:

- connecting to the robot
- opening DDS
- opening ROS transport
- creating hardware clients

Only operations that truly require runtime may request it.

# STEP 10 - COMMAND AUTHORITY

Do not create duplicate command authorities.

For Unitree, the existing architecture remains:

`UnitreeR1Adapter`
→ `R1Robot`
→ `R1CommandManager`
→ `R1AuditedLocoClient`
→ `R1LocoClient`
→ Unitree high-level SDK
→ factory controller

Do not create:

- DashboardCommandManager
- UnitreeDashboardController
- second R1 command dispatcher
- direct vendor SDK command path

For Booster, preserve the existing application/runtime command authority and do not add another one.

# STEP 11 - STOP SEMANTICS

Do not change STOP behavior in Stage 07.

Known gap G29 remains deferred.

Do not bypass:

- active robot command isolation
- command target guard
- enabled/armed state requirements

Stage 10/43 will resolve command-protection semantics.

# STEP 12 - SERVICE LAYER AFTER REFACTOR

After Stage 07, common services should be thin.

They may:

- resolve robot
- perform common validation
- call adapter
- translate typed result to API response

They should not:

- branch on `robot_id == "booster_t2"`
- import robot-specific runtime modules
- know vendor transport details
- own robot-specific path maps

Search specifically for robot-id conditional logic in common service/API modules.

Reduce it where Stage 07 scope allows.

# STEP 13 - REGISTRY NORMALIZATION

RobotRegistry should remain the single place that resolves:

`robot_id → RobotAdapter`

Ensure:

- adapters can be injected in tests
- metadata lookup does not initialize hardware
- unknown robot behavior remains consistent with Stage 06
- no direct adapter imports are scattered across route modules

Do not introduce another registry.

# STEP 14 - ERROR MODEL COMPATIBILITY

Preserve Stage 06 common errors.

Adapter failures should map cleanly into existing API errors such as:

- `ROBOT_NOT_FOUND`
- `ROBOT_INTEGRATION_PENDING`
- `ROBOT_UNAVAILABLE`
- `CAPABILITY_UNSUPPORTED`
- `CAPABILITY_UNAVAILABLE`
- `COMMAND_DISABLED`
- `COMMAND_REJECTED`
- `RUNTIME_UNAVAILABLE`

Do not invent a second public error format.

Robot-specific internal exceptions may be translated at the adapter boundary.

# STEP 15 - READ PATHS

Normalize current read paths through the adapter where practical:

- robot descriptor
- status
- capabilities
- telemetry
- teleop status
- motion catalog
- motion log

Do not implement future sensor/perception/navigation/manipulation read APIs merely because they may exist later.

# STEP 16 - COMMAND PATHS

Normalize current command paths through the adapter where practical:

- teleop cmd-vel request
- deadman
- execute request
- stop
- motion request

Maintain:

- explicit robot targeting
- Stage 05 command target isolation
- Stage 06 common command result model
- dry-run/mock behavior
- no physical Unitree execution

Do not create a generic `execute(any_command)` API if the current architecture is safer with typed methods.

# STEP 17 - FRONTEND IMPACT

Stage 07 is primarily backend architecture.

Do not refactor frontend pages.

Minimal frontend type/service compatibility adjustments are allowed only if necessary.

Do not start Stage 08 page/runtime work.

# STEP 18 - ARCHITECTURE GUARDS

Strengthen architecture tests where useful.

At minimum verify:

- common API/service modules do not import robot SDKs
- common API/service modules do not import `R1Robot`
- common services do not branch on concrete robot ids for path ownership
- Unitree metadata/capability access does not initialize runtime
- Booster requests stay on Booster adapter paths
- Unitree requests never hit Booster handlers
- unknown robots fail before any adapter runtime access

Avoid tests that depend on fragile internal line numbers or exact implementation structure.

# STEP 19 - CROSS-ROBOT ISOLATION TESTS

Add explicit tests for isolation.

Examples:

1. Booster telemetry request:
   - Booster adapter called
   - Unitree adapter untouched

2. Unitree telemetry request:
   - integration pending/unavailable result
   - Booster telemetry provider not called

3. Booster motion request:
   - Booster adapter only

4. Unitree refused command:
   - Unitree refusal path only
   - Booster motion log unchanged

5. Metadata reads:
   - no runtime initialization

# STEP 20 - TEST DOUBLE DESIGN

Use adapter fakes/mocks that match the real adapter contract.

Stage 01 found an important previous problem:

Unitree adapter tests passed because fake runtime signatures did not match the real `R1Robot` constructor.

Do not repeat that pattern.

When testing adapter contracts:

- keep fakes contract-accurate
- add signature/contract assertions where practical
- clearly separate adapter fake tests from real runtime integration tests

Do not claim physical integration from fake tests.

# STEP 21 - DOCUMENTATION

Create:

`dashboard/docs/stage07_robot_adapter_framework.md`

Document:

1. Adapter framework goals
2. Previous Stage 06 boundary
3. Final RobotAdapter contract
4. Registry behavior
5. Capability ownership
6. Path ownership
7. Read-operation boundary
8. Command-operation boundary
9. Booster adapter responsibilities
10. Unitree adapter responsibilities
11. Runtime laziness
12. Error translation
13. Cross-robot isolation
14. Test strategy
15. Remaining known gaps
16. Stage 08 entry criteria
17. Stage 09 dependency

Also update the Stage 01 known-gap/status matrix as appropriate.

If G28 is closed, mark it closed with the Stage 07 reference.

Do not close G1.

# STEP 22 - KNOWN GAPS TO PRESERVE

Do not accidentally close these out of scope:

- G1 - Unitree runtime constructor/network-interface integration
- G6 - telemetry remains Booster/ROS shaped
- G21 - active robot stored only in backend memory
- G27 - `/api/ai/state` capability ownership unresolved
- G29 - STOP after robot switch semantics
- G30 - request_id not logged
- G31 - generic unhandled 500/WebSocket error-frame behavior
- G32 - validation runs before robot lookup
- G33 - logs lack robot_id

Only change a gap if Stage 07 genuinely resolves it.

# STEP 23 - NO PHYSICAL EXECUTION

Do not:

- connect to physical Booster
- connect to physical Unitree
- start Unitree DDS
- start new ROS hardware transport
- enable real robot commands
- alter factory controllers
- bypass existing safety/command layers

Physical execution remains deferred.

# STEP 24 - TESTING

Run the actual project test commands after inspecting configuration.

At minimum run:

- full backend tests
- relevant adapter/registry/architecture subsets
- frontend tests
- TypeScript typecheck
- production frontend build
- static Python checks already used by the project

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

where appropriate.

Do not install new packages unless absolutely necessary.

# STEP 25 - STAGE BOUNDARY

Do NOT implement:

Stage 08 - Booster T2 adapter/runtime integration work

Stage 09 - Unitree R1 adapter/runtime integration

Stage 10 - connection manager

Stage 11 - global health/status system

Stage 40 - WebSocket redesign

Stage 43 - command protection

Only normalize the adapter framework.

# STEP 26 - GIT RULES

Do NOT commit automatically.

Do NOT push.

Leave unrelated files untouched.

At completion show:

- `git status --short`
- changed files
- `git diff --stat`
- tests executed
- test results

Wait for review.

# FINAL REPORT

Return:

1. Stage 07 result:
   - PASS
   - PARTIAL
   - FAIL

2. Existing adapter architecture found

3. RobotAdapter contract changes

4. Registry changes

5. Capability ownership changes

6. Path ownership changes

7. BoosterT2Adapter changes

8. UnitreeR1Adapter changes

9. Runtime laziness behavior

10. Read-path normalization

11. Command-path normalization

12. Cross-robot isolation behavior

13. Error translation behavior

14. Files created

15. Files modified

16. Tests added

17. Tests executed/results

18. Gaps closed

19. Gaps remaining

20. Stage 08 readiness

21. Stage 09 dependency status

22. Exact `git status --short`

Do not start Stage 08.

# SUCCESS CRITERION

Stage 07 is complete when the common backend no longer owns robot-specific path-routing knowledge that belongs in adapters, RobotAdapter is the clear robot-specific boundary, Booster behavior remains compatible, Unitree remains safely integration-pending without runtime initialization, and cross-robot isolation is covered by tests.

When Stage 07 finishes, send me the report plus `git status --short` and `git diff --stat` before committing.

## Prompt:
10/3/2026, 6:36:43 AM

Written for: you as the Stage 07 reviewer. The handoff is [stage07_robot_adapter_framework.md]\(dashboard/docs/stage07_robot_adapter_framework.md).\
\
\# Stage 07 result: PASS\
\
Nothing committed or pushed. Stages 08 and 09 are not started, and \`\~/robot_project/unitree_r1\` has no changes.\
\
\*\*The brief was cut off at Step 10\*\* ("… → \`R1LocoClient\` → Unit"). I implemented Steps 1–10 as written. For the missing rest I followed the Stage 05/06 pattern: tests, a stage doc, no commit, and this report. If the missing steps asked for something else, send them and I'll adjust.\
\
\*\*Main result: path ownership now sits in the adapters (G28 resolved).\*\* The common backend asks the robot's adapter whether it can serve telemetry, teleop or motions, and only ever gets that robot's own path back.\
\- \`RobotScope\` now holds only the registry. It references no robot service and contains no robot id, and a test enforces both.\
\- The legacy routes go through the same adapter lookup. Test: if Booster's paths are detached, every legacy route returns 503 and nothing is published.\
\- A Unitree request can't reach Booster logic. Unitree's adapter has no paths, and an adapter never reports another robot's path as available.\
\
\*\*Adapter contract:\*\* 12 members, and only \`descriptor\` must be implemented; a test pins the list so it grows only on purpose.\
\
\| Group | Members |\
\|---|---|\
\| Identity | \`descriptor\`, \`robot_id\`, \`selectable\` |\
\| Capabilities | \`capability_map\`, \`capability_support()\`, \`capabilities()\` |\
\| Paths | \`attach()\`, \`paths\`, \`availability()\` |\
\| Status | \`runtime_status()\`, \`data_source\`, \`execution_mode\` |\
\
\- Commands use small typed paths for telemetry, teleop and motions, which call each robot's existing command code.\
\- There is no generic command dispatcher and no speculative methods for sensors, perception and the other areas.\
\
\*\*Capability ownership:\*\* each adapter declares its support state for all nine areas. The descriptor's true/false fields are now derived from that, so the two can't disagree; true means anything except \`unsupported\`. The capabilities API and every availability check read the adapter. Values are unchanged from Stage 06.\
\
\*\*Typed results:\*\* the Stage 06 path-status and capability models are reused. A new runtime status (\`loaded\`, \`attached\`, \`physical_commands_enabled\`, \`detail\`) is added to \`/api/robots/{id}/status\`. That addition is the only API change, and the frontend type is mirrored.\
\
\*\*Booster T2:\*\* the adapter's \`attach()\` creates the feed (mock or ROS, with ROS loaded only in ROS mode) and wires up the existing Booster services unchanged.\
\- No Booster code was rewritten and no command logic was added; behaviour is unchanged.\
\- A test confirms these Booster objects are created only inside the Booster adapter. Moving the code itself into a Booster package is Stage 08.\
\
\*\*Unitree R1:\*\* metadata, capabilities, availability and status are all answered without a runtime.\
\- \`attach()\` refuses with the G1 reason instead of guessing a network interface.\
\- A spy test confirms zero attempts to construct \`R1Robot\` and no SDK import.\
\- \`R1CommandManager\` and the existing command chain are untouched and unreachable.\
\
\*\*Registry (G3 resolved):\*\* the module-level registry is gone. Each app builds its own, and the container attaches exactly one adapter: the default robot, or the injected feed's robot. A Unitree feed now fails at startup instead of being wired to Booster services.\
\
\*\*Gaps:\*\*\
\- \*\*Resolved:\*\* G28, G3, G5.\
\- \*\*Reduced:\*\* G7 (the frontend type is still true/false) and G4 (the Booster code moves in Stage 08).\
\- \*\*New, G34:\*\* health, config, AI state and the WebSocket still read the attached robot's feed directly.\
\- \*\*New, G35:\*\* only one robot runtime can be attached per process; this needs the Stage 10 load/unload policy.\
\- \*\*Open:\*\* G1, G21 and the Stage 06 gaps.\
\
\*\*Stage 08 readiness: READY.\*\* Stage 08 can move the Booster code behind the adapter without changing the lookup, the routes or the frontend.\
\
\*\*Files created:\*\* \`backend/app/robots/paths.py\`, \`backend/tests/test_adapter_framework.py\`, \`docs/stage07_robot_adapter_framework.md\`.\
\
\*\*Files modified:\*\*\
\- \*\*Backend \`api/\`:\*\* \`motions.py\`, \`status.py\`, \`teleop.py\`.\
\- \*\*Backend models:\*\* \`models/robot_api.py\`.\
\- \*\*Backend \`robots/\`:\*\* \`base.py\`, \`booster_t2.py\`, \`capabilities.py\`, \`registry.py\`, \`unitree_r1.py\`.\
\- \*\*Backend \`services/\`:\*\* \`container.py\`, \`robot_scope.py\`.\
\- \*\*Backend tests:\*\* \`test_command_target_guard.py\`, \`test_common_api.py\`, \`test_robot_selection.py\`. These now check the app's registry instead of the removed singleton.\
\- \*\*Frontend:\*\* \`types/robots.ts\`.\
\- \*\*Docs:\*\* \`stage01_dashboard_architecture.md\` (status rows 6, 8–10; gaps G3, G4, G5, G7; new G34–G35), \`stage06_common_backend_api.md\` (G28 marked resolved), \`README.md\` (test counts).\
\
\*\*Tests added:\*\* 20 in \`test_adapter_framework.py\`, covering the contract size, capability ownership, path ownership, Unitree without a runtime, one registry per app, and two code-structure checks. Two deliberate break checks were caught: removing the path-identity check, and pointing \`/api/status\` back at the service directly.\
\
\# Tests\
\
\| Check | Result |\
\|---|---|\
\| Backend \`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest\` (full) | \*\*218 passed\*\* (198 + 20) |\
\| Adapter, contract, guard, identity, selection and architecture subset | 135 passed |\
\| Frontend \`vitest run\` | 153 passed, 26 files |\
\| \`tsc -b\` | clean |\
\| \`npm run build\` | success |\
\| \`pyflakes app tests\` | clean |\
\
\# Git\
\
\`\`\`\
&#x20;M dashboard/README.md\
&#x20;M dashboard/backend/app/api/motions.py\
&#x20;M dashboard/backend/app/api/status.py\
&#x20;M dashboard/backend/app/api/teleop.py\
&#x20;M dashboard/backend/app/models/robot_api.py\
&#x20;M dashboard/backend/app/robots/base.py\
&#x20;M dashboard/backend/app/robots/booster_t2.py\
&#x20;M dashboard/backend/app/robots/capabilities.py\
&#x20;M dashboard/backend/app/robots/registry.py\
&#x20;M dashboard/backend/app/robots/unitree_r1.py\
&#x20;M dashboard/backend/app/services/container.py\
&#x20;M dashboard/backend/app/services/robot_scope.py\
&#x20;M dashboard/backend/tests/test_command_target_guard.py\
&#x20;M dashboard/backend/tests/test_common_api.py\
&#x20;M dashboard/backend/tests/test_robot_selection.py\
&#x20;M dashboard/docs/stage01_dashboard_architecture.md\
&#x20;M dashboard/docs/stage06_common_backend_api.md\
&#x20;M dashboard/frontend/src/types/robots.ts\
?? dashboard/backend/app/robots/paths.py\
?? dashboard/backend/tests/test_adapter_framework.py\
?? dashboard/docs/stage07_robot_adapter_framework.md\
\`\`\`\
\
\`git diff --stat\` (tracked files): \`18 files changed, 497 insertions(+), 240 deletions(-)\`, plus the 3 new files above. The two strategy documents were already committed in \`3a09810\` and were not touched. I'll wait for your review before committing.

## Response:
10/3/2026, 6:36:48 AM · gpt-5-6-thinking

Stage 07 looks **PASS** and the architectural direction is right.

The biggest win is that **G28 is genuinely resolved**: common services no longer own robot-specific path knowledge; the adapters do. That’s exactly the boundary we wanted before moving into robot-specific integration.

The other two closures also make sense:

- **G3 resolved**: no module-level singleton registry; each app owns its registry.
- **G5 resolved**: attachment/wiring is now adapter-controlled instead of silently crossing robot boundaries.

I also like the constraint that the normalized adapter contract is small and pinned at 12 members. That should help prevent it from turning into a huge speculative interface.

A few things are especially important and should be preserved going forward:

- `RobotScope` must remain robot-neutral.
- A Unitree request must never fall through to Booster services.
- Unitree metadata/status/capabilities must remain runtime-free until Stage 09.
- `attach()` refusing Unitree because of G1 is correct; guessing a network interface would have been the wrong fix.
- Do not “solve” G35 in Stage 08. One attached runtime per process belongs to the Stage 10 lifecycle/connection policy.
- Do not change STOP semantics yet; G29 still belongs to Stages 10/43.

The full validation is also strong: 218 backend tests, 153 frontend tests, clean typecheck/build, and static checks all pass.

One note: your Claude brief was cut at Step 10, so it did not see the later instructions I intended around cross-robot isolation, test-double accuracy, documentation, and preserved gaps. From the report, though, Claude effectively covered those anyway: it added isolation tests, runtime-construction spies, documentation, gap tracking, and avoided claiming physical integration.

So I would approve Stage 07 for commit.

Use this single block:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 07 — COMMIT ROBOT ADAPTER FRAMEWORK NORMALIZATION"
echo "============================================================"
echo

STAGE07_OK=true

echo "------------------------------------------------------------"
echo " 1. VERIFY BRANCH / CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -3 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. REVIEW DIFF"
echo "------------------------------------------------------------"

git --no-pager diff --stat

echo
echo "------------------------------------------------------------"
echo " 3. STAGE ONLY STAGE 07 FILES"
echo "------------------------------------------------------------"

git add \
  dashboard/README.md \
  dashboard/backend/app/api/motions.py \
  dashboard/backend/app/api/status.py \
  dashboard/backend/app/api/teleop.py \
  dashboard/backend/app/models/robot_api.py \
  dashboard/backend/app/robots/base.py \
  dashboard/backend/app/robots/booster_t2.py \
  dashboard/backend/app/robots/capabilities.py \
  dashboard/backend/app/robots/registry.py \
  dashboard/backend/app/robots/unitree_r1.py \
  dashboard/backend/app/services/container.py \
  dashboard/backend/app/services/robot_scope.py \
  dashboard/backend/tests/test_command_target_guard.py \
  dashboard/backend/tests/test_common_api.py \
  dashboard/backend/tests/test_robot_selection.py \
  dashboard/docs/stage01_dashboard_architecture.md \
  dashboard/docs/stage06_common_backend_api.md \
  dashboard/frontend/src/types/robots.ts \
  dashboard/backend/app/robots/paths.py \
  dashboard/backend/tests/test_adapter_framework.py \
  dashboard/docs/stage07_robot_adapter_framework.md

echo
echo "Staged files:"
git diff --cached --name-only

echo
echo "------------------------------------------------------------"
echo " 4. VERIFY UNRELATED STRATEGY DOCS ARE NOT STAGED"
echo "------------------------------------------------------------"

UNEXPECTED="$(
  git diff --cached --name-only |
  grep -E \
    'Intelligent robot-strategy\.pdf|Strategy Intelligent Robot Education and Development\.doc' \
    || true
)"

if [ -n "$UNEXPECTED" ]; then
    echo "[FAIL] Unrelated strategy documents are staged:"
    printf '%s\n' "$UNEXPECTED"
    STAGE07_OK=false
else
    echo "[PASS] No unrelated strategy documents staged"
fi

echo
echo "------------------------------------------------------------"
echo " 5. COMMIT"
echo "------------------------------------------------------------"

if [ "$STAGE07_OK" = true ]; then
    if git commit -m "stage 07. normalize robot adapter framework"; then
        echo "[PASS] Stage 07 committed"
    else
        echo "[FAIL] Stage 07 commit failed"
        STAGE07_OK=false
    fi
else
    echo "[FAIL] Commit skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 6. PUSH"
echo "------------------------------------------------------------"

if [ "$STAGE07_OK" = true ]; then
    if git push origin feature/shared-dashboard; then
        echo "[PASS] Stage 07 pushed"
    else
        echo "[FAIL] Stage 07 push failed"
        STAGE07_OK=false
    fi
else
    echo "[FAIL] Push skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 7. VERIFY LOCAL / REMOTE"
echo "------------------------------------------------------------"

if [ "$STAGE07_OK" = true ]; then
    git fetch origin

    LOCAL_HEAD="$(git rev-parse HEAD)"
    REMOTE_HEAD="$(git rev-parse origin/feature/shared-dashboard 2>/dev/null)"

    echo "Local : $LOCAL_HEAD"
    echo "Remote: $REMOTE_HEAD"

    if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "[PASS] Local and remote Stage 07 commits match"
    else
        echo "[FAIL] Local and remote commits differ"
        STAGE07_OK=false
    fi
fi

echo
echo "------------------------------------------------------------"
echo " 8. FINAL STATUS"
echo "------------------------------------------------------------"

git log -3 --oneline
git branch -vv
git status --short

echo
if [ "$STAGE07_OK" = true ]; then
    echo "============================================================"
    echo " [PASS] STAGE 07 — COMMITTED AND PUSHED"
    echo "============================================================"
else
    echo "============================================================"
    echo " [FAIL] STAGE 07 — GIT WORKFLOW INCOMPLETE"
    echo "============================================================"
fi

echo
```

After this passes, the next stage should be **Stage 08 — Booster T2 Adapter Integration**.

That stage should focus on moving the remaining Booster-specific feed/service ownership fully behind `BoosterT2Adapter`, while preserving behavior. It should not redesign the adapter framework again and should not touch Unitree runtime integration yet.

## Prompt:
10/3/2026, 6:37:40 AM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 07 — COMMIT ROBOT ADAPTER FRAMEWORK NORMALIZATION"
echo "============================================================"
echo

STAGE07_OK=true

echo "------------------------------------------------------------"
echo " 1. VERIFY BRANCH / CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -3 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. REVIEW DIFF"
echo "------------------------------------------------------------"

git --no-pager diff --stat

echo
echo "------------------------------------------------------------"
echo " 3. STAGE ONLY STAGE 07 FILES"
echo "------------------------------------------------------------"

git add \
  dashboard/README.md \
  dashboard/backend/app/api/motions.py \
  dashboard/backend/app/api/status.py \
  dashboard/backend/app/api/teleop.py \
  dashboard/backend/app/models/robot_api.py \
  dashboard/backend/app/robots/base.py \
  dashboard/backend/app/robots/booster_t2.py \
  dashboard/backend/app/robots/capabilities.py \
  dashboard/backend/app/robots/registry.py \
  dashboard/backend/app/robots/unitree_r1.py \
  dashboard/backend/app/services/container.py \
  dashboard/backend/app/services/robot_scope.py \
  dashboard/backend/tests/test_command_target_guard.py \
  dashboard/backend/tests/test_common_api.py \
  dashboard/backend/tests/test_robot_selection.py \
  dashboard/docs/stage01_dashboard_architecture.md \
  dashboard/docs/stage06_common_backend_api.md \
  dashboard/frontend/src/types/robots.ts \
  dashboard/backend/app/robots/paths.py \
echoecho "============================================================"/null)"Development\.doc' \

============================================================
 STAGE 07 — COMMIT ROBOT ADAPTER FRAMEWORK NORMALIZATION
============================================================

------------------------------------------------------------
 1. VERIFY BRANCH / CURRENT STATE
------------------------------------------------------------
feature/shared-dashboard
49b4ef6 (HEAD -> feature/shared-dashboard, origin/feature/shared-dashboard) stage 06. add common robot-scoped backend API model
3a09810 robot document
ad03236 stage 05. add robot-scoped data identity and command isolation
 M dashboard/README.md
 M dashboard/backend/app/api/motions.py
 M dashboard/backend/app/api/status.py
 M dashboard/backend/app/api/teleop.py
 M dashboard/backend/app/models/robot_api.py
 M dashboard/backend/app/robots/base.py
 M dashboard/backend/app/robots/booster_t2.py
 M dashboard/backend/app/robots/capabilities.py
 M dashboard/backend/app/robots/registry.py
 M dashboard/backend/app/robots/unitree_r1.py
 M dashboard/backend/app/services/container.py
 M dashboard/backend/app/services/robot_scope.py
 M dashboard/backend/tests/test_command_target_guard.py
 M dashboard/backend/tests/test_common_api.py
 M dashboard/backend/tests/test_robot_selection.py
 M dashboard/docs/stage01_dashboard_architecture.md
 M dashboard/docs/stage06_common_backend_api.md
 M dashboard/frontend/src/types/robots.ts
?? dashboard/backend/app/robots/paths.py
?? dashboard/backend/tests/test_adapter_framework.py
?? dashboard/docs/stage07_robot_adapter_framework.md

------------------------------------------------------------
 2. REVIEW DIFF
------------------------------------------------------------
 dashboard/README.md                                  |   2 +-
 dashboard/backend/app/api/motions.py                 |  15 ++++---
 dashboard/backend/app/api/status.py                  |   7 ++--
 dashboard/backend/app/api/teleop.py                  |  18 +++++----
 dashboard/backend/app/models/robot_api.py            |  18 +++++++++
 dashboard/backend/app/robots/base.py                 | 128 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++---
 dashboard/backend/app/robots/booster_t2.py           |  98 ++++++++++++++++++++++++++++++++++++++-------
 dashboard/backend/app/robots/capabilities.py         |  49 +++++++++++++++++++----
 dashboard/backend/app/robots/registry.py             |  13 +++++-
 dashboard/backend/app/robots/unitree_r1.py           |  58 +++++++++++++++++++++------
 dashboard/backend/app/services/container.py          |  71 ++++++++++++++++++++-------------
 dashboard/backend/app/services/robot_scope.py        | 192 ++++++++++++++++++++++++++++++-----------------------------------------------------------
 dashboard/backend/tests/test_command_target_guard.py |  17 ++++----
 dashboard/backend/tests/test_common_api.py           |  15 +++----
 dashboard/backend/tests/test_robot_selection.py      |   5 +--
 dashboard/docs/stage01_dashboard_architecture.md     |  17 ++++----
 dashboard/docs/stage06_common_backend_api.md         |   2 +-
 dashboard/frontend/src/types/robots.ts               |  12 ++++++
 18 files changed, 497 insertions(+), 240 deletions(-)

------------------------------------------------------------
 3. STAGE ONLY STAGE 07 FILES
------------------------------------------------------------

Staged files:
dashboard/README.md
dashboard/backend/app/api/motions.py
dashboard/backend/app/api/status.py
dashboard/backend/app/api/teleop.py
dashboard/backend/app/models/robot_api.py
dashboard/backend/app/robots/base.py
dashboard/backend/app/robots/booster_t2.py
dashboard/backend/app/robots/capabilities.py
dashboard/backend/app/robots/paths.py
dashboard/backend/app/robots/registry.py
dashboard/backend/app/robots/unitree_r1.py
dashboard/backend/app/services/container.py
dashboard/backend/app/services/robot_scope.py
dashboard/backend/tests/test_adapter_framework.py
dashboard/backend/tests/test_command_target_guard.py
dashboard/backend/tests/test_common_api.py
dashboard/backend/tests/test_robot_selection.py
dashboard/docs/stage01_dashboard_architecture.md
dashboard/docs/stage06_common_backend_api.md
dashboard/docs/stage07_robot_adapter_framework.md
dashboard/frontend/src/types/robots.ts

------------------------------------------------------------
 4. VERIFY UNRELATED STRATEGY DOCS ARE NOT STAGED
------------------------------------------------------------
[PASS] No unrelated strategy documents staged

------------------------------------------------------------
 5. COMMIT
------------------------------------------------------------
[feature/shared-dashboard 81fc8af] stage 07. normalize robot adapter framework
 21 files changed, 1230 insertions(+), 339 deletions(-)
 create mode 100644 dashboard/backend/app/robots/paths.py
 rewrite dashboard/backend/app/services/container.py (60%)
 rewrite dashboard/backend/app/services/robot_scope.py (70%)
 create mode 100644 dashboard/backend/tests/test_adapter_framework.py
 create mode 100644 dashboard/docs/stage07_robot_adapter_framework.md
[PASS] Stage 07 committed

------------------------------------------------------------
 6. PUSH
------------------------------------------------------------
Enumerating objects: 66, done.
Counting objects: 100% (66/66), done.
Delta compression using up to 16 threads
Compressing objects: 100% (35/35), done.
Writing objects: 100% (35/35), 23.16 KiB | 2.57 MiB/s, done.
Total 35 (delta 25), reused 0 (delta 0), pack-reused 0
remote: . Processing 1 references
remote: Processed 1 references in total
To http://172.20.1.97:3000/RobotDevelopmentTeam/booster_t2.git
   49b4ef6..81fc8af  feature/shared-dashboard -> feature/shared-dashboard
[PASS] Stage 07 pushed

------------------------------------------------------------
 7. VERIFY LOCAL / REMOTE
------------------------------------------------------------
Local : 81fc8af5fceb98afb9c84ff88569bff56f5251ca
Remote: 81fc8af5fceb98afb9c84ff88569bff56f5251ca
[PASS] Local and remote Stage 07 commits match

------------------------------------------------------------
 8. FINAL STATUS
------------------------------------------------------------
81fc8af (HEAD -> feature/shared-dashboard, origin/feature/shared-dashboard) stage 07. normalize robot adapter framework
49b4ef6 stage 06. add common robot-scoped backend API model
3a09810 robot document
  dev1                     748a0d9 section 35. ros2 teleop
  feature/ai               e8b5c0b dashboard ai stage B: AI page in the mockup layout
  feature/dashboard        e0b5e02 dashboard teleop: larger cameras, current command beside keyboard
  feature/manipulation     047e0a2 dashboard manipulation: closer to the mockup, custom grasp dry run
  feature/motions          88ef7e2 dashboard motions stage C: match the motions mockup layout
  feature/navigation       5a60c48 dashboard navigation: navigation page in the mockup layout
  feature/perception       d786a66 dashboard perception: perception page in the mockup layout
  feature/sensors          2c7eef6 dashboard sensors stage B: sensors page
  feature/settings         c5f5b72 section 36B-03. Unitree R1 dashboard adapter
* feature/shared-dashboard 81fc8af [origin/feature/shared-dashboard] stage 07. normalize robot adapter framework
  feature/speed-limits     8795ceb speed limits stage 3: dashboard limits match the teleop core
  main                     f4fbdbf Section 05 — inspect high-level SDK APIs and establish the PC ↔ Booster T2 network connection.

============================================================
 [PASS] STAGE 07 — COMMITTED AND PUSHED
============================================================

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$

## Response:
10/3/2026, 6:37:43 AM · gpt-5-6-thinking

Stage 07 is fully closed.

You now have:

```text
Branch: feature/shared-dashboard
Stage 06: 49b4ef6
Stage 07: 81fc8af
Remote: origin/feature/shared-dashboard
Local/remote: MATCH
Status: PASS
```

The push completed cleanly, and the Stage 07 commit is now the shared baseline.

Next is **Stage 08 - Booster T2 Adapter Integration**.

The goal for Stage 08 should be narrow: move the remaining Booster-specific feed/service ownership fully behind `BoosterT2Adapter`, preserve all existing Booster behavior, and avoid touching Unitree runtime integration. Stage 07 already normalized the adapter framework, so Stage 08 should use it rather than redesign it.

If you want, I can give you the full Stage 08 Claude/Codex prompt now.

## Prompt:
10/3/2026, 6:38:07 AM

then check visual validation

## Response:
10/3/2026, 6:38:13 AM · gpt-5-6-thinking

Yes. Before Stage 08, I recommend a dedicated **visual validation of Stages 02-07**. Since the automated tests already pass, this is specifically for things tests may miss: layout, theme contrast, clipping, selector appearance, responsive shell behavior, and inconsistent page styling.

Do **not** change code during the first pass. First inspect and record problems.

### 1. Start the dashboard

Use your normal dashboard startup procedure. If you need a clean manual check, start backend and frontend in separate terminals.

**Terminal 1 - backend:**

```bash
cd /home/member1/robot_project/booster_t2/dashboard/backend

export PYTHONPATH=/home/member1/robot_project/booster_t2/dashboard/backend

echo
echo "============================================================"
echo " DASHBOARD VISUAL VALIDATION - BACKEND"
echo "============================================================"
echo

python3 -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000
```

**Terminal 2 - frontend:**

```bash
cd /home/member1/robot_project/booster_t2/dashboard/frontend

echo
echo "============================================================"
echo " DASHBOARD VISUAL VALIDATION - FRONTEND"
echo "============================================================"
echo

npm run dev -- --host 0.0.0.0
```

Use the actual ports printed by Vite if they differ.

Then open the dashboard in your Windows browser, commonly something like:

```text
http://localhost:5173
```

Do not assume `4173` unless you're running the production preview rather than Vite dev mode.

---

## 2. Validate both themes

Check **every page twice**:

```text
DARK THEME
Overview
Teleop
Motions
Sensors
Safety
Perception
Navigation
Manipulation
AI
Replay
Logs
Settings

LIGHT THEME
Overview
Teleop
Motions
Sensors
Safety
Perception
Navigation
Manipulation
AI
Replay
Logs
Settings
```

The main things we're validating from Stage 02 are:

- backgrounds are correct
- cards are visually separated
- text remains readable
- secondary text isn't too faint
- borders aren't too strong in light mode
- overlay labels remain readable
- buttons use consistent styling
- disabled buttons don't look active
- focus/hover states make sense
- status badges use the same semantic language everywhere

---

## 3. Check the Stage 03 shell carefully

The top bar should visually read approximately as:

```text
[Control Center · Humanoid robots]
[Active Robot]
[Global Status]
[Clock]
```

Check that:

- no region collides with another
- top bar height remains stable
- `Booster T2` isn't incorrectly used as the product brand
- active robot information is distinct from the brand
- global status doesn't dominate the robot identity
- clock remains aligned
- long text does not overflow

Also verify the skip-to-content link isn't permanently visible. It should normally appear only when keyboard-focused.

---

## 4. Check the sidebar

Confirm all **12 entries** appear and remain in this order:

```text
Overview
Teleop
Motions
Sensors
Safety
Perception
Navigation
Manipulation
AI
Replay
Logs
Settings
```

Then verify:

- active page is immediately recognizable
- inactive pages aren't visually competing with it
- hover state is clear
- icons/text line up
- no text is clipped
- sidebar doesn't overlap page content
- collapsed state works correctly
- expanding it again works
- reload preserves the intended user choice

Resize the browser below approximately `1100px` and verify the automatic collapse behavior.

Then enlarge it again.

---

## 5. Check RobotSelector

This deserves special attention because Stage 02 fixed its styling and Stage 04 integrated it.

Check:

```text
Booster T2
Unitree R1
```

Booster should look like the currently usable robot.

Unitree must visibly communicate its current state such as:

```text
Integration Pending
```

or whatever Stage 04 settled on.

Most importantly, Unitree must **not look like a fully operational selectable robot** if the backend still blocks its selection.

Check:

- dark mode
- light mode
- selected appearance
- disabled appearance
- hover
- keyboard focus
- dropdown width
- long state labels
- alignment inside top bar

Do not trigger or enable Unitree runtime just for this check.

---

## 6. Check page headers

Stage 03 replaced multiple custom headers with `PageHeader`.

Open every page and look specifically at the top 100-150 pixels.

Titles should share:

- same left alignment
- same size
- same spacing from top bar
- same title/subtitle relationship
- same badge positioning
- same action/tool region positioning

Pay special attention to:

```text
Overview
Teleop
Navigation
Settings
```

Those were specifically identified during the earlier stages.

---

## 7. Check Teleop

Do **not** execute hardware commands.

Visually inspect:

- camera panels
- command panels
- keyboard controls
- button spacing
- disabled state
- MOCK/DRY RUN presentation
- top header
- active robot identity
- any connection badges
- overflow at reduced width

Nothing should visually suggest physical Unitree execution is available.

---

## 8. Check Navigation

Stage 02 changed a spacing value here and fixed an undefined `--space-6`.

Look carefully at:

- map/card boundaries
- pose controls
- spacing between pose fields
- overlay labels
- buttons
- coordinate values
- light-theme readability
- dark-theme readability

Check that the 24px normalized gap looks natural.

---

## 9. Check Settings

Specifically inspect the theme selector.

Stage 02 removed the unexpected blue border.

Check:

- select border
- hover
- focus
- dark mode
- light mode
- disabled controls
- spacing between settings sections

The focused select can still have an intentional focus ring; it just shouldn't have a permanent accidental blue border.

---

## 10. Check overlays

Stage 02 specifically fixed overlays.

Check any:

```text
Camera overlay
Depth overlay
Map overlay
Status overlay
```

The overlay itself may be dark/translucent, but text must stay readable in **both themes**.

A light global theme should not make overlay text dark.

---

## 11. Validate status colors

You should now have visually distinct states.

Conceptually:

```text
Connected            → success
Connecting           → informational
Reconnecting         → informational/warning
Degraded             → warning
Stale                → warning
Offline              → muted grey
Error                → red
Unsupported          → neutral
Integration Pending  → indigo/info
Test Later           → secondary/informational
```

Especially verify:

```text
Offline ≠ Error
```

A dropped backend connection may still intentionally appear red. That's okay because it represents a connectivity fault rather than simply a robot being offline.

---

## 12. Check four viewport sizes

You don't need exhaustive mobile testing yet-that's Stage 44.

Check roughly:

```text
1920 × 1080
1440 × 900
1366 × 768
1024 × 768
```

At each size check:

- sidebar
- top bar
- PageHeader
- content width
- cards
- horizontal overflow
- selector
- status display

At `1024`, the shell can be more compact, but it should not become unusable.

---

## 13. Keyboard validation

Use only the keyboard for a short pass.

Press:

```text
Tab
Shift+Tab
Enter
Space
Esc
```

where applicable.

Check:

- focus rings are visible
- sidebar navigation can be reached
- theme control can be reached
- RobotSelector can be reached
- disabled controls can't accidentally execute
- skip-to-content works
- focus does not disappear against dark/light backgrounds

---

## 14. Browser console

Open:

```text
F12 → Console
```

Then visit every page.

There should ideally be no:

```text
React errors
undefined CSS-variable related warnings
failed component rendering
uncaught Promise rejections
duplicate-key warnings
state-update warnings
```

Then inspect:

```text
F12 → Network
```

Look for unexpected:

```text
404
409
422
500
503
```

Some deliberately unavailable Unitree calls could have meaningful 409/503 responses, but normal Booster page loading should not generate a stream of errors.

---

## 15. Most important multi-robot check

At this stage, remember the dashboard is **not yet fully multi-robot at every page-body level**.

So we want:

```text
Shell:
robot-aware

API:
robot-scoped

Adapter layer:
robot-isolated

Page implementations:
still migrating stage-by-stage
```

If you see Booster-specific text inside page bodies, don't automatically treat it as a Stage 07 regression.

But if the **shared shell** says Booster in a place that should represent the product itself, that's a problem.

---

## 16. Give Claude a visual-validation task

Since Claude has been implementing the stages, you can also give it this compact verification prompt:

**document: Pre-Stage 08 Visual Validation**

Perform a visual-validation pass of the current shared dashboard before Stage 08.

Do not implement Stage 08.

Do not make architectural changes.

Current branch:

`feature/shared-dashboard`

Current baseline:

Stage 07 commit:
`81fc8af`

Read the Stage 01-07 dashboard documentation first.

Start the existing dashboard using its normal backend/frontend development procedure.

If a usable browser or browser automation tool is available, visually inspect the running dashboard.

If browser automation is not available, say so explicitly and do not claim visual validation that did not occur.

Validate both dark and light themes.

Inspect all 12 pages:

1. Overview
2. Teleop
3. Motions
4. Sensors
5. Safety
6. Perception
7. Navigation
8. Manipulation
9. AI
10. Replay
11. Logs
12. Settings

Focus especially on:

- Stage 02 design-system consistency
- Stage 03 application shell
- Stage 04 RobotSelector
- top-bar alignment
- sidebar behavior
- PageHeader consistency
- card spacing
- status badges
- button/input styling
- overlays
- light-theme contrast
- dark-theme contrast
- disabled states
- focus states
- horizontal overflow

Check approximate viewport widths corresponding to:

- 1920px
- 1440px
- 1366px
- 1024px

Verify sidebar auto-collapse around its existing 1100px breakpoint.

Validate RobotSelector presentation:

- Booster T2 appears as the usable/current robot
- Unitree R1 clearly communicates Integration Pending or its actual current state
- Unitree must not visually imply that physical integration is ready
- selector appearance is correct in both themes

Validate semantic colors:

- Offline is muted/grey
- Error is red
- Offline and Error are visually distinguishable
- Integration Pending is visually distinct
- status text accompanies color

Pay particular attention to:

- Overview
- Teleop
- Navigation
- Settings

Check the browser console for:

- React warnings/errors
- uncaught exceptions
- duplicate-key warnings
- rendering errors

Check normal Booster page loads for unexpected HTTP errors.

Do not enable robot hardware.

Do not initialize Unitree runtime.

Do not start Unitree DDS.

Do not execute physical commands.

If visual defects are found:

1. record them first;
2. classify each as:
   - BLOCKER
   - SHOULD FIX BEFORE STAGE 08
   - DEFER TO STAGE 44
3. do not automatically fix them unless they are clearly small Stage 02/03 regressions.

Return:

1. Visual-validation result: PASS / PARTIAL / FAIL
2. Browser/tool actually used
3. Themes checked
4. Viewports checked
5. Pages checked
6. Shell findings
7. Sidebar findings
8. Top-bar findings
9. RobotSelector findings
10. PageHeader findings
11. Light-theme findings
12. Dark-theme findings
13. Accessibility/focus findings
14. Console/network findings
15. Defects found and severity
16. Recommended fixes before Stage 08
17. Items safe to defer to Stage 44
18. Exact git status

Do not commit.
Do not push.
Do not start Stage 08.

If you send me **screenshots of the dashboard in dark and light mode**, especially Overview, Teleop, Navigation, and Settings, I can also visually review the actual rendered UI myself before we start Stage 08.

## Prompt:
10/3/2026, 6:40:03 AM

give me stage 8' prompt

## Response:
10/3/2026, 6:40:04 AM · gpt-5-6-thinking

Use this prompt for **Stage 08 - Booster T2 Adapter Integration**.

**document: Stage 08 - Booster T2 Adapter Integration**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation
- Stage 06 - common robot-scoped backend API model
- Stage 07 - Robot Adapter Framework normalization

Stage 07 commit:

`81fc8af5fceb98afb9c84ff88569bff56f5251ca`

Before changing anything, read the existing dashboard stage documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`

Also inspect the actual current source.

Do NOT rebuild the dashboard.

Do NOT start Stage 09.

# STAGE 08

## BOOSTER T2 ADAPTER INTEGRATION

The purpose of Stage 08 is to finish moving Booster-specific backend ownership behind `BoosterT2Adapter`.

Stage 07 established the adapter as the authoritative robot-specific boundary.

Stage 08 should now make Booster conform cleanly to that architecture without changing Booster behavior.

The target is:

Browser
→ common FastAPI API
→ RobotRegistry
→ BoosterT2Adapter
→ Booster-specific dashboard/runtime services
→ existing Booster application/runtime layer
→ official Booster high-level interfaces
→ factory controller

The common backend must not directly own Booster-specific feed/service/runtime wiring after this stage, except for clearly documented compatibility glue that cannot yet be removed.

# PRIMARY GOAL

Move remaining Booster-specific:

- feed ownership
- service ownership
- runtime attachment
- path construction
- Booster-only state assumptions

behind `BoosterT2Adapter`.

Do not redesign the adapter framework.

Do not rewrite working Booster command logic.

Do not change physical behavior.

# STEP 1 - AUDIT CURRENT BOOSTER OWNERSHIP

Inspect the current code and identify every Booster-specific object still created, owned or understood outside `BoosterT2Adapter`.

Inspect at minimum:

- `BoosterT2Adapter`
- `RobotAdapter`
- adapter path types
- service container
- telemetry/feed creation
- teleop service
- motion service
- status service
- command guard
- WebSocket wiring
- health/config/AI endpoints
- backend startup/lifespan logic
- dependency injection
- test fixtures
- legacy Booster routes

Search for:

- Booster-specific class imports in common modules
- Booster-specific service construction outside the adapter
- Booster-specific path ownership outside the adapter
- conditionals on `booster_t2`
- direct assumptions that the attached feed is Booster
- duplicate Booster runtime/service creation

Document the current state before editing.

# STEP 2 - BOOSTERT2ADAPTER OWNS BOOSTER RUNTIME ATTACHMENT

Normalize `BoosterT2Adapter.attach()` or the equivalent existing mechanism so the adapter is the single place responsible for assembling its dashboard-facing Booster runtime path.

It should own or construct only what is appropriate for the adapter boundary.

Conceptually this may include:

- Booster feed/provider
- Booster status path
- Booster teleop path
- Booster motion path
- Booster telemetry path

Use the actual current architecture.

Do not introduce a second runtime.

Do not duplicate services.

# STEP 3 - PRESERVE EXISTING BOOSTER SERVICES

Do not rewrite working Booster implementations merely to move files.

If existing services already correctly implement:

- telemetry
- teleop
- motions
- status
- command protection

reuse them behind the adapter.

Prefer composition over duplication.

If relocation is appropriate, preserve the public behavior and tests.

# STEP 4 - COMMON BACKEND MUST BECOME BOOSTER-NEUTRAL

After Stage 08, common modules should not need to know:

- Booster topic names
- Booster ROS service names
- Booster runtime class names
- Booster feed implementation details
- Booster mock/ROS switching details

Those decisions should live behind `BoosterT2Adapter` or clearly Booster-specific modules owned by it.

Search common modules for Booster-specific imports and constants.

Remove them where this stage safely allows.

# STEP 5 - FEED OWNERSHIP

Stage 07 noted that health, config, AI state and WebSocket still read the attached feed directly.

Do NOT solve all of G34 if that would expand into future stages.

But for Booster-specific feed ownership:

- the common container should not manufacture a Booster feed itself
- the Booster adapter should expose the correct adapter-facing path/provider
- common code should depend on adapter contracts, not Booster feed classes

If health/config/AI/WebSocket cannot yet be fully adapterized without entering later stages, preserve them and document the remaining gap precisely.

# STEP 6 - BOOSTER MOCK / ROS MODES

Inspect current Booster mode selection.

If Booster supports:

- mock mode
- ROS mode

preserve existing behavior exactly.

The adapter may decide which Booster implementation to attach based on existing configuration.

Do not invent new runtime modes.

Do not change defaults unless clearly required by the current architecture.

No physical execution should become enabled merely because ROS mode exists.

# STEP 7 - ROS IMPORT LAZINESS

Preserve lazy ROS-specific loading.

Mock/dashboard metadata tests should not require ROS packages.

If ROS-specific modules are currently imported only when ROS mode is active, preserve that behavior.

Do not make generic dashboard startup fail on machines without the ROS runtime.

Add tests if necessary.

# STEP 8 - COMMAND AUTHORITY

Do NOT create another Booster command manager or dispatcher.

Stage 08 is not a control redesign.

Preserve the existing Booster application command path.

The adapter may route existing typed calls into existing services, but it must not bypass them.

Do not add:

- direct motor commands
- direct joint control
- custom motion controller
- custom gait control
- custom balance controller
- vendor SDK calls from the common dashboard layer

# STEP 9 - BOOSTER PATH CONTRACTS

Normalize Booster implementation of the Stage 07 adapter paths.

At minimum validate the current supported areas:

- telemetry
- teleop
- motions
- status/runtime

Each path should:

- belong to the Booster adapter
- identify Booster as its robot
- never be reusable by Unitree
- expose typed behavior expected by Stage 06 APIs
- preserve execution mode information

Do not add speculative future paths.

# STEP 10 - BOOSTER DESCRIPTOR / CAPABILITIES

Ensure Booster descriptor and capability states come from one coherent adapter-owned source.

Avoid duplicated truth between:

- descriptor
- capability map
- runtime attachment
- common API

If a capability is marked available, the adapter should actually own the path required for that currently implemented area.

If not yet implemented, use the correct state rather than pretending it works.

# STEP 11 - STATUS / RUNTIME STATUS

Normalize Booster runtime status through the adapter.

Common status code should ask the adapter.

Booster adapter should be able to report concepts such as:

- attached
- runtime loaded
- data source
- execution mode
- physical commands enabled/disabled

Use existing Stage 07 models.

Do not create a second status schema.

# STEP 12 - TELEMETRY

Preserve current Booster telemetry behavior.

Do not redesign the Booster-shaped telemetry schema here if G6 is still open.

Stage 08 should ensure ownership is correct:

Booster telemetry request
→ Booster adapter
→ Booster telemetry provider/feed

No common service should silently provide Booster telemetry to another robot.

Do not perform the Stage 40 WebSocket redesign.

# STEP 13 - TELEOP

Preserve existing Booster teleop behavior.

Canonical robot-scoped teleop API should delegate through the Booster adapter.

Validate:

- cmd-vel path
- deadman
- execute request
- stop

Use existing services.

Do not alter STOP semantics.

Do not enable physical commands.

# STEP 14 - MOTIONS

Preserve existing Booster motion behavior.

Canonical robot-scoped motion API should delegate through the Booster adapter.

Validate:

- motion catalog
- motion log
- motion request

Do not create new motions.

Do not alter action semantics.

Do not bypass existing validation.

# STEP 15 - LEGACY ROUTES

Legacy Booster routes from Stage 06 must continue working.

They should ultimately resolve through:

common API
→ registry
→ BoosterT2Adapter
→ Booster path

not through a separate old implementation.

Avoid duplicate execution paths.

Add tests that canonical and legacy routes still match where Stage 06 promised compatibility.

# STEP 16 - UNITREE MUST REMAIN UNTOUCHED

Stage 08 is Booster-only.

Do not change Unitree runtime integration.

Do not fix G1 here.

Do not:

- construct `R1Robot`
- choose a network interface
- start DDS
- import Unitree SDK2 in common code
- enable Unitree commands
- modify `~/robot_project/unitree_r1`

Unitree remains integration-pending until Stage 09.

# STEP 17 - CROSS-ROBOT ISOLATION

Strengthen tests to ensure Booster integration cannot leak.

At minimum verify:

1. Booster telemetry:
   - Booster adapter path called

2. Unitree telemetry:
   - Booster path not called

3. Booster teleop:
   - Booster adapter path called

4. Unitree refused teleop:
   - Booster publisher unchanged

5. Booster motion request:
   - Booster motion path called

6. Unitree refused motion:
   - Booster motion log unchanged

7. Booster runtime attach:
   - Unitree runtime untouched

# STEP 18 - NO DUPLICATE BOOSTER OBJECTS

Stage 01 found a historical risk:

multiple Booster processes/components may each create their own command wrapper.

Stage 08 should audit the dashboard process specifically for duplicate ownership.

Within one dashboard backend process, there should be one intended Booster adapter/runtime attachment path.

Add tests or structural guards where practical.

Do not redesign external standalone Booster ROS nodes in this stage.

Document any remaining out-of-process ownership risk separately.

# STEP 19 - SERVICE CONTAINER

Normalize the service/container layer so it is robot-neutral.

It may:

- construct registry
- choose configured/default adapter
- call adapter attach
- expose common dependencies

It should not:

- directly construct Booster-specific feed classes
- import Booster-specific runtime services unnecessarily
- know Booster topic names

Do not create a second dependency container.

# STEP 20 - STARTUP / LIFESPAN

Inspect FastAPI startup/lifespan behavior.

Ensure dashboard startup does not accidentally:

- create multiple Booster adapters
- create multiple Booster feeds
- initialize Unitree
- enable physical commands

Startup should remain deterministic and testable.

# STEP 21 - ERROR MODEL

Preserve Stage 06 common errors.

Booster adapter/runtime failures must be translated into the existing common error system.

Do not expose raw Booster exceptions directly through HTTP.

Do not create Booster-specific public error formats.

# STEP 22 - FRONTEND

Stage 08 is primarily backend integration.

Do not redesign frontend pages.

Only make minimal frontend compatibility changes if required by a corrected backend contract.

Do not begin page-level migration work intended for later stages.

# STEP 23 - ARCHITECTURE TESTS

Add or strengthen tests for:

- no Booster-specific runtime construction in common service modules
- Booster adapter owns its feed/path construction
- common container is robot-neutral
- mock mode does not require ROS imports
- canonical and legacy Booster APIs share the same adapter path
- no Unitree request reaches Booster runtime
- only one Booster attachment occurs per app instance
- metadata/capability reads remain hardware-independent

Prefer behavior/contract tests over brittle source-string checks, but use architecture guards where they protect an important boundary.

# STEP 24 - GAPS

Review the current gap list.

Expected outcomes:

- G4 may be resolved if Booster implementation ownership fully moves behind the adapter.
- G34 may be reduced but should only be closed if health/config/AI/WebSocket are genuinely adapterized.
- G35 should remain open for Stage 10.
- G6 remains open unless telemetry shape is genuinely normalized, which is not required here.
- G1 remains open for Stage 09.
- G29 remains open for Stages 10/43.

Do not mark gaps closed just because tests pass.

# STEP 25 - DOCUMENTATION

Create:

`dashboard/docs/stage08_booster_t2_adapter_integration.md`

Document:

1. Stage 08 goal
2. Previous Booster ownership
3. Final Booster adapter responsibilities
4. Runtime/feed ownership
5. Mock vs ROS behavior
6. Path ownership
7. Telemetry flow
8. Teleop flow
9. Motion flow
10. Status/runtime flow
11. Legacy API compatibility
12. Cross-robot isolation
13. Startup/lifespan behavior
14. ROS import laziness
15. Command-authority boundary
16. Remaining gaps
17. Stage 09 entry criteria

Update Stage 01 gap tracking as appropriate.

# STEP 26 - TESTING

Run the actual existing project commands.

At minimum:

- full backend pytest
- Booster adapter/integration subset
- common API tests
- architecture guards
- cross-robot isolation tests
- frontend tests
- TypeScript typecheck
- production frontend build
- existing Python static checks

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

where appropriate.

Do not install new packages unless necessary.

# STEP 27 - STAGE BOUNDARY

Do NOT implement:

- Stage 09 Unitree R1 runtime integration
- Stage 10 connection manager/runtime lifecycle
- Stage 11 health/status redesign
- Stage 40 WebSocket redesign
- Stage 43 command protection
- physical hardware acceptance

Only complete Booster T2 adapter integration.

# STEP 28 - GIT

Do NOT commit.

Do NOT push.

At the end provide:

- `git status --short`
- changed files
- `git diff --stat`
- tests run
- results

Wait for review.

# FINAL REPORT

Return:

1. Stage 08 result:
   - PASS
   - PARTIAL
   - FAIL

2. Existing Booster ownership found

3. BoosterT2Adapter changes

4. Runtime/feed ownership changes

5. Container changes

6. Telemetry path changes

7. Teleop path changes

8. Motion path changes

9. Status/runtime path changes

10. Mock/ROS behavior

11. ROS import laziness

12. Legacy API compatibility

13. Cross-robot isolation

14. Duplicate-runtime/ownership findings

15. Unitree untouched confirmation

16. Files created

17. Files modified

18. Tests added

19. Tests executed/results

20. Gaps closed

21. Gaps reduced

22. Gaps remaining

23. Stage 09 readiness

24. Exact `git status --short`

Do not start Stage 09.

# SUCCESS CRITERION

Stage 08 is complete when Booster-specific dashboard runtime/feed/service ownership is cleanly behind `BoosterT2Adapter`, the common backend no longer owns Booster implementation details, all existing Booster behavior remains compatible, no duplicate Booster runtime is created in one dashboard app instance, Unitree remains untouched, and cross-robot isolation is enforced by tests.

After Claude finishes, send me the Stage 08 report, `git status --short`, and `git diff --stat` **before committing**.

## Prompt:
10/3/2026, 6:56:31 AM

[Attachment: Pasted text(20261003-135623).txt]

## Response:
10/3/2026, 6:56:34 AM · gpt-5-6-thinking

Stage 08 looks **PASS** and is ready to commit.

The architecture moved in the intended direction: Booster-specific code is now contained under the `BoosterT2Adapter` package boundary, common modules no longer import Booster implementation classes directly, and app startup attaches Booster exactly once. Unitree remains untouched and uninitialized. `Pasted text.txt`

The most important results are solid:

- Booster feed/service ownership is now behind `BoosterT2Adapter`. `Pasted text.txt`
- Canonical and legacy routes both resolve through the same adapter-owned paths rather than separate implementations. `Pasted text.txt`
- Cross-robot isolation is explicitly tested; Unitree requests do not hit Booster telemetry, teleop, motion, publisher, or motion log paths. `Pasted text.txt`
- The dashboard creates one Booster attachment/feed/service set per app instance, with one runtime start and stop. `Pasted text.txt`
- Unitree remains completely untouched: no `R1Robot`, no DDS, no SDK import, and no commands. `Pasted text.txt`
- Full validation passed: 239 backend tests, 153 frontend tests, clean typecheck/build, and clean pyflakes. `Pasted text.txt`

I agree with the gap handling too. **G4 can be closed**, while G34 should only be considered reduced because health/config/AI/WebSocket are still tied to the single attached robot at a higher architectural level. `Pasted text.txt`

One Git detail needs care: because Claude used `git mv`, many Stage 08 moves are already staged. That is okay, but don't use a blanket `git add .`. Stage the exact remaining files and verify the cached diff before committing.

Use this:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 08 - COMMIT BOOSTER T2 ADAPTER INTEGRATION"
echo "============================================================"
echo

STAGE08_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. VERIFY BRANCH / CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -3 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. REVIEW STAGE 08 DIFF"
echo "------------------------------------------------------------"

git --no-pager diff --stat -M HEAD

echo
echo "------------------------------------------------------------"
echo " 3. STAGE ALL STAGE 08 FILES"
echo "------------------------------------------------------------"

git add \
  dashboard/README.md \
  dashboard/backend/app/__init__.py \
  dashboard/backend/app/api/ai.py \
  dashboard/backend/app/api/config.py \
  dashboard/backend/app/api/health.py \
  dashboard/backend/app/main.py \
  dashboard/backend/app/models/motions.py \
  dashboard/backend/app/models/status.py \
  dashboard/backend/app/robots/booster_t2 \
  dashboard/backend/app/robots/paths.py \
  dashboard/backend/app/ros \
  dashboard/backend/app/services/container.py \
  dashboard/backend/app/services/telemetry_hub.py \
  dashboard/backend/app/websocket/telemetry.py \
  dashboard/backend/tests/conftest.py \
  dashboard/backend/tests/test_adapter_framework.py \
  dashboard/backend/tests/test_ai.py \
  dashboard/backend/tests/test_api.py \
  dashboard/backend/tests/test_architecture_rules.py \
  dashboard/backend/tests/test_booster_integration.py \
  dashboard/backend/tests/test_command_target_guard.py \
  dashboard/backend/tests/test_mock_core.py \
  dashboard/backend/tests/test_motions.py \
  dashboard/backend/tests/test_robot_identity.py \
  dashboard/backend/tests/test_robot_state.py \
  dashboard/backend/tests/test_status_derivation.py \
  dashboard/backend/tests/test_translator.py \
  dashboard/docs/ARCHITECTURE.md \
  dashboard/docs/stage01_dashboard_architecture.md \
  dashboard/docs/stage07_robot_adapter_framework.md \
  dashboard/docs/stage08_booster_t2_adapter_integration.md

echo
echo "------------------------------------------------------------"
echo " 4. VERIFY CACHED FILES"
echo "------------------------------------------------------------"

git diff --cached --name-status -M

echo
echo "------------------------------------------------------------"
echo " 5. VERIFY NO UNITREE PROJECT CHANGES"
echo "------------------------------------------------------------"

if [ -d /home/member1/robot_project/unitree_r1/.git ]; then
    UNITREE_STATUS="$(
      git -C /home/member1/robot_project/unitree_r1 status --short
    )"

    if [ -z "$UNITREE_STATUS" ]; then
        echo "[PASS] Unitree R1 project untouched"
    else
        echo "[FAIL] Unitree R1 project has changes:"
        printf '%s\n' "$UNITREE_STATUS"
        STAGE08_OK=false
    fi
else
    echo "[INFO] Unitree R1 repository not checked"
fi

echo
echo "------------------------------------------------------------"
echo " 6. VERIFY NO UNRELATED STRATEGY DOCS IN THIS COMMIT"
echo "------------------------------------------------------------"

UNEXPECTED="$(
  git diff --cached --name-only |
  grep -E \
    'Intelligent robot-strategy\.pdf|Strategy Intelligent Robot Education and Development\.doc' \
    || true
)"

if [ -n "$UNEXPECTED" ]; then
    echo "[FAIL] Unrelated strategy documents staged:"
    printf '%s\n' "$UNEXPECTED"
    STAGE08_OK=false
else
    echo "[PASS] No unrelated strategy documents staged"
fi

echo
echo "------------------------------------------------------------"
echo " 7. COMMIT"
echo "------------------------------------------------------------"

if [ "$STAGE08_OK" = true ]; then
    if git commit -m "stage 08. integrate Booster T2 behind robot adapter"; then
        echo "[PASS] Stage 08 committed"
    else
        echo "[FAIL] Stage 08 commit failed"
        STAGE08_OK=false
    fi
else
    echo "[FAIL] Commit skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 8. PUSH"
echo "------------------------------------------------------------"

if [ "$STAGE08_OK" = true ]; then
    if git push origin feature/shared-dashboard; then
        echo "[PASS] Stage 08 pushed"
    else
        echo "[FAIL] Stage 08 push failed"
        STAGE08_OK=false
    fi
else
    echo "[FAIL] Push skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 9. VERIFY LOCAL / REMOTE"
echo "------------------------------------------------------------"

if [ "$STAGE08_OK" = true ]; then
    git fetch origin

    LOCAL_HEAD="$(git rev-parse HEAD)"
    REMOTE_HEAD="$(git rev-parse origin/feature/shared-dashboard 2>/dev/null)"

    echo "Local : $LOCAL_HEAD"
    echo "Remote: $REMOTE_HEAD"

    if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "[PASS] Local and remote Stage 08 commits match"
    else
        echo "[FAIL] Local and remote commits differ"
        STAGE08_OK=false
    fi
fi

echo
echo "------------------------------------------------------------"
echo " 10. FINAL STATUS"
echo "------------------------------------------------------------"

git log -3 --oneline
git branch -vv
git status --short

echo
if [ "$STAGE08_OK" = true ]; then
    echo "============================================================"
    echo " [PASS] STAGE 08 - COMMITTED AND PUSHED"
    echo "============================================================"
else
    echo "============================================================"
    echo " [FAIL] STAGE 08 - GIT WORKFLOW INCOMPLETE"
    echo "============================================================"
fi
```

After that passes, the next stage is **Stage 09 - Unitree R1 Adapter / Runtime Integration**.

That will be one of the more important stages because it needs to resolve G1 correctly: inspect the real `R1Robot` constructor, determine how `network_interface` should be supplied, preserve lazy DDS startup, and connect the dashboard to the existing `R1CommandManager` without creating a second command authority.

## Prompt:
10/3/2026, 6:57:46 AM

[Attachment: Pasted text(20261003-135743).txt]

## Response:
10/3/2026, 6:57:47 AM · gpt-5-6-thinking

There is an important problem here: **Stage 08 is not actually fully committed**, even though the script printed PASS.

The failure happened here:

```text
fatal: pathspec 'dashboard/backend/app/ros' did not match any files
```

That caused the big `git add ...` command to stop before staging the remaining Stage 08 modifications. `Pasted text.txt`

As a result, commit `a43897a` contains only the already-staged `git mv` operations and the deletion:

```text
[feature/shared-dashboard a43897a] stage 08. integrate Booster T2 behind robot adapter
18 files changed, 1 deletion(-)
```

-not the actual Stage 08 implementation. `Pasted text.txt`

And your final status proves that the substantive Stage 08 changes are still sitting in the working tree: adapter edits, container changes, tests, docs, API changes, etc. `Pasted text.txt`

So the current situation is:

```text
a43897a - pushed, but contains mainly file moves
working tree - contains the real Stage 08 implementation
remote Stage 08 - incomplete
```

We should **not start Stage 09 yet**.

Because `a43897a` is already pushed, I recommend **not rewriting/amending history**. Make one immediate follow-up commit containing the remaining Stage 08 implementation.

Run this exact block:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 08 - COMPLETE MISSED IMPLEMENTATION COMMIT"
echo "============================================================"
echo

STAGE08_FIX_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. VERIFY CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -3 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. VERIFY REMAINING STAGE 08 DIFF"
echo "------------------------------------------------------------"

git --no-pager diff --stat
git --no-pager diff --name-status

echo
echo "------------------------------------------------------------"
echo " 3. STAGE REMAINING STAGE 08 FILES"
echo "------------------------------------------------------------"

git add \
  dashboard/README.md \
  dashboard/backend/app/__init__.py \
  dashboard/backend/app/api/ai.py \
  dashboard/backend/app/api/config.py \
  dashboard/backend/app/api/health.py \
  dashboard/backend/app/main.py \
  dashboard/backend/app/models/motions.py \
  dashboard/backend/app/models/status.py \
  dashboard/backend/app/robots/booster_t2/__init__.py \
  dashboard/backend/app/robots/booster_t2/adapter.py \
  dashboard/backend/app/robots/booster_t2/feed.py \
  dashboard/backend/app/robots/booster_t2/mock_feed.py \
  dashboard/backend/app/robots/booster_t2/motion_catalog.py \
  dashboard/backend/app/robots/booster_t2/motion_service.py \
  dashboard/backend/app/robots/booster_t2/robot_translator.py \
  dashboard/backend/app/robots/booster_t2/ros/robot_state_bridge.py \
  dashboard/backend/app/robots/booster_t2/ros/ros_manager.py \
  dashboard/backend/app/robots/booster_t2/ros/status_bridge.py \
  dashboard/backend/app/robots/booster_t2/status_service.py \
  dashboard/backend/app/robots/booster_t2/teleop_service.py \
  dashboard/backend/app/robots/booster_t2/translator.py \
  dashboard/backend/app/robots/paths.py \
  dashboard/backend/app/services/container.py \
  dashboard/backend/app/services/telemetry_hub.py \
  dashboard/backend/app/websocket/telemetry.py \
  dashboard/backend/tests/conftest.py \
  dashboard/backend/tests/test_adapter_framework.py \
  dashboard/backend/tests/test_ai.py \
  dashboard/backend/tests/test_api.py \
  dashboard/backend/tests/test_architecture_rules.py \
  dashboard/backend/tests/test_booster_integration.py \
  dashboard/backend/tests/test_command_target_guard.py \
  dashboard/backend/tests/test_mock_core.py \
  dashboard/backend/tests/test_motions.py \
  dashboard/backend/tests/test_robot_identity.py \
  dashboard/backend/tests/test_robot_state.py \
  dashboard/backend/tests/test_status_derivation.py \
  dashboard/backend/tests/test_translator.py \
  dashboard/docs/ARCHITECTURE.md \
  dashboard/docs/stage01_dashboard_architecture.md \
  dashboard/docs/stage07_robot_adapter_framework.md \
  dashboard/docs/stage08_booster_t2_adapter_integration.md

echo
echo "------------------------------------------------------------"
echo " 4. VERIFY WHAT IS STAGED"
echo "------------------------------------------------------------"

git diff --cached --name-status
git diff --cached --stat

echo
echo "------------------------------------------------------------"
echo " 5. VERIFY NOTHING REMAINS UNSTAGED"
echo "------------------------------------------------------------"

REMAINING="$(git diff --name-only)"

if [ -z "$REMAINING" ]; then
    echo "[PASS] No tracked Stage 08 changes remain unstaged"
else
    echo "[FAIL] Tracked files still remain unstaged:"
    printf '%s\n' "$REMAINING"
    STAGE08_FIX_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 6. VERIFY UNITREE PROJECT UNTOUCHED"
echo "------------------------------------------------------------"

UNITREE_STATUS="$(
  git -C /home/member1/robot_project/unitree_r1 status --short 2>/dev/null
)"

if [ -z "$UNITREE_STATUS" ]; then
    echo "[PASS] Unitree R1 project untouched"
else
    echo "[FAIL] Unitree R1 project has changes:"
    printf '%s\n' "$UNITREE_STATUS"
    STAGE08_FIX_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 7. COMMIT STAGE 08 COMPLETION"
echo "------------------------------------------------------------"

if [ "$STAGE08_FIX_OK" = true ]; then
    if git commit -m "stage 08. complete Booster T2 adapter integration"; then
        echo "[PASS] Remaining Stage 08 implementation committed"
    else
        echo "[FAIL] Commit failed"
        STAGE08_FIX_OK=false
    fi
else
    echo "[FAIL] Commit skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 8. PUSH"
echo "------------------------------------------------------------"

if [ "$STAGE08_FIX_OK" = true ]; then
    if git push origin feature/shared-dashboard; then
        echo "[PASS] Stage 08 completion pushed"
    else
        echo "[FAIL] Push failed"
        STAGE08_FIX_OK=false
    fi
else
    echo "[FAIL] Push skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 9. VERIFY LOCAL / REMOTE"
echo "------------------------------------------------------------"

if [ "$STAGE08_FIX_OK" = true ]; then
    git fetch origin

    LOCAL_HEAD="$(git rev-parse HEAD)"
    REMOTE_HEAD="$(git rev-parse origin/feature/shared-dashboard)"

    echo "Local : $LOCAL_HEAD"
    echo "Remote: $REMOTE_HEAD"

    if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "[PASS] Local and remote match"
    else
        echo "[FAIL] Local and remote differ"
        STAGE08_FIX_OK=false
    fi
fi

echo
echo "------------------------------------------------------------"
echo " 10. FINAL STATUS"
echo "------------------------------------------------------------"

git log -4 --oneline
git status --short

echo
if [ "$STAGE08_FIX_OK" = true ]; then
    echo "============================================================"
    echo " [PASS] STAGE 08 - FULL IMPLEMENTATION COMMITTED AND PUSHED"
    echo "============================================================"
else
    echo "============================================================"
    echo " [FAIL] STAGE 08 - COMPLETION WORKFLOW INCOMPLETE"
    echo "============================================================"
fi
```

### What we want afterward

Your history should contain **two Stage 08 commits**, approximately:

```text
<new hash> stage 08. complete Booster T2 adapter integration
a43897a   stage 08. integrate Booster T2 behind robot adapter
81fc8af   stage 07. normalize robot adapter framework
```

That's perfectly acceptable. The first Stage 08 commit records the file relocation; the second records the real integration changes.

And most importantly:

```text
git status --short
```

should be empty.

Do **not** start Stage 09 until this second commit is pushed and the working tree is clean.

## Prompt:
10/3/2026, 6:59:12 AM

[Attachment: Pasted text(20261003-135905).txt]

## Response:
10/3/2026, 6:59:13 AM · gpt-5-6-thinking

Stage 08 is now **fully closed and correct**.

The recovery worked exactly as intended:

- The remaining 42 Stage 08 files were staged cleanly.
- No tracked Stage 08 changes remained unstaged.
- Unitree R1 stayed untouched.
- The follow-up commit was created as `38987a0`.
- That commit was pushed successfully.
- Local and remote hashes match exactly. `Pasted text.txt`

Your final Stage 08 history is:

```text
38987a0 stage 08. complete Booster T2 adapter integration
a43897a stage 08. integrate Booster T2 behind robot adapter
81fc8af stage 07. normalize robot adapter framework
49b4ef6 stage 06. add common robot-scoped backend API model
```

And the final verification reported:

```text
[PASS] STAGE 08 - FULL IMPLEMENTATION COMMITTED AND PUSHED
```

`Pasted text.txt`

So we can move forward safely.

The next stage is:

**Stage 09 - Unitree R1 Adapter / Runtime Integration**

This stage should now use Booster as the reference pattern, but it must resolve the Unitree-specific G1 correctly rather than copying Booster mechanically. The critical tasks will be:

- inspect the real `R1Robot.__init__`
- determine the correct `network_interface` source
- preserve lazy runtime construction
- prevent DDS startup during metadata/status queries
- connect the adapter to the existing `R1CommandManager`
- keep `LowCmd` forbidden
- keep physical command execution disabled
- avoid creating any second Unitree command authority
- keep tests valid against the real constructor contract, not only fakes

If you want, I can give you the full Stage 09 Claude/Codex prompt now.

## Prompt:
10/3/2026, 7:00:48 AM

give me stage09. prompt

## Response:
10/3/2026, 7:00:51 AM · gpt-5-6-thinking

Use this for **Stage 09 - Unitree R1 Adapter / Runtime Integration**.

**document: Stage 09 - Unitree R1 Adapter / Runtime Integration**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation
- Stage 06 - common robot-scoped backend API model
- Stage 07 - Robot Adapter Framework normalization
- Stage 08 - Booster T2 adapter integration

Current Stage 08 baseline:

- `38987a0` - stage 08. complete Booster T2 adapter integration
- `a43897a` - stage 08. integrate Booster T2 behind robot adapter

Before modifying anything, read the existing dashboard documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`

Also inspect the real Unitree project source:

`/home/member1/robot_project/unitree_r1`

Do NOT assume constructor signatures, runtime fields, SDK behavior, or command-manager ownership from old fake tests.

Inspect the actual code first.

Do NOT start Stage 10.

# STAGE 09

## UNITREE R1 ADAPTER / RUNTIME INTEGRATION

The purpose of Stage 09 is to integrate the existing Unitree R1 runtime cleanly behind `UnitreeR1Adapter`.

The target architecture is:

Browser
→ common FastAPI dashboard
→ RobotRegistry
→ UnitreeR1Adapter
→ existing R1Robot
→ existing R1CommandManager
→ existing R1AuditedLocoClient
→ existing R1LocoClient
→ official Unitree high-level SDK
→ factory Unitree controller

Stage 09 must NOT create:

- a new Unitree command manager
- a new locomotion controller
- a new gait controller
- direct joint control
- LowCmd publishing
- direct motor control
- a parallel command dispatcher

The existing Unitree runtime remains authoritative.

# PRIMARY GOAL

Resolve Stage 01 gap G1 correctly.

Known G1:

- `UnitreeR1Adapter` previously constructed `R1Robot` incorrectly
- the real `R1Robot` requires a `network_interface`
- fake adapter tests previously hid this mismatch
- constructing the runtime may start DDS
- metadata/status queries must remain safe without runtime construction

Stage 09 must inspect the real runtime contract and integrate it correctly.

# STEP 1 - AUDIT THE REAL UNITREE RUNTIME

Before changing the dashboard, inspect these actual files in:

`/home/member1/robot_project/unitree_r1`

At minimum:

- `src/unitree_r1/robot.py`
- `src/unitree_r1/command_manager.py`
- `src/unitree_r1/loco_client.py`
- `src/unitree_r1/audited_loco_client.py`
- `src/unitree_r1/state_reader.py`
- `src/unitree_r1/arm_action_dashboard_adapter.py`

Also inspect any config/network/runtime files they depend on.

Determine exactly:

- `R1Robot.__init__` signature
- required `network_interface`
- optional constructor arguments
- whether constructor starts DDS
- whether constructor creates `R1CommandManager`
- where command manager is stored
- exact attribute names
- whether there is an explicit `start()` / `stop()` lifecycle
- whether `StateReader` starts DDS
- whether client construction starts DDS
- how shutdown is handled
- how commands are enabled/disabled
- how arm-action dashboard status is exposed
- what read-only state APIs are available

Do not modify Unitree files merely to simplify dashboard integration.

# STEP 2 - NETWORK INTERFACE SOURCE

Determine how the Unitree network interface should be provided.

Do not hard-code a random interface name.

Inspect existing Unitree project configuration/environment conventions.

Preferred sources, in order:

1. existing Unitree project config
2. existing environment variable
3. existing dashboard setting if already appropriate
4. new explicit dashboard config field only if necessary

The network interface must be explicit and traceable.

Examples might conceptually look like:

`eth0`
`enp...`

but do not assume the correct value.

Stage 09 must support running with no physical R1 present.

Missing interface configuration should result in a clean runtime-unavailable state, not a crash.

# STEP 3 - LAZY RUNTIME CONSTRUCTION

Metadata and capability queries must remain runtime-free.

The following must NOT construct `R1Robot`:

- robot list
- descriptor
- capability query
- integration metadata
- lightweight dashboard status if it can be answered statically

Only an operation that genuinely requires Unitree runtime access may request runtime creation.

Do not start DDS just because the dashboard starts.

# STEP 4 - UNITREE ADAPTER PACKAGE

Normalize Unitree into the same package structure pattern used by Booster where appropriate.

For example, if the current dashboard still has:

`app/robots/unitree_r1.py`

consider moving it to:

`app/robots/unitree_r1/adapter.py`

only if that fits the Stage 08 package pattern cleanly.

Do not move Unitree project runtime files themselves.

The dashboard package should contain only dashboard-side integration code.

Do not copy `R1Robot`, `R1CommandManager`, or SDK code into the Booster dashboard repository.

# STEP 5 - RUNTIME FACTORY

Create or normalize one Unitree runtime factory at the adapter boundary.

It must:

- construct the real `R1Robot` with the correct real signature
- supply the correct network interface source
- avoid duplicate runtime creation
- remain lazy
- be injectable for tests
- not hide signature mismatches with fake-only constructors

Prefer a factory callable over hard-coded construction scattered across methods.

# STEP 6 - REAL CONTRACT VALIDATION

Add tests that validate the dashboard integration against the actual `R1Robot` constructor contract without starting physical DDS.

Possible safe techniques:

- `inspect.signature`
- import the Unitree application class without constructing it
- factory-contract tests
- signature assertions

Do not rely only on a fake class with a different constructor.

This requirement is important because Stage 01 found exactly this previous failure mode.

# STEP 7 - COMMAND MANAGER OWNERSHIP

Inspect the real R1 runtime and identify the exact command-manager attribute.

Do not assume it is:

`runtime.command`

unless actual source confirms that.

The adapter must route through the existing `R1CommandManager`.

Do not create:

- `DashboardCommandManager`
- `R1DashboardCommandManager`
- `UnitreeController`
- another dispatch table

There must be exactly one application-level Unitree command authority.

# STEP 8 - UNITREE COMMAND CHAIN

Verify the actual runtime command chain and document it.

Expected conceptually:

`UnitreeR1Adapter`
→ `R1Robot`
→ `R1CommandManager`
→ `R1AuditedLocoClient`
→ `R1LocoClient`
→ official high-level Unitree SDK

If the real code differs in naming, document the actual chain.

Do not modify the chain unless required for safe adapter integration.

# STEP 9 - NO LOWCMD

Search the dashboard-side integration and Unitree command path.

The Stage 09 dashboard path must not:

- import `LowCmd`
- publish LowCmd
- create direct motor commands
- create direct joint commands
- use low-level DDS command topics

Read-only `LowState` telemetry through the existing Unitree runtime/state-reader path is allowed.

Add or preserve architecture guards for this.

# STEP 10 - COMMAND EXECUTION DEFAULT

Physical Unitree command execution must remain disabled by default.

Stage 09 is integration, not hardware acceptance.

The adapter should be able to attach the runtime safely while still reporting:

- commands disabled
- physical execution disabled
- integration/test state

Do not automatically enable commands at dashboard startup.

# STEP 11 - RUNTIME LIFECYCLE

Define a clear Unitree runtime lifecycle at the adapter boundary.

Conceptually:

- not constructed initially
- constructed only when needed
- initialized once
- reused while attached
- stopped/closed cleanly
- no duplicate DDS/session creation

Use actual runtime methods if they exist.

If the real Unitree runtime has no clean lifecycle abstraction, adapt around it without rewriting the Unitree project.

Document limitations.

# STEP 12 - DDS STARTUP BOUNDARY

Inspect exactly what operation starts DDS.

Stage 09 must make that boundary explicit.

Examples:

- R1Robot constructor
- StateReader construction
- client initialization
- explicit start method

Do not guess.

Document:

- when DDS starts
- why it starts
- which dashboard operation can trigger it
- which operations cannot trigger it

Metadata/capability endpoints must not start DDS.

# STEP 13 - UNITREE STATUS PATH

Implement or normalize a Unitree status path through the adapter.

Use the Stage 07/08 adapter result models.

Status should safely expose concepts such as:

- adapter attached
- runtime loaded
- runtime initialized
- network interface configured
- commands enabled/disabled
- physical commands enabled/disabled
- data source
- execution mode
- detail/reason

Do not fabricate connection state.

If no R1 is present, report unavailable/offline appropriately rather than pretending connected.

# STEP 14 - UNITREE TELEMETRY READ PATH

Use existing read-only Unitree state facilities where safe.

Inspect `state_reader.py`.

If Stage 09 can expose minimal real Unitree telemetry through the adapter without redesigning the telemetry schema, do so.

Possible safe categories:

- joint state
- IMU
- robot mode/state
- runtime status

Do not implement a giant new telemetry system.

G6 may remain open if common telemetry is still Booster-shaped.

If normalized telemetry belongs to later stages, document the limitation.

# STEP 15 - UNITREE TELEOP / MOTION PATHS

Only expose command paths that can safely delegate to existing `R1CommandManager`.

Do not invent direct SDK calls in adapter code.

If commands must remain unavailable until physical acceptance, the adapter should expose the correct capability/path state and return the common error model.

It is acceptable for Stage 09 to establish the real command path while leaving physical execution disabled.

# STEP 16 - SUPPORTED HIGH-LEVEL ACTIONS

Inspect the actual `R1CommandManager` command registry.

Do not assume action names.

Known historical examples may include:

- Damp
- Start
- StandUp
- ZeroTorque
- StopMove
- Move
- SetVelocity
- SpeedMode
- WaveHand
- ShakeHand

But use the real current source.

Document which actions are:

- exposed
- protected
- unavailable
- unsafe to expose directly

Do not automatically expose every available method to the dashboard UI.

# STEP 17 - DANGEROUS / SUPPORT-REMOVING ACTIONS

Stage 01 identified commands such as:

- `zero_torque`
- `damp`
- `stand_to_lie`

as potentially removing support while the robot is standing.

Do not make them ordinary dashboard buttons in Stage 09.

Preserve them behind existing command-manager rules.

If the adapter can technically route them, keep them protected or unavailable until Stage 43 command protection.

Document this explicitly.

# STEP 18 - STOP SEMANTICS

Do not redesign Unitree STOP semantics in Stage 09.

Stage 01 found STOP currently shares armed/enabled/session guards.

G29 remains assigned to Stages 10/43.

Do not bypass the existing guard simply to make STOP universally available.

# STEP 19 - ARM ACTION DASHBOARD ADAPTER

Inspect:

`arm_action_dashboard_adapter.py`

Determine whether any existing read-only status/metadata from it should be surfaced through Unitree adapter status/capability paths.

Do not treat it as the locomotion command gateway.

Do not route locomotion through it.

Preserve its intended role.

# STEP 20 - UNITREE CAPABILITIES

Update Unitree capability states based on actual integration.

Do not mark everything supported just because runtime attachment exists.

Each capability should be classified honestly, for example:

- supported
- unsupported
- integration_pending
- test_later
- unavailable

Use actual Stage 07 capability model.

Possible examples:

- telemetry: supported/test_later depending on implementation
- teleop: supported but physical execution disabled
- motions: supported/test_later
- manipulation: possibly partial via arm actions
- perception: unsupported unless real path exists
- navigation: unsupported unless real path exists
- audio: unsupported unless integrated
- AI: unsupported at this stage

Do not fake capability support.

# STEP 21 - SELECTABILITY

Re-evaluate whether Unitree should remain non-selectable after Stage 09.

If the adapter can safely attach and serve real metadata/status without hardware, it may be appropriate to make Unitree selectable in a safe integration/test state.

But only do this if the frontend/dashboard behavior will not misrepresent unsupported page functionality.

If Unitree remains non-selectable until Stage 10 or later, document why.

Do not enable selection just to demonstrate progress.

# STEP 22 - COMMON BACKEND NEUTRALITY

Common modules must not import:

- `unitree_sdk2py`
- `R1Robot`
- `R1CommandManager`
- Unitree DDS classes
- Unitree transport types

These belong inside the Unitree dashboard adapter package or the existing Unitree project.

The common API should only see adapter contracts.

# STEP 23 - UNITREE PROJECT IMMUTABILITY

Prefer not to modify:

`/home/member1/robot_project/unitree_r1`

Stage 09 is dashboard integration.

If you believe the Unitree project absolutely requires a change:

STOP and report the exact reason in the final handoff.

Do not silently modify it.

The preferred result is zero changes to the Unitree repository.

# STEP 24 - IMPORT PATH

The dashboard currently depends on the external Unitree project path.

Normalize how the Unitree source is made importable.

Do not sprinkle manual `sys.path` manipulation across multiple files.

Use one clear adapter/factory boundary.

If current project conventions already handle this, preserve them.

Document the dependency.

# STEP 25 - FAILURE BEHAVIOR

The dashboard must fail cleanly when:

- Unitree workspace is absent
- Unitree module import fails
- network interface is missing
- runtime construction fails
- DDS initialization fails
- physical R1 is absent
- command execution is disabled

Use Stage 06 common errors.

Do not crash the whole FastAPI application.

Booster must remain usable even if Unitree integration fails.

# STEP 26 - BOOSTER REGRESSION

Stage 09 must not disturb Stage 08 Booster ownership.

Run the full Booster test suite.

Verify:

- Booster still attaches exactly once
- canonical routes work
- legacy routes work
- Unitree failure cannot affect Booster
- no shared runtime pollution

# STEP 27 - CROSS-ROBOT ISOLATION

Add tests that prove:

1. Booster request never constructs Unitree runtime.
2. Unitree metadata does not construct Unitree runtime.
3. Unitree runtime request never constructs Booster runtime.
4. Unitree failure does not mutate Booster feed/log/publisher.
5. Booster failure does not mutate Unitree runtime state.
6. Unitree command path cannot route into Booster paths.
7. Unitree adapter cannot report Booster path ownership.

# STEP 28 - REAL CONSTRUCTOR TEST

Add a regression test specifically for G1.

The test should fail if the dashboard again attempts to construct `R1Robot` without the real required arguments.

Prefer a test based on the actual constructor signature plus adapter factory behavior.

Do not solve this with a permissive fake `*args, **kwargs` constructor.

# STEP 29 - TEST MODE WITHOUT PHYSICAL R1

Because no physical R1 is connected, Stage 09 acceptance must distinguish:

## Software acceptance

Can pass now:

- imports
- constructor contract
- adapter lifecycle
- network-interface config handling
- lazy runtime
- no DDS on metadata
- correct command manager ownership
- command-disabled behavior
- error handling
- cross-robot isolation

## Physical acceptance

Must remain:

`[IMPLEMENTED - TEST LATER]`

for:

- real Ethernet/DDS communication
- real R1 state reception
- real locomotion execution
- real gestures
- real arm commands

Do not mark physical functions PASS without hardware.

# STEP 30 - TESTING

Run the actual project test commands.

At minimum:

- full dashboard backend pytest
- Unitree adapter/runtime integration tests
- adapter framework tests
- common API tests
- architecture guards
- Booster integration tests
- cross-robot isolation tests
- frontend tests
- TypeScript typecheck
- frontend production build
- Python static checks

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

where appropriate.

Also run existing Unitree tests from:

`/home/member1/robot_project/unitree_r1`

at minimum:

- `tests/test_command_manager.py`
- `tests/section83_arm_action_dashboard_adapter_test.py`

Use the established invocation required by that project.

Do not claim those tests pass unless they actually run.

# STEP 31 - DOCUMENTATION

Create:

`dashboard/docs/stage09_unitree_r1_adapter_integration.md`

Document:

1. Stage 09 goal
2. Real Unitree runtime audit
3. R1Robot constructor contract
4. Network interface source
5. Runtime factory
6. Lazy initialization
7. DDS startup boundary
8. Runtime lifecycle
9. Command manager ownership
10. Actual command chain
11. Status path
12. Telemetry path
13. Teleop/motion path
14. Capability states
15. Dangerous action handling
16. STOP behavior
17. Cross-robot isolation
18. Failure handling
19. Software acceptance
20. Physical `[IMPLEMENTED - TEST LATER]`
21. Remaining gaps
22. Stage 10 entry criteria

Update Stage 01 gap tracking.

If G1 is truly resolved in software, mark it resolved with a Stage 09 reference.

Do not mark physical integration PASS.

# STEP 32 - EXPECTED GAP OUTCOMES

Review current gaps.

Likely:

- G1 - should be resolved in software
- G35 - remains open for Stage 10 runtime attach/load/unload policy
- G29 - remains open for Stages 10/43
- G6 - may remain open
- G21 - remains open
- G27 - remains open
- G30-G33 - remain open
- G34 - may remain reduced/open

Create new gaps if actual Unitree runtime inspection reveals real issues.

Do not hide them.

# STEP 33 - NO STAGE 10 WORK

Do not implement:

- multi-runtime load/unload policy
- persistent connection manager
- reconnect loops
- connection state machine
- automatic runtime switching
- hardware acceptance
- command protection redesign
- WebSocket Stage 40 redesign

Those belong later.

# STEP 34 - GIT

Do NOT commit.

Do NOT push.

At the end provide:

- `git status --short`
- `git diff --stat`
- created files
- modified files
- tests run
- results

Also explicitly report:

`git -C /home/member1/robot_project/unitree_r1 status --short`

It should ideally be empty.

Wait for review.

# FINAL REPORT

Return:

1. Stage 09 result:
   - PASS
   - PARTIAL
   - FAIL

2. Real R1Robot constructor found

3. Network-interface source

4. Unitree runtime factory design

5. Lazy runtime behavior

6. DDS startup boundary

7. Runtime lifecycle

8. Existing command-manager attribute/path

9. Actual Unitree command chain

10. UnitreeR1Adapter changes

11. Status path

12. Telemetry path

13. Teleop/motion path

14. Capability-state changes

15. Selectability decision

16. Dangerous-action handling

17. STOP behavior

18. Error/failure handling

19. Cross-robot isolation

20. G1 resolution status

21. Unitree repository modification status

22. Files created

23. Files modified

24. Tests added

25. Dashboard tests/results

26. Unitree project tests/results

27. Software acceptance result

28. Physical `[IMPLEMENTED - TEST LATER]` items

29. Gaps closed

30. Gaps remaining

31. Stage 10 readiness

32. Exact `git status --short`

Do not start Stage 10.

# SUCCESS CRITERION

Stage 09 is complete when the dashboard integrates the real Unitree R1 runtime contract behind `UnitreeR1Adapter`, supplies the real required network-interface configuration correctly, preserves lazy initialization, avoids DDS during metadata access, reuses the existing `R1CommandManager` as the sole command authority, contains no LowCmd/direct-joint control path, leaves physical execution disabled, preserves Booster isolation, and clearly separates software PASS from physical TEST LATER.

The most important thing to check when Claude reports back is that it uses the **actual `R1Robot` constructor and actual command-manager attribute**, not another fake approximation.

## Prompt:
10/3/2026, 7:18:35 AM

Written for: you as the Stage 09 reviewer. The handoff is [stage09_unitree_r1_adapter_integration.md]\(dashboard/docs/stage09_unitree_r1_adapter_integration.md).\
\
\# Stage 09 result: PASS\
\
G1 is resolved: the dashboard now builds the real \`R1Robot\` with its real constructor and an explicitly configured network interface, and the tests check against the real Unitree source. Nothing committed or pushed, Stage 10 not started, and \`\~/robot_project/unitree_r1\` has 0 changes (still at \`c9479a5\`).\
\
\*\*Decision for you.\*\* The brief was cut off in Step 8 ("Do"). Whatever came after probably said whether Unitree should become usable in this stage, so I kept the safe state. Unitree stays integration-pending and not selectable, commands stay disabled, and nothing in the running dashboard builds the R1 runtime. If the missing steps wanted Unitree reads exposed or the robot made selectable, send them and I'll do that on top.\
\
\*\*What the audit of the real Unitree code found:\*\*\
\- \*\*Constructor:\*\* \`R1Robot(network_interface, enable_commands=False, initialize_dds=True, audit_enabled=True)\`. The interface is required. With \`initialize_dds\` on, construction starts DDS for the whole process.\
\- \*\*Command manager:\*\* it really is at \`R1Robot.command\`. The chain is \`R1CommandManager.execute\` → \`R1AuditedLocoClient\` → \`R1LocoClient\` (checks enabled, initialized and armed) → the SDK's \`LocoClient\`.\
\- \*\*No start/stop lifecycle:\*\*\
&#x20; \- \`R1Robot.start()\` is a robot command (start walking), not a startup hook.\
&#x20; \- \`start_state_reader()\` opens the DDS subscriptions.\
&#x20; \- Nothing can shut the reader or DDS down.\
\
&#x20; So the dashboard must never treat \`R1Robot\` as something it starts and stops with the app.\
\- \*\*Construction side effect:\*\* building \`R1Robot\` always writes an audit record into the Unitree project's \`logs/\`.\
\- \*\*Network interface:\*\* the Unitree project has no config file or environment variable for it. Its CLI takes \`--interface \<name>\`, and starting DDS is an explicit \`--initialize-dds\` opt-in.\
\
\*\*What changed:\*\*\
\- \*\*Package:\*\* the Unitree dashboard code moved to \`app/robots/unitree_r1/\` (adapter, runtime, package init), following the Booster pattern. Nothing from the Unitree project was copied in.\
\- \*\*Configuration:\*\* three environment variables decide how the runtime would be built.\
\
&#x20; \| Variable | Default | Meaning |\
&#x20; \|---|---|---|\
&#x20; \| \`DASHBOARD_UNITREE_R1_INTERFACE\` | unset | network interface connected to the R1; unset means the runtime is unavailable, never guessed |\
&#x20; \| \`DASHBOARD_UNITREE_R1_INITIALIZE_DDS\` | \`false\` | whether this backend process owns DDS on that interface |\
&#x20; \| \`UNITREE_R1_ROOT\` | \`\~/robot_project/unitree_r1\` | Unitree workspace (the project's own convention); replaces the hard-coded path |\
\
&#x20; No environment variable can enable Unitree commands.\
\- \*\*One factory:\*\* it builds \`R1Robot\` by keyword with the real signature, only when needed, and at most once even under concurrent requests. With no interface configured it stops cleanly before importing anything from Unitree.\
\- \*\*Commands:\*\* \`execute_command\` stays disabled by default and refuses before any runtime exists. When enabled (tests only), it goes straight to \`R1Robot.command.execute\`. There is no second dispatcher, no copied runtime class and no command-name table.\
\- \*\*Status:\*\* the R1 status line now says which interface and DDS setting would be used, or which setting is missing. It still never builds the runtime.\
\
\*\*Tests (\`test_unitree_r1_adapter.py\`):\*\* rewritten, 24 tests. The old fake runtime with the wrong constructor, which is what hid G1, is gone. The contract now comes from the real source:\
\- \*\*Signature from source:\*\* \`R1Robot\`'s constructor is read from \`robot.py\` without importing it.\
\- \*\*Strict stand-in:\*\* a test stand-in accepts only that exact signature and uses the real \`R1Robot\` command manager.\
\- \*\*Real import:\*\* a fresh-interpreter test imports the real class and compares signatures. It ran here (no skips), with \`-B\` so no bytecode lands in the Unitree project.\
\- \*\*Break check:\*\* re-introducing the old G1 call fails 5 tests with the real "missing a required argument: 'network_interface'".\
\
Other tests:\
\- Stage 07/08 tests now use a spied factory with an interface configured, to prove nothing gets built even then.\
\- I fixed a flaky Stage 06 test that compared the mock's moving IMU and joint values exactly. It failed 1 run in 6; it now compares those by shape and everything else exactly, and passed 15 of 15.\
\
\| Check | Result |\
\|---|---|\
\| Backend \`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest\` (full) | \*\*255 passed\*\* (239 + 16), 0 skipped |\
\| Unitree, adapter, Booster, common API, identity, architecture and selection subset | 142 passed |\
\| \`pyflakes app tests\` | clean |\
\| Frontend \`vitest\` / \`tsc -b\` / build | 153 passed (26 files) / clean / success |\
\
\*\*Gaps:\*\*\
\- \*\*Resolved:\*\* G1.\
\- \*\*Reduced:\*\* G12 (Unitree path fixed; the Booster workspace path is still hard-coded).\
\- \*\*Still open:\*\*\
&#x20; \- G2 (\`initialize\`/\`arm\` aren't reachable through \`execute\`; Stage 14);\
&#x20; \- G18 (confirmed: the R1 runtime can't be shut down);\
&#x20; \- G35 (one robot runtime per backend process).\
\- \*\*New:\*\*\
&#x20; \- G36: each R1 build writes an audit session into Unitree's \`logs/\`.\
&#x20; \- G37: Unitree still has no dashboard data or command paths.\
\
\*\*Stage 10 readiness: READY.\*\* Stage 10 has to decide the lifecycle the runtime itself lacks:\
\- when to build \`R1Robot\`;\
\- when to call \`start_state_reader()\`, and never \`start()\`;\
\- how R1's process-wide DDS coexists with Booster's ROS in one process.\
\
\*\*\`git status --short\`:\*\*\
\`\`\`\
&#x20;M dashboard/README.md\
&#x20;A dashboard/backend/app/robots/unitree_r1/\_\_init\_\_.py\
RM dashboard/backend/app/robots/unitree_r1.py -> dashboard/backend/app/robots/unitree_r1/adapter.py\
&#x20;A dashboard/backend/app/robots/unitree_r1/runtime.py\
&#x20;M dashboard/backend/tests/test_adapter_framework.py\
&#x20;M dashboard/backend/tests/test_architecture_rules.py\
&#x20;M dashboard/backend/tests/test_booster_integration.py\
&#x20;M dashboard/backend/tests/test_common_api.py\
&#x20;M dashboard/backend/tests/test_unitree_r1_adapter.py\
&#x20;A dashboard/backend/tests/unitree_contract.py\
&#x20;M dashboard/docs/ARCHITECTURE.md\
&#x20;M dashboard/docs/stage01_dashboard_architecture.md\
&#x20;M dashboard/docs/stage08_booster_t2_adapter_integration.md\
&#x20;A dashboard/docs/stage09_unitree_r1_adapter_integration.md\
\`\`\`\
\
\`git diff --stat -M HEAD\`: \`15 files changed, 1053 insertions(+), 591 deletions(-)\`. The \`git mv\` rename is staged and the new files are marked intent-to-add (\`git add -N\`), so they appear in the diff. I'll wait for your review before committing.

## Response:
10/3/2026, 7:18:44 AM · gpt-5-6-thinking

Stage 09 looks **PASS** for the intended software-integration scope.

The most important thing is that G1 was resolved against the **real Unitree contract**, not another permissive fake:

- actual constructor confirmed as `R1Robot(network_interface, enable_commands=False, initialize_dds=True, audit_enabled=True)`
- `network_interface` is now explicit and never guessed
- real command authority is confirmed at `R1Robot.command`
- command routing remains `R1CommandManager → R1AuditedLocoClient → R1LocoClient → Unitree LocoClient`
- metadata/status access does not construct `R1Robot`
- commands remain disabled
- Unitree remains non-selectable/integration-pending
- no Unitree project files were modified
- no physical R1 behavior was claimed as tested

I also agree with Claude's conservative decision caused by the truncated prompt: **do not make Unitree selectable yet**. Since G37 says there are still no dashboard data/command paths, making it selectable now would imply more functionality than actually exists.

A particularly important discovery is this:

```text
R1Robot.start()
```

is a **robot motion command**, not an application-runtime lifecycle method. Stage 10 must never treat it like `runtime.start()`. Likewise, `start_state_reader()` is what opens the DDS subscriptions, and there is currently no corresponding shutdown mechanism. That should become a hard Stage 10 design constraint.

The new configuration is also appropriate:

```text
DASHBOARD_UNITREE_R1_INTERFACE
DASHBOARD_UNITREE_R1_INITIALIZE_DDS=false
UNITREE_R1_ROOT
```

And keeping `enable_commands=False` outside environment configuration is the right choice. An environment variable should not silently turn on Unitree motion.

The validation is strong:

```text
Backend full suite:       255 passed, 0 skipped
Focused integration:      142 passed
Frontend:                 153 passed
TypeScript:               clean
Production build:         success
Pyflakes:                 clean
Unitree repository:       unchanged
```

### Gap assessment

I agree with the reported state:

- **G1 - RESOLVED**
- **G12 - reduced**
- **G2 - open**
- **G18 - confirmed/open**
- **G35 - open**
- **G36 - new:** constructing `R1Robot` writes an audit session
- **G37 - new:** Unitree has runtime integration but still no dashboard data/command paths

G36 is worth remembering because runtime creation is therefore not completely side-effect-free even with DDS disabled. Stage 10 should avoid constructing R1 merely to answer status.

So Stage 09 is ready to commit.

One caution: like Stage 08, the `git mv` is already staged while several new files are only intent-to-add. We should explicitly stage the full Stage 09 set before committing.

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 09 - COMMIT UNITREE R1 ADAPTER / RUNTIME INTEGRATION"
echo "============================================================"
echo

STAGE09_OK=true

echo
echo "------------------------------------------------------------"
echo " 1. VERIFY CURRENT STATE"
echo "------------------------------------------------------------"

git branch --show-current
git log -4 --oneline
git status --short

echo
echo "------------------------------------------------------------"
echo " 2. REVIEW STAGE 09 DIFF"
echo "------------------------------------------------------------"

git --no-pager diff --stat -M HEAD
git --no-pager diff --name-status -M HEAD

echo
echo "------------------------------------------------------------"
echo " 3. STAGE EXACT STAGE 09 FILES"
echo "------------------------------------------------------------"

git add \
  dashboard/README.md \
  dashboard/backend/app/robots/unitree_r1 \
  dashboard/backend/tests/test_adapter_framework.py \
  dashboard/backend/tests/test_architecture_rules.py \
  dashboard/backend/tests/test_booster_integration.py \
  dashboard/backend/tests/test_common_api.py \
  dashboard/backend/tests/test_unitree_r1_adapter.py \
  dashboard/backend/tests/unitree_contract.py \
  dashboard/docs/ARCHITECTURE.md \
  dashboard/docs/stage01_dashboard_architecture.md \
  dashboard/docs/stage08_booster_t2_adapter_integration.md \
  dashboard/docs/stage09_unitree_r1_adapter_integration.md

echo
echo "------------------------------------------------------------"
echo " 4. VERIFY CACHED STAGE 09 CONTENT"
echo "------------------------------------------------------------"

git diff --cached --name-status -M
git diff --cached --stat -M

echo
echo "------------------------------------------------------------"
echo " 5. VERIFY NO TRACKED STAGE 09 CHANGES REMAIN UNSTAGED"
echo "------------------------------------------------------------"

REMAINING="$(git diff --name-only)"

if [ -z "$REMAINING" ]; then
    echo "[PASS] No tracked Stage 09 changes remain unstaged"
else
    echo "[FAIL] Tracked changes remain unstaged:"
    printf '%s\n' "$REMAINING"
    STAGE09_OK=false
fi

echo
echo "------------------------------------------------------------"
echo " 6. VERIFY UNITREE PROJECT IS UNCHANGED"
echo "------------------------------------------------------------"

UNITREE_STATUS="$(
  git -C /home/member1/robot_project/unitree_r1 status --short 2>/dev/null
)"

if [ -z "$UNITREE_STATUS" ]; then
    echo "[PASS] Unitree R1 repository unchanged"
else
    echo "[FAIL] Unitree R1 repository contains changes:"
    printf '%s\n' "$UNITREE_STATUS"
    STAGE09_OK=false
fi

echo
echo "Unitree HEAD:"
git -C /home/member1/robot_project/unitree_r1 log -1 --oneline

echo
echo "------------------------------------------------------------"
echo " 7. VERIFY NO LOW-LEVEL CONTROL FILES WERE INTRODUCED"
echo "------------------------------------------------------------"

LOWLEVEL="$(
  git diff --cached --name-only |
  grep -Ei 'lowcmd|motorcmd|motor_cmd|joint_command' \
  || true
)"

if [ -n "$LOWLEVEL" ]; then
    echo "[FAIL] Suspicious low-level control filenames staged:"
    printf '%s\n' "$LOWLEVEL"
    STAGE09_OK=false
else
    echo "[PASS] No suspicious low-level control filenames staged"
fi

echo
echo "------------------------------------------------------------"
echo " 8. COMMIT"
echo "------------------------------------------------------------"

if [ "$STAGE09_OK" = true ]; then
    if git commit -m "stage 09. integrate Unitree R1 runtime contract"; then
        echo "[PASS] Stage 09 committed"
    else
        echo "[FAIL] Stage 09 commit failed"
        STAGE09_OK=false
    fi
else
    echo "[FAIL] Commit skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 9. PUSH"
echo "------------------------------------------------------------"

if [ "$STAGE09_OK" = true ]; then
    if git push origin feature/shared-dashboard; then
        echo "[PASS] Stage 09 pushed"
    else
        echo "[FAIL] Stage 09 push failed"
        STAGE09_OK=false
    fi
else
    echo "[FAIL] Push skipped"
fi

echo
echo "------------------------------------------------------------"
echo " 10. VERIFY LOCAL / REMOTE"
echo "------------------------------------------------------------"

if [ "$STAGE09_OK" = true ]; then
    git fetch origin

    LOCAL_HEAD="$(git rev-parse HEAD)"
    REMOTE_HEAD="$(git rev-parse origin/feature/shared-dashboard 2>/dev/null)"

    echo "Local : $LOCAL_HEAD"
    echo "Remote: $REMOTE_HEAD"

    if [ "$LOCAL_HEAD" = "$REMOTE_HEAD" ]; then
        echo "[PASS] Local and remote Stage 09 commits match"
    else
        echo "[FAIL] Local and remote commits differ"
        STAGE09_OK=false
    fi
fi

echo
echo "------------------------------------------------------------"
echo " 11. FINAL STATUS"
echo "------------------------------------------------------------"

git log -5 --oneline
git branch -vv
git status --short

echo
if [ "$STAGE09_OK" = true ]; then
    echo "============================================================"
    echo " [PASS] STAGE 09 - COMMITTED AND PUSHED"
    echo "============================================================"
else
    echo "============================================================"
    echo " [FAIL] STAGE 09 - GIT WORKFLOW INCOMPLETE"
    echo "============================================================"
fi
```

After this passes, **Stage 10 - Dashboard Connection / Runtime Lifecycle Manager** becomes the critical next step.

Its main design problem is now much clearer: Booster has a normal attach/start/stop lifecycle, while Unitree uses process-wide DDS, `start_state_reader()` opens subscriptions, `R1Robot.start()` must **never** be treated as lifecycle startup, and Unitree currently has no shutdown mechanism. Stage 10 needs to normalize those differences without pretending the two robots have identical runtime semantics.

## Prompt:
10/3/2026, 7:21:19 AM

[Attachment: Pasted text(20261003-142112).txt]

## Response:
10/3/2026, 7:21:20 AM · gpt-5-6-thinking

Stage 09 is now **fully closed**.

The Git workflow completed cleanly:

- Stage 09 commit: `5af445f`
- Branch: `feature/shared-dashboard`
- Push: successful
- Local/remote hashes match exactly
- Unitree project remained unchanged at `c9479a5`
- No tracked Stage 09 changes remained unstaged before commit
- No suspicious low-level-control files were introduced `Pasted text.txt`

The final remote verification is exactly what we wanted:

```text
Local : 5af445fbe353d5720c95d1c19da53a5282ce610d
Remote: 5af445fbe353d5720c95d1c19da53a5282ce610d

[PASS] Local and remote Stage 09 commits match
```

`Pasted text.txt`

And your baseline is now:

```text
Stage 07: 81fc8af
Stage 08a: a43897a
Stage 08b: 38987a0
Stage 09: 5af445f
```

`Pasted text.txt`

So **Stage 10 can start**.

The main Stage 10 problem is now well-defined: build a common **connection/runtime lifecycle manager** without pretending Booster and Unitree have identical lifecycle semantics.

In particular:

- Booster can use a normal attach/start/stop style lifecycle.
- Unitree runtime construction has side effects.
- `R1Robot.start()` is a locomotion command, **not** lifecycle startup.
- `start_state_reader()` is the Unitree DDS/state subscription boundary.
- Unitree currently has no clean reader/DDS shutdown.
- Only one attached robot runtime per backend process remains the current limitation.
- Stage 10 should own active-runtime selection, lifecycle states, connect/disconnect semantics, and transitions-but still **must not enable physical commands**.

Next is **Stage 10 - Connection & Runtime Lifecycle Manager**.

## Prompt:
10/3/2026, 7:22:03 AM

check visual check

## Response:
10/3/2026, 7:22:09 AM · gpt-5-6-thinking

Yes. **Before Stage 10, we should do a real visual acceptance pass of the dashboard.** The automated tests prove the code works, but they do not prove that the rendered UI actually looks right.

I can review the visuals myself, but I need screenshots of the running dashboard. I cannot see your WSL/browser screen directly.

### What I want you to capture

Please run the current Stage 09 build (`5af445f`) and send screenshots for these pages:

```text
DARK THEME
1. Overview
2. Teleop
3. Motions
4. Sensors
5. Navigation
6. Settings

LIGHT THEME
7. Overview
8. Teleop
9. Navigation
10. Settings
```

For at least **Overview**, also send one screenshot with the browser around **1024-1100 px wide**, so I can inspect the sidebar collapse and top-bar behavior.

### What I will visually inspect

I’ll check these areas:

- **Top bar**
  - `Control Center · Humanoid robots` branding
  - active robot region
  - global status
  - clock
  - no overlap/clipping
  - no leftover Booster branding in the product identity

- **Robot selector**
  - Booster T2 current state
  - Unitree R1 clearly shown as `Integration Pending`
  - Unitree must not look operational/selectable yet
  - dropdown alignment, width and focus states
  - light/dark theme rendering

- **Sidebar**
  - all 12 pages
  - active-page highlighting
  - icon/text alignment
  - normal and collapsed layouts
  - no clipping around the 1100px breakpoint

- **PageHeader**
  - title alignment
  - subtitle spacing
  - badges
  - tools/actions
  - same visual structure across pages

- **Stage 02 design system**
  - consistent cards
  - spacing
  - typography
  - buttons
  - inputs
  - borders
  - radii
  - status badges

- **Semantic colors**
  - `Offline` = muted/grey
  - `Error` = red
  - `Degraded/Stale` = warning
  - `Integration Pending` = distinct informational state
  - no state communicated by color alone

- **Light theme**
  - readable secondary text
  - overlays remain readable
  - no accidental dark-on-dark labels
  - no excessive borders
  - Settings select doesn't have the old permanent blue border

- **Teleop**
  - camera panels
  - MOCK/DRY-RUN status
  - keyboard area
  - command cards
  - buttons
  - nothing visually suggesting Unitree physical commands are available

- **Navigation**
  - map
  - overlays
  - pose controls
  - normalized 24px spacing
  - no horizontal overflow

- **Responsive behavior**
  - 1920/1440-type desktop layout
  - roughly 1366px laptop
  - roughly 1024px compact layout

### Also check the browser console

With the dashboard running:

```text
F12 → Console
```

Click through all 12 pages.

We want no unexpected:

```text
React errors
uncaught exceptions
duplicate-key warnings
render failures
failed promises
```

Then check:

```text
F12 → Network
```

Normal Booster page loading should not continuously generate unexpected `404`, `409`, `422`, `500`, or `503` responses.

Unitree may legitimately report unavailable/integration-pending responses where explicitly requested.

### Important Stage 09 expectation

At this point, the correct visual state is approximately:

```text
Booster T2
  Dashboard usable
  Existing pages functional
  Mock/dry-run as configured

Unitree R1
  Visible
  Integration Pending
  Not selectable/operational yet
  No physical commands
```

That matches the Stage 09 architecture. Making Unitree look fully available right now would actually be a visual bug.

### Best way to send it

Upload the screenshots here, preferably in one batch. I will review them visually and classify findings as:

```text
BLOCKER
FIX BEFORE STAGE 10
DEFER TO STAGE 44
PASS
```

Then we can correct any visual regressions **before** starting the Stage 10 runtime/connection-manager work.

## Prompt:
10/3/2026, 7:22:58 AM

how to open the dashbaord

## Response:
10/3/2026, 7:23:03 AM · gpt-5-6-thinking

To open the dashboard, start the backend and frontend in **two WSL terminals**, then open the frontend URL in your Windows browser.

Use Terminal 1 for the backend:

```bash
cd /home/member1/robot_project/booster_t2/dashboard/backend

export PYTHONPATH=/home/member1/robot_project/booster_t2/dashboard/backend

echo
echo "============================================================"
echo " BOOSTER T2 SHARED DASHBOARD — BACKEND"
echo "============================================================"
echo

python3 -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000
```

You should see something like:

```text
Uvicorn running on http://0.0.0.0:8000
```

Then use Terminal 2 for the frontend:

```bash
cd /home/member1/robot_project/booster_t2/dashboard/frontend

echo
echo "============================================================"
echo " BOOSTER T2 SHARED DASHBOARD — FRONTEND"
echo "============================================================"
echo

npm run dev -- --host 0.0.0.0
```

Vite should print something similar to:

```text
Local:   http://localhost:5173/
Network: http://172.x.x.x:5173/
```

Now on Windows, open Chrome or Edge and go to:

```text
http://localhost:5173
```

If Vite prints a different port, use the exact port it shows.

You can also check the backend directly in the browser:

```text
http://localhost:8000/docs
```

That should open the FastAPI Swagger page.

For your current visual check, keep the dashboard in its normal safe/mock state. Do not enable Unitree commands or physical execution.

If either terminal shows an error, paste that terminal output here and I’ll trace it.

## Prompt:
10/3/2026, 7:24:12 AM

In stage 8. what have u done?

## Response:
10/3/2026, 7:24:16 AM · gpt-5-6-thinking

Stage 08 was **Booster T2 adapter integration**. The goal was to move the remaining Booster-specific dashboard backend code fully behind `BoosterT2Adapter`, without changing robot behavior.

What Stage 08 actually did:

- Moved Booster-specific backend code into `dashboard/backend/app/robots/booster_t2/`.
- Put Booster feed, mock feed, motion service, teleop service, status service, translators, motion catalog, and ROS bridge code behind the Booster adapter.
- Made `BoosterT2Adapter.attach()` the single place that assembles the Booster dashboard runtime.
- Kept existing mock/ROS behavior unchanged.
- Preserved lazy ROS loading so mock/dashboard tests do not require ROS.
- Kept physical commands disabled.
- Kept legacy API routes working, but routed them through the same adapter path as the new robot-scoped APIs.
- Removed common backend ownership of Booster-specific feed/service classes.
- Added cross-robot isolation tests so Unitree requests cannot accidentally hit Booster telemetry/teleop/motion paths.
- Added checks that one dashboard app creates only one Booster attachment/runtime.
- Did **not** modify Unitree runtime integration.
- Did **not** add custom motion control, direct joints, LowCmd, or new robot commands.

The key architecture after Stage 08 became:

```text
Browser
  ↓
Common FastAPI API
  ↓
RobotRegistry
  ↓
BoosterT2Adapter
  ↓
Booster-specific dashboard services
  ↓
Existing Booster runtime/application layer
```

The main files were reorganized roughly like this:

```text
dashboard/backend/app/robots/booster_t2/
├── __init__.py
├── adapter.py
├── feed.py
├── mock_feed.py
├── motion_catalog.py
├── motion_service.py
├── status_service.py
├── teleop_service.py
├── translator.py
├── robot_translator.py
├── subtitle_log.py
└── ros/
    ├── ros_manager.py
    ├── robot_state_bridge.py
    ├── status_bridge.py
    ├── teleop_bridge.py
    ├── topic_cache.py
    └── robot_msg_convert.py
```

Testing at Stage 08 was also strong:

```text
Backend: 239 passed
Frontend: 153 passed
TypeScript: clean
Production build: success
Pyflakes: clean
```

There were two Stage 08 commits because the first commit accidentally captured mainly the file moves, then we detected that the real implementation changes were still uncommitted and fixed it:

```text
a43897a  stage 08. integrate Booster T2 behind robot adapter
38987a0  stage 08. complete Booster T2 adapter integration
```

So `38987a0` is the commit that fully closes Stage 08.

One thing Stage 08 intentionally **did not** solve is the full multi-runtime lifecycle. That became Stage 10 work. It also left the common telemetry schema partly Booster-shaped and left some health/config/WebSocket concerns for later stages.

## Prompt:
10/3/2026, 7:25:13 AM

then stage 09

## Response:
10/3/2026, 7:25:16 AM · gpt-5-6-thinking

Stage 09 was **Unitree R1 adapter/runtime integration**. The purpose was to integrate the **real Unitree R1 runtime contract** behind `UnitreeR1Adapter` safely, without enabling hardware control.

The biggest thing Stage 09 fixed was **G1**: earlier, the dashboard adapter could have crashed because it constructed `R1Robot` without the required `network_interface`. Stage 09 inspected the real Unitree source and confirmed the constructor is:

```text
R1Robot(
    network_interface,
    enable_commands=False,
    initialize_dds=True,
    audit_enabled=True
)
```

So the dashboard now constructs it correctly and only through one controlled runtime factory.

The Unitree runtime configuration added was:

```text
DASHBOARD_UNITREE_R1_INTERFACE
DASHBOARD_UNITREE_R1_INITIALIZE_DDS
UNITREE_R1_ROOT
```

The important behavior is:

```text
DASHBOARD_UNITREE_R1_INTERFACE
    unset by default
    → dashboard does NOT guess eth0/enpXsY

DASHBOARD_UNITREE_R1_INITIALIZE_DDS
    false by default
    → dashboard does NOT automatically start Unitree DDS

UNITREE_R1_ROOT
    ~/robot_project/unitree_r1 by default
```

Also, **there is deliberately no environment variable that enables Unitree motion commands**.

Stage 09 confirmed the real command chain is:

```text
Dashboard
   ↓
UnitreeR1Adapter
   ↓
R1Robot
   ↓
R1Robot.command
   ↓
R1CommandManager.execute()
   ↓
R1AuditedLocoClient
   ↓
R1LocoClient
   ↓
Unitree SDK LocoClient
   ↓
Factory Unitree controller
```

So we did **not** create another command manager or dashboard controller.

That matters because the rule remains:

```text
ONE Unitree application-level command authority:
R1CommandManager
```

Stage 09 also found an important lifecycle issue. `R1Robot.start()` is **not** a software startup function. It is a **robot locomotion command**.

So this would be wrong:

```text
dashboard startup
→ runtime.start()   ❌
```

Instead, the Unitree runtime has:

```text
start_state_reader()
```

which opens the DDS/state subscriptions.

And currently there is **no corresponding clean reader/DDS shutdown method** in the Unitree runtime. That became an important Stage 10 problem.

Another important discovery: simply constructing `R1Robot` writes an audit session into the Unitree project's `logs/` directory. So even runtime construction has side effects. That is why metadata/status operations are kept lazy and do **not** construct `R1Robot`.

The dashboard-side structure became roughly:

```text
dashboard/backend/app/robots/unitree_r1/
├── __init__.py
├── adapter.py
└── runtime.py
```

The actual Unitree project stays here:

```text
/home/member1/robot_project/unitree_r1
```

and was **not modified**.

Stage 09 deliberately kept Unitree in this state:

```text
Unitree R1:
    visible in architecture
    integration pending
    not selectable
    commands disabled
    physical execution disabled
    runtime not created during metadata/status reads
```

So Stage 09 did **not** make Unitree fully usable from the UI yet. That was intentional.

The runtime factory now behaves like:

```text
metadata request
    ↓
NO R1Robot
NO DDS
NO Unitree SDK initialization

runtime-required request
    ↓
check configured interface
    ↓
construct R1Robot once
    ↓
reuse same instance
```

If the network interface is missing, it fails cleanly instead of doing this:

```text
guess eth0 ❌
guess Wi-Fi ❌
crash TypeError ❌
```

Stage 09 also explicitly preserved the low-level-control prohibition:

```text
NO LowCmd
NO MotorCmd
NO direct joint commands
NO direct DDS command topic
NO custom gait controller
NO custom balance controller
```

Read-only `LowState` through the existing Unitree state reader remains allowed.

The tests were also upgraded specifically so the old bug cannot come back. Instead of using a permissive fake runtime, the tests now inspect the **real Unitree source contract** and compare the real `R1Robot` signature.

Results were:

```text
Backend full suite:
255 passed
0 skipped

Focused Unitree/adapter/Booster/common tests:
142 passed

Frontend:
153 passed

TypeScript:
clean

Production build:
success

Pyflakes:
clean
```

The Stage 09 Git commit was:

```text
5af445f
stage 09. integrate Unitree R1 runtime contract
```

and it was pushed successfully.

So after Stage 09, the architecture is essentially:

```text
                 COMMON DASHBOARD
                       │
                 RobotRegistry
                 ┌─────┴─────┐
                 │           │
          BoosterT2Adapter   UnitreeR1Adapter
                 │           │
       Booster runtime       R1 runtime factory
                             │
                             └─ R1Robot
                                  │
                             R1CommandManager
```

But the Unitree side is still intentionally:

```text
runtime integration:       implemented
constructor contract:      fixed
network-interface config:  implemented
lazy loading:              implemented
command authority:         correct
DDS lifecycle:             incomplete
dashboard telemetry paths: not yet complete
dashboard command paths:   not yet enabled
hardware validation:       TEST LATER
```

The important remaining gaps after Stage 09 were:

```text
G18
Unitree runtime has no clean DDS/state-reader shutdown.

G35
Only one robot runtime can currently be attached per backend process.

G36
Constructing R1Robot writes an audit session.

G37
Unitree still has no full dashboard data/command paths.

G29
STOP semantics after robot switching are still unresolved.

G2
initialize/arm aren't exposed through normal execute flow yet.
```

And that is exactly why **Stage 10 is the connection/runtime lifecycle manager** rather than more command work.

## Prompt:
10/3/2026, 7:31:39 AM

give me stage 10 and stage 11' prompt.
I wll do it at a once

## Response:
10/3/2026, 7:31:44 AM · gpt-5-6-thinking

You can do **Stage 10 and Stage 11 in one Claude/Codex session**, but keep them as two explicit sub-stages and **do not commit between them**. Let the agent finish both, run the full regression suite, then send me one combined handoff for review before committing.

Use this prompt:

**document: Stages 10-11 - Runtime Lifecycle Manager + Global Health/Status System**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation
- Stage 06 - common robot-scoped backend API model
- Stage 07 - Robot Adapter Framework normalization
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration

Current Stage 09 commit:

`5af445fbe353d5720c95d1c19da53a5282ce610d`

Before changing anything, read the existing documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`

Also inspect the actual current code before making assumptions.

Do NOT rebuild existing architecture.

Do NOT start Stage 12.

# COMBINED TASK

Implement:

## Stage 10 - Connection & Runtime Lifecycle Manager

then immediately:

## Stage 11 - Global Health / Status System

Treat them as separate architectural milestones even though they are implemented in one working session.

Do not commit between Stage 10 and Stage 11.

# ============================================================
# STAGE 10 - CONNECTION & RUNTIME LIFECYCLE MANAGER
# ============================================================

# OBJECTIVE

Create one common runtime/connection lifecycle layer that can manage Booster T2 and Unitree R1 safely despite their different runtime semantics.

The manager must own lifecycle state and transitions without pretending the two robots have identical startup/shutdown behavior.

Target architecture:

Browser
→ common API
→ Runtime/Connection Manager
→ RobotRegistry
→ RobotAdapter
→ robot-specific runtime lifecycle
→ existing robot application/runtime

The manager must NOT become a command authority.

# KNOWN ROBOT LIFECYCLE DIFFERENCES

## Booster T2

Booster has a comparatively conventional adapter/runtime lifecycle.

Stage 08 established:

- one adapter attachment per app
- runtime/feed start once
- runtime/feed stop once
- mock/ROS mode
- no physical execution automatically enabled

Preserve this.

## Unitree R1

Stage 09 confirmed:

`R1Robot.start()` is a locomotion command.

It is NOT a lifecycle startup method.

Never call it as runtime startup.

Actual relevant Unitree behavior:

- constructing `R1Robot` has side effects
- constructor can initialize process-wide DDS
- `start_state_reader()` opens DDS subscriptions
- there is no clean corresponding reader/DDS shutdown method
- constructing `R1Robot` writes an audit session
- commands are disabled by default
- network interface must be explicit
- Unitree remains integration-pending/not selectable at the Stage 09 baseline

These facts must shape Stage 10.

# STEP 10.1 - AUDIT CURRENT STARTUP/LIFESPAN

Inspect:

- FastAPI lifespan/startup/shutdown
- service container
- adapter attach logic
- Booster runtime startup/shutdown
- Unitree runtime factory
- registry
- active robot handling
- robot selection backend
- current runtime status model
- health/config/WebSocket use of attached robot
- tests

Document what currently starts at application boot.

# STEP 10.2 - CONNECTION STATE MODEL

Normalize the state machine defined in Stage 01:

- offline
- connecting
- connected
- reconnecting
- degraded
- stale
- error

You may also need an internal runtime state distinct from connection state, for example:

- unloaded
- loading
- loaded
- starting
- running
- stopping
- unavailable
- failed

Do not conflate:

- runtime loaded
- transport initialized
- robot connected
- telemetry fresh
- commands enabled

Those are different concepts.

# STEP 10.3 - ONE RUNTIME MANAGER

Create one common lifecycle manager/service.

Naming should fit existing conventions, e.g. conceptually:

`RobotRuntimeManager`

Do not create multiple managers for active robot, connection, and lifecycle if one cohesive service can own the state.

It should coordinate:

- adapter resolution
- runtime attachment
- runtime loading
- robot switching
- state tracking
- lifecycle errors
- status snapshots

It must NOT implement robot commands.

# STEP 10.4 - ACTIVE ROBOT RUNTIME POLICY

Resolve G35.

Current limitation:

only one robot runtime can be attached per backend process.

Stage 10 should establish an explicit policy.

Preferred architecture for now:

- one active robot runtime at a time
- inactive robots remain metadata-only
- switching active robot transitions runtime ownership safely
- do not run Booster and Unitree hardware transports concurrently unless the current architecture truly supports it

Document this as a policy, not an accidental limitation.

# STEP 10.5 - SWITCHING POLICY

Define safe active-robot transitions.

Conceptually:

Current robot A
→ stop/detach runtime if supported
→ update runtime state
→ select robot B
→ prepare/load B only when allowed
→ expose B state

Do not issue motion commands while switching.

Do not carry command state from one robot to another.

If the previous runtime cannot actually be shut down cleanly, such as Unitree DDS, handle that explicitly rather than pretending detach succeeded.

# STEP 10.6 - UNITREE NO-SHUTDOWN PROBLEM

G18 is confirmed.

Unitree has no clean DDS/state-reader shutdown.

Do not invent one.

Do not kill threads/processes unsafely.

Stage 10 must choose and document a safe lifecycle policy.

Possible acceptable policy:

- once Unitree DDS is started in a backend process, that process owns it until process termination;
- switching away from Unitree after DDS start may be prohibited or may require process restart;
- before DDS starts, Unitree runtime metadata may still be unloaded safely.

Choose based on the actual current implementation.

The API/UI must expose this limitation honestly.

# STEP 10.7 - UNITREE RUNTIME CREATION

Do not construct Unitree merely because:

- app starts
- robot list is requested
- selector renders
- status metadata is requested

Only build it when an operation genuinely requires runtime.

Respect:

`DASHBOARD_UNITREE_R1_INTERFACE`

and:

`DASHBOARD_UNITREE_R1_INITIALIZE_DDS`

Missing interface must produce a clean unavailable state.

# STEP 10.8 - UNITREE STATE READER

Do not automatically call `R1Robot.start()`.

If Stage 10 needs Unitree state reception, only use:

`start_state_reader()`

and only after explicitly deciding this backend owns DDS/state reading.

If no hardware is connected, physical state reception remains:

`[IMPLEMENTED - TEST LATER]`

# STEP 10.9 - BOOSTER LIFECYCLE

Preserve Stage 08 behavior.

Do not regress:

- one attachment per app
- one runtime/feed
- one start
- one stop
- mock mode independent of ROS installation
- physical commands off

# STEP 10.10 - RUNTIME SNAPSHOT

Create a common runtime/connection snapshot model suitable for Stage 11.

It should be able to represent at least:

- robot_id
- selected/active
- adapter attached
- runtime loaded
- runtime running/ready where meaningful
- transport initialized
- connection state
- data freshness/stale state
- commands enabled
- physical commands enabled
- data source
- execution mode
- detail/reason
- last transition timestamp
- error if present

Do not fabricate fields the robot cannot know.

# STEP 10.11 - ACTIVE ROBOT PERSISTENCE

G21 says active robot currently lives only in backend memory.

Stage 10 may either:

A. keep it process-local and document it, or
B. add a minimal persistence strategy if that clearly fits existing architecture.

Do not build a database just for this.

If no good persistence layer exists, keep G21 open.

# STEP 10.12 - COMMAND ISOLATION DURING TRANSITIONS

While runtime state is:

- connecting
- reconnecting
- switching
- stopping
- failed
- unavailable

commands should be rejected through the existing command guard/common error model.

Do not create a second command guard.

# STEP 10.13 - STOP SEMANTICS

Do not fully solve Stage 43 command protection.

G29 remains important.

At minimum ensure switching cannot accidentally send STOP to the wrong robot.

Do not weaken explicit robot targeting.

Do not bypass Unitree's existing armed/enabled/session checks.

# STEP 10.14 - CONNECTION API

Add or normalize common API endpoints for runtime/connection state only as needed.

Prefer robot-scoped forms such as:

`/api/robots/{robot_id}/connection`
`/api/robots/{robot_id}/runtime`

or equivalent existing conventions.

Do not create redundant APIs if status already covers this cleanly.

# STEP 10.15 - SELECTABILITY

Re-evaluate Unitree selectability only after lifecycle policy exists.

If Unitree still has no usable dashboard data path, it may remain non-selectable.

If selection can safely represent metadata/runtime state without implying control capability, selection may be enabled only if the UI clearly communicates:

- unavailable
- integration pending
- test later

Do not make Unitree appear operational simply because runtime construction works.

# STEP 10.16 - NO PHYSICAL COMMAND ENABLE

Stage 10 must not enable physical commands.

Keep:

- Booster physical execution policy unchanged
- Unitree `enable_commands=False`
- Unitree physical command execution disabled

No environment variable should silently enable physical motion.

# STEP 10.17 - RUNTIME MANAGER TESTS

Add focused tests for:

- initial state
- Booster lifecycle
- Unitree unloaded metadata state
- missing Unitree interface
- Unitree factory laziness
- one runtime policy
- active robot switching
- switching failure
- runtime load failure
- command rejection during transitions
- no Unitree runtime on Booster requests
- no Booster runtime on Unitree metadata
- Unitree `R1Robot.start()` never called by lifecycle manager
- `start_state_reader()` only called at the intended boundary
- one Unitree runtime construction max
- Unitree no-shutdown limitation represented correctly

Do not fake physical connectivity.

# STEP 10.18 - STAGE 10 DOCUMENTATION

Create:

`dashboard/docs/stage10_runtime_connection_manager.md`

Document:

1. lifecycle goals
2. connection state model
3. runtime state model
4. manager ownership
5. active runtime policy
6. Booster lifecycle
7. Unitree lifecycle
8. DDS ownership
9. Unitree no-shutdown limitation
10. switching behavior
11. runtime snapshot
12. command isolation during transitions
13. API behavior
14. physical execution boundary
15. gaps resolved/reduced
16. Stage 11 input contract

Do not commit yet.

# ============================================================
# STAGE 11 - GLOBAL HEALTH / STATUS SYSTEM
# ============================================================

After Stage 10 is complete in the working tree, continue immediately into Stage 11.

Do not commit Stage 10 separately.

# OBJECTIVE

Create a robot-neutral global health/status model for the dashboard using the Stage 10 runtime/connection manager as the source of lifecycle truth.

Stage 11 owns:

- global robot status
- health summary
- connection/runtime summary
- stale/degraded/error semantics
- shell-level status data
- health aggregation

It does NOT implement new robot functionality.

# STEP 11.1 - AUDIT CURRENT HEALTH

Inspect:

- `/api/health`
- `/api/status`
- robot-scoped status
- current top-bar global status
- frontend status services/hooks
- telemetry freshness
- Booster health logic
- Unitree status logic
- WebSocket hello/status metadata

Identify Booster-specific assumptions.

# STEP 11.2 - HEALTH VS CONNECTION VS RUNTIME

Keep these separate.

## Runtime state

Examples:

- unloaded
- loaded
- running
- unavailable
- failed

## Connection state

Use:

- offline
- connecting
- connected
- reconnecting
- degraded
- stale
- error

## Health

Health should summarize system condition, not merely duplicate connection.

Possible health levels:

- healthy
- degraded
- unhealthy
- unknown

Use existing design-system semantics where possible.

Do not create too many overlapping state taxonomies.

# STEP 11.3 - ROBOT HEALTH SNAPSHOT

Define one robot-neutral health snapshot.

It should be able to summarize:

- robot_id
- connection state
- runtime state
- telemetry freshness
- command availability
- physical execution availability
- capability issues
- active errors
- warnings
- data source
- execution mode
- timestamp

Robot-specific details may live under extensions/details.

# STEP 11.4 - GLOBAL DASHBOARD HEALTH

Define what the global top-bar health represents.

For example:

- backend process health
- active robot health
- runtime/transport health

Avoid pretending all registered robots are connected.

The top bar should primarily reflect the active robot plus backend health.

Document the rule.

# STEP 11.5 - STALE SEMANTICS

Standardize stale behavior.

A robot may be:

- runtime loaded
- transport present
- but telemetry stale

That should not necessarily become generic `error`.

Use `stale` explicitly.

Use existing `_ms` age conventions from Stage 06.

# STEP 11.6 - DEGRADED SEMANTICS

Define degraded clearly.

Examples:

- some telemetry streams missing
- optional subsystem unavailable
- backend operational but partial robot data

Do not use degraded as a catch-all.

# STEP 11.7 - ERROR SEMANTICS

Reserve `error` for actual fault/failure conditions.

Offline remains distinct from error.

Integration pending remains distinct from error.

Unsupported remains distinct from error.

# STEP 11.8 - BOOSTER HEALTH

Adapt existing Booster health into the new common model.

Preserve existing information.

Do not make common health depend directly on Booster feed classes.

Use adapter/runtime manager paths.

# STEP 11.9 - UNITREE HEALTH

Unitree health must be honest when no R1 is connected.

Possible states may include:

- integration pending
- runtime unavailable
- interface missing
- DDS not initialized
- state reader not started
- telemetry unavailable
- test later

Do not report healthy/connected without evidence.

Do not construct runtime just to calculate health if static status is sufficient.

# STEP 11.10 - SHELL STATUS INTEGRATION

Connect Stage 11 health data to the existing Stage 03 global-status region.

Do not redesign the shell.

The top bar should display concise, robot-neutral status.

Examples conceptually:

- Connected
- Degraded
- Stale
- Offline
- Error
- Integration Pending

Use Stage 02 semantic styles.

# STEP 11.11 - ROBOTSELECTOR STATUS

Where appropriate, let the selector show each robot's high-level availability state.

Do not make unavailable robots look selectable.

Do not duplicate separate health polling per component if shared data already exists.

# STEP 11.12 - HEALTH API

Normalize or create common robot-scoped health API endpoints if required.

Prefer the Stage 06 robot-scoped API conventions.

Keep legacy compatibility if current frontend depends on older endpoints.

# STEP 11.13 - ERROR/WARNING DETAILS

A health snapshot may expose structured issues.

Use a typed model where useful:

- code
- severity
- message
- subsystem
- retryable
- timestamp

Do not expose raw Python exceptions.

# STEP 11.14 - CAPABILITY IMPACT

If a capability is:

- unsupported
- unavailable
- integration_pending
- test_later

that should be reflected appropriately without automatically making whole-robot health unhealthy.

For example:

unsupported navigation on a robot that does not provide navigation is not an error.

# STEP 11.15 - TELEMETRY FRESHNESS

Use existing timestamp/freshness conventions.

Do not invent a second stale calculation if one already exists.

Centralize freshness policy where practical.

If thresholds remain Booster-specific, keep G25 documented for Stage 39.

# STEP 11.16 - WEBSOCKET BOUNDARY

Stage 40 still owns the streaming redesign.

Stage 11 may add health/status fields to existing stream metadata if simple and compatible.

Do not rewrite the WebSocket architecture.

# STEP 11.17 - FRONTEND STATUS STATE

Create or normalize one frontend source of truth for global health/status if needed.

Avoid:

- top bar polling one endpoint
- selector polling another
- pages inventing their own connection state

Reuse existing robot context/services where appropriate.

Do not introduce Redux/Zustand just for this.

# STEP 11.18 - VISUAL STATUS RULES

Use the Stage 02 status semantics:

- connected → success
- connecting → info
- reconnecting → info/warning
- degraded → warning
- stale → warning
- offline → muted grey
- error → red
- unsupported → neutral
- integration pending → informational/indigo
- test later → secondary/informational

Status must include text, not only color.

# STEP 11.19 - TESTS

Add tests for:

- Booster healthy/connected mock state
- Booster stale state
- Booster degraded state
- backend/runtime error
- Unitree interface missing
- Unitree integration pending
- Unitree runtime not constructed by health query
- offline vs error distinction
- unsupported capability does not mark robot unhealthy
- stale telemetry maps to stale
- shell status uses active robot
- selector status matches common health model
- no cross-robot health leakage
- legacy health/status compatibility

# STEP 11.20 - DOCUMENTATION

Create:

`dashboard/docs/stage11_global_health_status.md`

Document:

1. health/status goals
2. runtime vs connection vs health
3. health snapshot schema
4. global top-bar health rule
5. stale semantics
6. degraded semantics
7. error semantics
8. Booster mapping
9. Unitree mapping
10. capability impact
11. frontend state ownership
12. selector integration
13. API behavior
14. WebSocket boundary
15. visual semantics
16. known gaps
17. Stage 12 entry criteria

Update Stage 01 gap/status tracking.

# ============================================================
# COMBINED STAGE RULES
# ============================================================

# DO NOT IMPLEMENT

Do not start:

- Stage 12 Overview page redesign
- Stage 13 Teleop UI
- Stage 14 Teleop backend bridge
- Stage 16 motion execution work
- Stage 40 WebSocket redesign
- Stage 43 command protection
- Stage 46 Booster hardware acceptance
- Stage 47 Unitree hardware acceptance

Do not enable physical execution.

Do not modify factory robot software.

Do not add LowCmd/direct-joint/direct-motor paths.

# UNITREE PROJECT

Prefer zero changes to:

`/home/member1/robot_project/unitree_r1`

If modification is absolutely required, stop and report why.

At the end explicitly show:

`git -C /home/member1/robot_project/unitree_r1 status --short`

# TESTING

After both stages are implemented, run:

- full dashboard backend pytest
- runtime manager tests
- health/status tests
- adapter framework tests
- Booster integration tests
- Unitree adapter tests
- common API tests
- architecture guards
- cross-robot isolation tests
- frontend vitest
- TypeScript typecheck
- production frontend build
- Python static checks

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

where appropriate.

Also rerun the existing Unitree project contract tests that Stage 09 used if Stage 10 touches Unitree runtime assumptions.

# VISUAL VALIDATION

If a usable browser/browser automation tool is available, visually inspect:

- top-bar global status
- RobotSelector
- Overview
- Teleop
- Settings

in dark and light themes.

If no browser is available, explicitly say visual validation was not performed.

Do not claim visual PASS without rendering.

# GIT RULES

Do NOT commit Stage 10 separately.

Do NOT commit Stage 11 automatically.

Do NOT push.

At the end of the combined task provide:

- `git status --short`
- `git diff --stat -M HEAD`
- created files
- modified files
- tests/results
- Unitree repository status

Wait for review.

# FINAL REPORT

Return one combined report with two explicit sections.

## Stage 10

1. Result: PASS / PARTIAL / FAIL
2. Existing lifecycle architecture found
3. Runtime manager design
4. Runtime states
5. Connection states
6. Active-runtime policy
7. Booster lifecycle behavior
8. Unitree lifecycle behavior
9. DDS ownership policy
10. Unitree no-shutdown policy
11. Switching behavior
12. Command isolation during transitions
13. API changes
14. G35 status
15. G18 status
16. G21 status
17. Remaining gaps

## Stage 11

18. Result: PASS / PARTIAL / FAIL
19. Existing health architecture found
20. Health snapshot model
21. Runtime/connection/health distinction
22. Booster health mapping
23. Unitree health mapping
24. stale/degraded/error semantics
25. shell/top-bar integration
26. RobotSelector integration
27. API changes
28. frontend state ownership
29. WebSocket boundary
30. remaining gaps

## Combined validation

31. Files created
32. Files modified
33. Tests added
34. Backend test results
35. Frontend test results
36. Static-check results
37. Visual-validation result
38. Unitree repository status
39. Software acceptance
40. Physical `[IMPLEMENTED - TEST LATER]`
41. Stage 12 readiness
42. Exact `git status --short`
43. `git diff --stat -M HEAD`

Do not start Stage 12.

# SUCCESS CRITERION

Stages 10 and 11 are complete when:

- runtime lifecycle ownership is centralized;
- Booster and Unitree lifecycle differences are represented honestly;
- Unitree `R1Robot.start()` is never used as lifecycle startup;
- Unitree DDS/state reader starts only at an explicit ownership boundary;
- the lack of Unitree shutdown is handled as a real policy constraint;
- one active-runtime policy is explicit;
- command execution remains isolated and disabled during unsafe transitions;
- the dashboard has one robot-neutral health/status model;
- shell and selector show consistent active-robot status;
- offline, stale, degraded, error, unsupported and integration-pending remain distinct;
- no physical execution is enabled;
- Booster remains fully regressed;
- Unitree project stays unchanged.

One warning for this combined run: if Claude discovers that the Unitree no-shutdown limitation makes safe runtime switching impossible, it should **preserve that limitation and report it**, not fake a disconnect implementation. That is more important than forcing G35 closed.

## Prompt:
10/3/2026, 7:45:00 AM

give me next stage's prompt

## Response:
10/3/2026, 7:45:05 AM · gpt-5-6-thinking

After Stages 10-11, the next stage in your roadmap is:

**Stage 12 - Overview Page**

Use this prompt with Claude/Codex.

**document: Stage 12 - Overview Page**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline includes completed:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation
- Stage 06 - common robot-scoped backend API model
- Stage 07 - Robot Adapter Framework normalization
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - connection/runtime lifecycle manager
- Stage 11 - global health/status system

Before changing anything, read all relevant dashboard documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage02_design_system.md`
- `dashboard/docs/stage03_application_shell.md`
- Stage 04/05 docs
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage11_global_health_status.md`

Inspect the actual current frontend/backend implementation before modifying it.

Do NOT rebuild the dashboard.

Do NOT start Stage 13.

# STAGE 12

## OVERVIEW PAGE

The goal of Stage 12 is to make the Overview page the primary robot-neutral operational summary for the currently active robot.

It should answer, at a glance:

- Which robot is active?
- Is the backend healthy?
- Is the robot connected?
- Is the runtime loaded/running?
- Is telemetry fresh?
- Are commands available?
- Are physical commands enabled?
- What major capabilities are available?
- Are there warnings/errors?
- What are the key live robot metrics?
- What needs operator attention?

The page must work for both Booster T2 and Unitree R1 without pretending unsupported functions exist.

# CORE RULE

The Overview page must consume the common APIs and Stage 10/11 state model.

It must NOT directly know:

- Booster ROS topics
- Unitree DDS internals
- vendor SDK classes
- LowCmd
- robot-specific transport details

Robot-specific details may appear only through adapter-provided/common API data.

# STEP 1 - AUDIT CURRENT OVERVIEW

Inspect the existing Overview page.

Identify:

- current cards/panels
- existing data sources
- Booster-specific text
- mock-only assumptions
- hard-coded robot values
- direct API calls
- duplicate health/status logic
- duplicated CSS
- stale placeholder content
- current responsive behavior

Do not rewrite until you understand the current page.

# STEP 2 - ACTIVE ROBOT IDENTITY

The top of the Overview page should clearly show the active robot.

Use the shared active-robot state.

Show, where available:

- display name
- model
- robot id if useful
- integration state
- connection state

Do not hard-code "Booster T2".

# STEP 3 - GLOBAL STATUS SUMMARY

Use Stage 11 health/status data.

Provide a concise summary covering:

- connection
- runtime
- telemetry freshness
- command availability
- physical execution state

Use the shared Stage 02 status badges.

Do not calculate an independent Overview-only health state.

# STEP 4 - PRIMARY STATUS CARDS

Create or normalize a small set of high-value cards.

Recommended categories:

1. Connection
2. Runtime
3. Telemetry
4. Commands
5. Safety/health
6. Execution mode

Do not create excessive cards.

Each card should communicate:

- current state
- concise supporting detail
- timestamp/age where relevant

# STEP 5 - ROBOT METRICS

Show useful current metrics only when the active robot provides them.

Potential categories:

- battery/power
- joint state summary
- IMU summary
- temperatures
- compute
- network
- uptime
- current motion/state

Do not invent values.

If a metric is unsupported/unavailable, show an explicit neutral state or omit the detailed metric according to the design rules.

# STEP 6 - CAPABILITY SUMMARY

Show the active robot's capability states using the common capability model.

Include the nine shared capability categories:

- telemetry
- teleop
- motions
- sensors
- perception
- navigation
- manipulation
- audio
- AI

Use `CapabilityStateBadge` or the current shared component.

Do not infer capability from page existence.

# STEP 7 - ALERTS / ATTENTION AREA

Provide a concise area for current warnings/errors.

Examples:

- runtime unavailable
- interface missing
- stale telemetry
- degraded subsystem
- integration pending
- test later
- command disabled

Use Stage 11 structured issues if available.

Do not display raw backend exception strings.

# STEP 8 - BOOSTER T2 BEHAVIOR

For Booster, preserve real existing information.

In mock mode, clearly indicate mock/dry-run state.

Do not imply physical commands are active if they are not.

If Booster telemetry is available, display a useful summary.

Do not reintroduce direct Booster-specific backend calls into the Overview page.

# STEP 9 - UNITREE R1 BEHAVIOR

Unitree may still be:

- integration pending
- runtime unloaded
- interface missing
- DDS disabled
- no telemetry available
- physical commands disabled

The Overview page should represent that honestly.

Do not show fake joint/battery/IMU values.

Do not construct `R1Robot` merely to populate the Overview page.

If Unitree is not selectable yet, ensure the page logic is still capable of rendering its neutral state for tests/future use.

# STEP 10 - RUNTIME DETAILS

Use Stage 10 runtime snapshot.

Show meaningful values such as:

- loaded/unloaded
- transport initialized
- active/inactive
- data source
- execution mode
- command availability

Do not expose low-level transport implementation unless useful to operator diagnostics.

# STEP 11 - FRESHNESS

If telemetry has a timestamp/age:

- show fresh/stale clearly
- use `_ms` age conventions consistently
- do not show excessive precision
- do not treat stale as generic error

Reuse Stage 11 freshness policy.

# STEP 12 - COMMAND STATE

Overview should show whether commands are:

- unavailable
- disabled
- dry-run/mock
- available
- physical execution disabled

Do not add command buttons in Stage 12.

Overview is informational.

Command controls belong to Teleop/Motions stages.

# STEP 13 - SAFETY DISPLAY

Show high-level safety/health state if available.

Do not create new safety logic.

Do not claim vendor safety state if it is unavailable.

Use existing health/safety information.

# STEP 14 - NO CONTROL BUTTONS

Do not add:

- movement controls
- StandUp
- Damp
- ZeroTorque
- StopMove
- locomotion buttons
- arm actions
- direct joint controls

Overview is not a command page.

# STEP 15 - ROBOT-NEUTRAL COMPONENTS

Extract reusable Overview components only when clearly useful.

Possible shared components:

- OverviewStatusCard
- MetricCard
- HealthIssueList
- CapabilitySummary

Do not create a giant component framework.

Use existing Stage 02 design-system primitives.

# STEP 16 - EMPTY / UNSUPPORTED / UNAVAILABLE STATES

Handle:

- no active robot
- robot offline
- runtime unloaded
- telemetry unavailable
- unsupported metrics
- integration pending
- backend error

No blank panels.

No fake data.

No confusing spinners that never finish.

# STEP 17 - LOADING BEHAVIOR

Use the shared frontend state/services.

Avoid multiple independent polling loops.

Overview should consume the common data layer established in previous stages.

Do not build another robot-status store.

# STEP 18 - REFRESH / POLLING

Inspect existing refresh behavior.

If polling already exists, reuse it.

Do not add aggressive high-frequency polling.

Stage 40 owns the full WebSocket live telemetry redesign.

# STEP 19 - TOP BAR CONSISTENCY

The Overview page must not conflict with the Stage 03/11 top bar.

Top bar:
global concise status.

Overview:
more detailed active-robot summary.

Do not duplicate the same full information twice.

# STEP 20 - VISUAL LAYOUT

Use a clear operator-dashboard hierarchy.

Recommended structure:

PageHeader

→ Active robot summary
→ high-level status cards
→ alerts/issues
→ key metrics
→ capability summary

Keep dense but readable.

Avoid marketing-style oversized cards.

# STEP 21 - RESPONSIVE BEHAVIOR

Ensure the page works at approximately:

- 1920px
- 1440px
- 1366px
- 1024px

Do not perform the full Stage 44 responsive cleanup.

No horizontal scrolling under normal use.

# STEP 22 - LIGHT / DARK THEMES

Verify both themes.

Pay attention to:

- status badges
- metric cards
- muted text
- warning/error panels
- empty states
- integration-pending state

Use only Stage 02 design tokens.

# STEP 23 - ACCESSIBILITY

Ensure:

- status has text labels
- no color-only meaning
- cards have meaningful headings
- focus remains visible
- semantic elements are used where practical

# STEP 24 - BACKEND CHANGES

Prefer no backend changes if Stage 10/11 already expose the required data.

If a small missing field is genuinely necessary, extend the common robot-neutral API.

Do not add robot-specific Overview endpoints.

Do not bypass RobotAdapter.

# STEP 25 - TESTS

Add frontend tests covering at minimum:

- active robot identity
- healthy Booster state
- Booster mock/dry-run indication
- stale telemetry
- degraded/error states
- capability states
- Unitree integration-pending/unavailable state
- no fake Unitree telemetry
- no command controls
- loading state
- API error state

If backend changes are made, add corresponding backend tests.

# STEP 26 - REGRESSION

Run:

- full backend tests
- full frontend tests
- TypeScript typecheck
- production build
- static checks already used in project

Do not install new dependencies unless required.

# STEP 27 - VISUAL VALIDATION

If browser tooling is available, render the Overview page in:

- dark theme
- light theme

At approximately:

- 1920px
- 1366px
- 1024px

Check:

- card balance
- top-bar relationship
- RobotSelector relationship
- status colors
- text contrast
- no overflow

If no browser is available, explicitly say visual validation was not performed.

Do not claim visual PASS without rendering.

# STEP 28 - DOCUMENTATION

Create:

`dashboard/docs/stage12_overview_page.md`

Document:

1. Stage 12 goal
2. previous Overview state
3. final layout
4. data sources
5. active-robot identity
6. health/status summary
7. runtime summary
8. telemetry summary
9. capability summary
10. alerts/issues
11. Booster behavior
12. Unitree behavior
13. empty/unavailable states
14. refresh behavior
15. visual rules
16. remaining gaps
17. Stage 13 entry criteria

# STEP 29 - DO NOT START STAGE 13

Do not implement:

- Teleop controls
- keyboard driving
- joystick
- motion buttons
- command execution
- new robot actions

Only Overview.

# STEP 30 - PHYSICAL EXECUTION

Do not enable physical execution.

Do not initialize Unitree merely for display.

Do not alter Booster command policy.

# STEP 31 - UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end report its Git status.

# STEP 32 - GIT

Do NOT commit.

Do NOT push.

At completion show:

- `git status --short`
- `git diff --stat -M HEAD`
- files created
- files modified
- tests/results
- visual-validation result
- Unitree repository status

Wait for review.

# FINAL REPORT

Return:

1. Stage 12 result: PASS / PARTIAL / FAIL
2. Existing Overview architecture found
3. Final Overview layout
4. Active-robot identity behavior
5. Health/status integration
6. Runtime integration
7. Telemetry summary
8. Capability summary
9. Alerts/issues behavior
10. Booster behavior
11. Unitree behavior
12. Empty/unavailable states
13. Files created
14. Files modified
15. Tests added
16. Backend test results
17. Frontend test results
18. Typecheck/build results
19. Visual-validation result
20. Unitree repository status
21. Remaining gaps
22. Stage 13 readiness
23. Exact `git status --short`
24. `git diff --stat -M HEAD`

Do not start Stage 13.

# SUCCESS CRITERION

Stage 12 is complete when the Overview page gives a clear robot-neutral operational summary of the active robot using the common lifecycle, health and capability models, accurately distinguishes Booster from Unitree states, displays no fake data, contains no control actions, preserves cross-robot isolation, and renders cleanly in both themes.

After Stage 12, the next stage is **Stage 13 - Teleop Page UI**.

## Prompt:
10/3/2026, 7:48:51 AM

give me next stage's prompt

## Response:
10/3/2026, 7:48:55 AM · gpt-5-6-thinking

The next stage is **Stage 13 - Teleop Page UI**.

Use this prompt for Claude/Codex.

**document: Stage 13 - Teleop Page UI**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

Branch:

`feature/shared-dashboard`

Current baseline includes completed:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend data identity and command isolation
- Stage 06 - common robot-scoped backend API model
- Stage 07 - Robot Adapter Framework normalization
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - connection/runtime lifecycle manager
- Stage 11 - global health/status system
- Stage 12 - Overview page

Before changing anything, read the current dashboard documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage02_design_system.md`
- `dashboard/docs/stage03_application_shell.md`
- Stage 04/05 docs
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage11_global_health_status.md`
- `dashboard/docs/stage12_overview_page.md`

Inspect the actual current source before modifying anything.

Do NOT rebuild the dashboard.

Do NOT start Stage 14.

# STAGE 13

## TELEOP PAGE - UI ONLY

The purpose of Stage 13 is to finish the Teleop page as a robot-neutral operator interface.

This stage owns:

- Teleop visual structure
- control presentation
- keyboard/control instructions
- current command display
- command availability display
- deadman UI
- speed-limit controls/presentation
- robot-specific capability states
- camera/telemetry context around teleop
- mock/dry-run presentation
- disabled/unavailable states

This stage does NOT own:

- backend command execution integration
- new command APIs
- physical command enablement
- Unitree runtime command activation

Those belong to Stage 14 and later.

# CORE RULE

Stage 13 is UI-only.

No user interaction added in this stage may cause a new physical robot command.

If the existing page already has working command paths, preserve existing behavior but do not expand execution scope.

Prefer display/local UI behavior over new backend wiring.

# STEP 1 - AUDIT EXISTING TELEOP PAGE

Inspect the current Teleop page and all related components/styles/services.

Identify:

- current layout
- camera panels
- keyboard UI
- velocity/control UI
- command state display
- deadman UI
- speed controls
- Booster-specific text
- robot-specific assumptions
- existing API calls
- existing event handlers
- current MOCK/DRY RUN behavior
- mobile/laptop behavior
- duplicated CSS
- hard-coded colors/spacing

Do not rewrite until the existing behavior is understood.

# STEP 2 - PAGE STRUCTURE

Normalize the Teleop page into clear operator regions.

Recommended hierarchy:

PageHeader

→ active robot / Teleop availability summary
→ visual context / camera area
→ primary drive-control area
→ command-state / deadman area
→ speed / limits area
→ help / keyboard legend
→ warnings / unavailable state

Use the existing design system.

Do not overfill the page.

# STEP 3 - ACTIVE ROBOT CONTEXT

The Teleop page must clearly reflect the currently active robot.

Show:

- robot name/model
- teleop capability state
- connection state
- runtime state
- execution mode
- command availability

Do not hard-code Booster T2.

Use common robot context/state.

# STEP 4 - TELEOP AVAILABILITY

Use capability and health/runtime information to decide how the UI should present Teleop.

Possible states:

- available
- unavailable
- unsupported
- integration pending
- test later
- offline
- stale
- runtime unavailable
- commands disabled

The page must never imply that a robot can be driven when it cannot.

# STEP 5 - BOOSTER T2 UI

For Booster, preserve existing Teleop concepts.

The page may show existing controls such as:

- forward
- backward
- left
- right
- rotation
- stop
- velocity
- deadman
- current command

Do not create new backend behavior.

If current Booster Teleop uses mock/dry-run, indicate that prominently.

# STEP 6 - UNITREE R1 UI

Unitree currently may still be:

- integration pending
- command path unavailable
- physical execution disabled
- test later

Represent this honestly.

If Unitree Teleop is not yet usable, show a clear unavailable/integration-pending state instead of active drive controls.

Do not add fake Unitree controls just for visual symmetry.

# STEP 7 - DRIVE CONTROL VISUALS

Normalize the visual presentation of directional controls.

Support clear operator understanding of:

- forward
- backward
- strafe left/right if applicable
- rotate left/right
- stop

Do not assume all robots have identical kinematics.

If a robot lacks a motion type, hide/disable that control based on capability/configuration.

Do not wire new commands in this stage.

# STEP 8 - KEYBOARD CONTROL UI

If the current dashboard supports keyboard teleop, present the key map clearly.

Examples may include:

- W/A/S/D
- arrows
- Q/E
- space/stop

But inspect the existing implementation and preserve the actual key mapping.

Do not invent key bindings.

The UI should clearly indicate:

- which keys are active
- when keyboard control is disabled
- whether focus must be inside the page
- whether deadman is required

# STEP 9 - DEADMAN UI

Visually represent deadman state.

Examples:

- inactive
- held/active
- unavailable
- disabled

Do not change backend deadman semantics.

Do not add a bypass.

Do not automatically activate deadman on page load.

# STEP 10 - CURRENT COMMAND DISPLAY

Show the current/last requested teleop command in a clear panel.

Possible fields:

- linear X
- linear Y
- angular Z
- execution mode
- request id if useful
- accepted/rejected state
- age/timestamp

Use existing data only.

Do not fabricate values.

# STEP 11 - SPEED / LIMITS DISPLAY

Present speed-limit controls or status using existing data.

Do not silently change limits.

If the project already has:

- linear speed max
- lateral speed max
- angular speed max

show them clearly.

Any editable controls in Stage 13 should be UI-only or use existing non-hardware configuration behavior.

Do not add new physical command paths.

# STEP 12 - STOP CONTROL PRESENTATION

A visible STOP control may remain if it already exists.

But Stage 13 must not alter STOP semantics.

Known command-protection questions remain for later stages.

Do not create a universal emergency-stop behavior here.

Label the control accurately.

If it is only a motion stop and not an emergency stop, do not call it E-STOP.

# STEP 13 - EXECUTION MODE

Make execution mode highly visible.

Examples:

- MOCK
- DRY RUN
- PHYSICAL DISABLED
- TEST LATER

Do not let the UI look live/physical when commands are not physically executable.

# STEP 14 - CAMERA / VISUAL CONTEXT

Preserve existing camera/visual panels.

Normalize:

- panel sizing
- overlays
- labels
- empty states
- disconnected state
- loading state

Do not redesign perception pipelines.

Do not add new video transport.

# STEP 15 - TELEMETRY CONTEXT

Show only small Teleop-relevant telemetry if useful, such as:

- connection state
- IMU orientation summary
- current motion state
- command rate/status
- robot mode

Do not turn Teleop into the Sensors page.

# STEP 16 - SAFETY / WARNING PANEL

Show meaningful warnings such as:

- commands disabled
- runtime unavailable
- stale telemetry
- integration pending
- deadman inactive
- physical execution disabled

Use Stage 11 health/status data.

Do not implement new safety logic.

# STEP 17 - ROBOT-NEUTRAL UI

Create shared Teleop UI components where practical.

Possible components:

- TeleopControlPad
- KeyboardLegend
- CommandStateCard
- DeadmanIndicator
- SpeedLimitPanel
- TeleopAvailabilityPanel

Do not create separate full Teleop pages for Booster and Unitree.

Robot-specific behavior should come from data/capabilities.

# STEP 18 - NO BACKEND EXECUTION WORK

Do NOT implement Stage 14.

Do not:

- add command routes
- change command guard
- add SDK calls
- add ROS publishers
- call R1CommandManager directly from frontend
- enable Unitree commands
- enable Booster physical commands
- bypass adapter architecture

# STEP 19 - FRONTEND STATE

Reuse existing:

- active robot context
- runtime status
- health/status state
- capability state
- existing teleop state/services

Do not create another global store.

# STEP 20 - LOADING / EMPTY / ERROR STATES

Handle:

- no active robot
- loading
- backend unavailable
- robot offline
- runtime unloaded
- Teleop unsupported
- Teleop integration pending
- commands disabled
- stale state

No blank areas.

No endless spinners.

# STEP 21 - ACCESSIBILITY

Ensure:

- controls have labels
- keyboard focus is visible
- disabled controls are semantically disabled
- state is not communicated only by color
- keyboard legend is readable
- stop control is visually distinct without falsely implying emergency-stop semantics

# STEP 22 - RESPONSIVE BEHAVIOR

Validate roughly at:

- 1920px
- 1440px
- 1366px
- 1024px

The page should remain usable on laptop screens.

Avoid horizontal overflow.

Do not perform full Stage 44 responsive cleanup.

# STEP 23 - LIGHT / DARK THEMES

Verify both themes.

Pay particular attention to:

- camera overlays
- disabled control buttons
- keyboard legend
- command-state panel
- warning banners
- speed controls
- focus states

Use Stage 02 tokens only.

# STEP 24 - TESTS

Add frontend tests covering at minimum:

- Booster Teleop available state
- Booster mock/dry-run state
- commands-disabled state
- Unitree integration-pending/unavailable state
- current command display
- deadman status
- speed-limit display
- keyboard legend
- stop button labeling
- no direct vendor/robot-specific SDK calls
- no new backend command execution triggered by rendering

Where existing interactions can be safely tested in mock mode, test their UI state only.

# STEP 25 - REGRESSION

Run:

- full frontend test suite
- TypeScript typecheck
- production build
- full backend tests as regression
- architecture guards
- static checks already used in the project

No new packages unless necessary.

# STEP 26 - VISUAL VALIDATION

If browser tooling is available, visually validate Teleop in:

- dark theme
- light theme

At approximately:

- 1920px
- 1366px
- 1024px

Check:

- top-bar relationship
- page header
- camera panel sizing
- control balance
- keyboard legend
- deadman display
- speed section
- warnings
- no overflow

If no browser is available, explicitly say so.

Do not claim visual PASS without rendering.

# STEP 27 - DOCUMENTATION

Create:

`dashboard/docs/stage13_teleop_ui.md`

Document:

1. Stage 13 goal
2. previous Teleop layout
3. final layout
4. active robot behavior
5. Booster state
6. Unitree state
7. drive-control UI
8. keyboard UI
9. deadman UI
10. speed/limits UI
11. current command display
12. camera/telemetry context
13. execution-mode display
14. warning/error states
15. responsive behavior
16. visual-validation status
17. Stage 14 entry criteria

# STEP 28 - UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end report:

`git -C /home/member1/robot_project/unitree_r1 status --short`

# STEP 29 - PHYSICAL EXECUTION

No physical execution enablement.

No Unitree command activation.

No direct Booster physical command changes.

Physical acceptance remains later.

# STEP 30 - GIT

Do NOT commit.

Do NOT push.

At completion provide:

- `git status --short`
- `git diff --stat -M HEAD`
- files created
- files modified
- tests/results
- visual-validation result
- Unitree repository status

Wait for review.

# FINAL REPORT

Return:

1. Stage 13 result: PASS / PARTIAL / FAIL
2. Existing Teleop architecture found
3. Final page layout
4. Active robot handling
5. Booster behavior
6. Unitree behavior
7. Drive-control UI
8. Keyboard UI
9. Deadman UI
10. Current-command display
11. Speed/limits display
12. Execution-mode display
13. Camera/telemetry behavior
14. Warning/error behavior
15. Accessibility changes
16. Responsive behavior
17. Files created
18. Files modified
19. Tests added
20. Backend/frontend test results
21. Typecheck/build results
22. Visual-validation result
23. Unitree repository status
24. Remaining gaps
25. Stage 14 readiness
26. Exact `git status --short`
27. `git diff --stat -M HEAD`

Do not start Stage 14.

# SUCCESS CRITERION

Stage 13 is complete when Teleop is a clear, robot-neutral operator interface that accurately represents Booster and Unitree availability, exposes no false physical capability, uses the shared health/runtime/capability models, contains no new command execution plumbing, and renders consistently in dark and light themes.

After this, **Stage 14 - Teleop Backend Bridge** is the next stage.

## Prompt:
10/3/2026, 8:38:51 AM

Written for: you, reviewing Stages 10–12. Details are in [stage10_runtime_connection_manager.md]\(dashboard/docs/stage10_runtime_connection_manager.md), [stage11_global_health_status.md]\(dashboard/docs/stage11_global_health_status.md) and [stage12_overview_page.md]\(dashboard/docs/stage12_overview_page.md).\
\
\# Stages 10, 11 and 12: all PASS\
\
All three are done and committed on \`feature/stage10-11-runtime-health\`, as you chose; nothing is pushed:\
\- \`0aed36c\`: Stages 10–11 together\
\- \`601223a\`: Stage 12\
\
The Unitree project has 0 changes. Stage 13 is not started.\
\
\*\*Two decisions for you:\*\*\
\- \*\*One Booster behaviour change.\*\* While the ROS graph is still being discovered and robot data is already live, Booster teleop commands other than STOP are now refused (503). The Stage 10 brief asked for this and Stage 01 §11 requires it. Without robot data the robot counts as offline, and Booster behaves exactly as before. If you'd rather not change Booster at all, it's a one-line removal.\
\- \*\*Your running dashboard is out of date.\*\* The backend from this morning (PID 136660) still runs the old code and is still on \`--host 0.0.0.0\`. Restart it with \`--host 127.0.0.1\` to see the new Overview and to stay local-only.\
\
\*\*Visual check not done.\*\* There is no browser or automation tool on this machine, so I didn't look at any page on screen, in either theme or at any width. I only reviewed the layout rules by reading them.\
\
\## Stage 10: runtime and connection manager\
\
\- \*\*One owner.\*\* A new runtime manager owns every robot's runtime lifecycle. It tracks the runtime's state (from unloaded through running to failed) separately from the robot's connection state (offline, connecting, connected, stale, degraded, error).\
\- \*\*One runtime per backend process.\*\* This is now an explicit policy rather than an accident. The backend's own robot (Booster) owns that slot; the Unitree runtime is never built in the same process, and loading it is refused without touching Unitree.\
\- \*\*Switching robots\*\* only changes the selection. Nothing is sent to either robot (no STOP, no release), and no runtime is started or stopped. While a switch is in progress, every command is refused, and a failed switch keeps the previous robot.\
\- \*\*Unitree:\*\*\
&#x20; \- \`R1Robot.start()\` is never called.\
&#x20; \- The state reader starts only when this process owns DDS (\`DASHBOARD_UNITREE_R1_INITIALIZE_DDS=true\`).\
&#x20; \- Once DDS is up it can't be shut down, and the dashboard says so ("held until process exit") instead of pretending it stopped.\
&#x20; \- Before DDS starts, the runtime can be released cleanly.\
\- \*\*Commands during transitions\*\* are refused through the existing guard, with no second guard: while switching, while the runtime isn't running, and (except STOP) while connecting.\
\- \*\*New endpoint:\*\* \`GET /api/robots/{id}/runtime\`.\
\- \*\*Booster lifecycle is unchanged:\*\* one attachment, one start, one stop. One improvement: a feed that fails to start now shows as failed in the dashboard instead of crashing startup.\
\- \*\*The active robot is still not persisted.\*\* There is no persistence layer, and I didn't add a database. A backend restart resets the active robot to Booster.\
\
\## Stage 11: health and status\
\
\- \*\*One health summary per robot.\*\* It has a status word, a health level (healthy, degraded, unhealthy, unknown), the runtime details, the nine capability areas and a list of issues. Offline, stale, degraded, error, unsupported and integration-pending each stay distinct.\
\- \*\*API:\*\* \`/api/health\` keeps its old fields and adds backend health plus every robot's health. There is also a new \`/api/robots/{id}/health\`.\
\- \*\*Top bar\*\* shows the backend plus the active robot only, never a mix of all robots. The warning and error counts come from that robot's issues.\
\- \*\*One store, one 1-second poll\*\* for the whole frontend; no extra polling loops. Other open tabs now notice a robot change within a second.\
\- \*\*Selector\*\* options show each robot's status ("Booster T2 · Connected"). Unitree stays disabled, labelled integration pending.\
\- \*\*Booster\*\* details are kept: its subsystem tiles and alerts are passed through unchanged.\
\- \*\*Unitree\*\* health is honest: integration pending, interface missing, nothing built.\
\
\## Stage 12: Overview page\
\
The Overview now reads only the shared health data and the live telemetry, which is shown only when it belongs to the active robot. It no longer uses Booster topics, ROS links or the Booster-only config identity.\
\- \*\*Layout:\*\* the active robot, then six status cards (connection, runtime, telemetry, commands, health, physical execution), then attention items, capabilities, live values, subsystems, the command chart and logs. No command buttons.\
\- \*\*Unitree\*\* shows integration pending, runtime unavailable and offline, with no made-up values.\
\- \*\*No backend changes\*\* were needed.\
\
\## Results\
\
\| Check | Result |\
\|---|---|\
\| Backend tests (\`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1\`, full) | \*\*295 passed\*\* (255 + 40 new) |\
\| \`pyflakes\` | clean |\
\| Frontend vitest | \*\*174 passed\*\* (21 new) |\
\| \`tsc -b\` | clean |\
\| Production build | success |\
\| Break checks (I broke the code on purpose to confirm the new tests catch it) | 4 of 4 caught |\
\| Unitree project: \`git -C \~/robot_project/unitree_r1 status --short\` | empty (HEAD \`c9479a5\`) |\
\| Visual validation | \*\*not performed\*\* |\
\
Physical execution stays disabled for both robots. It is implemented but awaits a hardware test.\
\
\*\*Gaps opened (G38–G42):\*\*\
\- G38: moving the runtime to another robot needs a backend restart.\
\- G39: Booster alert issue codes are per subsystem, not per alert.\
\- G40/G42: no visual validation.\
\- G41: the Overview's live values still use the Booster-shaped telemetry, and neither robot reports battery.\
\
\*\*Git:\*\*\
\- \`git status --short\`: clean.\
\- \`git diff --stat -M 5af445f HEAD\`: 59 files changed, 4734 insertions(+), 557 deletions(-). Of that, Stage 12 alone is 24 files changed, 1330 insertions(+), 461 deletions(-).\
\
\*\*Brief cut-offs:\*\* your Stage 12 brief was cut off after Step 31 ("STEP"), so I followed the earlier pattern for the rest. The Stage 10–11 brief said not to start Stage 12; your later message superseded that.

## Response:
10/3/2026, 8:39:08 AM · gpt-5-6-thinking

> **Reviewing implementation status**
>
> I’m treating this as a code review: most behavioral checks pass, but visual validation and hardware execution remain pending. I’m also noting that runtime selection is process-scoped, while teleoperation is correctly blocked during connection.
>
> **Reviewed implementation status**
>
> 
>
> Worked for 19s

I’d accept **Stages 10, 11, and 12 as software PASS**, with one explicit caveat: **visual acceptance is still pending** because the pages were never rendered and inspected.

The architecture changes are sensible. Stage 10 now separates runtime state from connection state, makes the single-runtime-per-process rule explicit, and-critically-does **not** misuse `R1Robot.start()` as lifecycle startup. The Unitree “DDS held until process exit” limitation is represented honestly rather than papered over. That is the right choice.

I would also **keep the Booster behavior change**: while ROS discovery is still in progress but robot data is already live, non-STOP teleop commands returning `503` is safer and consistent with the connection-state rules. I would not remove that one-line guard. STOP remaining exceptional while connecting is also reasonable for now, pending the later Stage 43 command-protection work.

Stage 11 also looks clean: one health snapshot per robot, one frontend poller, the top bar reflects backend + active robot rather than mixing every registered robot, and Unitree remains visibly `integration pending` instead of being presented as healthy/connected.

Stage 12 is also within scope: the Overview became robot-neutral, uses common health/runtime state, has no command buttons, and refuses to invent Unitree telemetry. The remaining Booster-shaped live-value schema is correctly tracked as G41 rather than hidden.

### One thing I would change in wording

This line:

> “Physical execution stays disabled for both robots. It is implemented but awaits a hardware test.”

I’d record it more precisely as:

```text
Physical execution: disabled by policy
Software command paths: implemented where applicable
Hardware execution acceptance: [IMPLEMENTED - TEST LATER]
```

That avoids anyone later reading the docs and assuming actual physical motion has already been validated.

### The open gaps make sense

I would keep all five:

```text
G38 - moving runtime ownership to another robot requires backend restart
G39 - Booster alert issue codes are subsystem-level
G40 - Stage 10/11 visual validation missing
G41 - Overview live values still use Booster-shaped telemetry; battery absent
G42 - Stage 12 visual validation missing
```

G38 is especially important. The selector can now change **selection**, but it does not mean the backend has dynamically transferred runtime ownership from Booster to Unitree. Keep those concepts separate.

### Before Stage 13: do the visual check

Your currently running backend is stale, so first stop the old process and restart the current branch locally bound to `127.0.0.1`. Since you already know PID `136660`, use a normal terminal interrupt if it is foreground; if it is genuinely an old detached process, terminate that process explicitly from the shell you manage it from.

Then start the current branch.

Terminal 1:

```bash
cd /home/member1/robot_project/booster_t2

git branch --show-current
git log -3 --oneline
git status --short

cd dashboard/backend

export PYTHONPATH=/home/member1/robot_project/booster_t2/dashboard/backend

python3 -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Terminal 2:

```bash
cd /home/member1/robot_project/booster_t2/dashboard/frontend

npm run dev -- --host 127.0.0.1
```

Then open the Vite URL it prints, typically:

```text
http://localhost:5173
```

For visual acceptance, check at least:

- Overview - dark + light
- Teleop - dark + light
- Settings - dark + light
- top bar + RobotSelector
- ~1366px width
- ~1024px width

For the **new Overview**, specifically verify:

```text
Active robot identity
6 status cards
Attention/issues section
Capabilities
Live values
Subsystems
Command chart
Logs
```

And confirm Unitree visually shows something equivalent to:

```text
Integration Pending
Runtime unavailable/unloaded
Offline
Physical commands disabled
No fake telemetry values
```

### Git/branch situation

One important process detail: these commits are currently on:

```text
feature/stage10-11-runtime-health
```

not your main dashboard-development branch:

```text
feature/shared-dashboard
```

So **do not start Stage 13 on the wrong branch accidentally**.

Once the visual check is acceptable, I recommend bringing the two commits back into `feature/shared-dashboard`:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " INTEGRATE STAGES 10-12 INTO SHARED DASHBOARD"
echo "============================================================"
echo

git status --short

git switch feature/shared-dashboard

git pull --ff-only origin feature/shared-dashboard

git merge --no-ff feature/stage10-11-runtime-health \
  -m "merge stages 10-12 runtime health and overview"

git log -5 --oneline
git status --short

git push origin feature/shared-dashboard

git fetch origin

echo
echo "Local:"
git rev-parse feature/shared-dashboard

echo
echo "Remote:"
git rev-parse origin/feature/shared-dashboard

git status --short
```

Only run that merge after the visual pass.

So my review result is:

```text
Stage 10: PASS
Stage 11: PASS
Stage 12: PASS

Automated validation: PASS
Architecture review: PASS
Physical hardware validation: TEST LATER
Visual validation: PENDING
Ready for Stage 13 after visual check + branch integration
```

Once you show me the screenshots-or confirm the visual check is clean-we can treat G40/G42 as closed and continue with Stage 13.

## Prompt:
10/3/2026, 8:46:36 AM

go on stage 13

## Response:
10/3/2026, 8:46:49 AM · gpt-5-6-thinking

Yes - proceed to **Stage 13 - Teleop Page UI**.

Because Stages 10-12 currently live on `feature/stage10-11-runtime-health`, Stage 13 should start from the branch/commit that actually contains Stage 12 (`601223a`) unless you already merged those commits into `feature/shared-dashboard`.

Use this prompt with Claude/Codex:

**document: Stage 13 - Teleop Page UI**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Stages completed:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend identity and command isolation
- Stage 06 - common backend API model
- Stage 07 - robot adapter framework
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - runtime/connection manager
- Stage 11 - global health/status
- Stage 12 - Overview page

Stage 10-11 commit:

`0aed36c`

Stage 12 commit:

`601223a`

Before changing anything, verify that `HEAD` contains `601223a`.

Do not accidentally start from the older Stage 09-only branch.

Read the current stage documentation, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage02_design_system.md`
- `dashboard/docs/stage03_application_shell.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage11_global_health_status.md`
- `dashboard/docs/stage12_overview_page.md`

Inspect the actual current Teleop implementation before editing it.

Do NOT rebuild the page blindly.

Do NOT start Stage 14.

# STAGE 13

## TELEOP PAGE - UI

The purpose of Stage 13 is to make the Teleop page a clean, robot-neutral operator interface using the runtime, health, capability and robot-selection architecture already built.

Stage 13 is primarily FRONTEND UI work.

It does NOT introduce new physical command execution.

# SUCCESS TARGET

The finished Teleop page should immediately tell the operator:

- which robot is active
- whether Teleop is supported
- whether the robot is connected
- whether runtime is ready
- whether telemetry is fresh
- whether commands are available
- whether execution is MOCK / DRY RUN / PHYSICAL DISABLED / TEST LATER
- what movement controls exist
- what keyboard mapping exists
- current command state
- deadman state
- speed/limit state
- why controls are disabled when unavailable

# CRITICAL SAFETY RULE

Do not enable physical robot motion in Stage 13.

Do not change command authority.

Do not add direct SDK calls.

Do not add ROS publishers.

Do not call Unitree SDK directly.

Do not add LowCmd, direct-joint or direct-motor control.

Existing backend behavior may remain wired where already present, but Stage 13 must not broaden execution scope.

# 1. AUDIT CURRENT TELEOP PAGE

Inspect:

- Teleop page component
- Teleop CSS
- related components
- current API/service calls
- keyboard handlers
- directional controls
- deadman handling
- STOP control
- velocity/speed controls
- camera/video area
- command-status display
- runtime/health hooks
- robot capability data
- active-robot state
- mock/dry-run indicators
- tests

Identify:

- Booster-specific assumptions
- hard-coded robot names
- duplicated status logic
- duplicated styles
- misleading enabled controls
- obsolete layout code
- direct legacy API usage
- functionality that belongs to Stage 14 instead

Do not change behavior until the audit is understood.

# 2. ROBOT-NEUTRAL PAGE HEADER

Use the shared `PageHeader`.

The page should identify Teleop as a function, not as a Booster-specific page.

Do not hard-code:

`Booster T2 Teleop`

Prefer the active robot context already provided by the shared shell/state system.

# 3. TELEOP AVAILABILITY SUMMARY

At the top of the page show a concise availability area using common state.

It should be able to express:

- Available
- Commands disabled
- Runtime unavailable
- Offline
- Connecting
- Degraded
- Stale
- Unsupported
- Integration Pending
- Test Later

Use the shared design-system badges.

Do not create another private Teleop health calculation.

# 4. EXECUTION MODE

Make execution mode obvious.

Possible states include:

- MOCK
- DRY RUN
- PHYSICAL DISABLED
- TEST LATER

If physical commands are disabled, the page must not visually imply that the robot is live-controllable.

# 5. BOOSTER T2 PRESENTATION

Preserve existing Booster Teleop concepts.

Where the current implementation supports them, present:

- forward/backward
- lateral movement
- rotation
- STOP
- deadman
- current velocity/request
- speed limits
- camera context

Do not alter backend command semantics.

Do not change the Stage 10 connection/runtime guard.

When the Booster ROS graph is still being discovered and live robot data already exists, non-STOP commands may currently be rejected by the Stage 10 runtime policy.

Represent that state clearly.

Do not work around that guard from the UI.

# 6. UNITREE R1 PRESENTATION

Unitree must remain honest.

If it is still:

- Integration Pending
- not selectable
- without dashboard command paths
- physical execution disabled

then the Teleop page should NOT display active drive controls as though they work.

Render an informative unavailable/integration-pending state.

Explain concisely that Teleop execution is not currently available.

Do not fabricate controls merely so both robots look identical.

# 7. PRIMARY CONTROL PAD

Normalize the directional-control layout.

Use existing actual supported controls.

Potential movement concepts include:

- Forward
- Backward
- Left
- Right
- Rotate Left
- Rotate Right
- Stop

Do not assume every robot supports the same axes.

Controls should be driven by capability/configuration, not hard-coded vendor assumptions.

# 8. KEYBOARD CONTROL DISPLAY

Inspect the real existing keyboard mappings.

Display the actual keys.

Do not invent mappings.

Clearly show:

- movement keys
- rotation keys
- stop key
- deadman requirement if applicable

If keyboard control is unavailable, its legend should appear disabled or unavailable rather than active.

# 9. KEYBOARD SAFETY

Do not add global key interception that can unexpectedly command the robot while the user is typing elsewhere.

Preserve or improve existing focus rules.

Input/select fields must not accidentally trigger movement commands.

Stage 13 may improve UI-state handling but must not redesign command execution.

# 10. DEADMAN STATE

Provide a clear deadman indicator.

Possible states:

- inactive
- active
- unavailable
- required
- disabled

Do not automatically activate deadman.

Do not bypass it.

Do not change backend lease semantics.

# 11. STOP PRESENTATION

Preserve the existing STOP control if present.

Important:

STOP is a motion stop.

Do not label it `E-STOP` unless it truly represents a hardware/safety emergency stop.

Stage 13 must not redefine STOP behavior.

G29 / command protection remains later work.

# 12. CURRENT COMMAND PANEL

Provide a compact current-command / last-request view.

Use real existing data.

Where available, show:

- linear X
- linear Y
- angular Z
- accepted/rejected state
- execution mode
- age/timestamp
- request id if genuinely useful

Do not invent zeros that could be interpreted as live telemetry when no command data exists.

Use an explicit empty/unavailable state.

# 13. SPEED AND LIMITS PANEL

Show current movement limits clearly.

Use existing configuration/state.

Potential values:

- forward/backward linear limit
- lateral limit
- angular limit

Do not change safety limits merely because the UI slider permits a larger range.

UI controls must be bounded by existing backend/config limits.

If controls are editable but not yet bridged safely, keep them local/display-only or disabled.

Stage 14 owns backend command integration.

# 14. CAMERA / VISUAL CONTEXT

Preserve the existing Teleop visual/camera area.

Normalize its presentation using the design system.

Handle:

- live image
- loading
- unavailable
- offline
- stale
- no source

Do not add new video transport.

Do not implement perception functionality here.

# 15. TELEOP-RELEVANT STATUS

Show only operator-relevant status.

Good examples:

- connection
- runtime
- telemetry freshness
- command availability
- execution mode
- deadman
- current motion

Do not duplicate the entire Overview or Sensors pages.

# 16. WARNING / ISSUE AREA

Use Stage 11 health issues.

Potential messages:

- Commands disabled
- Physical execution disabled
- Runtime unavailable
- Telemetry stale
- Robot offline
- Integration pending
- Deadman inactive
- Backend unavailable

Do not expose raw Python/backend exceptions directly.

# 17. LOADING / ERROR / EMPTY STATES

Handle explicitly:

- backend loading
- no active robot
- selected robot unavailable
- runtime unloaded
- robot offline
- stale telemetry
- capability unsupported
- integration pending
- API failure

No permanent spinner.

No empty blank panels.

No fake robot values.

# 18. USE ONE STATE SOURCE

Reuse existing shared frontend state introduced in Stages 04, 10 and 11.

Do not create a second Teleop-specific global robot store.

Avoid separate polling loops if global health/runtime data already provides the state.

# 19. POLLING / LIVE DATA

Do not redesign streaming.

Stage 40 owns WebSocket live telemetry redesign.

Reuse current data flow.

Do not add aggressive polling just to make Teleop appear more live.

# 20. ROBOT-SPECIFIC CONTENT

Robot-specific values are allowed.

Robot-specific visual architecture is not.

Both robots should use shared:

- layout
- cards
- status badges
- buttons
- warning panels
- typography
- spacing

Do not create a separate Unitree Teleop theme or page.

# 21. COMPONENTS

Create reusable Teleop components only where there is clear value.

Possible components:

- `TeleopAvailability`
- `TeleopControlPad`
- `KeyboardLegend`
- `DeadmanIndicator`
- `CurrentCommandCard`
- `SpeedLimitPanel`

Do not over-componentize trivial markup.

# 22. NO NEW COMMAND EXECUTION

This is critical.

Do not implement Stage 14.

Do not add or modify:

- robot command endpoints
- ROS publishers
- Unitree command invocation
- command managers
- SDK calls
- motion dispatch
- physical enable logic

If an existing control currently sends an existing mock/dry-run command, preserve it without expanding scope.

# 23. NO DANGEROUS UNITREE ACTIONS

Do not expose:

- ZeroTorque
- Damp
- StandToLie
- direct locomotion SDK methods
- arm commands

Stage 13 is Teleop layout work, not Unitree command exposure.

# 24. RESPONSIVE LAYOUT

Validate the Teleop layout conceptually for:

- 1920px
- 1440px
- 1366px
- 1024px

Prioritize desktop/laptop operator use.

Avoid:

- horizontal overflow
- excessively tiny control buttons
- cameras crushing control panels
- top bar overlap

Full responsive cleanup remains Stage 44.

# 25. LIGHT AND DARK THEMES

Use only Stage 02 design tokens.

Check:

- directional controls
- disabled buttons
- STOP
- speed sliders
- keyboard keys
- warning panels
- camera overlays
- current command values
- focus rings

Offline must remain visually different from Error.

# 26. ACCESSIBILITY

Ensure:

- button labels are meaningful
- disabled state uses real HTML semantics where practical
- focus is visible
- controls have accessible labels
- keyboard mappings are understandable without color
- STOP has clear text
- warning/status state uses text plus color

# 27. TESTS

Add focused frontend tests.

At minimum cover:

1. active Booster identity/context
2. Booster Teleop available state
3. Booster mock/dry-run presentation
4. commands disabled
5. connecting state
6. stale state
7. offline state
8. Unitree integration-pending/unavailable presentation
9. Unitree controls not falsely enabled
10. control pad labels
11. actual keyboard mapping
12. deadman indicator
13. STOP is not labelled E-STOP
14. current command display
15. empty command state
16. speed-limit display
17. camera unavailable/loading state
18. physical execution disabled state
19. backend/API error
20. rendering causes no new command call

Do not write tests that require physical robots.

# 28. BACKEND REGRESSION

Even though Stage 13 is frontend-focused, run the full backend suite to ensure nothing is accidentally broken.

No backend changes should normally be required.

If you discover a missing field required for a correct UI, make the smallest robot-neutral API change possible and document it.

# 29. VISUAL VALIDATION

Visual validation is still an outstanding project gap.

If browser or browser automation is available, render Teleop in:

Dark:
- ~1920px
- ~1366px
- ~1024px

Light:
- ~1920px
- ~1366px
- ~1024px

Inspect:

- header
- status summary
- cameras
- control pad
- keyboard legend
- command card
- deadman
- speed controls
- warning states
- footer/low content
- horizontal overflow

Also inspect Stage 12 Overview if convenient because G40/G42 remain open.

If no browser is available, explicitly report:

`Visual validation: NOT PERFORMED`

Do not claim PASS by static inspection alone.

# 30. UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At completion show:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected: empty.

# 31. DOCUMENTATION

Create:

`dashboard/docs/stage13_teleop_ui.md`

Document:

1. Stage goal
2. Previous Teleop implementation
3. Final layout
4. Data/state sources
5. Active robot behavior
6. Booster behavior
7. Unitree behavior
8. availability logic
9. directional controls
10. keyboard controls
11. deadman presentation
12. STOP presentation
13. current command display
14. speed/limits display
15. camera/visual context
16. warnings/issues
17. execution-mode display
18. responsive behavior
19. accessibility
20. visual-validation status
21. remaining gaps
22. Stage 14 entry criteria

Update Stage 01 gap/status tracking only where Stage 13 genuinely changes status.

# 32. TEST / BUILD COMMANDS

Inspect package configuration and use actual project scripts.

Run at minimum:

- frontend full test suite
- `tsc -b`
- production frontend build
- full backend pytest
- architecture guards
- Python static checks currently used by project

Do not install new dependencies unless absolutely necessary.

# 33. PHYSICAL EXECUTION STATUS

At the end explicitly report:

Booster physical Teleop:
`[IMPLEMENTED - TEST LATER]` or the actual current appropriate state

Unitree physical Teleop:
`[IMPLEMENTED - TEST LATER]` or unavailable according to the actual architecture

Do not call either physically validated without hardware testing.

# 34. GIT RULES

Do NOT commit.

Do NOT push.

At completion show:

- current branch
- `git status --short`
- `git diff --stat -M HEAD`
- created files
- modified files
- tests/results
- visual-validation result
- Unitree repository status

Wait for review.

# FINAL REPORT

Return:

1. Stage 13 result: PASS / PARTIAL / FAIL
2. Branch and baseline commit
3. Existing Teleop architecture found
4. Final layout
5. Active robot handling
6. Availability logic
7. Booster behavior
8. Unitree behavior
9. Directional-control UI
10. Keyboard UI
11. Deadman UI
12. STOP presentation
13. Current-command display
14. Speed/limits display
15. Camera/visual context
16. Execution-mode display
17. Warning/error states
18. State ownership/polling
19. Accessibility
20. Responsive behavior
21. Files created
22. Files modified
23. Tests added
24. Frontend tests/results
25. Backend regression results
26. Typecheck/build results
27. Static-check results
28. Visual-validation result
29. Unitree repository status
30. Physical execution status
31. Gaps closed/reduced/opened
32. Remaining gaps
33. Stage 14 readiness
34. Exact `git status --short`
35. `git diff --stat -M HEAD`

Do not start Stage 14.

# SUCCESS CRITERION

Stage 13 is complete when Teleop is a clear robot-neutral operator interface, Booster retains its existing safe behavior, Unitree does not falsely appear controllable, runtime/health/capability state is reused rather than duplicated, no new command execution path is introduced, and the page is ready for Stage 14 backend-bridge work.

After Stage 13, we’ll move to **Stage 14 - Teleop Backend Bridge**, where we connect the UI to the common adapter-backed command path without enabling physical execution prematurely.

## Prompt:
10/3/2026, 9:06:42 AM

Written for: you, reviewing Stage 13. Details are in [stage13_teleop_page.md]\(dashboard/docs/stage13_teleop_page.md).\
\
\# Stage 13 Teleop UI: PASS\
\
The Teleop page now gets its state from the shared health data and works for both robots. It is committed as \`b55ef52\` on a new branch, \`feature/stage13-teleop-ui\`, created from your merge \`655a9ac\` (which contains \`601223a\`); nothing is pushed. There are no backend, endpoint or command-meaning changes, the Unitree project has 0 changes, and Stage 14 is not started.\
\
\*\*Decision for you.\*\* Your brief was cut off at test item 17 ("camera"). I covered items 1–17 and followed the earlier stage pattern for the rest. Your last git answer was "commit when stage done", so I committed at the end of the stage. If you meant that only for Stages 10–12, \`b55ef52\` can be undone with \`git reset --soft HEAD\~1\`.\
\
\*\*Visual check not done.\*\* There is still no browser on this machine, so I didn't look at the page on screen at any width or in either theme.\
\
\*\*What the page now shows.\*\*\
\- \*\*Header:\*\* the title is plain "Teleop", and the subtitle names the active robot.\
\- \*\*Execution badges:\*\* MOCK or DRY RUN, plus TEST LATER where it applies, and PHYSICAL DISABLED always.\
\- \*\*Teleop status bar:\*\* an overall state with the backend's reason (Available, Commands disabled, Runtime unavailable, Offline, Connecting, Degraded, Stale, Unsupported, Integration pending, Test later). Below it: connection, runtime, telemetry freshness, commands (Accepted / STOP only / Not accepted) and deadman.\
\- \*\*Connecting state from Stage 10:\*\* while Booster's ROS graph is still being discovered and robot data is already live, the page shows "Connecting" and "STOP only" with the backend's reason. The movement keys are disabled, and STOP still works.\
\- \*\*Keyboard keys and help:\*\* generated from the real key mapping, so they can't drift from what the keys actually do. Esc and Space are both labelled STOP, and the old "Emergency Stop" wording is gone. A movement axis whose speed limit is zero is shown as "not supported".\
\- \*\*Current command:\*\* splits what the keyboard is requesting from what the robot last reported. With no reported data it says so instead of showing zeros.\
\- \*\*Speed limits:\*\* shown read-only. The cameras still say there is no video source yet.\
\- \*\*Unitree:\*\* integration pending, with a short explanation and no drive controls. The keyboard sends nothing at all for it, not even STOP, since there is nothing to stop.\
\
\*\*Keyboard behaviour (only ever sends less than before).\*\*\
\- \*\*No teleop path:\*\* the keyboard does nothing at all.\
\- \*\*Backend refusing commands:\*\* movement, deadman and execute requests are blocked, but STOP still goes out.\
\- \*\*Earlier quirk fixed:\*\* pressing Z while blocked used to send deadman=true for a moment; it no longer does.\
\- \*\*Unchanged:\*\* the backend lease, the watchdog and all guards.\
\
\*\*Still to do, for later stages.\*\*\
\- G43: the keyboard still uses the old \`/api/teleop/\*\` routes rather than the per-robot ones. Moving it is backend work for Stage 14.\
\- G44: Teleop has no clickable STOP button; Space/Esc only, as before. That's a Stage 43 decision.\
\
\| Check | Result |\
\|---|---|\
\| Frontend tests | \*\*203 passed\*\* (29 new) |\
\| \`tsc -b\` | clean |\
\| Production build | success |\
\| Backend tests | 295 passed (no backend change) |\
\| \`pyflakes\` | clean |\
\| Break checks (code broken on purpose to confirm the tests catch it) | 2 of 2 caught |\
\| Unitree project | 0 changes (HEAD \`c9479a5\`) |\
\| Visual validation | \*\*not performed\*\* |\
\
\*\*Git:\*\*\
\- \`git status --short\`: clean.\
\- \`git diff --stat -M 655a9ac HEAD\`: 24 files changed, 1411 insertions(+), 286 deletions(-).

## Response:
10/3/2026, 9:06:47 AM · gpt-5-6-thinking

I’d accept **Stage 13 as PASS**.

The stage stayed within scope: UI/state presentation changed, backend command semantics did not, Unitree remains non-controllable, and physical execution is still disabled. The reported regression results are strong enough for software acceptance.

On your two decisions:

- **Keep commit `b55ef52`.** Do **not** soft-reset it. Stage 13 is complete, tested, and clean, so having a dedicated commit is exactly what I want.
- The cut-off after test item 17 is fine. You followed the established stage pattern and did not drift into Stage 14.

The new Teleop behavior also looks correct architecturally:

- Blocking movement while Stage 10 reports `connecting` is consistent with the runtime guard.
- Allowing only STOP in that state is appropriate for now.
- Fixing the `Z` deadman quirk is good because it removes an unintended command-side effect.
- Unitree sending **nothing at all**, including no STOP, is correct because there is no Unitree teleop execution path yet.
- Removing the misleading “Emergency Stop” wording is important. Space/Esc are motion STOP, not an E-stop.
- Showing requested command separately from last reported robot command is a better operator model than filling unavailable data with zeros.

I would keep these two gaps exactly as you recorded them:

```text
G43 - Teleop keyboard still uses legacy /api/teleop/* routes.
       Move to robot-scoped command routes in Stage 14.

G44 - No clickable STOP button.
       Leave this for Stage 43 command-protection / operator-control decisions.
```

The validation state is therefore:

```text
Stage 13 software implementation: PASS
Frontend tests:              203 passed
Backend regression:          295 passed
TypeScript:                  PASS
Production build:            PASS
Pyflakes:                    PASS
Unitree repo:                unchanged
Physical execution:          disabled
Visual validation:           PENDING
Stage 14 readiness:          YES
```

One caveat remains the same as Stages 10-12: **do not close the visual-validation gap yet**. Static review plus tests are not a substitute for actually rendering Teleop in dark/light themes and at laptop widths.

For branch hygiene, since `feature/stage13-teleop-ui` starts from merge `655a9ac` and contains Stage 13 commit `b55ef52`, I’d keep it as-is for now. Before Stage 14, either continue from this branch or merge/cherry-pick it into your main shared-dashboard integration branch according to the branch workflow you’ve been using. The important thing is that Stage 14 starts from a commit containing `b55ef52`.

So the current clean sequence is:

```text
655a9ac  merged Stages 10-12 baseline
└── b55ef52  Stage 13 Teleop UI
```

Next is **Stage 14 - Teleop Backend Bridge**. That stage should resolve G43 by moving Teleop onto the explicit robot-scoped adapter-backed command path while still keeping physical execution disabled.

## Prompt:
10/3/2026, 9:09:46 AM

Next is **Stage 14 — Teleop Backend Bridge**

## Response:
10/3/2026, 9:09:49 AM · gpt-5-6-thinking

Yes. Next is **Stage 14 - Teleop Backend Bridge**.

This stage should resolve **G43** by moving Teleop off the legacy `/api/teleop/*` routes onto the explicit **robot-scoped adapter-backed command path**, while still keeping physical execution disabled.

Use this prompt:

**document: Stage 14 - Teleop Backend Bridge**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Completed:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend identity and command isolation
- Stage 06 - common backend API model
- Stage 07 - robot adapter framework
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - runtime/connection manager
- Stage 11 - global health/status
- Stage 12 - Overview page
- Stage 13 - Teleop UI

Stage 13 commit:

`b55ef52`

Stage 13 branch:

`feature/stage13-teleop-ui`

Stage 13 baseline contains merge:

`655a9ac`

Before changing anything:

1. verify current branch/HEAD;
2. verify `HEAD` contains `b55ef52`;
3. inspect the current Stage 13 Teleop code;
4. inspect Stage 06/07/08/10 command-routing architecture;
5. read the current documentation.

Relevant docs include:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage11_global_health_status.md`
- `dashboard/docs/stage12_overview_page.md`
- `dashboard/docs/stage13_teleop_page.md`

Do NOT start Stage 15.

# STAGE 14

## TELEOP BACKEND BRIDGE

The purpose of Stage 14 is to connect the Stage 13 Teleop UI to the common robot-scoped backend command path.

This stage should:

- remove frontend dependence on legacy `/api/teleop/*` routes;
- use explicit robot-scoped routes;
- route requests through RobotRegistry / RobotAdapter;
- preserve existing Booster command semantics;
- keep Unitree Teleop unavailable unless a real adapter command path already exists;
- preserve Stage 10 runtime/connection command guards;
- preserve existing deadman/lease/watchdog semantics;
- preserve STOP behavior;
- keep physical execution disabled.

# PRIMARY TARGET

Resolve:

`G43 - Teleop keyboard still uses legacy /api/teleop/* routes`

The frontend should issue commands against the explicit active robot id, not a hidden/global teleop target.

# CRITICAL SAFETY RULE

Do not enable physical robot motion.

Do not weaken any existing command guard.

Do not bypass:

- runtime state checks
- connection state checks
- command availability
- deadman rules
- lease/watchdog
- adapter boundaries
- Unitree armed/enabled/session checks

Do not add LowCmd, direct joint control, direct motor control, or custom motion control.

# 1. AUDIT EXISTING TELEOP COMMAND FLOW

Trace the full current request path from keyboard/control interaction to robot-specific execution.

Document:

Frontend
→ Teleop service/client
→ API route
→ common command guard
→ adapter/path
→ Booster service/runtime

Also inspect Unitree behavior.

Identify every remaining use of:

`/api/teleop/*`

and classify it as:

- frontend use
- legacy compatibility route
- test-only use
- backend internal use

Do not remove compatibility aliases blindly.

# 2. DEFINE CANONICAL ROBOT-SCOPED ROUTES

Use Stage 06 conventions.

Prefer explicit routes such as:

`POST /api/robots/{robot_id}/teleop/...`

Exact route names should follow existing backend conventions.

Likely command categories include existing equivalents of:

- deadman
- execute/velocity
- stop
- status/readback if applicable

Do not invent a new command vocabulary if the current backend already defines one.

# 3. EXPLICIT ROBOT ID REQUIRED FOR COMMANDS

Commands must target an explicit robot id.

Do not allow:

`active`

as a command target.

Stage 06 already established:

- `active` may be allowed for reads;
- commands to `active` are rejected;
- command requests require an explicit robot identity.

Preserve that rule.

# 4. FRONTEND TELEOP CLIENT

Update the frontend Teleop service/client so every command uses the current explicit `robot_id`.

Do not let the Teleop page resolve the robot independently from the shared active-robot state.

One shared source of robot identity.

# 5. ROBOT SWITCH ISOLATION

Ensure that an in-flight or stale UI state cannot send a command to the wrong robot after selection changes.

Important behavior:

- request created for robot A must remain scoped to robot A;
- switching to robot B must not rewrite an already-built request into B;
- no command may rely only on global `active` server state.

Add tests for this.

# 6. REQUEST IDENTITY

Preserve/request a request id if current Teleop APIs already use one.

If Stage 06 still has request-id echo-only behavior, do not redesign full idempotency unless required.

Do not turn this into a general command transaction framework.

# 7. BOOSTER COMMAND PATH

For Booster, keep the existing application/runtime authority.

Canonical route should eventually reach the same existing Booster Teleop service/path already used before Stage 14.

Do not create a second Booster command implementation.

Preserve:

- deadman behavior
- watchdog
- lease/session behavior
- velocity semantics
- speed clamping
- STOP semantics
- mock/dry-run behavior
- ROS behavior

The bridge changes routing, not robot behavior.

# 8. UNITREE COMMAND PATH

Do not create a fake Unitree Teleop implementation.

If Unitree Teleop remains integration pending, robot-scoped Unitree Teleop commands should return a clear common error such as:

- unsupported
- unavailable
- integration pending

using the existing error envelope.

Do not instantiate R1Robot merely because a Teleop request arrived if the capability is unavailable by policy.

Do not call Unitree SDK directly from common routes.

# 9. ADAPTER OWNERSHIP

Common routes must not import Booster-specific or Unitree-specific command classes.

They should resolve:

robot_id
→ RobotRegistry
→ RobotAdapter
→ robot-specific Teleop path/service

Preserve Stage 07/08 adapter ownership.

# 10. CAPABILITY VALIDATION

Validate Teleop capability before execution.

Use the existing capability model.

Do not make unsupported capability a generic 500.

Return the standard common error model.

# 11. RUNTIME / CONNECTION GUARD

Preserve Stage 10 behavior.

Non-STOP commands should remain rejected when appropriate during:

- switching
- connecting
- reconnecting
- runtime not running
- unavailable
- failed

Do not add another independent guard.

Use the existing guard/lifecycle manager.

# 12. STOP BEHAVIOR

STOP remains special where current policy allows it.

Do not redefine STOP semantics in Stage 14.

Do not call it E-STOP.

Do not solve G44 here.

Do not add a clickable STOP button merely because backend routing changes.

Stage 43 owns broader command-protection/STOP policy.

# 13. DEADMAN

Preserve exact current deadman semantics.

No automatic deadman activation.

No bypass.

No implicit deadman reset on robot switch unless current policy explicitly requires it.

If robot switching requires clearing frontend local deadman state for safety, that is acceptable UI state cleanup, but do not alter backend lease semantics without evidence.

# 14. SPEED LIMITS

Do not change speed values or limits.

Canonical robot-scoped requests must preserve the same limit enforcement already present.

Frontend values remain bounded by existing configuration.

# 15. LEGACY ROUTES

Keep legacy `/api/teleop/*` routes temporarily if compatibility requires them.

If retained:

- mark/document them as deprecated;
- ensure they delegate to the same canonical implementation;
- do not duplicate logic;
- do not let frontend Stage 14 continue using them.

Goal:

Frontend → robot-scoped routes only.

Legacy external compatibility may remain until a later cleanup stage.

# 16. ERROR MODEL

Use the common Stage 06 error envelope.

Examples:

- explicit robot required
- unknown robot
- unsupported capability
- integration pending
- runtime unavailable
- connecting
- commands disabled
- deadman required
- command rejected

Do not expose raw exceptions.

# 17. STATUS CODES

Use existing conventions consistently.

Examples may include:

- 400 for invalid request
- 404 for unknown robot
- 409 for conflicting runtime/state transitions
- 422 for validation where appropriate
- 503 for temporarily unavailable/runtime/connection conditions

Do not arbitrarily change current API semantics.

# 18. TELEOP STATUS READS

If Teleop has read/status endpoints, make them robot-scoped too where appropriate.

Reads may support `active` only if that remains consistent with Stage 06.

Commands must still require explicit ids.

# 19. FRONTEND BEHAVIOR

Stage 13 UI should visually behave the same after migration.

Do not redesign Teleop.

Expected existing presentation remains:

- Teleop status
- execution mode
- current command
- deadman
- keyboard map
- speed limits
- camera unavailable state
- Unitree integration-pending state

Stage 14 is routing/backend bridge work.

# 20. NO DUPLICATE COMMAND PATHS

After migration, there must be exactly one canonical implementation path per Teleop command.

Avoid:

new robot-scoped implementation
+
old legacy implementation
+
Booster direct implementation

Instead:

legacy alias
→ canonical common implementation
→ adapter
→ existing robot-specific Teleop service

# 21. TESTS - BACKEND ROUTING

Add focused backend tests for:

1. explicit Booster robot id accepted;
2. `active` command target rejected;
3. unknown robot rejected;
4. Unitree Teleop unavailable/integration pending;
5. unsupported capability error;
6. Booster route reaches existing Booster Teleop service;
7. runtime guard still blocks movement while connecting;
8. STOP still allowed where current policy allows;
9. switching blocks commands;
10. failed runtime blocks commands;
11. no cross-robot command leakage;
12. robot A request cannot execute on robot B;
13. legacy route delegates to canonical implementation;
14. common route contains no Booster-specific imports;
15. Unitree request does not construct runtime when capability unavailable.

# 22. TESTS - FRONTEND ROUTING

Add frontend tests for:

1. Teleop client sends explicit current robot id;
2. no Stage 13 interaction uses `/api/teleop/*`;
3. Booster movement uses robot-scoped route;
4. deadman uses robot-scoped route;
5. STOP uses robot-scoped route;
6. Unitree unavailable UI sends no Teleop request;
7. robot switch changes future request target;
8. stale event/request cannot silently target newly selected robot;
9. backend rejection still maps to current UI states;
10. keyboard behavior remains unchanged.

# 23. ARCHITECTURE GUARDS

Add/extend static architecture tests so frontend/common backend regressions cannot reintroduce legacy route usage.

Useful guards may include:

- Teleop frontend source does not contain `/api/teleop/`
- common router does not import Booster Teleop implementation directly
- common router does not import Unitree SDK/runtime implementation directly

Do not use brittle checks unnecessarily.

# 24. REGRESSION

Run full:

- backend pytest with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`
- frontend vitest
- `tsc -b`
- production build
- pyflakes
- architecture tests
- Booster integration tests
- Unitree adapter tests
- Stage 10 lifecycle tests
- Stage 11 health tests
- Stage 13 Teleop tests

# 25. BREAK TESTS

Deliberately verify at least these regressions are caught:

- replace robot-scoped frontend URL with legacy `/api/teleop/*`
- allow `active` command target
- route Booster command without adapter boundary
- make Unitree unavailable command instantiate runtime

Restore code after each check.

Report the result.

# 26. VISUAL VALIDATION

Stage 14 should not materially redesign UI.

If browser is available, smoke-check Teleop after route migration.

If browser is unavailable, report:

`Visual validation: NOT PERFORMED`

Do not claim visual PASS.

# 27. DOCUMENTATION

Create:

`dashboard/docs/stage14_teleop_backend_bridge.md`

Document:

1. Stage goal
2. previous Teleop command flow
3. canonical robot-scoped routes
4. explicit robot-id rule
5. frontend client changes
6. adapter routing
7. Booster execution path
8. Unitree unavailable behavior
9. runtime/connection guard
10. STOP behavior
11. deadman behavior
12. speed-limit preservation
13. legacy compatibility routes
14. error/status-code behavior
15. cross-robot isolation
16. tests
17. gaps resolved
18. remaining gaps
19. Stage 15 entry criteria

Update Stage 01 gap/status tracking:

- close G43 if fully resolved;
- keep G44 open;
- add new gaps only if genuinely discovered.

# 28. UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At completion show:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected: empty.

# 29. PHYSICAL EXECUTION

Do not enable physical execution.

Expected final state should remain conceptually:

Booster:
- software Teleop route implemented
- physical execution policy unchanged
- hardware acceptance still later

Unitree:
- Teleop backend bridge unavailable/integration pending unless existing architecture truly supports it
- no new physical execution

# 30. GIT

Do NOT push.

If your current workflow is "commit when stage done", you may create one Stage 14 commit after all tests pass.

Preferred commit message:

`stage 14. migrate teleop to robot-scoped backend bridge`

Before committing show:

- current branch
- `git status --short`
- `git diff --stat -M HEAD`

After committing show:

- commit hash
- `git status --short`
- `git log -3 --oneline`

Do not push.

# FINAL REPORT

Return:

1. Stage 14 result: PASS / PARTIAL / FAIL
2. Branch and starting commit
3. Existing Teleop command flow found
4. Canonical robot-scoped route design
5. Explicit robot-id behavior
6. Frontend Teleop client changes
7. Booster command path
8. Unitree behavior
9. Adapter ownership
10. Runtime/connection guard behavior
11. STOP behavior
12. Deadman behavior
13. Speed-limit behavior
14. Legacy route status
15. Error model/status codes
16. Cross-robot isolation behavior
17. Files created
18. Files modified
19. Backend tests added
20. Frontend tests added
21. Architecture guards added
22. Backend full-suite result
23. Frontend full-suite result
24. Typecheck/build result
25. Static-check result
26. Break-test result
27. Visual-validation result
28. Unitree repository status
29. Physical execution status
30. G43 status
31. G44 status
32. New/remaining gaps
33. Stage 15 readiness
34. Commit hash if committed
35. Exact `git status --short`
36. `git diff --stat -M <starting_commit> HEAD`

Do not start Stage 15.

# SUCCESS CRITERION

Stage 14 is complete when:

- Stage 13 Teleop no longer uses legacy `/api/teleop/*` routes;
- every Teleop command names an explicit robot id;
- commands go through the common adapter-backed backend;
- Booster semantics are unchanged;
- Unitree does not gain fake Teleop capability;
- Stage 10 command guards remain authoritative;
- STOP/deadman/watchdog behavior is preserved;
- cross-robot command leakage is impossible;
- physical execution remains disabled;
- G43 is closed.

After this, the next stage should be **Stage 15 - Motions Page UI**.

## Prompt:
10/3/2026, 9:33:07 AM

Written for (the Stage 14 doc): engineers continuing the staged dashboard.\
\
\# Stage 14 Teleop backend bridge: PASS\
\
The Teleop keyboard and the Navigation STOP button now send every command to \`/api/robots/{robot_id}/teleop/\*\` for the active robot, named explicitly, so G43 is closed. The canonical robot-scoped routes already existed from Stage 06; the frontend just wasn't using them. Committed as \`7309088\` on a new branch, \`feature/stage14-teleop-bridge\`, created from \`b55ef52\`; nothing is pushed and Stage 15 is not started.\
\
Booster command behaviour is unchanged, Unitree teleop is still integration pending, and physical execution stays disabled. Visual validation was \*\*NOT PERFORMED\*\* (no browser), though no component or style changed. Details are in [stage14_teleop_backend_bridge.md]\(dashboard/docs/stage14_teleop_backend_bridge.md).\
\
\*\*Decision for you:\*\* I found one more gap of the same kind (G45). The Motions page still calls the legacy \`/api/motions/\*\` routes, which don't name the robot. I left it for the Motions stage rather than widen Stage 14; say if you'd rather have it fixed now.\
\
1\. \*\*Result:\*\* PASS.\
2\. \*\*Branch:\*\* \`feature/stage14-teleop-bridge\`, starting from \`b55ef52\` (which contains \`655a9ac\`).\
3\. \*\*Flow found:\*\*\
&#x20;  \- Keyboard hook and Navigation STOP → \`api.teleop.\*\` → \`POST /api/teleop/\*\`.\
&#x20;  \- The legacy handler then used the implicit robot: \`services.robots.teleop(feed_robot_id)\`.\
&#x20;  \- From there: registry → \`adapter.availability("teleop")\` → the Booster \`TeleopService\` → target guard plus Stage 10 block → limit check → ROS teleop topics or the mock core.\
&#x20;  \- \*\*Uses of \`/api/teleop/\*\`:\*\*\
&#x20;    \- frontend: \`apiClient.ts\`;\
&#x20;    \- legacy route: \`api/teleop.py\`;\
&#x20;    \- tests: 7 backend test files;\
&#x20;    \- backend internal: none.\
4\. \*\*Routes:\*\* the existing Stage 06 set, with no new command names: \`cmd-vel\`, \`deadman\`, \`execute-request\`, \`stop\`, and \`GET .../teleop/status\`.\
5\. \*\*Explicit robot id:\*\* the backend refuses \`active\` for commands (400 \`EXPLICIT_ROBOT_REQUIRED\`). The new frontend client also refuses it without sending anything.\
6\. \*\*Frontend client:\*\*\
&#x20;  \- \`api.teleop(robotId)\` returns a client bound to that robot.\
&#x20;  \- Both callers take the id from the one shared robot store.\
&#x20;  \- No Teleop page component, style or text changed.\
7\. \*\*Booster:\*\* the route reaches the same \`TeleopService\` instance as before; tests check the instance, the calls and the published messages.\
8\. \*\*Unitree:\*\* all teleop commands get 409 \`ROBOT_INTEGRATION_PENDING\`. The Unitree runtime (\`R1Robot\`) is never built (the test's loader fails on any load), and the Booster path is never used.\
9\. \*\*Adapter ownership:\*\* route modules import nothing robot-specific; a new test checks this.\
10\. \*\*Runtime and connection guard:\*\* unchanged, and no second guard was added.\
&#x20;   \- Switching: everything refused, including STOP.\
&#x20;   \- Runtime FAILED: everything refused.\
&#x20;   \- Connecting: movement refused, STOP passes.\
11\. \*\*STOP:\*\* same high-level STOP as before, never called E-STOP, and no new STOP button.\
12\. \*\*Deadman:\*\* semantics unchanged (300 ms refresh, 1 s backend lease, 500 ms watchdog). On a robot switch the keyboard drops its held state locally and sends nothing to either robot.\
13\. \*\*Speed limits:\*\* no values changed; over-limit requests still get 422 \`COMMAND_REJECTED\`.\
14\. \*\*Legacy routes:\*\* kept and marked deprecated. Each handler is now one line that calls the robot-scoped handler.\
15\. \*\*Error model:\*\* the common Stage 06 body throughout: 400, 404, 409 (integration pending or target mismatch), 501, 503 (retryable runtime or robot unavailable), and 422.\
16\. \*\*Cross-robot isolation:\*\*\
&#x20;   \- A request keeps the robot it was built for.\
&#x20;   \- A request for a robot that is no longer active is refused with 409, never redirected.\
&#x20;   \- A late reply from the old robot doesn't update the new robot's view.\
17\. \*\*Files created:\*\* \`backend/tests/test_teleop_bridge.py\`, \`frontend/src/services/teleopRouting.test.ts\`, \`docs/stage14_teleop_backend_bridge.md\`.\
18\. \*\*Files modified:\*\* \`api/teleop.py\`, \`api/robot_scoped.py\` (docstring only), \`apiClient.ts\`, \`useKeyboardTeleop.ts\`, \`keyboardTeleop.ts\`, \`NavPanels.tsx\`, \`architecture.test.ts\`, \`apiClient.test.ts\`, \`keyboardTeleop.test.ts\`, the Stage 01 doc and the README.\
19\. \*\*Backend tests added:\*\* 21, covering all 15 requested items.\
20\. \*\*Frontend tests added:\*\* 11 (7 routing, 3 keyboard and robot switch, 1 architecture). All 10 requested items are covered at the client and pure-function level, because there is no browser test environment to drive the hook itself.\
21\. \*\*Architecture guards:\*\*\
&#x20;   \- no \`/api/teleop\` or hand-built teleop path anywhere in the frontend;\
&#x20;   \- \`api.teleop\` used only by the keyboard hook and Navigation STOP, both with the shared robot id;\
&#x20;   \- route modules have no Booster or Unitree imports or names;\
&#x20;   \- the legacy module has no command logic of its own.\
22\. \*\*Backend full suite:\*\* 316 passed. The focused set (architecture, Booster, Unitree, Stage 10, Stage 11, bridge) is 109 passed.\
23\. \*\*Frontend full suite:\*\* 214 passed (29 files). The Stage 13 Teleop set is 50 passed.\
24\. \*\*Typecheck and build:\*\* \`tsc -b\` clean, production build OK.\
25\. \*\*Static check:\*\* pyflakes clean.\
26\. \*\*Break checks:\*\* 8 of 8 caught, and the code was restored after each.\
&#x20;   \- legacy URL in the frontend;\
&#x20;   \- \`active\` accepted by the backend;\
&#x20;   \- \`active\` let through by the frontend client;\
&#x20;   \- a command routed around the adapter boundary;\
&#x20;   \- a Booster import in the route module;\
&#x20;   \- a Unitree request building the runtime;\
&#x20;   \- the legacy route keeping its own copy of the command logic;\
&#x20;   \- keyboard commands going to a newly selected robot.\
27\. \*\*Visual validation:\*\* NOT PERFORMED.\
28\. \*\*Unitree repo:\*\* \`git status --short\` is empty; HEAD \`c9479a5\`.\
29\. \*\*Physical execution:\*\* disabled and unchanged.\
30\. \*\*G43:\*\* closed.\
31\. \*\*G44:\*\* open (Stage 43).\
32\. \*\*Gaps:\*\*\
&#x20;   \- New: G45 (Motions page on legacy routes).\
&#x20;   \- Still open: G2/G37 (no Unitree teleop path), G13 (Booster physical execution not bound), G30 (request id is echo-only), G42 (no visual check).\
&#x20;   \- G14 is also open: the Navigation STOP isn't capability-aware, so Unitree refuses it with the backend's reason.\
33\. \*\*Stage 15 readiness:\*\* ready, once you've reviewed this.\
34\. \*\*Commit:\*\* \`7309088\`.\
35\. \*\*\`git status --short\`:\*\* empty.\
36\. \*\*\`git diff --stat -M b55ef52 HEAD\`:\*\* 14 files changed, 803 insertions(+), 58 deletions(-).

## Response:
10/3/2026, 9:33:11 AM · gpt-5-6-thinking

Stage 14 is **PASS**.

The implementation stayed nicely inside scope: the frontend now uses explicit robot-scoped teleop routes, Booster still lands on the same existing TeleopService, Unitree remains integration-pending, and no physical execution or vendor-specific bypass was added.

I would **leave G45 for Stage 15**. Don’t widen Stage 14 now. The Motions page is the natural place to migrate `/api/motions/*` to explicit robot-scoped routes, just like Teleop was handled here.

The important Stage 14 outcomes are:

- G43 is closed.
- Explicit robot identity is enforced on every Teleop command.
- `active` remains invalid for commands.
- Cross-robot late/stale requests cannot silently jump targets.
- Legacy routes are compatibility aliases only.
- STOP/deadman/watchdog semantics remain unchanged.
- Unitree requests return integration-pending without constructing `R1Robot`.
- Stage 10 runtime/connection guards remain authoritative.
- No UI redesign happened, so the lack of visual validation is not a blocker for Stage 14 itself, though the broader visual gap remains open.

I’d keep these gaps as-is:

```text
G44 - clickable STOP button / command-protection decision → Stage 43
G45 - Motions page still uses legacy /api/motions/* → Stage 15
G14 - Navigation STOP is not capability-aware
G2/G37 - Unitree command/teleop path not available
G13 - Booster physical execution binding not accepted
G30 - request_id is still echo-only
G42 - visual validation still pending
```

Your validation numbers are strong:

```text
Backend:          316 passed
Focused backend:  109 passed
Frontend:         214 passed
Stage 13 set:      50 passed
TypeScript:        PASS
Production build:  PASS
Pyflakes:          PASS
Break tests:       8/8 caught
Unitree repo:      unchanged
Physical execution: disabled
```

Keep commit:

```text
7309088
stage 14. migrate teleop to robot-scoped backend bridge
```

No need to undo it.

The next stage should be **Stage 15 - Motions Page UI + robot-scoped Motions route migration**, and I’d deliberately include **G45 closure inside Stage 15** so we don’t repeat this legacy-route debt later.

## Prompt:
10/3/2026, 9:33:38 AM

**Stage 15 — Motions Page UI + robot-scoped Motions route migratio**

## Response:
10/3/2026, 9:33:39 AM · gpt-5-6-thinking

Use this for **Stage 15 - Motions Page UI + robot-scoped Motions route migration**.

**document: Stage 15 - Motions Page UI + Robot-Scoped Motions Route Migration**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Completed stages:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend identity and command isolation
- Stage 06 - common backend API model
- Stage 07 - robot adapter framework
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - runtime/connection manager
- Stage 11 - global health/status
- Stage 12 - Overview page
- Stage 13 - Teleop page UI
- Stage 14 - Teleop backend bridge

Latest Stage 14 commit:

`7309088`

Stage 14 branch:

`feature/stage14-teleop-bridge`

Stage 14 starts from:

`b55ef52`

Before changing anything:

1. verify current branch and HEAD;
2. verify `HEAD` contains `7309088`;
3. inspect the existing Motions page and motion backend;
4. trace all current `/api/motions/*` use;
5. read the current stage documentation;
6. do not start Stage 16.

Relevant docs include:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage11_global_health_status.md`
- `dashboard/docs/stage12_overview_page.md`
- `dashboard/docs/stage13_teleop_page.md`
- `dashboard/docs/stage14_teleop_backend_bridge.md`

# STAGE 15

## MOTIONS PAGE UI + ROBOT-SCOPED MOTIONS ROUTE MIGRATION

The goals are:

1. finish the Motions page as a robot-neutral operator interface;
2. close G45 by removing frontend dependence on legacy `/api/motions/*` routes;
3. move motion reads/actions to explicit robot-scoped routes;
4. preserve Booster behavior;
5. keep Unitree honest and integration-pending where unsupported;
6. keep physical execution disabled;
7. do not implement new robot motion capabilities.

# CRITICAL SAFETY RULE

Do not create:

- custom motion controllers;
- gait controllers;
- balance controllers;
- direct joint commands;
- direct motor commands;
- LowCmd;
- vendor SDK calls from common frontend/backend;
- any new physical execution path.

The dashboard may expose only already-existing high-level motion/action capabilities through the existing robot application/runtime authority.

# 1. AUDIT CURRENT MOTIONS FLOW

Trace the full current flow.

Frontend:
→ Motions page
→ motion API/service
→ `/api/motions/*`
→ backend motion handler
→ robot-specific motion service
→ existing Booster runtime/application

Also inspect any Unitree motion path.

Find every use of:

`/api/motions/`

Classify each as:

- frontend use;
- legacy compatibility route;
- tests;
- backend internal use.

Document what already exists before changing it.

# 2. CLOSE G45

G45:

`Motions page still uses legacy /api/motions/* routes.`

The Stage 15 frontend must stop using legacy motion routes.

Use explicit robot-scoped routes.

Canonical form should follow Stage 06 conventions, such as:

`/api/robots/{robot_id}/motions/...`

Use the actual existing route names already present in the backend.

Do not invent unnecessary APIs.

# 3. EXPLICIT ROBOT ID

Every motion command/action must name an explicit robot id.

Do not permit:

`active`

as a command target.

Reads may support `active` only if current Stage 06 rules allow it.

Commands must remain explicit.

# 4. ROBOT-SCOPED MOTIONS CLIENT

Update the frontend motion service/client so the active robot id is captured explicitly.

Preferred pattern conceptually:

`api.motions(robotId)`

similar to Stage 14 Teleop.

Do not duplicate active-robot state.

Use the one shared robot store/context.

# 5. REQUEST TARGET IS IMMUTABLE

A motion request built for robot A must stay scoped to robot A.

If the user switches to robot B:

- future actions use B;
- already-created A requests stay A;
- no stale callback may silently update B's motion state;
- old results must not leak into the new robot view.

Add tests.

# 6. PAGE HEADER

The Motions page title should remain generic:

`Motions`

Use the shared PageHeader.

Show the active robot in the subtitle/context.

Do not hard-code Booster T2.

# 7. MOTION AVAILABILITY

Use the shared capability, runtime and health models.

The page must distinguish:

- available;
- commands disabled;
- runtime unavailable;
- offline;
- connecting;
- degraded;
- stale;
- unsupported;
- integration pending;
- test later.

Do not calculate another private health model.

# 8. MOTION CATALOG

Display only motions/actions reported by the robot-specific adapter/service.

Do not invent common motions.

Do not assume Booster and Unitree have identical catalogs.

Motion entries may contain, where available:

- id;
- display name;
- category;
- description;
- availability;
- execution mode;
- requirements;
- status.

Use actual existing metadata.

# 9. BOOSTER T2 MOTIONS

Preserve current Booster motion behavior.

Do not change existing motion meaning.

If current Booster supports high-level motion actions, keep the same execution path.

Do not introduce direct low-level motion control.

Preserve:

- existing action validation;
- execution guards;
- mock/dry-run behavior;
- existing runtime/application authority.

# 10. UNITREE R1 MOTIONS

Do not fake Unitree support.

Inspect the current Unitree adapter/runtime.

If high-level Unitree actions are not yet exposed through the dashboard adapter, show:

- integration pending;
- unsupported/unavailable;
- test later;

as appropriate.

Do not expose SDK functions directly from common UI.

Do not construct R1Robot merely to list unsupported motions.

# 11. NO MOTION PARITY ASSUMPTION

Do not force both robots into the same action list.

Example:

If Booster supports:
- stand;
- walk preset;
- gesture A;

and Unitree supports some different future set, the UI should derive that from the adapter/capability model.

Shared page architecture, robot-specific catalog.

# 12. MOTION CARDS / LIST

Normalize the visual layout.

Each motion item should clearly show:

- name;
- category;
- availability;
- execution state;
- action trigger where allowed;
- why it is disabled where not allowed.

Avoid large marketing-style cards.

Prefer operator clarity.

# 13. MOTION EXECUTION UI

Existing motion actions may remain callable through existing safe software paths.

Stage 15 may migrate routing but must not broaden execution.

If physical execution is disabled, the page must show that clearly.

Button states must reflect real backend command availability.

# 14. EXECUTION MODE

Show:

- MOCK;
- DRY RUN;
- PHYSICAL DISABLED;
- TEST LATER;

where applicable.

Do not make a motion button look physically live if execution is disabled.

# 15. CURRENT / LAST MOTION STATE

If current backend data supports it, show:

- active motion;
- last requested motion;
- accepted/rejected;
- status;
- timestamp/age;
- request id if useful.

Do not fabricate state.

If no data exists, say so.

# 16. MOTION CATEGORIES

If existing motion catalog supports categories, preserve them.

Examples may include:

- locomotion;
- posture;
- gesture;
- upper-body;
- utility.

Do not create arbitrary categories if current backend metadata doesn't support them.

# 17. SEARCH / FILTER

If existing page already has filtering/search, preserve and normalize it.

Do not add excessive UI unless useful.

Optional filters may include:

- category;
- available only;
- supported;
- mock/test.

Do not let filtering change execution permissions.

# 18. DANGEROUS ACTION LABELING

If any high-level action has significant safety implications, label it accurately.

Do not relabel normal motion stop as emergency stop.

Do not create E-STOP functionality here.

# 19. COMMAND GUARDS

Use the existing common guard from Stage 10.

Do not add a second guard.

Motion execution should remain blocked during relevant states such as:

- switching;
- runtime failed;
- unavailable;
- commands disabled;
- integration pending.

Use existing error semantics.

# 20. LEGACY MOTIONS ROUTES

Keep `/api/motions/*` only if compatibility requires them.

If retained:

- mark/document deprecated;
- make them delegate to canonical robot-scoped handlers;
- keep no independent command logic;
- frontend must no longer use them.

# 21. COMMON ADAPTER BOUNDARY

Common routes must not import:

- Booster motion implementation classes;
- Unitree SDK classes;
- robot-specific runtime internals.

Canonical path should be:

robot_id
→ registry
→ adapter
→ motion path/service
→ existing robot-specific authority

# 22. UNITREE RUNTIME LAZINESS

A Unitree motion catalog or unsupported-state read should not build `R1Robot` unless actual adapter behavior requires it.

Integration-pending should remain cheap and metadata-only.

Add tests.

# 23. ERROR MODEL

Use the common Stage 06 error envelope.

Expected classes may include:

- explicit robot required;
- unknown robot;
- unsupported capability;
- integration pending;
- runtime unavailable;
- commands disabled;
- command rejected;
- invalid motion id.

Do not expose raw exceptions.

# 24. STATUS CODES

Preserve project conventions.

Do not arbitrarily change working semantics.

Examples:

- 400 invalid/explicit-id issue;
- 404 unknown robot or motion;
- 409 state/target/integration conflict;
- 422 validation or command rejection;
- 501 unsupported;
- 503 temporarily unavailable.

# 25. CROSS-ROBOT ISOLATION

Add strong tests ensuring:

- Booster motion request cannot execute on Unitree;
- Unitree motion request cannot execute Booster path;
- stale Booster result does not update Unitree page;
- robot switch changes future request target only;
- no use of implicit active robot for motion commands.

# 26. FRONTEND PAGE STATE

Reuse existing:

- active robot store;
- health store;
- runtime status;
- capability map;
- common API client.

Do not create a new global Motions store unless current architecture genuinely requires one.

# 27. POLLING / STREAMING

Do not redesign live streaming.

Stage 40 owns WebSocket redesign.

Reuse existing refresh mechanisms.

# 28. EMPTY / ERROR STATES

Handle:

- no active robot;
- loading;
- backend unavailable;
- motions unsupported;
- runtime unavailable;
- integration pending;
- no catalog;
- no action history;
- command rejected.

No blank page.

No infinite spinner.

No fake actions.

# 29. ACCESSIBILITY

Ensure:

- motion buttons have accessible names;
- disabled actions are semantically disabled;
- reason for disabled state is visible;
- keyboard focus is visible;
- state is not conveyed by color only.

# 30. RESPONSIVE LAYOUT

Validate conceptually at:

- 1920px;
- 1440px;
- 1366px;
- 1024px.

Avoid horizontal overflow.

Do not perform full Stage 44 responsive cleanup.

# 31. LIGHT / DARK THEMES

Use Stage 02 design tokens.

Check:

- motion cards;
- status badges;
- disabled buttons;
- warnings;
- selected filters;
- current motion panel.

# 32. BACKEND TESTS

Add tests for at least:

1. explicit Booster robot id accepted;
2. `active` rejected for motion commands;
3. unknown robot rejected;
4. Booster catalog returned through adapter;
5. Booster motion execution reaches existing service;
6. Unitree integration pending;
7. Unitree unsupported request does not construct runtime;
8. runtime guard blocks execution where required;
9. no cross-robot command leakage;
10. legacy route delegates to canonical handler;
11. canonical route contains no robot-specific imports;
12. invalid motion id handled consistently.

# 33. FRONTEND TESTS

Add tests for at least:

1. explicit robot id in motion requests;
2. no `/api/motions/*` use in frontend;
3. Booster catalog rendering;
4. Booster available motion state;
5. physical-disabled state;
6. commands-disabled state;
7. Unitree integration-pending state;
8. no fake Unitree motion actions;
9. robot switch updates future request target;
10. stale old-robot response ignored;
11. empty catalog;
12. API error;
13. motion status display;
14. disabled reason display.

# 34. ARCHITECTURE GUARDS

Add or extend guards so regressions cannot reintroduce:

- `/api/motions/*` frontend usage;
- direct Booster imports in common motion routes;
- direct Unitree imports in common motion routes;
- duplicate legacy command logic.

Keep guards robust and not overly brittle.

# 35. BREAK TESTS

Deliberately verify tests catch at least:

- frontend changed back to `/api/motions/*`;
- `active` accepted for a motion command;
- common route bypasses adapter;
- Unitree unsupported request constructs runtime;
- stale robot A response updates robot B.

Restore code after each.

# 36. FULL REGRESSION

Run:

- full backend pytest with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`;
- focused motion tests;
- adapter tests;
- Booster integration tests;
- Unitree tests;
- Stage 10 runtime tests;
- Stage 11 health tests;
- Stage 14 Teleop bridge tests;
- full frontend vitest;
- `tsc -b`;
- production build;
- pyflakes;
- architecture guards.

# 37. VISUAL VALIDATION

If browser automation is available, render Motions in:

Dark:
- 1920px;
- 1366px;
- 1024px.

Light:
- 1920px;
- 1366px;
- 1024px.

Check:

- header;
- availability summary;
- catalog layout;
- disabled states;
- execution mode;
- current-motion state;
- warnings;
- no overflow.

If no browser exists, explicitly report:

`Visual validation: NOT PERFORMED`

Do not claim PASS from static inspection.

# 38. G45

Close G45 only if:

- no frontend source uses `/api/motions/*`;
- all motion commands use explicit robot ids;
- legacy aliases have no independent command logic.

# 39. G44 / TELEOP

Do not work on G44.

Stage 15 is Motions only.

# 40. PHYSICAL EXECUTION

Do not enable physical execution.

Report separately:

Booster motion software path:
- implemented / current state

Booster physical motion:
- disabled / `[IMPLEMENTED - TEST LATER]` as appropriate

Unitree motion software path:
- integration pending / current actual state

Unitree physical motion:
- not accepted / test later

# 41. DOCUMENTATION

Create:

`dashboard/docs/stage15_motions_page.md`

Document:

1. stage goal;
2. previous Motions architecture;
3. legacy route audit;
4. canonical robot-scoped routes;
5. explicit robot identity;
6. final page layout;
7. motion catalog model;
8. Booster behavior;
9. Unitree behavior;
10. execution mode;
11. command guard behavior;
12. cross-robot isolation;
13. legacy route compatibility;
14. errors/status codes;
15. accessibility;
16. responsive behavior;
17. visual-validation result;
18. tests;
19. G45 status;
20. remaining gaps;
21. Stage 16 entry criteria.

Update Stage 01 gap tracking accordingly.

# 42. UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At completion show:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected: empty.

# 43. GIT

Do NOT push.

If stage passes, one Stage 15 commit is allowed.

Preferred commit message:

`stage 15. migrate motions to robot-scoped page and routes`

Before commit show:

- branch;
- `git status --short`;
- `git diff --stat -M HEAD`.

After commit show:

- commit hash;
- final `git status --short`;
- `git log -3 --oneline`.

# FINAL REPORT

Return:

1. Stage 15 result: PASS / PARTIAL / FAIL
2. branch and starting commit
3. existing Motions architecture
4. legacy route audit
5. robot-scoped route design
6. explicit robot-id behavior
7. final page layout
8. catalog model
9. Booster behavior
10. Unitree behavior
11. execution mode behavior
12. current/last motion state
13. runtime/command guard behavior
14. legacy route status
15. error/status-code behavior
16. cross-robot isolation
17. files created
18. files modified
19. backend tests added
20. frontend tests added
21. architecture guards
22. backend test results
23. frontend test results
24. typecheck/build results
25. static-check result
26. break-test result
27. visual-validation result
28. Unitree repository status
29. physical execution status
30. G45 status
31. remaining gaps
32. Stage 16 readiness
33. commit hash if committed
34. exact `git status --short`
35. `git diff --stat -M <starting_commit> HEAD`

Do not start Stage 16.

# SUCCESS CRITERION

Stage 15 is complete when:

- the Motions page is robot-neutral;
- frontend no longer uses legacy `/api/motions/*`;
- every motion command uses explicit robot identity;
- motion requests flow through the adapter-backed common backend;
- Booster behavior is preserved;
- Unitree gains no fake motion capability;
- physical execution remains disabled;
- cross-robot leakage is prevented;
- G45 is closed.

After Stage 15, we’ll move to **Stage 16 - Motion Execution / Motion Backend Integration**.

## Prompt:
10/3/2026, 10:05:05 AM

Written for (the Stage 15 doc): engineers continuing the staged dashboard.\
\
\# Stage 15 Motions page and robot-scoped routes: PASS\
\
The Motions page now works for both robots, and every motion read and dry-run request names its robot through \`/api/robots/{robot_id}/motions/\*\`, so G45 is closed. Committed as \`a493f46\` on a new branch, \`feature/stage15-motions-page\`, created from \`7309088\`; nothing is pushed and Stage 16 is not started.\
\
Booster motion behaviour is unchanged, Unitree gains no fake actions, nothing executes, and physical execution stays disabled. Visual validation was \*\*NOT PERFORMED\*\* (no browser). That matters more here than in Stage 14, because this stage did change the page's layout, components and CSS. Details are in [stage15_motions_page.md]\(dashboard/docs/stage15_motions_page.md).\
\
\*\*Changes to earlier stages' code, for your review:\*\*\
\- \*\*Shared availability:\*\* I made the Stage 13 Teleop availability mapping and summary bar shared, so Motions doesn't compute a second health model. Teleop's output is unchanged and its tests pass; the only visible difference is the MOCK and DRY RUN badge tooltip wording.\
\- \*\*Thumbnail crash fixed:\*\* the new tests found that the card thumbnail code crashed on any category outside the Booster list. It now shows no picture, and Booster pose pictures are used only for the Booster catalog.\
\
1\. \*\*Result:\*\* PASS.\
2\. \*\*Branch:\*\* \`feature/stage15-motions-page\`, starting from \`7309088\`.\
3\. \*\*Existing architecture:\*\*\
&#x20;  \- \*\*Request path:\*\* \`useMotions\` (used by both the Motions and Manipulation pages) → \`api.motions.\*\` → legacy \`/api/motions/\*\` with the implicit robot → registry → adapter → Booster \`MotionService\` → dry-run checks. There is no execution path.\
&#x20;  \- \*\*Page:\*\* it was Booster-specific (subtitle, robot pictures, default tab, "on T2" wording, and an "Execute" button that only ever did a dry run).\
&#x20;  \- \*\*Unitree:\*\* motions are integration pending, and the dashboard has no Unitree motion path.\
4\. \*\*Legacy route audit:\*\*\
&#x20;  \- frontend: \`apiClient.ts\`;\
&#x20;  \- legacy route: \`api/motions.py\` (3 routes);\
&#x20;  \- tests: 7 backend test files;\
&#x20;  \- backend internal: none.\
5\. \*\*Routes:\*\* the existing Stage 06 set: \`GET .../motions/catalog\`, \`GET .../motions/log\`, \`POST .../motions/{action_id}/request\`.\
6\. \*\*Explicit robot id:\*\* the backend refuses \`active\` for requests (400). The new \`api.motions(robotId)\` client refuses \`active\` even for reads, without sending anything. The hook takes the robot from the shared robot store and requests nothing for a robot without a motions path.\
7\. \*\*Page layout:\*\*\
&#x20;  \- \*\*Header:\*\* title "Motions", a subtitle naming the robot, and badges MOCK / DRY RUN / TEST LATER / PHYSICAL DISABLED.\
&#x20;  \- \*\*Availability bar:\*\* state and reason, then connection, runtime, telemetry, requests and execution.\
&#x20;  \- \*\*Below it\*\*, one of:\
&#x20;    \- loading or error;\
&#x20;    \- "Motions are not available for \<robot>";\
&#x20;    \- the grid: robot model (only for a robot with model images), catalog, Execution Control, Action Log.\
8\. \*\*Catalog:\*\*\
&#x20;  \- Only what the robot's catalog reports, with no common motion list.\
&#x20;  \- Tabs come from the catalog's own categories, tested with a made-up second robot's catalog.\
&#x20;  \- The "show only available" filter changes the view only, never what can be requested.\
9\. \*\*Booster:\*\* same service, checks, records and errors. The card button now says "Dry run" (it never did anything else) and shows a visible reason when disabled.\
10\. \*\*Unitree:\*\* integration pending, with no catalog, actions, buttons or requests. The backend answers 409, and the Unitree runtime (\`R1Robot\`) is never built (tested).\
11\. \*\*Execution mode:\*\*\
&#x20;   \- header badges from the backend;\
&#x20;   \- "Dry run only" with the backend's own explanation;\
&#x20;   \- Execute Request shown disabled;\
&#x20;   \- Stop Action disabled ("Nothing is executing"), never called E-STOP;\
&#x20;   \- hazards labelled in text.\
12\. \*\*Current and last motion:\*\* active motion is shown as "NONE", which follows from there being no execution path. The last request shows its result, time, request number and checks, with explicit empty states when there is none.\
13\. \*\*Guards:\*\* existing ones only. Motion requests are refused while switching, while the runtime is FAILED or not running, and while connecting (motion requests get no STOP exemption). Reads are never blocked. Dry run buttons are disabled with the backend's reason.\
14\. \*\*Legacy routes:\*\* kept and deprecated; each is one line that calls the canonical handler.\
15\. \*\*Error model:\*\* unchanged codes in the common body: 400, 404 (robot or motion), 409 (integration pending, target mismatch, execute mode), 501, 503, and 422.\
16\. \*\*Cross-robot isolation:\*\*\
&#x20;   \- A request keeps the robot it was built for.\
&#x20;   \- A request for a robot that is no longer active is refused with 409, never redirected.\
&#x20;   \- A late catalog, log, result or error from the previous robot is dropped.\
&#x20;   \- A robot switch clears the old data and refetches.\
17\. \*\*Files created:\*\*\
&#x20;   \- backend: \`tests/test_motions_bridge.py\`;\
&#x20;   \- frontend: \`components/AvailabilitySummary.tsx\`, \`services/robotMotions.ts\`, \`services/motionsRouting.test.ts\`, \`utils/capabilityAvailability.ts\`;\
&#x20;   \- docs: \`docs/stage15_motions_page.md\`.\
18\. \*\*Files modified:\*\*\
&#x20;   \- backend: \`api/motions.py\`, \`api/robot_scoped.py\` (docstring), \`tests/conftest.py\` (shared two-robot fixture), \`test_teleop_bridge.py\`;\
&#x20;   \- frontend: \`MotionsPage.tsx\` and its test, the 5 motions components, \`TeleopAvailability.tsx\`, \`useMotions.ts\`, \`apiClient.ts\`, \`teleopAvailability.ts\`, \`motionPoses.ts\`, \`robotMedia.ts\`, \`architecture.test.ts\`;\
&#x20;   \- styles: \`components.css\`, \`motions.css\`, \`teleop.css\`;\
&#x20;   \- docs: the Stage 01 doc and the README.\
19\. \*\*Backend tests added:\*\* 16, covering all 12 requested items.\
20\. \*\*Frontend tests added:\*\* 24 net. The Motions page test went from 7 to 20, routing has 10, and the architecture guard 1. All 14 requested items are covered.\
21\. \*\*Architecture guards:\*\*\
&#x20;   \- no \`/api/motions\` or hand-built motion paths anywhere in the frontend;\
&#x20;   \- \`api.motions\` used only in \`useMotions\`, bound to the shared robot id;\
&#x20;   \- route modules have no Booster or Unitree names;\
&#x20;   \- the legacy modules only delegate.\
22\. \*\*Backend:\*\* 332 passed; the focused set is 157 passed.\
23\. \*\*Frontend:\*\* 238 passed (30 files).\
24\. \*\*Typecheck and build:\*\* \`tsc -b\` clean, build OK.\
25\. \*\*Static check:\*\* pyflakes clean.\
26\. \*\*Break checks:\*\* 9 of 9 caught, and the code was restored after each.\
&#x20;   \- All 5 that you asked for are caught: legacy URL in the frontend, \`active\` accepted, adapter bypass, Unitree runtime built, and a stale result updating the new robot's view.\
&#x20;   \- I added 4 more, and one of them was \*\*not\*\* caught at first: a change inside the hook so that a robot without a motions path still made requests. I moved that rule into a small pure function with its own test, and it is caught now. The hook's wiring itself still isn't run in tests, because there is no DOM test environment.\
27\. \*\*Visual validation:\*\* NOT PERFORMED.\
28\. \*\*Unitree repo:\*\* \`git status --short\` is empty; HEAD \`c9479a5\`.\
29\. \*\*Physical execution:\*\*\
&#x20;   \- Booster software path: catalog and dry-run validation, no execution path.\
&#x20;   \- Booster physical motion: disabled.\
&#x20;   \- Unitree software path: integration pending.\
&#x20;   \- Unitree physical motion: not accepted.\
30\. \*\*G45:\*\* closed.\
31\. \*\*Gaps:\*\*\
&#x20;   \- New: G46. The shared motion model is Booster-shaped (\`T2Support\`, \`sdk_call\`, \`section\`) and has no active-motion state.\
&#x20;   \- Still open:\
&#x20;     \- G2/G17/G37: no Unitree motion path;\
&#x20;     \- G13: no Booster execution path;\
&#x20;     \- G6/G41: Booster-shaped joint summary;\
&#x20;     \- G30: request id is echo-only;\
&#x20;     \- G42: no visual check;\
&#x20;     \- G44: untouched.\
32\. \*\*Stage 16 readiness:\*\* ready, once you've reviewed this. A browser check of the Motions page is the main open item.\
33\. \*\*Commit:\*\* \`a493f46\`.\
34\. \*\*\`git status --short\`:\*\* empty.\
35\. \*\*\`git diff --stat -M 7309088 HEAD\`:\*\* 29 files changed, 1660 insertions(+), 447 deletions(-).

## Response:
10/3/2026, 10:05:12 AM · gpt-5-6-thinking

Stage 15 is **PASS**.

The stage stayed within scope and, importantly, closed **G45** cleanly without sneaking in motion execution work. I would keep commit `a493f46` exactly as-is.

The strongest parts of the implementation are:

- frontend motion reads and dry-run requests now use explicit `/api/robots/{robot_id}/motions/*` routes;
- `active` is rejected for motion commands;
- stale responses from a previous robot are dropped instead of updating the new robot;
- Unitree remains integration-pending and does not construct `R1Robot`;
- Booster still reaches the same existing dry-run validation path;
- legacy motion routes remain compatibility aliases only;
- the page no longer pretends the old “Execute” button executes anything;
- shared availability logic was reused instead of creating a second Motions-specific health model.

I also approve the thumbnail fix. A shared motions UI should never crash just because another robot reports a category outside Booster's known list. Restricting Booster pose imagery to Booster catalogs is the right boundary.

### G46 should stay open

The new gap is legitimate:

```text
G46 - shared motion schema is still Booster-shaped:
      T2Support
      sdk_call
      section
      no active-motion state
```

Do not try to fix that retroactively in Stage 15.

That is exactly the kind of schema problem Stage 16 should address while implementing the actual common motion execution contract.

### Current motion state wording

For now this is acceptable:

```text
Active motion: NONE
```

because there is genuinely no execution path yet.

But once Stage 16 adds execution, don't infer active state merely from the last request. We will need a real lifecycle such as:

```text
idle
requesting
accepted
running
completed
failed
cancelled
```

only to the extent the underlying robot runtime can truthfully provide it.

### Physical state remains correct

Keep this distinction:

```text
Booster
  catalog: implemented
  validation/dry-run: implemented
  physical motion execution: disabled

Unitree
  dashboard motion path: integration pending
  physical execution: unavailable / test later
```

That is more precise than saying motions are generally “implemented.”

### Validation status

Your Stage 15 software acceptance looks solid:

```text
Backend:           332 passed
Focused backend:   157 passed
Frontend:          238 passed
TypeScript:        PASS
Production build:  PASS
Pyflakes:          PASS
Break tests:       9 / 9 caught
Unitree repo:       unchanged
G45:                CLOSED
Visual validation: PENDING
```

The browser gap matters more here because Stage 15 changed layout and CSS, so keep **G42 open**.

### Remaining gaps I agree with

```text
G2/G17/G37
No Unitree motion path yet.

G13
No Booster execution path.

G6/G41
Shared telemetry/joint summary still Booster-shaped.

G30
request_id is echo-only.

G42
Visual validation not performed.

G44
Clickable STOP / command-protection work untouched.

G46
Motion schema remains Booster-shaped and lacks active-motion state.
```

### Git

Keep:

```text
feature/stage15-motions-page
a493f46
```

No reset needed.

So the review result is:

```text
Stage 15 implementation: PASS
G45:                  CLOSED
Motion execution:     NOT STARTED
Physical execution:   DISABLED
Visual acceptance:    PENDING
Stage 16 readiness:   YES
```

The next stage should be **Stage 16 - Motion Execution / Common Motion Backend Integration**. This is where I would explicitly tackle **G13** and **G46**, while still keeping physical execution disabled until the later hardware-acceptance stages.

## Prompt:
10/3/2026, 10:11:38 AM

Stage 16 — Motion Execution / Common Motion Backend Integratio

## Response:
10/3/2026, 10:11:42 AM · gpt-5-6-thinking

Use this prompt for **Stage 16 - Motion Execution / Common Motion Backend Integration**.

**document: Stage 16 - Motion Execution / Common Motion Backend Integration**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Completed stages:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend identity and command isolation
- Stage 06 - common backend API model
- Stage 07 - robot adapter framework
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - runtime/connection manager
- Stage 11 - global health/status
- Stage 12 - Overview page
- Stage 13 - Teleop page UI
- Stage 14 - Teleop backend bridge
- Stage 15 - Motions page + robot-scoped routes

Latest Stage 15 commit:

`a493f46`

Stage 15 branch:

`feature/stage15-motions-page`

Before changing anything:

1. verify current branch and HEAD;
2. verify `HEAD` contains `a493f46`;
3. read Stage 15 motion-page documentation;
4. inspect the existing Booster motion service and validation path;
5. inspect the Unitree R1 high-level command architecture;
6. inspect Stage 10 runtime guards;
7. inspect Stage 06/07 adapter contracts;
8. inspect current motion schemas;
9. do not start Stage 17.

Relevant docs include:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage06_common_backend_api.md`
- `dashboard/docs/stage07_robot_adapter_framework.md`
- `dashboard/docs/stage08_booster_t2_adapter_integration.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage11_global_health_status.md`
- `dashboard/docs/stage15_motions_page.md`

# STAGE 16

## MOTION EXECUTION / COMMON MOTION BACKEND INTEGRATION

The goals are:

1. define a robot-neutral motion execution contract;
2. resolve the Booster-shaped shared motion schema problem;
3. connect Booster high-level motion execution through the existing application/runtime authority;
4. expose truthful motion lifecycle state;
5. preserve explicit robot identity;
6. preserve all Stage 10 runtime/connection guards;
7. keep Unitree motion execution integration-pending unless an existing safe high-level path is already present and can be integrated without bypassing the existing Unitree command authority;
8. keep physical execution disabled by policy.

# IMPORTANT SCOPE

Stage 16 adds common software execution plumbing.

It does NOT mean hardware execution is accepted.

Physical hardware acceptance remains later.

Do not interpret "execution" as permission to activate real robot motion.

# TARGET ARCHITECTURE

Browser
→ robot-scoped common motions API
→ common motion execution service
→ RobotRegistry
→ RobotAdapter
→ robot-specific motion execution path
→ existing robot application/runtime authority
→ vendor high-level SDK/controller

No frontend vendor knowledge.

No common-backend vendor SDK imports.

No duplicate robot command authority.

# CRITICAL SAFETY RULE

Do not add:

- LowCmd;
- direct motor commands;
- direct joint commands;
- custom gait control;
- custom balance control;
- custom motion controller;
- vendor SDK calls from common code;
- hidden physical-enable switches.

Do not weaken existing guards.

# GAPS TARGETED

Primary gaps:

`G13 - Booster has no common dashboard execution path`

`G46 - shared motion model is Booster-shaped and has no real active-motion lifecycle`

Also reduce where practical:

`G30 - request id is echo-only`

Do not force G30 closed if proper idempotency needs a later dedicated stage.

# 1. AUDIT EXISTING BOOSTER MOTION AUTHORITY

Trace exactly how Booster high-level motion execution currently works outside the dashboard.

Identify:

- existing high-level motion/action API;
- existing validation layer;
- current command authority;
- motion/action identifiers;
- execution request structure;
- status/result structure;
- cancel/stop capabilities;
- whether execution is synchronous or asynchronous;
- whether active motion can be queried truthfully;
- what mock/dry-run execution means;
- what physical execution gate exists.

Do not create a second Booster execution system.

# 2. AUDIT UNITREE MOTION AUTHORITY

Inspect the existing Unitree R1 project and Stage 09 runtime contract.

Known authority:

`R1Robot.command`
→ `R1CommandManager.execute()`

Confirm current supported high-level actions and current enabled/armed/session requirements.

Do not modify the Unitree project.

Do not expose Unitree actions yet unless the dashboard adapter already has a safe motion integration boundary that can be connected without bypassing `R1CommandManager`.

If not, keep Unitree integration-pending.

# 3. DEFINE ROBOT-NEUTRAL MOTION MODEL

Replace or normalize shared fields that are Booster-specific.

Current G46 examples:

- `T2Support`
- `sdk_call`
- `section`

These must not be required common fields.

Define a common motion descriptor conceptually capable of representing:

- action_id
- display_name
- category
- description
- support/availability
- execution_mode
- hazard/safety metadata where already known
- requires_confirmation if existing policy supports it
- parameters/schema if already supported
- robot-specific metadata under an extension/details field

Do not erase useful Booster metadata.

Move robot-specific metadata under a robot-specific details/extension structure.

# 4. MOTION EXECUTION REQUEST MODEL

Define a common request structure.

At minimum support:

- explicit robot_id from route
- action_id
- request_id
- optional supported parameters
- execution intent/mode where appropriate

Do not accept implicit `active` for execution.

Do not accept arbitrary vendor function names from the frontend.

The frontend should refer to motion/action ids only.

# 5. MOTION LIFECYCLE MODEL

Introduce a truthful common lifecycle.

Possible states:

- idle
- validating
- accepted
- running
- completed
- failed
- rejected
- cancelling
- cancelled

Use only states the underlying implementation can truthfully support.

Do not invent `running` if Booster only returns immediate acceptance with no runtime confirmation.

If the underlying system can only report:

request accepted
→ result completed

then model exactly that.

# 6. ACTIVE MOTION STATE

Resolve the Stage 15 placeholder where possible.

The page should no longer infer:

`NONE`

solely because no execution API existed.

Create a common status/read model capable of reporting:

- no active motion;
- accepted/pending request;
- currently active action if known;
- last terminal result;
- started_at;
- updated_at;
- completed_at if known;
- failure/rejection reason;
- request id.

Do not fabricate state.

# 7. COMMON MOTION EXECUTION SERVICE

Create one common service responsible for:

- validation of common request fields;
- explicit robot targeting;
- adapter lookup;
- capability check;
- runtime/connection guard;
- dispatch to adapter motion execution;
- normalization of result/status;
- request tracking where needed.

This service must NOT implement robot motion itself.

# 8. ROBOT ADAPTER CONTRACT

Extend the adapter contract minimally if required.

Possible concepts:

- motion_catalog()
- request_motion()
- motion_status()
- cancel_motion()

Do not bloat `RobotAdapter` unnecessarily.

If a capability-specific interface is cleaner, use that.

Preserve Stage 07 architecture principles.

# 9. BOOSTER EXECUTION ADAPTER

Connect Booster execution through the existing Booster runtime/application command authority.

Do not duplicate:

- motion validation;
- command mapping;
- safety checks;
- runtime authority.

The dashboard adapter should translate common motion action ids into the existing Booster high-level application action path.

# 10. BOOSTER EXECUTION MODES

Preserve existing modes.

Possible modes may include:

- dry-run
- software/mock
- physical-disabled

Do not silently promote dry-run into physical execution.

If the underlying Booster runtime supports real execution but policy disables it, reject or keep it unavailable according to existing command policy.

# 11. PHYSICAL EXECUTION MUST REMAIN DISABLED

This is mandatory.

Even after Stage 16, the dashboard must not enable physical execution simply because a software execution path exists.

Keep the physical boundary explicit.

Examples:

software motion execution:
implemented

physical hardware execution:
disabled by policy / `[IMPLEMENTED - TEST LATER]`

# 12. UNITREE MOTION EXECUTION

Default expectation:

Unitree stays integration-pending in Stage 16 unless the existing dashboard adapter already has a safe high-level motion path.

If integrating Unitree is not already architecturally ready:

- do not create it;
- return integration-pending;
- do not build R1Robot for catalog/status where unnecessary;
- do not call `R1CommandManager` from common code;
- document Stage 17/appropriate future stage entry criteria.

# 13. EXPLICIT ROBOT ID

Every execution request must target:

`/api/robots/{robot_id}/motions/...`

Reject:

`active`

for commands.

Keep reads consistent with existing Stage 06 policy.

# 14. CANONICAL EXECUTION ENDPOINT

Use existing robot-scoped route style.

If Stage 15 already has:

`POST /api/robots/{robot_id}/motions/{action_id}/request`

prefer evolving its semantics rather than adding a redundant endpoint.

If the existing route is dry-run-only, decide carefully whether to:

- add an explicit execution mode field;
- add a separate execute endpoint;
- retain request endpoint for dry-run and add execute only if needed.

Avoid ambiguous behavior.

The API name must make dry-run versus execution meaning obvious.

# 15. DO NOT BREAK STAGE 15 DRY RUN

Preserve dry-run validation.

The system should clearly distinguish:

- validate/dry-run
- execute

Do not make existing dry-run buttons suddenly execute.

If Stage 15 UI still has a Dry run button, it must remain dry-run.

Actual execute UI may be added only if it can be kept disabled under current physical policy and if Stage 16 scope requires it.

# 16. EXECUTION PERMISSION MODEL

Separate:

- motion capability exists;
- software execution path exists;
- runtime ready;
- command allowed;
- physical execution enabled.

These are not the same thing.

Do not collapse them into one boolean.

# 17. COMMAND GUARD

Use existing Stage 10 guard.

Do not create a second lifecycle guard.

Block execution during:

- switching;
- connecting;
- reconnecting where appropriate;
- runtime unavailable;
- runtime failed;
- commands disabled;
- integration pending.

Do not allow motion-specific code to bypass global command-state policy.

# 18. ACTION VALIDATION

Preserve existing Booster validation.

Do not duplicate rule logic in the dashboard.

Common service may validate common shape.

Robot-specific validation belongs in the existing robot-specific application/service.

# 19. REQUEST ID

Inspect current request-id behavior.

Improve it only if it is safe and small.

At minimum:

- request id should be included consistently;
- status/log/result should refer to the same id.

If proper duplicate suppression/idempotency is not already supported, keep G30 open.

Do not invent unreliable in-memory idempotency and claim it solves G30.

# 20. MOTION LOG

Normalize motion log entries where needed.

Common fields may include:

- request_id
- robot_id
- action_id
- display_name
- requested_at
- state/result
- execution_mode
- message/reason

Robot-specific validation details may remain in extensions.

Do not expose internal SDK call names as required common UI fields.

# 21. CANCEL / STOP MOTION

Inspect existing robot capabilities.

If Booster supports cancelling a currently executing high-level action through its existing authority, expose that safely through the common adapter.

If not, do not fake a cancel operation.

Do not reuse Teleop STOP unless semantics truly match.

Do not invent E-STOP.

# 22. MOTION STATUS API

Add or normalize a robot-scoped status endpoint only if needed.

Examples conceptually:

`GET /api/robots/{robot_id}/motions/status`

or an equivalent existing route.

It should report normalized motion lifecycle state.

Do not duplicate health/status APIs unnecessarily.

# 23. FRONTEND INTEGRATION

Update the Motions page to consume the normalized common motion model.

Remove Booster-specific shared-schema assumptions.

The frontend should not depend on:

- `T2Support`
- `sdk_call`
- `section`

as required common fields.

Booster-specific details may remain optional and rendered only when relevant.

# 24. EXECUTION UI

Do not accidentally make physical execution possible.

If Stage 16 introduces an Execute action in the UI, under current policy it should remain unavailable/disabled unless a safe nonphysical execution mode truly exists.

Prefer:

- Dry run remains available;
- Execute shows disabled with reason such as `Physical execution disabled`.

Do not create a misleading live Execute button.

# 25. ACTIVE MOTION PANEL

Update the Stage 15 motion-status area to use real normalized state.

Show:

- active action if known;
- lifecycle state;
- request id;
- elapsed/age where useful;
- result/reason.

If no active execution exists:

`No active motion`

is preferable to a fabricated `NONE` value.

# 26. CROSS-ROBOT ISOLATION

Guarantee:

- Booster execution cannot target Unitree;
- Unitree request cannot fall through to Booster;
- a request for robot A remains A;
- switching robots does not transfer active motion ownership;
- late status/log response from A does not update B;
- motion request id is robot-scoped.

# 27. ROBOT SWITCH WHILE MOTION ACTIVE

Define behavior.

Do not silently cancel or transfer motions.

If physical execution is disabled, this may only apply to mock/software states now, but architecture must be clear.

Possible policy:

- selection may change;
- existing robot execution remains associated with original robot;
- UI stops presenting it as active on new robot;
- no implicit STOP/cancel is sent.

Document the policy.

# 28. LEGACY ROUTES

Keep legacy `/api/motions/*` compatibility only if still required.

Legacy routes must delegate to canonical robot-scoped service.

No independent execution logic.

# 29. ERROR MODEL

Use Stage 06 envelope.

Support consistent errors such as:

- unknown robot;
- explicit robot required;
- unsupported capability;
- integration pending;
- invalid action;
- runtime unavailable;
- command disabled;
- validation rejected;
- execution disabled;
- execution conflict.

No raw exceptions.

# 30. STATUS CODES

Preserve project conventions.

Examples:

- 400 malformed/explicit-id violation;
- 404 robot/action not found;
- 409 lifecycle/target/integration/execution conflict;
- 422 validation rejection;
- 501 unsupported;
- 503 temporarily unavailable.

Do not make all execution rejection a 500.

# 31. BACKEND TESTS

Add focused tests for at least:

1. Booster common motion descriptor has no required T2-specific fields;
2. Booster robot-specific metadata remains available under extension/details;
3. explicit robot id required;
4. `active` rejected for execution;
5. Booster dry-run unchanged;
6. Booster execution dispatch reaches existing authority;
7. physical execution remains disabled;
8. runtime guard blocks execution;
9. invalid action rejected;
10. validation failure normalized;
11. motion status normalized;
12. last request/result linked by request id;
13. Unitree integration-pending;
14. Unitree request does not construct runtime when unavailable;
15. no cross-robot dispatch;
16. stale result does not update another robot;
17. legacy route delegates only;
18. common motion service has no vendor imports;
19. request id is robot-scoped;
20. cancellation behavior matches actual support.

# 32. FRONTEND TESTS

Add tests for:

1. catalog renders without T2-specific common fields;
2. Booster-specific metadata is optional;
3. Dry run remains dry-run;
4. Execute cannot become physical while policy disabled;
5. normalized active-motion status;
6. no active motion empty state;
7. rejected motion reason;
8. request id display where applicable;
9. robot switch isolation;
10. Unitree integration-pending;
11. no fake Unitree actions;
12. no vendor SDK names required by common UI;
13. no legacy `/api/motions/*` paths return;
14. physical-disabled state clearly shown.

# 33. ARCHITECTURE GUARDS

Extend guards for:

- common motion schemas do not require Booster-specific fields;
- common motion service/router contains no Booster/Unitree SDK imports;
- frontend does not depend on vendor SDK call names;
- frontend uses only robot-scoped motion routes;
- Unitree unavailable path does not construct runtime.

# 34. BREAK TESTS

Deliberately verify tests catch at least:

- reintroducing required `T2Support`;
- common service importing Booster motion implementation directly;
- Unitree request falling through to Booster;
- physical execution accidentally enabled;
- `active` accepted for execute;
- Stage 15 Dry run accidentally calling execute;
- stale old-robot execution state updating new robot.

Restore code after each.

# 35. FULL REGRESSION

Run:

- full backend pytest with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`;
- focused motion execution tests;
- Stage 15 motion tests;
- Stage 14 teleop tests;
- Stage 10 runtime tests;
- Stage 11 health tests;
- Booster integration tests;
- Unitree adapter tests;
- full frontend vitest;
- `tsc -b`;
- production build;
- pyflakes;
- architecture guards.

# 36. VISUAL VALIDATION

If browser tooling exists, inspect:

- Motions page;
- dry-run state;
- disabled execution state;
- active-motion area;
- Unitree integration-pending state;

in dark/light themes.

If no browser exists:

`Visual validation: NOT PERFORMED`

Do not claim visual PASS.

# 37. DOCUMENTATION

Create:

`dashboard/docs/stage16_motion_execution_backend.md`

Document:

1. stage goal;
2. existing Booster motion authority;
3. Unitree motion authority findings;
4. old Booster-shaped schema;
5. new common motion descriptor;
6. robot-specific extensions;
7. execution request model;
8. motion lifecycle model;
9. active-motion model;
10. common execution service;
11. adapter contract changes;
12. Booster dispatch path;
13. Unitree behavior;
14. dry-run vs execute;
15. physical execution boundary;
16. runtime/command guards;
17. request-id behavior;
18. status/log normalization;
19. cancellation/stop behavior;
20. cross-robot isolation;
21. tests;
22. gaps closed/reduced;
23. remaining gaps;
24. Stage 17 entry criteria.

Update Stage 01 gap tracking.

# 38. GAP STATUS

Close G13 only if a real common Booster execution path exists through the existing robot authority.

Close G46 only if the common motion schema no longer requires Booster-specific fields and truthful motion-state representation exists.

Reduce/keep G30 honestly.

Do not close Unitree motion gaps unless actual safe integration exists.

# 39. UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At completion show:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected: empty.

# 40. PHYSICAL ACCEPTANCE

At completion report separately:

Booster software motion execution:
- actual state

Booster physical execution:
- disabled / `[IMPLEMENTED - TEST LATER]`

Unitree software motion execution:
- actual state

Unitree physical execution:
- unavailable / `[IMPLEMENTED - TEST LATER]` only if genuinely implemented

Do not call hardware validated.

# 41. GIT

Do NOT push.

If Stage 16 passes, one commit is allowed.

Preferred commit message:

`stage 16. add common motion execution backend`

Before commit show:

- branch;
- `git status --short`;
- `git diff --stat -M HEAD`.

After commit show:

- commit hash;
- `git status --short`;
- `git log -3 --oneline`.

# FINAL REPORT

Return:

1. Stage 16 result: PASS / PARTIAL / FAIL
2. branch and starting commit
3. Booster motion authority found
4. Unitree motion authority found
5. previous schema problem
6. new common motion descriptor
7. robot-specific extension model
8. execution request model
9. lifecycle/status model
10. active-motion behavior
11. common execution service
12. adapter changes
13. Booster dispatch path
14. Unitree behavior
15. dry-run behavior
16. execution behavior
17. physical execution boundary
18. runtime/connection guard behavior
19. request-id behavior
20. log/status normalization
21. cancel/stop behavior
22. cross-robot isolation
23. files created
24. files modified
25. backend tests added
26. frontend tests added
27. architecture guards
28. backend results
29. frontend results
30. typecheck/build results
31. static-check results
32. break-test results
33. visual-validation result
34. Unitree repository status
35. G13 status
36. G46 status
37. G30 status
38. remaining gaps
39. Stage 17 readiness
40. commit hash if committed
41. exact `git status --short`
42. `git diff --stat -M <starting_commit> HEAD`

Do not start Stage 17.

# SUCCESS CRITERION

Stage 16 is complete when:

- the common motion model is robot-neutral;
- Booster-specific metadata is optional/extended rather than required;
- Booster has one real common dashboard execution path through existing authority;
- dry-run and execution are explicitly separated;
- physical execution remains disabled;
- motion lifecycle/status is represented truthfully;
- Unitree gains no fake execution capability;
- cross-robot motion leakage is impossible;
- G13 and G46 are closed only if truly resolved.

After Stage 16, the next stage should be **Stage 17 - Unitree R1 High-Level Motion Integration**, assuming the Stage 16 review confirms the common execution contract is ready.

## Prompt:
10/3/2026, 10:38:13 AM

Written for (the Stage 16 doc): engineers continuing the staged dashboard.\
\
\# Stage 16 motion execution backend: PARTIAL\
\
The motion model is now robot-neutral and reports truthful lifecycle state, so G46 is closed. Booster still can't execute motions from the dashboard, because there is no existing Booster action system for it to call, so G13 stays open. I haven't committed, since your brief allows a commit only if the stage passes. Details are in [stage16_motion_execution_backend.md]\(dashboard/docs/stage16_motion_execution_backend.md).\
\
\*\*Why G13 can't close.\*\* Booster has no high-level action execution authority that the dashboard could reach:\
\- no ROS interface for action requests or action status, and no action server;\
\- the C++ wrapper (\`BoosterT2Wrapper\`) has no backend bound in production code;\
\- the real SDK action calls exist only in standalone command-line probe programs;\
\- the core action validator isn't wired to ROS or the dashboard.\
\
Connecting execution would mean building that action system (new ROS command interfaces or SDK calls), which the permanent rules forbid. It needs a Booster-side action interface first, which is a decision for you.\
\
\*\*Decision for you:\*\* should I commit this as Stage 16 PARTIAL? Everything is on the new branch \`feature/stage16-motion-execution\` (from \`a493f46\`), uncommitted. Visual validation was \*\*NOT PERFORMED\*\* (no browser).\
\
1\. \*\*Result:\*\* PARTIAL.\
2\. \*\*Branch:\*\* \`feature/stage16-motion-execution\`, starting from \`a493f46\`.\
3\. \*\*Booster motion authority found:\*\* none reachable; see above.\
4\. \*\*Unitree motion authority found:\*\* \`R1Robot.command\` → \`R1CommandManager.execute()\`, which requires the session to be enabled, initialized and armed.\
&#x20;  \- The dashboard can't initialize or arm a session (G2).\
&#x20;  \- The command set includes damp, zero torque and stand-to-lie, which need protection first (G17).\
&#x20;  \- The adapter has no motions path, so Unitree stays integration pending.\
5\. \*\*Previous schema problem:\*\* the shared action model required Booster fields (\`support: T2Support\`, \`sdk_call\`, \`section\`). Execution was a single flag. Records had no lifecycle or status, and a request id appeared only when the client sent one.\
6\. \*\*New common descriptor:\*\*\
&#x20;  \- Required: \`id\`, \`label\`, \`category\`, \`group\`, \`description\`, \`availability\`, \`availability_detail\`.\
&#x20;  \- Optional: \`requirement\`, \`hazard\`, \`param\`, \`extensions\`.\
7\. \*\*Robot-specific data:\*\* Booster's \`t2_support\`, \`sdk_call\` and \`section\` now live under \`extensions\`. The UI shows them generically and never reads them by name.\
8\. \*\*Request model:\*\* same route as before, \`POST /api/robots/{robot_id}/motions/{action_id}/request\`, with an explicit \`mode\` of \`dry_run\` or \`execute\`. It takes action ids only, and \`active\` is refused.\
9\. \*\*Lifecycle:\*\* only \`VALIDATED\` or \`REJECTED\`, both final, with \`requested_at\` and \`finished_at\`. There are no running or completed states, because nothing can report them.\
10\. \*\*Active motion:\*\* new read \`GET .../motions/status\` returns:\
&#x20;   \- the execution facts;\
&#x20;   \- the active request (none today);\
&#x20;   \- the last request;\
&#x20;   \- what the robot itself reports running, from its own state topic.\
\
&#x20;   The page shows "No active motion" from this read and "Motion status not read yet" before it.\
11\. \*\*Common service:\*\* \`MotionRequests\` handles every motion read and request. It assigns request ids and builds the status, and has no motion logic, validation, guard or robot-specific imports of its own.\
12\. \*\*Adapter changes:\*\* \`MotionPath\` gains \`reported_actions()\` and a documented contract. \`RobotAdapter\` is unchanged.\
13\. \*\*Booster dispatch:\*\* service → registry → Booster \`MotionService\`, which runs the guard, then the unknown-action check, then either refuses execute (409 \`COMMAND_DISABLED\`, reason \`no_execution_path\`) or runs the same dry-run validation as before.\
14\. \*\*Unitree:\*\* integration pending for every motion route (409). The Unitree runtime is never built (tested).\
15\. \*\*Dry run:\*\* unchanged, and it is the only thing the page sends.\
16\. \*\*Execute:\*\* dispatched to the robot path and refused there. The page has no Execute button; it shows "Not available: no software execution path, physical execution disabled".\
17\. \*\*Physical boundary:\*\* the facts are kept separate (\`dry_run\` true, \`software_execution\` false, \`physical_execution\` false, \`cancel\` false). Health and \`/api/config\` still say physical is disabled. Execute would stay unavailable even if a software path existed.\
18\. \*\*Guards:\*\* the existing Stage 10 guard runs before the execute refusal (connecting and FAILED both return 503). No second guard was added.\
19\. \*\*Request ids:\*\* a client id is kept; otherwise the service generates \`{robot_id}-{12 hex}\`. Record, log and status all carry the same id. There is no duplicate suppression.\
20\. \*\*Log and status:\*\* records now have \`state\`, \`requested_at\`, \`finished_at\` and \`request_id\`. The Action Log shows state and request id.\
21\. \*\*Cancel:\*\* not offered, since nothing can be running. Stop Action stays disabled ("Not supported"). Teleop STOP is not reused.\
22\. \*\*Cross-robot isolation:\*\*\
&#x20;   \- Requests stay with their robot.\
&#x20;   \- A request for a robot that is no longer active gets 409.\
&#x20;   \- A robot with no motion path never sees another robot's state.\
&#x20;   \- Late status, log or results from the previous robot are dropped.\
&#x20;   \- A switch sends no cancel or stop and transfers nothing.\
23\. \*\*Files created:\*\*\
&#x20;   \- backend: \`services/motion_requests.py\`, \`tests/test_motion_execution.py\`;\
&#x20;   \- frontend: \`utils/motionView\.ts\`, fixtures \`motion_record_rejected.json\` and \`motion_status.json\`;\
&#x20;   \- docs: \`docs/stage16_motion_execution_backend.md\`.\
24\. \*\*Files modified:\*\*\
&#x20;   \- backend: \`models/motions.py\`, \`paths.py\`, \`motion_service.py\`, \`motion_catalog.py\`, \`robot_scoped.py\`, \`config.py\`, \`container.py\`, plus 4 test files updated to the new fields;\
&#x20;   \- frontend: \`types/motions.ts\`, \`apiClient.ts\`, \`robotMotions.ts\`, \`useMotions.ts\`, \`ExecutionControlPanel.tsx\`, \`ActionCard.tsx\`, \`ActionLogPanel.tsx\`, \`ManipPanels.tsx\`, \`MotionsPage.tsx\`, \`motions.css\`, and 4 test files;\
&#x20;   \- fixtures regenerated from the backend;\
&#x20;   \- docs: the Stage 01 doc and the README.\
25\. \*\*Backend tests added:\*\* 18, covering all 20 requested items.\
26\. \*\*Frontend tests added:\*\* 5 net, covering all 14 requested items.\
27\. \*\*Architecture guards:\*\*\
&#x20;   \- no Booster field names (\`sdk_call\`, \`t2_support\`, \`T2Support\`, \`DRY_RUN_OK\`, \`execution_path\`) anywhere in the frontend;\
&#x20;   \- the only motion request the frontend sends is a dry run;\
&#x20;   \- the common motion code has no robot-specific imports or names.\
28\. \*\*Backend results:\*\* 350 passed; the focused set is 155 passed.\
29\. \*\*Frontend results:\*\* 243 passed (30 files).\
30\. \*\*Typecheck and build:\*\* \`tsc -b\` clean, build OK.\
31\. \*\*Static check:\*\* pyflakes clean.\
32\. \*\*Break checks:\*\* 10 of 10 caught, and the code was restored after each. All 7 you asked for are included.\
33\. \*\*Visual validation:\*\* NOT PERFORMED.\
34\. \*\*Unitree repo:\*\* \`git status --short\` is empty; HEAD \`c9479a5\`.\
35\. \*\*G13:\*\* open.\
36\. \*\*G46:\*\* closed.\
37\. \*\*G30:\*\* reduced, not closed.\
38\. \*\*Remaining gaps:\*\* G13, G2/G17/G37, G30, G6/G41, G42, G44.\
&#x20;   \- Booster software motion execution: not available (dry run only).\
&#x20;   \- Booster physical execution: disabled.\
&#x20;   \- Unitree software motion execution: integration pending.\
&#x20;   \- Unitree physical execution: unavailable.\
&#x20;   \- Nothing is hardware-validated.\
39\. \*\*Stage 17 readiness:\*\* ready once you decide on the commit. G13 needs the Booster-side action interface first.\
40\. \*\*Commit:\*\* none yet.\
41\. \*\*\`git status --short\`:\*\* 29 modified, 6 untracked (listed above).\
42\. \*\*Diff:\*\* \`git diff --stat -M a493f46\` shows 29 tracked files changed, 760 insertions(+), 362 deletions(-), plus 6 new files (647 lines).

## Response:
10/3/2026, 10:38:15 AM · gpt-5-6-thinking

I would treat Stage 16 as **PARTIAL but worth committing**.

The reason is simple: the stage produced a substantial, coherent architectural improvement that stands on its own, even though **G13 cannot legitimately close** under the current project rules.

The key finding is important: there is no existing Booster high-level execution authority reachable from the dashboard. Building one now would mean creating new command plumbing or SDK-backed execution, which would violate the current “use existing authority, don’t invent a new motion controller/command path” rule. So keeping execution unavailable is the correct outcome.

I approve these Stage 16 results:

- G46 **closed**
- G30 **reduced but open**
- G13 **open**
- Unitree motion execution **integration pending**
- no physical execution enabled
- no fake running/completed lifecycle states
- no fake cancel/stop support
- no vendor-specific fields required by the common frontend
- no direct Unitree/Booster SDK imports in common motion code
- dry-run preserved exactly as dry-run

The new lifecycle model is also correct. Since no real execution path exists, limiting states to:

```text
VALIDATED
REJECTED
```

is much better than fabricating `RUNNING` or `COMPLETED`.

I also like this split:

```text
dry_run: true
software_execution: false
physical_execution: false
cancel: false
```

That makes the capability boundary explicit instead of collapsing everything into one misleading boolean.

For G30, keep it open. Generating a stable request id and carrying it through record/log/status is useful, but without duplicate suppression or idempotent replay handling, it is not solved.

So my recommendation is:

**Commit Stage 16 as PARTIAL. Do not reset it.**

Use a commit message that says exactly what happened rather than pretending execution was completed:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " STAGE 16 - COMMIT PARTIAL COMMON MOTION BACKEND"
echo "============================================================"
echo

git branch --show-current
git status --short
git diff --stat -M a493f46

git add \
  dashboard/backend \
  dashboard/frontend \
  dashboard/docs \
  dashboard/README.md

echo
echo "------------------------------------------------------------"
echo " STAGED FILES"
echo "------------------------------------------------------------"

git diff --cached --name-status
git diff --cached --stat -M

echo
echo "------------------------------------------------------------"
echo " UNITREE REPOSITORY"
echo "------------------------------------------------------------"

git -C /home/member1/robot_project/unitree_r1 status --short
git -C /home/member1/robot_project/unitree_r1 log -1 --oneline

if [ -z "$(git -C /home/member1/robot_project/unitree_r1 status --short)" ]; then
  echo "[PASS] Unitree repository unchanged"
else
  echo "[FAIL] Unitree repository has changes"
fi

echo
echo "------------------------------------------------------------"
echo " COMMIT"
echo "------------------------------------------------------------"

git commit -m "stage 16. normalize common motion backend and lifecycle"

echo
echo "------------------------------------------------------------"
echo " VERIFY"
echo "------------------------------------------------------------"

git status --short
git log -3 --oneline

echo
echo "============================================================"
echo " STAGE 16 - PARTIAL COMMIT COMPLETE"
echo "============================================================"
```

I would **not push yet** until you show me that commit result.

The project state after that should be recorded as:

```text
Stage 16: PARTIAL

G46 - CLOSED
Common motion schema is robot-neutral.

G30 - REDUCED
Request ids are generated and propagated consistently,
but duplicate suppression/idempotency does not exist.

G13 - OPEN
No Booster high-level execution authority exists for the
dashboard to call.

Booster:
  catalog                implemented
  dry-run                implemented
  common lifecycle model implemented
  software execution     unavailable
  physical execution     disabled

Unitree:
  common schema          compatible
  dashboard motion path  integration pending
  software execution     unavailable
  physical execution     unavailable
```

The next stage should **not** blindly be “Unitree motion execution.” Before that, we need a design decision about command authority on both robots. In particular, Booster now needs an approved high-level action interface before G13 can ever close.

## Prompt:
10/3/2026, 10:42:48 AM

[Attachment: Pasted text(20261003-174146).txt]

## Response:
10/3/2026, 10:42:50 AM · gpt-5-6-thinking

Stage 16 partial commit is clean and complete.

The commit was created successfully on `feature/stage16-motion-execution` as:

```text
002942e  stage 16. normalize common motion backend and lifecycle
```

It contains the full intended Stage 16 scope: 35 files, including the new common `motion_requests.py`, motion execution tests, normalized frontend fixtures, and the Stage 16 design doc. `Pasted text.txt`

The Unitree repo also stayed untouched at `c9479a5`, exactly as required. `Pasted text.txt`

The branch history is now:

```text
002942e  stage 16. normalize common motion backend and lifecycle
a493f46  stage 15. migrate motions to robot-scoped page and routes
7309088  stage 14. migrate teleop to robot-scoped backend bridge
```

`Pasted text.txt`

So I’d record the project state as:

```text
Stage 16: PARTIAL - committed

G46: CLOSED
G30: REDUCED
G13: OPEN

Booster:
  common motion model      implemented
  dry-run                  implemented
  truthful lifecycle       implemented
  software execution       unavailable
  physical execution       disabled

Unitree:
  common schema compatible
  motion integration       pending
  software execution       unavailable
  physical execution       unavailable
```

The next stage should **not** try to fake Booster execution. The clean next step is to establish the missing action-authority side explicitly-i.e. define how a real Booster high-level action interface should exist without violating your “no custom motion controller” rule.

## Prompt:
10/3/2026, 10:45:21 AM

what is next setp

## Response:
10/3/2026, 10:45:25 AM · gpt-5-6-thinking

The next step should be **Stage 17 - Booster High-Level Action Interface Design & Integration Boundary**.

Why this is next: Stage 16 proved the dashboard side is ready, but **G13 is blocked because Booster has no existing high-level action authority that the dashboard can call**. So before adding execution, we need to define the missing safe interface on the Booster side-without creating a custom motion controller.

The goal of Stage 17 should be:

- keep the existing Booster SDK / built-in motion functions as the true motion authority;
- create one clean application-level action interface that the dashboard can call;
- expose only approved high-level actions;
- keep validation in the existing Booster action validator;
- avoid direct SDK calls from the dashboard;
- avoid LowCmd, motor, joint, gait, or balance control;
- keep physical execution disabled by policy during software validation;
- prepare G13 to close later once the interface is proven.

Conceptually:

```text
Dashboard
   ↓
Common motion service
   ↓
BoosterT2Adapter
   ↓
Booster high-level action interface
   ↓
Existing Booster action validator
   ↓
Existing Booster SDK high-level action call
```

Not:

```text
Dashboard
   ↓
SDK directly          ❌
LowCmd                ❌
joint commands        ❌
custom gait           ❌
custom controller     ❌
```

So the immediate roadmap becomes:

```text
Stage 17
Booster high-level action interface / authority boundary

Stage 18
Booster action execution integration into dashboard

Stage 19
Unitree R1 high-level motion integration

Stage 20
Motion lifecycle / cancellation / result handling refinement
```

The key rule for Stage 17: **design and expose the safe action interface, but do not physically execute motions yet.**

If you want, I can give you the full **Stage 17 prompt** now.

## Prompt:
10/3/2026, 10:47:19 AM

give 17~20's  prompt. I have no device yet. but I have to comptlet all program.
we have to do all possible test
give me prompt

## Response:
10/3/2026, 10:47:22 AM · gpt-5-6-thinking

Yes. Since you have **no physical Booster T2 or Unitree R1 yet**, the right strategy is to finish **all software architecture, adapters, mocks, contract tests, execution-state logic, failure injection, and hardware-boundary tests now**, while marking only hardware acceptance as:

`[IMPLEMENTED - TEST LATER]`

Use this combined prompt for **Stages 17-20** in one development session.

**document: Stages 17-20 - High-Level Action Integration, Execution, Unitree Motions, and Motion Lifecycle Completion**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# DEVELOPMENT CONSTRAINT

There is currently NO physical Booster T2 and NO physical Unitree R1 available.

The goal is therefore:

**complete every part of the software that can be completed without hardware, and test every behavior that can be tested without hardware.**

Do not leave software incomplete merely because hardware is absent.

Use:

- mock runtimes;
- fake adapters;
- strict contract doubles;
- dependency injection;
- recorded fixtures;
- failure injection;
- deterministic state-machine tests;
- architecture guards;
- API tests;
- frontend tests;
- integration tests;
- subprocess/fresh-interpreter contract tests where useful.

Only actual hardware-dependent acceptance may remain:

`[IMPLEMENTED - TEST LATER]`

Do not fake hardware PASS.

# CURRENT BASELINE

Completed:

- Stage 01 - architecture lock
- Stage 02 - design system
- Stage 03 - application shell
- Stage 04 - multi-robot selector
- Stage 05 - robot-scoped frontend identity and command isolation
- Stage 06 - common backend API model
- Stage 07 - robot adapter framework
- Stage 08 - Booster T2 adapter integration
- Stage 09 - Unitree R1 adapter/runtime integration
- Stage 10 - runtime/connection manager
- Stage 11 - global health/status
- Stage 12 - Overview
- Stage 13 - Teleop UI
- Stage 14 - Teleop backend bridge
- Stage 15 - Motions page + robot-scoped routes
- Stage 16 - common motion model/lifecycle normalization - PARTIAL

Stage 16 commit:

`002942e`

Stage 16 branch:

`feature/stage16-motion-execution`

Stage 16 status:

- G46 CLOSED - common motion schema robot-neutral
- G30 REDUCED - request ids propagated but no duplicate suppression
- G13 OPEN - Booster has no existing dashboard-reachable execution authority
- Unitree motion integration pending
- physical execution disabled

Before changing anything:

1. verify current branch and HEAD;
2. verify `HEAD` contains `002942e`;
3. inspect the actual Booster and Unitree source;
4. inspect Stage 16 documentation and implementation;
5. do not assume interfaces exist;
6. do not create a custom motion controller.

Relevant docs include all stage docs through Stage 16, especially:

- `dashboard/docs/stage01_dashboard_architecture.md`
- `dashboard/docs/stage09_unitree_r1_adapter_integration.md`
- `dashboard/docs/stage10_runtime_connection_manager.md`
- `dashboard/docs/stage14_teleop_backend_bridge.md`
- `dashboard/docs/stage15_motions_page.md`
- `dashboard/docs/stage16_motion_execution_backend.md`

# PERMANENT ROBOT CONTROL RULES

These rules apply to all four stages.

Do NOT create:

- custom gait controllers;
- custom balance controllers;
- custom motion controllers;
- LowCmd;
- direct motor commands;
- direct joint commands;
- raw actuator authority;
- dashboard-owned SDK command authority.

The intended authority chain is always:

Dashboard
→ common robot-scoped API
→ RobotAdapter
→ robot-specific application-level command interface
→ existing vendor high-level SDK / built-in controller

The dashboard must never become the robot motion controller.

# ============================================================
# STAGE 17 - BOOSTER HIGH-LEVEL ACTION INTERFACE
# ============================================================

# OBJECTIVE

Establish the missing Booster application-level high-level action interface required to eventually close G13.

This stage is NOT about implementing a new motion controller.

It is about providing one safe software boundary around EXISTING Booster SDK high-level/built-in actions.

# 17.1 AUDIT BOOSTER ACTION SOURCES

Inspect all Booster code and SDK integration.

Locate:

- BoosterT2Wrapper;
- vendor SDK wrapper;
- built-in high-level action functions;
- standalone SDK/action probe programs;
- action validator;
- existing action catalog;
- existing mappings;
- current mock implementations;
- any ROS service/action/topic interfaces;
- any production backend binding.

Produce an exact inventory.

Classify each action as:

- SDK built-in high-level action;
- validation-only;
- probe-only;
- unavailable;
- unsafe/not allowed;
- requires real hardware confirmation.

# 17.2 DO NOT TURN PROBES INTO CONTROLLERS

Standalone probe code may be used to understand:

- signatures;
- action ids;
- parameter formats;
- expected result structures.

Do not make the dashboard launch probe executables as its control architecture.

Do not copy vendor command logic into common backend code.

# 17.3 APPLICATION-LEVEL ACTION PORT

Create a Booster-specific application-level interface around EXISTING built-in SDK actions.

Conceptually:

`BoosterActionPort`

or a similarly suitable name.

Responsibilities:

- expose approved high-level action ids;
- accept validated requests;
- dispatch to an injected backend implementation;
- return normalized result/status;
- contain no gait/joint/motor logic.

This should live in the Booster application/runtime side, not common dashboard code.

# 17.4 BACKEND INTERFACE

Define a narrow backend/protocol that can have:

1. mock backend;
2. unavailable backend;
3. real SDK backend adapter.

The interface should represent high-level actions only.

Example conceptual operations:

- catalog/capabilities;
- request action;
- get request status;
- cancel action only if vendor API supports it.

Do not expose arbitrary SDK function names publicly.

# 17.5 REAL SDK ADAPTER

If the repository already contains enough SDK bindings to construct a safe high-level adapter without inventing a motion controller, implement the software adapter.

Important:

- physical execution must remain disabled by policy;
- real hardware calls must not be triggered in tests;
- instantiation should be injectable/lazy;
- no device required for import/contract validation.

If the actual SDK cannot be called safely without hardware, implement the adapter boundary and contract but leave runtime activation hardware-gated.

# 17.6 MOCK ACTION BACKEND

Implement a deterministic mock backend.

It should support configurable scenarios:

- immediate success;
- delayed success;
- reject;
- validation failure;
- runtime unavailable;
- timeout;
- execution failure;
- cancellation if supported;
- duplicate request;
- stale response.

It must not sleep unpredictably.

Use controllable clocks/events where possible.

# 17.7 ACTION ALLOWLIST

Only approved built-in high-level actions may be reachable.

Do not allow arbitrary SDK method names from HTTP/frontend.

Map:

common action id
→ Booster approved action descriptor
→ Booster high-level SDK adapter

# 17.8 ACTION VALIDATOR INTEGRATION

Reuse the existing Booster action validator.

Do not duplicate validation rules.

Order should be conceptually:

request
→ common validation
→ runtime/connection guard
→ Booster action validator
→ high-level action port

# 17.9 NO PHYSICAL ENABLE

Even if the real adapter is implemented, physical dispatch must remain disabled unless the explicit later hardware-acceptance policy enables it.

Software should distinguish:

- action interface available;
- mock execution available;
- real adapter installed;
- physical execution enabled.

# 17.10 TESTS

Test at least:

- approved action mapping;
- unknown action;
- forbidden arbitrary SDK name;
- mock success;
- mock reject;
- timeout;
- execution failure;
- validation failure;
- runtime unavailable;
- duplicate request;
- cancellation if supported;
- real adapter construction contract;
- no hardware call during import;
- no SDK call during metadata/catalog reads;
- no LowCmd/direct control;
- no direct common-dashboard SDK import.

# 17.11 DOCUMENTATION

Create:

`dashboard/docs/stage17_booster_action_interface.md`

Document:

- existing Booster action sources;
- authority boundary;
- interface contract;
- mock backend;
- real adapter boundary;
- validator integration;
- physical policy;
- hardware-test requirements;
- Stage 18 entry criteria.

# STAGE 17 ACCEPTANCE

Stage 17 may PASS without a robot if:

- Booster action authority boundary exists;
- mock execution is complete;
- real SDK adapter contract is implemented/validated as far as hardware-free testing permits;
- no physical action is sent;
- architecture tests prove no low-level path exists.

Hardware activation remains:

`[IMPLEMENTED - TEST LATER]`

# ============================================================
# STAGE 18 - BOOSTER MOTION EXECUTION INTEGRATION
# ============================================================

# OBJECTIVE

Connect the Stage 16 common motion backend to the Stage 17 Booster high-level action interface.

Goal:

Dashboard
→ robot-scoped motions API
→ MotionRequests
→ Booster adapter
→ Booster high-level action interface
→ injected action backend

This should close G13 in SOFTWARE if the Stage 17 action interface is genuinely callable in mock/software mode.

Do not confuse software execution availability with physical execution.

# 18.1 CONNECT EXISTING COMMON MOTION SERVICE

Do not create a second motion request framework.

Reuse:

- Stage 16 `MotionRequests`;
- normalized descriptors;
- normalized request ids;
- lifecycle/status model;
- robot-scoped routes.

# 18.2 DRY RUN REMAINS DRY RUN

Preserve:

`mode = dry_run`

It must only validate.

Do not let dry run dispatch to action execution.

# 18.3 SOFTWARE EXECUTION MODE

Add/enable an execution mode that uses the mock/application action backend.

This may execute the software action lifecycle without hardware.

Example:

request execute
→ validation
→ accepted
→ running
→ completed

using deterministic mock/backend behavior.

# 18.4 PHYSICAL EXECUTION POLICY

Real hardware execution remains disabled.

If `execute` currently means physical, introduce an explicit distinction rather than silently changing meaning.

Possible explicit modes:

- dry_run
- simulated/mock
- physical

Use existing project naming conventions if already defined.

Do not create confusing overlapping terms.

# 18.5 LIFECYCLE

Now that software execution exists, extend the truthful lifecycle as supported:

- VALIDATING
- ACCEPTED
- RUNNING
- COMPLETED
- FAILED
- REJECTED
- CANCELLING
- CANCELLED

Only include states actually observable from the action interface.

# 18.6 ACTIVE MOTION

Make active motion real in mock/software execution.

Status should include:

- robot_id;
- action_id;
- request_id;
- lifecycle state;
- start time;
- update time;
- end time;
- result/reason;
- execution mode.

# 18.7 CONCURRENCY POLICY

Define what happens if a second motion is requested while one is running.

Do not guess silently.

Possible policy:

- reject with conflict;
- queue not supported.

Prefer rejection unless an existing action system already supports queueing.

Test it.

# 18.8 ROBOT SWITCH

Switching selected robot must not:

- transfer execution;
- rewrite ownership;
- send implicit stop;
- update the new robot with old motion state.

The original robot owns the action state.

# 18.9 CANCEL

If Stage 17 backend supports cancel, wire it.

If not:

- do not fake cancel;
- report unsupported.

Do not reuse Teleop STOP unless semantics are truly identical.

# 18.10 G30 REQUEST IDS

Implement stronger request identity if practical.

At minimum:

- server-generated id when absent;
- supplied client id preserved;
- duplicate id for same robot/action/mode handled deterministically.

Preferred if architecture supports it:

same robot + same request id
→ same existing request/result

not duplicate execution.

If proper idempotency is implemented and tested, G30 may close.

Otherwise keep reduced/open.

# 18.11 API TESTS

Test:

- dry run;
- software/mock execute;
- lifecycle progression;
- second concurrent request;
- cancel if supported;
- failure;
- timeout;
- duplicate request id;
- stale status;
- cross-robot isolation;
- runtime switching;
- physical mode rejected;
- Unitree not affected.

# 18.12 FRONTEND

Update Motions page so execution capability is truthful.

If mock/software execution is available:

show an explicit nonphysical execution action such as:

- Simulate
- Software test
- Mock execute

Use the project's chosen terminology.

Do not label it simply `Execute` if users could mistake it for physical execution.

Physical action button remains disabled or absent.

# 18.13 DOCUMENTATION

Create:

`dashboard/docs/stage18_booster_motion_execution.md`

# STAGE 18 SUCCESS

Stage 18 PASS means:

- Booster common software execution path exists;
- motion lifecycle works;
- no physical robot required;
- G13 may close for software architecture;
- physical acceptance still TEST LATER.

# ============================================================
# STAGE 19 - UNITREE R1 HIGH-LEVEL MOTION INTEGRATION
# ============================================================

# OBJECTIVE

Integrate the Unitree R1's EXISTING high-level `R1CommandManager` into the common motion architecture without adding a second authority.

Known authority:

`R1Robot.command`
→ `R1CommandManager.execute()`

The dashboard must route through this.

Do not call Unitree SDK directly from common backend.

# 19.1 AUDIT REAL COMMAND CATALOG

Inspect the actual Unitree project source.

Identify supported high-level commands, including known examples such as:

- Damp
- Start
- StandUp
- ZeroTorque
- StopMove
- Move
- SetVelocity
- SpeedMode
- WaveHand
- ShakeHand

Use exact code, not memory.

Classify:

- safe for ordinary motion page;
- teleop-related;
- hazardous;
- session/lifecycle control;
- unavailable without hardware;
- not appropriate for dashboard exposure.

# 19.2 SAFETY CLASSIFICATION

Actions such as:

- ZeroTorque;
- Damp;
- StandToLie or similar;

must not simply appear as ordinary motion buttons.

Represent hazard class and protection requirements.

Do not implement final operator confirmation policy if it belongs to Stage 43, but ensure these actions cannot accidentally become ordinary one-click commands now.

# 19.3 SESSION PREREQUISITES

Known Unitree command requirements include:

- commands enabled;
- initialized;
- armed.

The dashboard currently cannot fully initialize/arm the session.

Implement the SOFTWARE state model and prerequisite reporting.

Do not fake armed/initialized hardware state.

Use mock state for tests.

# 19.4 UNITREE MOTION PATH

Add a Unitree motion capability path behind `UnitreeR1Adapter`.

Common path:

MotionRequests
→ Unitree motion path
→ R1CommandManager

No common-code SDK imports.

# 19.5 RUNTIME LAZINESS

Catalog/metadata must not construct `R1Robot` unnecessarily.

Runtime creation only when execution/runtime operation truly requires it.

Preserve Stage 09 rules.

# 19.6 SOFTWARE MOCK MODE

Because no R1 exists, implement a strict Unitree mock command backend.

It should emulate:

- enabled/not enabled;
- initialized/not initialized;
- armed/not armed;
- accepted command;
- running command if applicable;
- completed;
- failed;
- rejected;
- timeout.

The mock must use the same common adapter contract.

# 19.7 REAL R1 CONTRACT TESTS

Use real source inspection/fresh-interpreter tests to validate:

- `R1Robot.command`;
- `R1CommandManager.execute`;
- method signatures;
- command names;
- no lifecycle misuse of `R1Robot.start()`.

Do not initialize DDS/hardware during these tests.

# 19.8 NO `R1Robot.start()` LIFECYCLE CALL

Keep the Stage 09 invariant.

`R1Robot.start()` is a robot command, not runtime lifecycle startup.

Architecture tests should prevent regression.

# 19.9 COMMON CATALOG

Translate Unitree high-level commands into common motion descriptors.

Vendor-specific details go in extensions.

Do not force Booster naming onto Unitree.

# 19.10 EXECUTION MODES

Support software/mock execution.

Physical Unitree execution remains disabled.

If the runtime isn't configured/armed, return structured state/reason.

# 19.11 FRONTEND

The Motions page should now be able to render Unitree actions from the common catalog.

Do not create a separate Unitree Motions page.

Hazardous actions should show appropriate disabled/protected states.

# 19.12 TESTS

Test extensively:

- Unitree catalog without constructing runtime;
- real command contract;
- mock enabled/disabled;
- initialized/uninitialized;
- armed/unarmed;
- action success;
- action reject;
- timeout;
- hazardous action blocked;
- cross-robot isolation;
- Booster never called;
- no SDK call from common backend;
- no DDS startup for metadata;
- R1Robot.start never used as lifecycle;
- robot switch;
- duplicate request;
- stale response;
- runtime failure;
- physical mode rejected.

# 19.13 DOCUMENTATION

Create:

`dashboard/docs/stage19_unitree_motion_integration.md`

# STAGE 19 SUCCESS

PASS without hardware is allowed when:

- Unitree common motion catalog exists;
- software/mock command path is complete;
- real R1 command contract is validated against source;
- execution prerequisites are modeled;
- physical mode remains disabled;
- hardware-dependent behaviors are clearly TEST LATER.

# ============================================================
# STAGE 20 - MOTION LIFECYCLE, IDEMPOTENCY, FAILURE, AND RECOVERY
# ============================================================

# OBJECTIVE

Make the motion system robust enough that the software side is effectively production-complete before hardware arrives.

This stage focuses on:

- lifecycle consistency;
- request identity;
- duplicate suppression;
- timeout;
- stale results;
- failure recovery;
- cancellation;
- robot switching;
- backend restart behavior;
- frontend reconciliation;
- exhaustive tests.

# 20.1 FINAL COMMON STATE MACHINE

Review Booster and Unitree software capabilities.

Define the smallest truthful common lifecycle.

Example:

- VALIDATING
- ACCEPTED
- RUNNING
- COMPLETED
- REJECTED
- FAILED
- CANCELLING
- CANCELLED
- TIMED_OUT

Do not include states no backend can support.

# 20.2 STATE TRANSITION TABLE

Document allowed transitions.

Examples:

VALIDATING → REJECTED
VALIDATING → ACCEPTED
ACCEPTED → RUNNING
RUNNING → COMPLETED
RUNNING → FAILED
RUNNING → CANCELLING
CANCELLING → CANCELLED
RUNNING → TIMED_OUT

Reject impossible transitions.

Add deterministic unit tests for every allowed and forbidden transition.

# 20.3 REQUEST IDEMPOTENCY

Resolve G30 if feasible.

Preferred behavior:

same robot_id + request_id
→ no duplicate execution.

If request contents match:
return existing request/status.

If same request id has different action/parameters:
return conflict.

Do not use request id globally across robots unless deliberately designed.

# 20.4 DUPLICATE / RETRY TESTS

Test:

- duplicate during validation;
- duplicate while running;
- duplicate after completed;
- duplicate after failed;
- same id different action;
- same id different robot;
- client retry after timeout;
- frontend retry after network failure.

# 20.5 TIMEOUT POLICY

Define separate timeout concepts if needed:

- request/HTTP timeout;
- execution timeout;
- stale-status timeout.

Do not treat browser timeout as proof robot execution failed.

# 20.6 LOST CONNECTION

Model what happens when:

action running
→ robot connection stale/offline.

Do not fabricate completion.

State may become:

- unknown;
- stale;
- failed;

only according to evidence.

If needed, introduce an explicit `UNKNOWN`/`UNCONFIRMED` terminal/nonterminal condition, but only if it improves truthfulness.

# 20.7 BACKEND RESTART

Because process memory may be lost, define startup behavior.

Do not pretend an in-memory request survived restart.

Possible truthful policy:

- prior request history unavailable after restart;
- robot-reported active action may repopulate status if supported;
- otherwise status is unknown/no active request.

Document this.

# 20.8 ROBOT SWITCH

Exhaustively test:

- A running → select B;
- B page must not show A action;
- switch back to A;
- A state restored if still known;
- no implicit cancel;
- no implicit execution on B.

# 20.9 CANCELLATION

Normalize cancellation only where supported.

If one robot lacks it, capability should report unsupported.

Do not emulate cancel with Teleop STOP unless vendor semantics guarantee equivalence.

# 20.10 LOGGING / AUDIT

Ensure every request record contains:

- robot_id;
- request_id;
- action_id;
- mode;
- requested_at;
- lifecycle events;
- final state/reason;
- adapter/source;
- physical/software execution state.

Do not log secrets or huge raw SDK objects.

# 20.11 FAILURE INJECTION SUITE

Create deterministic tests for:

- validation reject;
- runtime unavailable;
- connection lost;
- adapter exception;
- backend exception;
- timeout;
- malformed result;
- stale response;
- duplicate result;
- late completion;
- cancellation race;
- robot switching race;
- backend restart simulation;
- request id collision.

# 20.12 PROPERTY / TABLE TESTS

Where practical, use parameterized/table-driven tests for:

- all lifecycle transitions;
- all connection states vs command permission;
- all capability states;
- both robot ids;
- all execution modes.

Do not add a heavy testing dependency just for property testing unless already present.

# 20.13 FRONTEND RECONCILIATION

Test UI behavior for:

- accepted;
- running;
- complete;
- rejected;
- failed;
- timeout;
- stale;
- unknown/unconfirmed;
- duplicate retry;
- robot switch;
- backend reconnect.

No fake progress.

# 20.14 HARDWARE SIMULATION MATRIX

Create a documented acceptance matrix with three levels:

## LEVEL A - PURE SOFTWARE
Must PASS now.

Examples:
- schema;
- state machines;
- request routing;
- idempotency;
- cross-robot isolation;
- frontend.

## LEVEL B - SDK CONTRACT / HARDWARE-ABSENT
Must PASS now.

Examples:
- real SDK imports;
- signatures;
- command mapping;
- adapter construction;
- no accidental hardware calls;
- DDS laziness.

## LEVEL C - PHYSICAL HARDWARE
Mark `[IMPLEMENTED - TEST LATER]`.

Examples:
- actual StandUp;
- actual WaveHand;
- real stop/cancel;
- real action completion timing;
- real network loss during motion.

# 20.15 VISUAL VALIDATION

If browser tooling exists, inspect Motions page for both robots and all lifecycle states.

If unavailable:

`Visual validation: NOT PERFORMED`

Keep the gap open.

# 20.16 DOCUMENTATION

Create:

`dashboard/docs/stage20_motion_lifecycle_recovery.md`

Include:

- final state machine;
- transition table;
- request id/idempotency;
- timeout policy;
- reconnect policy;
- restart policy;
- cancellation;
- audit/logging;
- software test matrix;
- physical hardware acceptance matrix;
- remaining hardware-only tests.

# ============================================================
# COMBINED TEST REQUIREMENTS
# ============================================================

Because hardware is unavailable, maximize automated validation.

Run after each stage and once after all four:

## BACKEND

- full pytest
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`
- Booster adapter tests
- Unitree adapter tests
- runtime manager tests
- health tests
- teleop tests
- motion tests
- architecture tests
- cross-robot isolation tests
- lifecycle tests
- failure injection tests

## FRONTEND

- full vitest
- Motions tests
- robot-switch tests
- error-state tests
- lifecycle-state tests
- API routing tests
- architecture guards

## STATIC / BUILD

- pyflakes
- TypeScript `tsc -b`
- production frontend build
- any existing lint/static checks

## CONTRACT TESTING

Validate real Booster SDK wrappers where possible without device.

Validate real Unitree source contracts without initializing hardware/DDS.

Use fresh interpreter subprocess tests where import isolation matters.

# BREAK TESTS

Intentionally introduce and verify detection of at least:

1. common backend directly imports Booster SDK;
2. common backend directly imports Unitree SDK;
3. arbitrary SDK function name accepted from frontend;
4. LowCmd/direct joint control introduced;
5. physical execution accidentally enabled;
6. Unitree `R1Robot.start()` used as lifecycle;
7. duplicate request causes two executions;
8. stale response updates wrong robot;
9. robot switch transfers active motion;
10. dry-run triggers execution;
11. failed action shown as completed;
12. unsupported cancel shown as available;
13. request-id collision accepted with different action;
14. Unitree catalog constructs runtime/DDS;
15. Booster catalog performs hardware action.

Restore code after each break test.

# NO DEVICE POLICY

Do not weaken tests because hardware is absent.

Instead:

- mock hardware boundary;
- test software completely;
- validate real SDK signatures/contracts statically/dynamically where safe;
- keep hardware operations behind injectable interfaces;
- mark only the actual physical observations as TEST LATER.

# GIT WORKFLOW

Do not push automatically.

Use one commit per completed stage.

Recommended messages:

Stage 17:
`stage 17. add Booster high-level action interface`

Stage 18:
`stage 18. integrate Booster software motion execution`

Stage 19:
`stage 19. integrate Unitree high-level motion path`

Stage 20:
`stage 20. harden motion lifecycle idempotency and recovery`

If a stage is PARTIAL but has valuable coherent architecture, do not discard it. Report PARTIAL and wait for review before committing unless explicitly instructed otherwise.

After each stage provide:

- branch;
- starting commit;
- result PASS/PARTIAL/FAIL;
- files changed;
- tests;
- gap changes;
- Unitree repo status;
- physical-test-later list;
- git status;
- diff stat.

# UNITREE REPOSITORY

Do not modify:

`/home/member1/robot_project/unitree_r1`

unless absolutely necessary.

If modification seems necessary, STOP implementation of that portion and report why.

At the end of each stage:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected empty.

# FINAL COMBINED REPORT

After Stage 20 report:

1. Stage 17 result
2. Stage 18 result
3. Stage 19 result
4. Stage 20 result
5. final Booster action architecture
6. final Unitree action architecture
7. common motion model
8. final lifecycle model
9. idempotency behavior
10. timeout behavior
11. cancellation behavior
12. reconnect behavior
13. backend restart behavior
14. cross-robot isolation
15. physical execution policy
16. Booster software-test result
17. Unitree software-test result
18. Booster SDK contract-test result
19. Unitree SDK contract-test result
20. backend full-test result
21. frontend full-test result
22. build/static result
23. break-test result
24. visual-validation result
25. Unitree repository status
26. gaps closed
27. gaps reduced
28. gaps still open
29. every `[IMPLEMENTED - TEST LATER]` item
30. next-stage readiness
31. commit hashes
32. exact final `git status --short`
33. final `git log -6 --oneline`

# OVERALL SUCCESS CRITERION

Stages 17-20 are software-complete when:

- Booster has a clean high-level action authority boundary;
- Booster common software motion execution works without hardware;
- Unitree high-level actions route only through R1CommandManager;
- both robots use the robot-neutral motion model;
- request ids and lifecycle are robust;
- duplicate execution is prevented;
- failures and reconnects are handled truthfully;
- cross-robot leakage is impossible;
- dry-run can never become physical execution accidentally;
- common code contains no vendor command authority;
- no LowCmd/direct motor/joint/custom motion controller exists;
- all hardware-independent tests pass;
- all remaining hardware-dependent tests are explicitly marked `[IMPLEMENTED - TEST LATER]`.

For your no-device situation, this is the important rule: **we should not stop development just because hardware is absent.** We should finish the program through mocks, strict SDK-contract checks, fault injection, lifecycle testing, and cross-robot isolation; then leave only actual physical movement/network/sensor acceptance for later.

## Prompt:
10/3/2026, 12:10:44 PM

That message was a check-in timer I had set earlier while waiting on the code audits, not a new request. Stages 17–20 are already finished, so there's nothing left to continue.

- **Commits:** all four stages are committed (`4ff5f76`, `7da6833`, `2697f7c`, `7af5691`) and not pushed.
- **Tests:** backend 506, Booster package 114 and frontend 277 all pass, and the production build works.
- **Working tree:** clean, and the Unitree project is unchanged.

The four decisions in my previous report still need your review before the next stage:
1. Unitree R1 is now selectable on the Motions page, so its motion catalog can be shown.
2. The motion mode `execute` was replaced by an explicit `physical` mode (always refused), plus a new `simulate` mode.
3. The Booster action interface is a new Python package outside the dashboard, and its real hardware connection isn't configured yet.
4. A new gap, G49: the existing runtime guard still accepts commands when the robot link is OFFLINE, STALE or ERROR, which must be tightened before any physical execution.

## Response:
10/3/2026, 12:10:47 PM · gpt-5-6-thinking

I’d approve **Stages 17-20 as software-complete**, with the four decisions handled like this:

1. **Unitree selectable on the Motions page: approve.**  
   This is fine **only if selection means “inspect/use the robot-neutral motion catalog and software/mock state,” not “robot is physically controllable.”** Keep the UI explicit about runtime/session prerequisites and physical execution being unavailable. Selectable ≠ operational.

2. **Replace `execute` with `simulate` + `physical`: approve.**  
   This is a cleaner contract. `simulate` is unambiguously nonphysical, while `physical` is explicit and can remain hard-refused. I prefer this over an overloaded `execute` flag because it makes accidental escalation much harder.

3. **New Booster action interface outside the dashboard: approve, with a boundary condition.**  
   That is actually the right place for it. The dashboard should consume an application-level action interface, not become the Booster command authority. Keep the real hardware backend unconfigured/default-disabled until hardware acceptance. The important architecture is:

```text
Dashboard
→ common motion API
→ Booster adapter
→ Booster action interface/package
→ real SDK backend later
```

not:

```text
Dashboard
→ Booster SDK directly
```

4. **G49: must stay open and becomes a pre-physical blocker.**  
   I would classify this as **BLOCKER BEFORE ANY PHYSICAL EXECUTION**. If the runtime guard currently permits commands while link state is `OFFLINE`, `STALE`, or `ERROR`, we should tighten that before any hardware mode can ever be enabled.

I’d define the intended command-permission policy approximately like this:

```text
CONNECTED
  normal commands allowed, subject to all other guards

CONNECTING
  motion commands blocked
  STOP may remain specially allowed if existing policy requires

RECONNECTING
  motion commands blocked

DEGRADED
  allowed only if the degradation does not affect the command path
  otherwise blocked by capability/health policy

STALE
  motion commands blocked

OFFLINE
  motion commands blocked

ERROR
  motion commands blocked
```

And separately:

```text
physical mode
  always refused until later hardware acceptance explicitly enables it
```

So the project status I’d record now is:

```text
Stages 17-20: PASS - software complete

Booster:
  action interface: implemented
  simulate mode: implemented
  physical backend: not configured
  physical execution: disabled

Unitree:
  motion catalog: available in dashboard
  selectable for motion inspection/software flow
  simulate/mock path: implemented
  physical execution: disabled

Tests:
  backend: 506 passed
  Booster package: 114 passed
  frontend: 277 passed
  production build: PASS

Unitree repo: unchanged
Working tree: clean

G49: OPEN - blocker before physical execution
```

The next stage should be **Stage 21 - Runtime Command Guard Hardening**, focused specifically on closing G49 before we continue toward any hardware-enable work.

## Prompt:
10/3/2026, 12:56:23 PM

next 21,22's prompt

## Response:
10/3/2026, 12:56:25 PM · gpt-5-6-thinking

Yes. I’d make **Stage 21 = Runtime Command Guard Hardening** and **Stage 22 = Physical-Execution Policy & Hardware-Absent Acceptance Harness**.

Use this combined prompt:

**document: Stages 21-22 - Runtime Command Guard Hardening + Physical Execution Policy & Hardware-Absent Acceptance**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Stages 17-20 are complete and committed:

- Stage 17: `4ff5f76`
- Stage 18: `7da6833`
- Stage 19: `2697f7c`
- Stage 20: `7af5691`

Nothing is pushed.

Current validated state:

- backend tests: 506 passed
- Booster package tests: 114 passed
- frontend tests: 277 passed
- production build: PASS
- working tree: clean
- Unitree project: unchanged

Important current decisions:

1. Unitree R1 is selectable on the Motions page for catalog/software-flow visibility.
2. Motion modes are:
   - `dry_run`
   - `simulate`
   - `physical`
3. `physical` is always refused.
4. Booster high-level action interface is a separate Python package outside the dashboard.
5. Booster real hardware connection is not configured yet.
6. Unitree real physical motion remains disabled.
7. No physical robot is currently available.
8. G49 is OPEN:

`The existing runtime guard still accepts commands when robot link state is OFFLINE, STALE, or ERROR.`

G49 is a BLOCKER before any physical execution can ever be enabled.

Before changing anything:

1. verify current branch and HEAD;
2. verify `HEAD` contains `7af5691`;
3. inspect Stage 10 runtime guard implementation;
4. inspect Stage 20 motion lifecycle/request handling;
5. inspect Teleop and Motions command paths;
6. inspect health/connection state definitions;
7. inspect current Booster and Unitree adapter behavior;
8. do not start Stage 23.

# GLOBAL HARDWARE POLICY

There is still NO physical Booster T2 and NO physical Unitree R1 available.

Therefore:

- finish every software behavior possible now;
- use mocks/fakes/contract tests/failure injection;
- do not leave software logic incomplete merely because hardware is absent;
- physical observations only may remain `[IMPLEMENTED - TEST LATER]`.

Do not fake hardware PASS.

# ============================================================
# STAGE 21 - RUNTIME COMMAND GUARD HARDENING
# ============================================================

# OBJECTIVE

Close G49 by making command permission depend correctly on connection state, runtime state, capability state, and execution mode.

This stage must establish one authoritative command-permission policy used by Teleop, Motions, and future command paths.

Do not add a second independent guard.

# 21.1 AUDIT CURRENT GUARD

Trace the existing Stage 10 guard.

Document exactly what it currently checks:

- selected robot;
- target robot;
- switching;
- runtime state;
- connection state;
- command availability;
- execution mode;
- capability state.

Find why OFFLINE, STALE, or ERROR currently pass.

# 21.2 DEFINE COMMAND-PERMISSION MATRIX

Create one explicit table for command permission.

At minimum define behavior for:

- CONNECTED
- CONNECTING
- RECONNECTING
- DEGRADED
- STALE
- OFFLINE
- ERROR

Also include runtime states such as:

- UNLOADED
- LOADING
- RUNNING
- STOPPING
- FAILED
- UNAVAILABLE

Do not conflate runtime state with connection state.

# 21.3 NORMAL COMMAND POLICY

Default policy should be:

## CONNECTED

Normal commands may proceed, subject to all other guards.

## CONNECTING

Normal commands blocked.

Existing STOP exception may remain if current policy intentionally permits it.

## RECONNECTING

Normal commands blocked.

## STALE

Normal commands blocked.

## OFFLINE

Normal commands blocked.

## ERROR

Normal commands blocked.

## DEGRADED

Do not use a blanket rule without evidence.

If the degradation affects only an unrelated optional subsystem, command execution may remain allowed.

If command-path health is degraded, block.

Represent this through structured reasons/capability impact rather than guessing.

# 21.4 STOP SPECIAL CASE

Audit STOP behavior separately.

Do not assume all STOP operations are equivalent.

Teleop motion STOP may be permitted in states where normal movement is blocked, only if:

- the backend target is still known;
- the route semantics are safe;
- current project policy already permits it.

Do not call this E-STOP.

Do not expand STOP beyond existing semantics.

# 21.5 PHYSICAL MODE

`physical` must remain denied regardless of connection state.

Even when:

- CONNECTED
- RUNNING
- healthy

physical must still fail because hardware acceptance has not enabled it.

The command guard must not become the only physical safety gate.

# 21.6 DRY_RUN AND SIMULATE

Clarify software-only behavior.

`dry_run`:
- should not require a physical robot connection if it only validates static/request rules;
- should still require a valid robot identity and capability.

`simulate`:
- may run with a mock/software backend according to the existing Stage 18-20 architecture;
- should not be blocked merely because physical link is offline if the selected execution backend is explicitly simulation-only.

This distinction is important.

Do not globally apply physical-link rules to software-only execution modes.

# 21.7 TELEOP POLICY

Teleop is different from simulation-only motions.

Real Teleop movement commands depend on robot connectivity.

Test:

- CONNECTED → allowed subject to deadman/lease/etc.
- CONNECTING → movement blocked
- RECONNECTING → blocked
- STALE → blocked
- OFFLINE → blocked
- ERROR → blocked

Preserve STOP exception only where current policy supports it.

# 21.8 MOTION POLICY

For Motions:

`dry_run`
- allowed without physical connectivity if validation is software-only.

`simulate`
- allowed through mock/software backend.

`physical`
- always refused.

If a future real physical execution backend exists, it must later require CONNECTED + runtime ready + all physical acceptance gates.

# 21.9 UNITREE SESSION PREREQUISITES

Preserve Unitree conditions:

- commands enabled;
- initialized;
- armed;
- runtime available;
- capability available.

Do not let connection-state hardening bypass these prerequisites.

# 21.10 BOOSTER PREREQUISITES

Preserve Booster:

- existing action validator;
- teleop deadman;
- watchdog;
- lease/session behavior;
- runtime ownership;
- adapter authority.

# 21.11 STRUCTURED REJECTION REASONS

Normalize reasons such as:

- robot_offline
- telemetry_stale
- connection_error
- reconnecting
- connecting
- runtime_failed
- runtime_unavailable
- switching
- commands_disabled
- capability_unavailable
- physical_execution_disabled

Use existing common error envelope.

Do not expose raw exceptions.

# 21.12 ONE GUARD API

Centralize policy in one reusable guard/policy layer.

Do not scatter:

`if offline`
`if stale`
`if error`

across Teleop and Motions separately.

Robot-specific prerequisites may remain adapter/service-specific, but common lifecycle/connection policy should be centralized.

# 21.13 CROSS-ROBOT RULE

A command for robot A must never be validated using robot B's connection/runtime state.

Add tests.

# 21.14 STALE STATE

Clarify what makes STALE.

Reuse Stage 11 freshness policy.

Do not invent another stale timer.

Test boundary conditions around stale transitions using fake clock/time injection if available.

# 21.15 CONNECTION RECOVERY

Test:

OFFLINE → CONNECTING → CONNECTED

and:

CONNECTED → STALE → RECONNECTING → CONNECTED

Ensure command permission changes correctly at every state.

No stale cached permission.

# 21.16 FAILURE INJECTION

Inject:

- runtime failure;
- connection error;
- stale telemetry;
- switching in progress;
- capability unavailable;
- backend unavailable.

Confirm no command escapes.

# 21.17 API TESTS

Add tests across:

- Teleop movement
- Teleop STOP
- motion dry_run
- motion simulate
- motion physical

for every relevant connection state.

Use parameterized tables where practical.

# 21.18 FRONTEND

Do not redesign pages.

Ensure frontend consumes backend rejection/state correctly.

UI may disable controls earlier for UX, but backend remains authoritative.

# 21.19 ARCHITECTURE GUARD

Add a test preventing command paths from bypassing the central runtime/connection guard.

# 21.20 BREAK TESTS

Verify tests fail if:

1. OFFLINE movement is allowed;
2. STALE movement is allowed;
3. ERROR movement is allowed;
4. physical mode is allowed when connected;
5. simulate mode is incorrectly blocked solely by physical-link offline state;
6. robot A command checks robot B health;
7. Teleop bypasses the common guard;
8. motion execute bypasses the common guard.

Restore code after each.

# 21.21 DOCUMENTATION

Create:

`dashboard/docs/stage21_runtime_command_guard.md`

Document:

- previous bug;
- final permission matrix;
- Teleop policy;
- motion mode policy;
- STOP exception;
- degraded semantics;
- Unitree prerequisites;
- Booster prerequisites;
- structured errors;
- recovery behavior;
- G49 resolution.

# STAGE 21 SUCCESS

Stage 21 PASS means:

- G49 closed;
- OFFLINE/STALE/ERROR cannot run real robot movement commands;
- simulation-only execution still works correctly without hardware;
- physical remains hard-disabled;
- all command paths use the central policy.

# ============================================================
# STAGE 22 - PHYSICAL EXECUTION POLICY & HARDWARE-ABSENT ACCEPTANCE
# ============================================================

# OBJECTIVE

Build the complete software-side physical-execution gate and acceptance harness now, without enabling hardware.

The goal is to make the project ready for later hardware acceptance by ensuring physical execution has multiple explicit prerequisites and cannot be enabled accidentally.

Stage 22 should NOT physically execute anything.

# 22.1 DEFINE PHYSICAL EXECUTION GATE

Create one explicit policy object/service for physical-mode permission.

Do not hide policy in random booleans.

Possible concept:

`PhysicalExecutionPolicy`

It should evaluate software prerequisites but return DENIED under the current project policy.

# 22.2 REQUIRED PREREQUISITES

Model prerequisites for eventual physical execution.

Common prerequisites should include at least:

- physical mode explicitly requested;
- robot supports physical execution;
- physical backend configured;
- physical execution policy enabled;
- active robot matches target;
- connection CONNECTED;
- runtime RUNNING/ready;
- command capability available;
- no switching;
- no stale/error/offline state;
- robot-specific session prerequisites satisfied;
- hardware acceptance flag/status present.

Do not make all robots share identical robot-specific prerequisites.

# 22.3 HARDWARE ACCEPTANCE FLAG

Introduce a clear machine-readable hardware acceptance state if one does not already exist.

For now:

Booster:
`NOT_ACCEPTED`

Unitree:
`NOT_ACCEPTED`

This must not be user-toggleable from the normal dashboard.

Do not create a UI checkbox that enables real hardware.

# 22.4 PHYSICAL BACKEND CONFIGURATION

Represent whether a real physical backend is configured.

Booster:
currently not configured.

Unitree:
runtime/session prerequisites may exist, but physical acceptance still false.

Expose this state for diagnostics.

# 22.5 SOFTWARE VS HARDWARE READINESS

Keep separate:

- software_execution_ready;
- physical_backend_configured;
- hardware_acceptance_complete;
- physical_execution_allowed.

Do not collapse them.

# 22.6 HARD DENY DEFAULT

Default result:

`physical_execution_allowed = false`

even if all other software conditions appear healthy.

A future hardware acceptance stage must explicitly change the policy.

# 22.7 NO ENVIRONMENT VARIABLE BACKDOOR

Audit configuration.

There must not be a simple undocumented env var such as:

`ENABLE_REAL_ROBOT=true`

that bypasses acceptance.

If physical enable configuration exists, it must still require hardware acceptance state and all guards.

# 22.8 BOOSTER PHYSICAL POLICY

Model:

- Booster action interface present;
- real hardware backend configured? currently false;
- physical acceptance? false;
- command guard state;
- physical execution allowed? false.

# 22.9 UNITREE PHYSICAL POLICY

Model:

- R1 runtime configured;
- command enabled;
- initialized;
- armed;
- DDS ownership;
- physical acceptance false;
- physical execution allowed false.

Do not construct runtime just to display static physical-policy status.

# 22.10 ACCEPTANCE HARNESS

Create a hardware-absent acceptance harness that can validate every prerequisite independently.

Use fakes for:

- connected/disconnected;
- runtime ready/failed;
- backend configured/unconfigured;
- accepted/not accepted;
- initialized/armed;
- stale/healthy;
- capability available/unavailable.

# 22.11 TRUTH TABLE TESTS

Create comprehensive table-driven tests.

For physical execution, prove:

only the theoretical fully-valid combination could pass the software prerequisites,

but under current policy:

hardware acceptance false
→ final physical permission false.

Test hundreds of combinations if parameterization makes this practical.

# 22.12 SECURITY / BYPASS TESTS

Verify physical execution cannot be enabled by:

- frontend request field alone;
- modifying execution mode to `physical`;
- legacy route;
- `active` robot alias;
- direct common service call;
- missing health data;
- stale cached state;
- switching;
- backend reconnect;
- malformed acceptance data.

# 22.13 LEGACY ROUTES

Any legacy Teleop/Motion aliases must still pass through:

- explicit target rules;
- central runtime guard;
- physical execution policy.

No compatibility route may bypass protection.

# 22.14 FRONTEND PRESENTATION

Expose physical status truthfully.

Examples:

- Physical execution disabled
- Hardware backend not configured
- Hardware acceptance pending
- TEST LATER

Do not add an enable button.

# 22.15 API STATUS

If useful, expose a read-only robot-scoped diagnostics/status endpoint or fields containing:

- software execution ready;
- physical backend configured;
- hardware acceptance status;
- physical execution allowed;
- reasons.

Prefer extending an existing runtime/health/config model over adding unnecessary APIs.

# 22.16 ACCEPTANCE MATRIX DOCUMENT

Create a formal hardware acceptance checklist for later real-device work.

Separate:

## Booster

Potential later checks:

- network reachability;
- SDK connection;
- built-in action catalog;
- StandUp/known-safe action;
- command rejection when disconnected;
- STOP behavior;
- timeout;
- link loss;
- completion status;
- physical limits;
- restart recovery.

## Unitree

Potential later checks:

- Ethernet/DDS connection;
- R1 runtime construction;
- state reader;
- initialize;
- arm;
- safe high-level action;
- StopMove;
- link loss;
- completion status;
- restart limitations;
- DDS no-shutdown behavior.

Do not run these now.

Mark each:

`[IMPLEMENTED - TEST LATER]`

where software support exists.

# 22.17 MOCK HARDWARE ACCEPTANCE MODE

If useful, implement test-only dependency injection that lets tests simulate:

`hardware_acceptance_complete = true`

This must be test-only/injected, not available from production UI or normal environment configuration.

Use it to prove that even an accepted device still requires all other guards.

# 22.18 FUTURE ENABLE PATH TEST

Test hypothetical:

hardware accepted
+ backend configured
+ CONNECTED
+ runtime ready
+ capability available
+ robot-specific prerequisites satisfied

→ software policy can theoretically return allowed.

This proves the architecture is complete.

Production/default state must still deny.

# 22.19 FRONTEND TESTS

Test:

- physical disabled badge;
- backend-not-configured reason;
- hardware acceptance pending reason;
- Unitree prerequisite status;
- no enable control;
- simulate still usable where allowed;
- physical request rejection displayed correctly.

# 22.20 BREAK TESTS

Verify tests catch:

1. hardware acceptance check removed;
2. physical backend configuration check removed;
3. offline check removed;
4. stale check removed;
5. runtime readiness check removed;
6. Unitree arm check removed;
7. frontend gains a physical-enable button;
8. physical mode accepted through legacy route;
9. test-only acceptance override leaks into production;
10. config env var alone enables physical execution.

Restore code after each.

# 22.21 VISUAL VALIDATION

If browser available, inspect:

- Motions
- Teleop
- Overview
- Settings

for physical execution status.

If no browser:

`Visual validation: NOT PERFORMED`

Keep visual gap open.

# 22.22 DOCUMENTATION

Create:

`dashboard/docs/stage22_physical_execution_policy.md`

Document:

1. goal;
2. current physical policy;
3. prerequisite model;
4. hardware acceptance state;
5. backend configuration state;
6. Booster rules;
7. Unitree rules;
8. default deny;
9. test-only injection;
10. future enable path;
11. frontend behavior;
12. API/status behavior;
13. bypass prevention;
14. physical acceptance matrix;
15. `[IMPLEMENTED - TEST LATER]` list;
16. Stage 23 entry criteria.

# ============================================================
# COMBINED TEST REQUIREMENTS
# ============================================================

Run after Stage 21 and again after Stage 22:

## BACKEND

- full pytest
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`
- runtime guard tests
- Teleop tests
- Motions tests
- Booster action tests
- Unitree action tests
- lifecycle/idempotency tests
- cross-robot tests
- physical policy tests
- architecture guards
- failure injection

## BOOSTER PACKAGE

Run the entire Booster high-level action package test suite.

## FRONTEND

- full vitest
- Teleop
- Motions
- Overview
- status/health
- physical-policy UI tests
- architecture guards

## STATIC / BUILD

- pyflakes
- `tsc -b`
- production build
- any existing lint/static checks

# NO DEVICE TESTING REQUIREMENT

Since no robot exists, maximize:

- fake-clock tests;
- strict mocks;
- deterministic state transitions;
- failure injection;
- table-driven policy tests;
- fresh-interpreter SDK contract tests;
- architecture guards.

Do not skip a software test merely because hardware is missing.

# UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end of each stage:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected: empty.

# GIT WORKFLOW

Do not push.

Use one commit per passing stage.

Recommended commit messages:

Stage 21:

`stage 21. harden runtime command guard`

Stage 22:

`stage 22. add physical execution policy and acceptance harness`

If a stage is PARTIAL but has coherent valuable work, report it and wait for review before committing unless explicitly instructed otherwise.

# FINAL REPORT

Return separate Stage 21 and Stage 22 sections.

## Stage 21

1. PASS/PARTIAL/FAIL
2. existing guard bug
3. final connection permission matrix
4. runtime-state matrix
5. Teleop behavior
6. STOP behavior
7. dry_run behavior
8. simulate behavior
9. physical behavior
10. degraded behavior
11. structured rejection reasons
12. cross-robot isolation
13. recovery behavior
14. tests
15. break tests
16. G49 status

## Stage 22

17. PASS/PARTIAL/FAIL
18. physical policy architecture
19. prerequisite model
20. hardware acceptance state
21. physical backend configuration
22. Booster policy
23. Unitree policy
24. default deny behavior
25. test-only acceptance injection
26. future theoretical allow path
27. legacy-route protection
28. frontend status
29. hardware acceptance matrix
30. tests
31. break tests

## Combined

32. backend full-test result
33. Booster package result
34. frontend result
35. typecheck/build
36. static checks
37. visual-validation status
38. Unitree repo status
39. gaps closed
40. gaps reduced
41. gaps remaining
42. `[IMPLEMENTED - TEST LATER]` list
43. Stage 23 readiness
44. Stage 21 commit
45. Stage 22 commit
46. final `git status --short`
47. final `git log -6 --oneline`

Do not start Stage 23.

# SUCCESS CRITERION

Stages 21-22 are complete when:

- G49 is closed;
- OFFLINE/STALE/ERROR cannot run real robot movement commands;
- software simulation remains available without hardware where intended;
- physical mode remains impossible by default;
- hardware acceptance is an explicit required gate;
- backend configuration is a separate required gate;
- legacy routes cannot bypass protection;
- no UI control can enable real motion;
- all hardware-independent tests pass;
- only real-device acceptance remains `[IMPLEMENTED - TEST LATER]`.

After these, the next logical stage is **Stage 23 - Sensors Page / Sensor Data Normalization**, unless your existing roadmap assigns Stage 23 differently.

## Prompt:
10/3/2026, 1:44:28 PM

Written for (the two stage docs): engineers continuing the staged dashboard.\
\
\# Stages 21–22: both PASS\
\
G49 is closed: OFFLINE, STALE and ERROR links (and connecting, reconnecting or degraded ones) can no longer run any robot movement command. Physical execution now has one explicit policy that denies it for both robots in every state, and nothing at runtime can switch it on. Each stage is one commit on its own branch, nothing is pushed, and the Unitree project is unchanged. Visual validation was \*\*NOT PERFORMED\*\* (no browser).\
\
\*\*Decisions for you:\*\*\
\- \*\*Dry runs and simulations no longer depend on the robot's runtime or link.\*\* They only need the target robot active and no switch in progress. As a result, a selected Unitree R1 can now be validated and simulated in the normal Booster-run backend; its physical requests are still refused. Its simulation runs the real R1 command chain, which loads the Unitree SDK modules into that backend process but starts no DDS. I tested that this works alongside a live ROS 2 node in the same process.\
\- \*\*STOP keeps its Stage 10 rule:\*\* it is accepted in every link state while the runtime is running, because it only stops motion. Your brief allowed this only where existing policy permits it, which it does. If you want STOP refused when the robot is OFFLINE or ERROR, that's a one-row change.\
\- \*\*API change:\*\* refusal reasons are renamed. \`connection\` became \`connecting\`, \`reconnecting\`, \`telemetry_stale\`, \`robot_offline\`, \`connection_error\` or \`command_path_degraded\`; \`runtime_state\` became \`runtime_failed\` or \`runtime_unavailable\`.\
\- \*\*Your brief was cut off\*\* after "COMBINED TEST REQUIREMENTS → BACKEND"; I ran the same checks as in earlier stages.\
\
\*\*Stage 21: runtime command guard (PASS, \`1377935\`)\*\*\
\- \*\*Root cause:\*\* with the runtime running, the old guard refused only CONNECTING and RECONNECTING links, so OFFLINE, STALE, DEGRADED and ERROR all passed.\
\- \*\*Fix:\*\* one policy file, \`command_policy.py\`, now decides every lifecycle and connection refusal by command kind, using only the target robot's own state:\
\
&#x20; \| Kind | Covers | Allowed when |\
&#x20; \|---|---|---|\
&#x20; \| movement | teleop velocity, deadman, execute request; physical motions | runtime RUNNING and the command path CONNECTED |\
&#x20; \| stop | teleop STOP | runtime RUNNING, any link state |\
&#x20; \| software | dry run, simulate | always, except during a robot switch |\
\
\- \*\*DEGRADED:\*\* decided from which connection hops a command actually travels, not guessed. Today every hop is on the command path, so DEGRADED blocks movement.\
\- \*\*Visible to the UI:\*\* the runtime snapshot reports a permission per kind, and the Teleop and Motions pages follow it.\
\
\*\*Stage 22: physical execution policy (PASS, \`3d95bb0\`)\*\*\
\- \*\*Twelve named prerequisites:\*\* support, backend configured, project policy, active target, no switch, runtime ready, link connected, telemetry fresh, capability, robot-specific prerequisites (Unitree: enabled, initialized, armed, DDS owned; unknown is never counted as met), and hardware acceptance.\
\- \*\*Production values:\*\* both robots \`NOT_ACCEPTED\`, project policy disabled.\
\- \*\*Defence in depth:\*\* the robots' own gates still apply afterwards (the Booster action port's physical switch, and the Unitree adapter and R1 session).\
\- \*\*Future enable path:\*\* a test-only injected policy, with a fake RPC transport and never hardware, shows that an accepted, fully prepared robot would reach acknowledgement. The same test shows the other gates still refuse offline, protected or invalid requests.\
\- \*\*Status:\*\* read-only on the Motions page (the reasons, acceptance pending, Unitree prerequisites), with no enable control anywhere.\
\
\| Check | Stage 21 | Stage 22 |\
\|---|---|---|\
\| Backend tests | 866 passed | 903 passed |\
\| Booster package tests | 114 passed | 114 passed |\
\| Frontend tests | 281 passed | 286 passed |\
\| \`tsc -b\`, build, pyflakes | clean | clean |\
\| Break checks (code broken on purpose) | 8 of 8 caught | 10 of 10 caught |\
\
Notable tests:\
\- every one of the 420 policy combinations;\
\- every command kind over HTTP for every runtime and connection state;\
\- real link recovery sequences and STALE boundaries;\
\- the full 4096-case truth table for physical execution (only the all-met combination passes);\
\- bypass attempts: extra fields, legacy route, \`active\` alias, direct service call, switching;\
\- an audit of every environment variable the backend reads.\
\
\*\*Gaps:\*\*\
\- Closed: G49.\
\- New: G50 (hardware acceptance not yet run; the checklist is in the Stage 22 doc).\
\- Still open: G2, G17, G42, G44, G47, G48. G48 is reduced for software modes.\
\
\*\*\`[IMPLEMENTED — TEST LATER]\`:\*\* the Booster RPC hardware backend; Unitree physical dispatch through \`R1Robot.command\`; real initialized/armed facts; and every item of the Booster and Unitree hardware acceptance checklist.\
\
\*\*Git:\*\*\
\- Branches: \`feature/stage21-runtime-command-guard\` (\`1377935\`) → \`feature/stage22-physical-execution-policy\` (\`3d95bb0\`).\
\- \`git status --short\`: empty.\
\- \`git diff --stat -M 7af5691 HEAD\`: 54 files changed, 2393 insertions(+), 232 deletions(-).\
\- Unitree project: \`git status --short\` is empty.\
\
Docs: [stage21_runtime_command_guard.md]\(dashboard/docs/stage21_runtime_command_guard.md), [stage22_physical_execution_policy.md]\(dashboard/docs/stage22_physical_execution_policy.md)

## Response:
10/3/2026, 1:44:34 PM · gpt-5-6-thinking

I’d approve **Stages 21 and 22 as PASS**.

The two design decisions are both reasonable, with one note on STOP semantics.

Your Stage 21 policy is clean:

```text
movement
  requires runtime RUNNING + command path CONNECTED

stop
  requires runtime RUNNING
  link state may be anything

software
  dry_run / simulate
  allowed independent of physical link/runtime
  except while robot switching
```

That separation is exactly what we want. `dry_run` and `simulate` are software operations, so tying them to physical-link health would be unnecessarily restrictive.

I also approve allowing Unitree simulation in the Booster-hosted backend **provided DDS is not started and no physical session is initialized**. Loading the Unitree SDK modules into the process is acceptable if the tests confirm coexistence with ROS 2 and there is no hidden transport initialization.

For STOP, I would **keep the current Stage 10 behavior for now**:

```text
STOP:
  runtime RUNNING
  any link state
```

I would not change that row yet. A stop command is intentionally more permissive than motion, and refusing it merely because telemetry or the link state is stale could remove a useful last command path. Stage 43 is the better place to make the final STOP/operator-safety decision.

The renamed refusal reasons are also an improvement. They are much more actionable than generic `connection` or `runtime_state`:

```text
connecting
reconnecting
telemetry_stale
robot_offline
connection_error
command_path_degraded
runtime_failed
runtime_unavailable
```

Stage 22 also looks strong. The important architectural result is that physical permission is now a conjunction of explicit prerequisites rather than a loose boolean:

```text
support
+ backend configured
+ project policy
+ active target
+ no switch
+ runtime ready
+ link connected
+ telemetry fresh
+ capability
+ robot-specific prerequisites
+ hardware acceptance
→ theoretical physical permission
```

and production still forces:

```text
project policy = disabled
hardware acceptance = NOT_ACCEPTED
physical_execution_allowed = false
```

That is exactly the right default-deny model.

The 4096-case truth-table test is especially valuable here because it proves there is no accidental alternative path through the prerequisite matrix.

I’d record the current state as:

```text
Stage 21: PASS
  commit: 1377935
  G49: CLOSED

Stage 22: PASS
  commit: 3d95bb0

Backend: 903 passed
Booster package: 114 passed
Frontend: 286 passed
TypeScript/build/pyflakes: PASS
Unitree repo: unchanged
Working tree: clean
Visual validation: still pending
```

And the remaining gaps:

```text
G2   Unitree session initialization/arm integration
G17  protected/hazardous Unitree actions
G42  visual validation
G44  clickable STOP / final STOP operator policy
G47  remaining motion/runtime integration gap from earlier work
G48  reduced for software execution modes
G50  real hardware acceptance not yet performed
```

The `[IMPLEMENTED - TEST LATER]` items should stay exactly that way:

```text
Booster real RPC hardware backend
Unitree physical dispatch through R1Robot.command
real initialized/armed Unitree facts
Booster hardware acceptance checklist
Unitree hardware acceptance checklist
```

The next logical stage is **Stage 23 - Sensors Page / Robot-Neutral Sensor Data Normalization**.

## Prompt:
10/3/2026, 1:48:07 PM

Stage23~26

## Response:
10/3/2026, 1:48:10 PM · gpt-5-6-thinking

Next I’d structure the roadmap like this:

- **Stage 23 - Sensors Page + Robot-Neutral Sensor Data Model**
- **Stage 24 - Safety Page + Safety-State Normalization**
- **Stage 25 - Perception Page + Perception Data Integration**
- **Stage 26 - Navigation Page + Navigation State/Command Integration**

Because you still have **no physical Booster T2 or Unitree R1**, the rule remains: finish all software, mocks, contracts, state machines, failure injection, frontend/backend tests, and integration plumbing now; leave only true physical acceptance as `[IMPLEMENTED - TEST LATER]`.

Use this combined prompt.

**document: Stages 23-26 - Sensors, Safety, Perception, and Navigation**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Stages 01-22 are complete through:

Stage 21:
`1377935`

Stage 22:
`3d95bb0`

Current validated state after Stage 22:

- backend tests: 903 passed
- Booster package tests: 114 passed
- frontend tests: 286 passed
- TypeScript/build/pyflakes: clean
- Unitree repository: unchanged
- physical execution: disabled
- hardware acceptance: NOT_ACCEPTED
- visual validation: still not performed

Important closed/reduced gaps:

- G49 CLOSED - runtime command guard hardened
- physical execution has explicit default-deny policy
- dry_run/simulate are software-only and independent of physical robot link
- physical mode remains denied

Still open includes:

- G2 - Unitree initialize/arm integration
- G17 - protected/hazardous Unitree actions
- G42 - visual validation
- G44 - final STOP/operator-control policy
- G47/G48 - remaining integration gaps
- G50 - hardware acceptance not performed

# GLOBAL NO-DEVICE RULE

There is currently:

- NO physical Booster T2
- NO physical Unitree R1

Complete every software feature possible without hardware.

Use:

- mock feeds;
- strict typed fixtures;
- contract tests;
- fake clocks;
- failure injection;
- recorded/static fixtures where available;
- adapter doubles;
- deterministic state machines;
- architecture tests;
- cross-robot tests.

Only actual hardware observations may remain:

`[IMPLEMENTED - TEST LATER]`

Never fake hardware PASS.

# PERMANENT ARCHITECTURE RULES

All four stages must preserve:

Browser
→ common frontend
→ common robot-scoped backend
→ RobotRegistry
→ RobotAdapter
→ robot-specific application/runtime
→ vendor-supported interface

Common code must not directly import:

- Booster SDK
- Unitree SDK command implementations
- ROS-specific Booster implementation classes
- Unitree DDS command classes

No custom motion controller.
No LowCmd.
No direct joints.
No direct motors.

Do not start Stage 27.

# ============================================================
# STAGE 23 - SENSORS PAGE + ROBOT-NEUTRAL SENSOR MODEL
# ============================================================

# OBJECTIVE

Make the Sensors page fully robot-neutral and define one common sensor-data model capable of representing both Booster T2 and Unitree R1 without forcing Booster-shaped telemetry onto Unitree.

This stage should address remaining telemetry-schema debt such as:

- G6
- G41

where practical.

# 23.1 AUDIT EXISTING SENSORS

Inspect:

- Sensors page
- telemetry endpoint/model
- Booster feed
- Unitree state model
- health/status
- current sensor cards
- joint summary
- IMU
- battery
- temperatures
- compute
- network
- camera/LiDAR placeholders
- frontend polling/data ownership

Identify every Booster-specific assumption.

# 23.2 COMMON SENSOR SNAPSHOT

Create/normalize a common sensor snapshot.

It should be able to represent optional groups such as:

- joints
- IMU
- battery
- temperatures
- compute
- network
- odometry
- contact state
- cameras
- depth
- LiDAR
- microphones/audio
- robot-specific sensors

Do not require every robot to provide every group.

# 23.3 SENSOR GROUP MODEL

Each sensor group should support:

- supported
- available
- freshness
- timestamp
- state
- values
- issue/reason
- source

Do not use fake zeros for missing data.

# 23.4 JOINT MODEL

Remove Booster-specific joint assumptions from the common layer.

Common joint data should support:

- name
- position
- velocity if available
- effort/torque if available
- temperature if available
- status/freshness

Do not require identical joint counts.

Do not assume Booster and Unitree have the same joint names.

# 23.5 IMU

Normalize where available:

- orientation
- angular velocity
- linear acceleration

Preserve units explicitly.

Do not fabricate unavailable components.

# 23.6 BATTERY

Neither robot currently necessarily reports battery through the common model.

Represent:

- unsupported
- unavailable
- unknown

rather than fake percentages.

# 23.7 SENSOR FRESHNESS

Reuse Stage 11 stale/freshness policy.

Do not create another timer system.

Sensor-level freshness may be more granular than robot-level freshness.

# 23.8 BOOSTER

Preserve all existing Booster telemetry.

Translate it into the common sensor snapshot through Booster adapter/path.

Do not remove useful Booster-specific detail.

Put truly robot-specific data under extensions/details.

# 23.9 UNITREE

Use only state that can be obtained without unsafe runtime activation.

If Unitree state is mock/simulated:

label it clearly.

Do not start DDS just to render metadata.

# 23.10 FRONTEND SENSORS PAGE

Recommended structure:

PageHeader
→ robot/sensor availability summary
→ sensor freshness summary
→ joint section
→ IMU
→ power/battery
→ temperatures
→ compute/network
→ other sensor groups

Only render groups that are supported/relevant.

# 23.11 NO FAKE DATA

For unavailable sensors:

show:
- Not available
- Not reported
- Integration pending
- Test later

Do not fill zero values.

# 23.12 TESTS

Test:

- Booster sensor normalization
- Unitree sensor normalization
- different joint counts
- missing velocity/effort
- no battery
- stale IMU
- fresh joint data
- unavailable sensor
- unsupported sensor
- no cross-robot telemetry leakage
- stale old-robot reply ignored
- metadata query does not start Unitree DDS
- frontend does not require Booster-only fields

# 23.13 BREAK TESTS

Catch at least:

- hard-coded Booster joint count
- fake battery 0%
- Unitree state mapped as Booster shape
- stale Booster data shown after switching to Unitree
- Unitree metadata starting DDS
- direct robot-specific import in common sensor code

# 23.14 DOC

Create:

`dashboard/docs/stage23_sensor_normalization.md`

# STAGE 23 SUCCESS

PASS when:

- Sensors page is robot-neutral;
- common sensor model handles both robots;
- no fake missing data;
- sensor freshness is explicit;
- cross-robot isolation holds;
- G6/G41 are closed or honestly reduced.

# ============================================================
# STAGE 24 - SAFETY PAGE + SAFETY-STATE NORMALIZATION
# ============================================================

# OBJECTIVE

Create one robot-neutral safety/status presentation without inventing a second safety controller.

Dashboard safety is OBSERVATION + POLICY PRESENTATION.

The dashboard is not allowed to become the robot safety authority.

# 24.1 AUDIT SAFETY SOURCES

Inspect current:

- Safety page
- runtime guard
- physical execution policy
- health issues
- Booster safety state
- Unitree command/session prerequisites
- hardware acceptance state
- STOP semantics
- stale/offline/error state
- hazardous action metadata

# 24.2 COMMON SAFETY SNAPSHOT

Create one read-only common safety snapshot capable of representing:

- command permission
- connection safety
- runtime safety
- physical execution permission
- hardware acceptance
- session prerequisites
- hazardous-action protection
- robot-reported safety state where available
- warnings
- faults
- unknown states

Do not imply a state is safe when unknown.

# 24.3 DISTINGUISH POLICY VS ROBOT FACT

Each field should make clear whether it is:

- dashboard policy
- backend/runtime fact
- robot-reported fact
- unavailable/unknown

Do not merge them into one green/red boolean.

# 24.4 BOOSTER

Expose existing Booster safety-related facts only.

Do not invent e-stop or joint-limit authority if not present in this project.

# 24.5 UNITREE

Represent:

- commands enabled
- initialized
- armed
- DDS ownership
- hazardous command protection
- physical acceptance

Unknown must remain unknown.

# 24.6 STOP

Do not redefine STOP in Stage 24.

Keep Stage 21 behavior.

G44 remains Stage 43 unless only read-only labeling is changed.

# 24.7 HAZARDOUS ACTIONS

Use Stage 19 hazard classification.

Examples like:

- ZeroTorque
- Damp
- StandToLie

must remain visibly protected/disabled according to current policy.

Do not enable them.

# 24.8 SAFETY PAGE LAYOUT

Recommended:

PageHeader
→ overall safety/policy summary
→ command permission
→ physical execution
→ hardware acceptance
→ robot-specific prerequisites
→ active warnings/faults
→ hazardous actions summary

No control to bypass policy.

# 24.9 NO ENABLE SWITCH

There must be no UI switch that enables:

- physical execution
- hardware acceptance
- armed state
- safety bypass

# 24.10 TESTS

Test:

- offline
- stale
- error
- connected
- physical-disabled
- hardware not accepted
- Unitree uninitialized
- Unitree unarmed
- hazardous action blocked
- unknown fact
- no fake green safe state
- no bypass control
- cross-robot isolation

# 24.11 BREAK TESTS

Catch:

- unknown displayed as safe
- physical enable toggle added
- hardware acceptance editable
- Unitree unarmed shown ready
- STOP relabeled E-STOP
- policy bypass

# 24.12 DOC

Create:

`dashboard/docs/stage24_safety_page.md`

# STAGE 24 SUCCESS

PASS when:

- Safety page truthfully presents policy and robot facts;
- no new safety authority is created;
- no hardware enable control exists;
- unknown/unavailable states remain explicit.

# ============================================================
# STAGE 25 - PERCEPTION PAGE + PERCEPTION DATA INTEGRATION
# ============================================================

# OBJECTIVE

Make the Perception page robot-neutral and create the common data contract for perception outputs.

Do not implement a new perception stack.

The dashboard displays outputs produced by robot/application perception systems.

# 25.1 AUDIT CURRENT PAGE

Inspect:

- Perception page
- camera placeholders
- detections
- segmentation
- depth
- point cloud
- object list
- frame freshness
- existing Booster data
- any Unitree perception capability
- mock data

# 25.2 COMMON PERCEPTION SNAPSHOT

Define optional sections such as:

- RGB camera
- depth
- detections
- segmentation
- point cloud metadata
- tracked objects
- frame timestamp
- source
- freshness
- capability state

Do not require all robots to provide all outputs.

# 25.3 DETECTION MODEL

A common detection may contain:

- class/label
- confidence
- bounding box
- track id optional
- timestamp
- source camera

Do not force YOLO-specific internal fields into common API.

# 25.4 IMAGE TRANSPORT

Do not redesign streaming architecture.

Stage 40 owns WebSocket/live streaming redesign.

Use current image/fixture/placeholder mechanisms.

# 25.5 BOOSTER

Expose existing Booster perception data where available.

If no runtime feed exists yet, show unavailable/test-later honestly.

# 25.6 UNITREE

Do not claim perception support unless source actually exists.

If integration pending, render that.

# 25.7 MOCK MODE

Create deterministic perception fixtures for software tests:

- no detections
- one detection
- many detections
- stale frame
- malformed frame metadata
- missing depth
- integration pending

# 25.8 PAGE LAYOUT

Recommended:

PageHeader
→ availability/freshness
→ primary camera view
→ detection/segmentation summary
→ object list
→ depth/point-cloud status
→ issues

# 25.9 PERFORMANCE

Do not introduce expensive high-frequency rerenders or huge fixtures.

# 25.10 TESTS

Test:

- empty detections
- one/many detections
- stale frame
- missing camera
- unsupported depth
- Unitree integration pending
- robot switch isolation
- no old frame leaking after switch
- no vendor-specific fields required

# 25.11 BREAK TESTS

Catch:

- Booster-only detection fields becoming required
- stale image shown as fresh
- old robot image after switch
- fake Unitree camera
- direct perception vendor import in common code

# 25.12 DOC

Create:

`dashboard/docs/stage25_perception_page.md`

# STAGE 25 SUCCESS

PASS when:

- Perception page is robot-neutral;
- fixtures/mock data are deterministic;
- no fake hardware/perception capability;
- cross-robot isolation holds;
- streaming architecture is not prematurely rewritten.

# ============================================================
# STAGE 26 - NAVIGATION PAGE + NAVIGATION STATE/COMMAND INTEGRATION
# ============================================================

# OBJECTIVE

Normalize Navigation into a common robot-neutral interface and ensure all navigation commands are explicit robot-scoped commands protected by existing command policies.

Do not implement a new navigation planner.

Use existing robot/application navigation capabilities only.

# 26.1 AUDIT CURRENT NAVIGATION

Inspect:

- Navigation page
- map view
- robot pose
- goal controls
- STOP button
- current legacy/new routes
- capability state
- robot-specific assumptions
- map source
- localization source
- navigation status
- Teleop STOP reuse

Identify G14 if still open:

Navigation STOP is not capability-aware.

# 26.2 COMMON NAVIGATION MODEL

Define common read state capable of representing:

- supported
- available
- map availability
- localization availability
- pose
- goal
- navigation state
- path metadata
- freshness
- error/reason

Do not require all robots to support navigation.

# 26.3 POSE MODEL

Use a robot-neutral pose:

- frame
- x
- y
- z if relevant
- orientation/yaw
- timestamp
- freshness

Do not hard-code ROS-specific names in frontend.

# 26.4 GOAL MODEL

Common goal request:

- explicit robot id
- target pose
- request id
- mode

Do not allow `active` as a command target.

# 26.5 COMMAND POLICY

Navigation commands must use Stage 21 central guard.

Physical navigation commands must remain denied unless explicitly allowed by Stage 22 policy.

Simulation-only navigation may be permitted if a software backend exists.

# 26.6 NAVIGATION STOP

Resolve G14 if possible.

Navigation STOP must be capability-aware.

If robot has no navigation capability:

do not send Teleop STOP as a fallback.

Do not assume stopping navigation == stopping teleop motion.

Use the correct robot/application navigation stop/cancel interface if one exists.

If no such interface exists:
- mark unsupported;
- do not fake it.

# 26.7 NO NEW NAVIGATION CONTROLLER

Do not create:

- planner
- SLAM algorithm
- local planner
- velocity controller
- path follower

This stage is dashboard integration only.

# 26.8 BOOSTER

Use only existing navigation state/command capabilities.

If unavailable:
show unavailable.

Do not invent ROS navigation commands unless already part of Booster application architecture.

# 26.9 UNITREE

Same rule.

Do not expose navigation unless actual application/runtime support exists.

# 26.10 MAP UI

Preserve existing map UI.

Normalize:

- robot pose
- target
- path
- no-map state
- stale localization
- unavailable state

Do not redesign map transport.

# 26.11 CROSS-ROBOT ISOLATION

Ensure:

- robot A pose does not show on B
- stale goal result does not update B
- a goal remains bound to the original robot
- switching sends no implicit cancel
- Navigation STOP never falls through to another robot's Teleop path

# 26.12 TESTS

Test:

- no navigation capability
- map unavailable
- stale pose
- valid simulated pose
- explicit robot id
- `active` command target rejected
- offline command blocked
- physical request blocked
- simulated request allowed only when software path exists
- navigation STOP capability-aware
- cross-robot isolation
- stale result ignored

# 26.13 BREAK TESTS

Catch:

- Navigation STOP falling back to Teleop STOP
- implicit active robot command
- offline goal accepted
- physical navigation accepted
- Unitree fake navigation support
- old robot pose leaking after switch

# 26.14 FRONTEND

Recommended layout:

PageHeader
→ navigation availability
→ map
→ localization/pose
→ goal state
→ navigation state
→ path summary
→ warnings

No fake actionable controls when unsupported.

# 26.15 DOC

Create:

`dashboard/docs/stage26_navigation_page.md`

Document:

- existing architecture
- common model
- pose model
- goal model
- robot-scoped command flow
- Booster behavior
- Unitree behavior
- STOP semantics
- command guard integration
- cross-robot isolation
- hardware-test-later items
- Stage 27 criteria

# STAGE 26 SUCCESS

PASS when:

- Navigation page is robot-neutral;
- navigation commands are robot-scoped;
- Stage 21/22 guards apply;
- unsupported robots do not receive commands;
- G14 closes if a proper stop/cancel capability model exists;
- no planner/controller is created.

# ============================================================
# COMBINED TEST REQUIREMENTS
# ============================================================

Run after EACH stage and once after Stage 26.

## BACKEND

Run full:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest`

Also focused suites for:

- adapter framework
- runtime manager
- health
- command policy
- physical policy
- sensors
- safety
- perception
- navigation
- teleop regression
- motion regression
- Booster integration
- Unitree integration
- cross-robot isolation
- architecture guards

## BOOSTER PACKAGE

Run full Booster application/action package suite.

## FRONTEND

Run full vitest plus focused:

- Sensors
- Safety
- Perception
- Navigation
- active robot switching
- stale data
- unsupported state
- architecture tests

## STATIC / BUILD

Run:

- pyflakes
- `tsc -b`
- production frontend build
- existing lint/static checks

# HARDWARE-ABSENT TEST MATRIX

For every Stage 23-26 feature, classify tests:

## A - Pure software
Must PASS now.

## B - Contract/hardware-absent integration
Must PASS now.

## C - Actual hardware observation
Mark:

`[IMPLEMENTED - TEST LATER]`

Do not skip A or B because hardware is unavailable.

# VISUAL VALIDATION

If browser tooling exists, inspect every page in:

- dark theme
- light theme
- ~1920 px
- ~1366 px
- ~1024 px

If no browser exists:

`Visual validation: NOT PERFORMED`

Do not claim visual PASS.

Keep G42 open.

# BREAK-TEST REQUIREMENT

Across Stages 23-26 deliberately verify tests catch at least:

1. Booster-specific sensor field made globally required
2. fake battery data
3. stale sensor presented fresh
4. Unitree metadata starts DDS
5. unknown safety state displayed safe
6. hardware acceptance becomes editable
7. hazardous action shown unprotected
8. fake Unitree perception support
9. stale camera frame after robot switch
10. navigation uses implicit active target
11. navigation command bypasses Stage 21 guard
12. navigation physical mode bypasses Stage 22
13. Navigation STOP falls through to Teleop STOP
14. data from robot A appears on robot B

Restore code after each test.

# UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end of every stage:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected empty.

# GIT WORKFLOW

Do not push.

Use one commit per passing stage.

Recommended commits:

Stage 23:
`stage 23. normalize robot sensor data and sensors page`

Stage 24:
`stage 24. add robot-neutral safety status page`

Stage 25:
`stage 25. normalize perception data and page`

Stage 26:
`stage 26. integrate robot-neutral navigation page`

If a stage is PARTIAL, do not discard coherent work. Report and wait for review before committing unless explicitly instructed otherwise.

# FINAL REPORT

Provide four explicit sections.

## Stage 23
- result
- sensor model
- Booster mapping
- Unitree mapping
- freshness
- G6/G41 status
- tests
- commit

## Stage 24
- result
- safety model
- policy vs robot facts
- Booster behavior
- Unitree behavior
- hazardous actions
- tests
- commit

## Stage 25
- result
- perception model
- Booster behavior
- Unitree behavior
- mock fixtures
- freshness
- tests
- commit

## Stage 26
- result
- navigation model
- pose/goal model
- Booster behavior
- Unitree behavior
- navigation STOP
- G14 status
- guard integration
- tests
- commit

## Combined
- full backend result
- Booster package result
- frontend result
- typecheck/build
- static checks
- break checks
- visual validation
- Unitree repo status
- gaps closed
- gaps reduced
- gaps remaining
- all `[IMPLEMENTED - TEST LATER]`
- Stage 27 readiness
- final `git status --short`
- final `git log -8 --oneline`

Do not start Stage 27.

# OVERALL SUCCESS CRITERION

Stages 23-26 are complete when:

- Sensors is robot-neutral;
- Safety is observational/policy-oriented and creates no new safety authority;
- Perception is robot-neutral and displays only real/mock-declared capabilities;
- Navigation uses explicit robot-scoped state and commands;
- Stage 21/22 protection applies everywhere;
- no vendor-specific fields become common requirements;
- no cross-robot data leakage occurs;
- no custom controller/planner/perception system is created;
- every software/hardware-absent test passes;
- only true physical validation remains `[IMPLEMENTED - TEST LATER]`.

After these four, I’d expect **Stage 27 to begin Manipulation**, unless your implementation uncovers a dependency that should be resolved first.

## Prompt:
10/3/2026, 3:13:48 PM

give me 29~32 prompt

## Response:
10/3/2026, 3:13:54 PM · gpt-5-6-thinking

Continuing the same roadmap, I’d structure **Stages 29-32** as:

- **Stage 29 - Replay Page + Recorded Session/Data Playback**
- **Stage 30 - Logs Page + Robot-Neutral Logging/Audit Model**
- **Stage 31 - Settings Page + Robot-Neutral Configuration Model**
- **Stage 32 - Configuration Persistence, Validation & Import/Export**

The important rule remains: **finish everything software-testable now without devices**, and leave only actual robot/device acceptance as `[IMPLEMENTED - TEST LATER]`.

**document: Stages 29-32 - Replay, Logs, Settings, and Configuration Persistence**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT PROJECT RULE

There is currently NO physical Booster T2 and NO physical Unitree R1 available.

Complete every software feature that can be implemented and validated without physical robots.

Use:

- deterministic mocks;
- fixtures;
- fake clocks;
- contract tests;
- failure injection;
- adapter doubles;
- recorded data where available;
- strict schema tests;
- architecture guards;
- frontend tests;
- backend integration tests.

Only actual physical-device verification may remain:

`[IMPLEMENTED - TEST LATER]`

Never report physical PASS without hardware.

# CURRENT ARCHITECTURE

Preserve the architecture already established:

Browser
→ shared frontend
→ robot-scoped common API
→ RobotRegistry
→ RobotAdapter
→ robot-specific application/runtime
→ approved vendor/high-level interface

Do not bypass adapters.

Do not introduce:

- direct Booster SDK calls from common code;
- direct Unitree SDK calls from common code;
- LowCmd;
- direct motor/joint control;
- custom motion controller;
- custom safety controller.

Stages 29-32 are primarily operator-data/configuration stages.

Do not start Stage 33.

# ============================================================
# STAGE 29 - REPLAY PAGE + RECORDED SESSION/DATA PLAYBACK
# ============================================================

# OBJECTIVE

Build a robot-neutral Replay page that can inspect and replay previously recorded dashboard/runtime data without issuing robot commands.

Replay must be strictly observational unless explicitly operating against a software-only simulation backend.

Replay must NEVER accidentally command physical robots.

# 29.1 AUDIT EXISTING REPLAY FUNCTIONALITY

Inspect:

- Replay page
- existing fixture/session data
- telemetry logs
- motion/action history
- event timestamps
- ROS bag support if any
- Unitree recorded state support if any
- existing frontend replay controls
- current data format
- current storage paths

Document what already exists.

# 29.2 REPLAY SESSION MODEL

Create a robot-neutral recorded-session model.

Possible metadata:

- session_id
- robot_id
- robot model
- started_at
- ended_at
- duration
- source type
- schema version
- streams available
- event count
- data source
- software/runtime version
- notes

Do not require Booster-specific fields.

# 29.3 SUPPORTED STREAM TYPES

Represent optional recorded streams such as:

- robot state
- joint state
- IMU
- sensor snapshots
- health/status
- commands
- motion requests
- perception output
- navigation state
- safety events
- logs

A session does not need to contain every stream.

# 29.4 REPLAY TIMELINE

Implement deterministic timeline state:

- stopped
- playing
- paused
- seeking
- ended
- error

Provide:

- current playback time
- total duration
- playback speed
- selected timestamp

No real-time sleep-dependent tests.

Use fake clock/timeline abstraction where practical.

# 29.5 PLAYBACK SPEED

Support safe software playback speeds such as:

- 0.25x
- 0.5x
- 1x
- 2x
- 4x

if useful.

Playback speed must affect UI replay only.

Never send commands to robot runtime.

# 29.6 SEEK

Support seeking to a timestamp.

Seeking should restore the nearest truthful recorded snapshot/state.

Do not interpolate fields where interpolation would be misleading.

# 29.7 COMMAND EVENTS

Recorded command events may be displayed on the timeline.

They must NOT be reissued.

Replay of:

`StandUp`
`Move`
`Teleop`
`Motion`
etc.

means display the historical event only.

No physical or software command dispatch.

# 29.8 ROBOT ISOLATION

A Booster recording must remain Booster-scoped.

A Unitree recording must remain Unitree-scoped.

Changing active live robot must not rewrite replay session ownership.

# 29.9 LIVE VS REPLAY MODE

Clearly distinguish:

- LIVE
- REPLAY

The operator must never confuse recorded data with current robot telemetry.

Replay data must not overwrite the common live robot store.

Use a separate replay state boundary.

# 29.10 PAGE LAYOUT

Recommended:

PageHeader
→ replay/live mode indicator
→ session selector
→ session metadata
→ timeline controls
→ time/event ruler
→ synchronized snapshot panels
→ recorded events
→ session issues

# 29.11 SOURCE FILE VALIDATION

Validate imported/session data:

- schema version
- required metadata
- robot id
- timestamp ordering
- corrupted records
- unknown stream types

Do not crash on unknown optional streams.

# 29.12 NO ARBITRARY FILE EXECUTION

Replay files are data only.

Never execute:

- code
- shell
- Python
- SDK commands
- embedded scripts

from imported replay sessions.

# 29.13 TEST FIXTURES

Create deterministic Booster and Unitree session fixtures.

Include:

- normal session
- empty session
- partial streams
- stale events
- corrupted record
- timestamp disorder
- unknown optional stream
- old schema
- future unsupported schema

# 29.14 TESTS

Test:

- load Booster replay
- load Unitree replay
- pause/play
- seek
- playback speed
- end-of-session
- corrupted session
- missing stream
- robot switch does not alter replay
- live data not overwritten
- recorded commands never dispatched
- no physical API invoked

# 29.15 BREAK TESTS

Ensure tests catch:

- replay command being sent to robot
- replay data replacing live store
- Booster recording shown as Unitree
- malformed timestamps accepted silently
- arbitrary code field executed
- seek leaking previous robot state

# 29.16 DOC

Create:

`dashboard/docs/stage29_replay_page.md`

# STAGE 29 SUCCESS

PASS when:

- replay is robot-neutral;
- replay and live state are isolated;
- no recorded command can execute;
- deterministic timeline tests pass;
- no hardware is required.

# ============================================================
# STAGE 30 - LOGS PAGE + ROBOT-NEUTRAL LOG/AUDIT MODEL
# ============================================================

# OBJECTIVE

Build a common structured logging/audit model and finish the Logs page for both robots.

The Logs page should support:

- runtime logs;
- operator events;
- commands;
- health issues;
- motion events;
- system warnings/errors;
- audit events.

Do not expose raw unbounded logs blindly.

# 30.1 AUDIT CURRENT LOGGING

Inspect:

- Logs page
- backend logs
- Booster logs
- Unitree audit logs
- motion/action logs
- request ids
- health issues
- startup/shutdown events
- runtime manager events

Identify duplicated and robot-specific formats.

# 30.2 COMMON LOG ENTRY

Define a common log record.

Possible fields:

- timestamp
- level
- robot_id optional
- subsystem
- category
- code
- message
- request_id optional
- source
- execution mode
- structured details
- correlation/session id optional

Do not require vendor-specific fields.

# 30.3 LEVELS

Normalize levels such as:

- DEBUG
- INFO
- WARNING
- ERROR
- CRITICAL

Preserve source level when possible.

Do not mark offline as ERROR automatically unless the source says it is an error.

# 30.4 CATEGORIES

Useful categories may include:

- backend
- runtime
- connection
- command
- motion
- teleop
- sensor
- safety
- perception
- navigation
- AI
- replay
- configuration

Do not over-classify.

# 30.5 ROBOT FILTERING

Support:

- all
- Booster
- Unitree
- active robot

Reads may use active robot where current API policy allows.

Log entries themselves retain explicit robot ownership.

# 30.6 REQUEST CORRELATION

Use existing request ids where available.

A motion/action request should be traceable across:

request
→ validation
→ simulation/execution
→ result

Do not claim full distributed tracing if it does not exist.

# 30.7 UNITREE AUDIT LOG

Do not directly mutate Unitree's own audit format.

Normalize read-only views into common log entries.

Do not modify Unitree project files.

# 30.8 BOOSTER LOGS

Preserve existing Booster logs and action records.

Translate them into common format.

# 30.9 LOG QUERY API

Implement/normalize robot-neutral read APIs supporting practical filters:

- robot
- level
- subsystem/category
- time range
- request id
- text search

Avoid arbitrary regex if unnecessary.

# 30.10 PAGINATION / LIMITS

Do not return unbounded logs.

Use:

- limit
- cursor/offset
- newest-first or clearly documented ordering

Protect backend memory.

# 30.11 FRONTEND PAGE

Recommended:

PageHeader
→ filters
→ severity summary
→ structured log table/list
→ detail drawer/panel
→ request/correlation context

Do not dump raw JSON as the default view.

# 30.12 SENSITIVE DATA

Audit logs for:

- secrets
- tokens
- passwords
- private keys
- full environment dumps

Never expose them in frontend.

Add redaction where necessary.

# 30.13 TESTS

Test:

- Booster entry normalization
- Unitree entry normalization
- global/backend entry
- request-id filtering
- robot filtering
- severity filtering
- pagination
- malformed source entry
- secret redaction
- no cross-robot leakage
- stable ordering

# 30.14 BREAK TESTS

Catch:

- password/token visible
- Unitree entry assigned Booster id
- unbounded log query
- wrong request correlation
- ERROR inferred from harmless offline state
- cross-robot result leak

# 30.15 DOC

Create:

`dashboard/docs/stage30_logs_audit.md`

# STAGE 30 SUCCESS

PASS when:

- structured log model is robot-neutral;
- logs are bounded/filterable;
- request correlation works where supported;
- sensitive fields are protected;
- no cross-robot leakage occurs.

# ============================================================
# STAGE 31 - SETTINGS PAGE + ROBOT-NEUTRAL CONFIGURATION MODEL
# ============================================================

# OBJECTIVE

Finish Settings as a robot-neutral configuration interface.

Separate:

- dashboard configuration
- robot-specific software configuration
- read-only hardware/runtime facts
- protected settings that cannot be changed from UI

Do not expose dangerous physical-enable controls.

# 31.1 AUDIT CURRENT SETTINGS

Inspect:

- Settings page
- `/api/config`
- environment variables
- Booster hard-coded topics/limits
- Unitree interface settings
- runtime configuration
- theme/UI settings
- motion limits
- polling rates
- stale thresholds
- physical policy
- hardware acceptance

Identify G25 and any Booster-specific configuration debt.

# 31.2 CONFIGURATION DOMAINS

Separate configuration into domains.

Example:

## Dashboard
- UI/display
- refresh/polling
- logging

## Common robot policy
- stale thresholds
- software behavior

## Booster
- Booster-specific software settings

## Unitree
- network interface
- DDS ownership
- Unitree-specific software settings

## Protected/read-only
- physical execution policy
- hardware acceptance
- runtime-discovered facts

# 31.3 COMMON CONFIG SCHEMA

Create typed metadata for each configurable field:

- key
- label
- description
- type
- current value
- default
- allowed values/range
- mutable
- restart required
- robot scope
- sensitive
- source

Do not hard-code forms separately per field if a schema-driven model fits.

# 31.4 MUTABILITY

Clearly distinguish:

- editable now
- read-only
- requires restart
- environment-controlled
- hardware-derived
- protected

Do not make environment/runtime facts editable.

# 31.5 PHYSICAL POLICY

The following must remain read-only:

- physical execution allowed
- hardware acceptance
- Unitree armed
- Unitree initialized
- hardware safety acceptance

No UI toggle.

# 31.6 UNITREE SETTINGS

Possible editable or display-only fields depend on existing architecture.

Examples:

- configured interface
- initialize DDS policy
- Unitree root path

Do not let Settings silently construct R1Robot.

# 31.7 BOOSTER SETTINGS

Move remaining Booster-specific settings out of common literal configuration where possible.

Address G25 if still open.

Examples may include:

- topic configuration
- stale thresholds
- limits

Keep robot-specific settings behind the Booster adapter/config section.

# 31.8 VALIDATION

All mutations must be validated server-side.

Types:

- numeric ranges
- enums
- path constraints
- interface-name syntax where appropriate
- timeout values

Frontend validation is UX only.

# 31.9 SAFE APPLY

For settings that can update live:

- apply atomically
- return normalized result
- rollback/no-change on validation failure

For restart-required values:

- store pending value only if persistence architecture supports it
- clearly show restart required

Do not pretend value is active if not applied.

# 31.10 SETTINGS PAGE LAYOUT

Recommended:

PageHeader
→ dashboard settings
→ common policy
→ Booster settings
→ Unitree settings
→ protected/read-only status
→ restart-required information

Only show robot-specific sections where useful.

# 31.11 SENSITIVE VALUES

Never return secrets in clear text.

Use:

- redacted
- write-only
- not exposed

as appropriate.

# 31.12 TESTS

Test:

- common setting
- Booster setting
- Unitree setting
- read-only field
- invalid numeric value
- invalid enum
- restart-required field
- protected physical setting mutation rejected
- hardware acceptance mutation rejected
- Unitree config read doesn't construct runtime
- sensitive value redaction

# 31.13 BREAK TESTS

Catch:

- physical execution toggle added
- hardware acceptance editable
- Booster-only setting exposed globally
- Unitree read constructing runtime
- invalid config accepted
- secret rendered in frontend

# 31.14 DOC

Create:

`dashboard/docs/stage31_settings_configuration.md`

# STAGE 31 SUCCESS

PASS when:

- settings are robot-neutral at the common level;
- robot-specific config is scoped;
- G25 is closed/reduced;
- protected settings cannot be mutated;
- no hardware/runtime side effects occur merely from reading Settings.

# ============================================================
# STAGE 32 - CONFIGURATION PERSISTENCE, VALIDATION & IMPORT/EXPORT
# ============================================================

# OBJECTIVE

Make configuration durable and safely transferable without introducing a database unless necessary.

This stage owns:

- persistence
- schema/versioning
- import/export
- validation
- atomic save
- rollback
- restart-required tracking

It does not own runtime command execution.

# 32.1 AUDIT EXISTING CONFIG STORAGE

Determine where config currently comes from:

- defaults
- environment
- files
- process memory
- frontend local storage
- hard-coded values

Document precedence.

# 32.2 CONFIG PRECEDENCE

Define one deterministic precedence model.

Example:

compiled/default
→ persisted config
→ environment override
→ runtime/read-only fact

Use actual project needs.

Do not allow persisted config to override protected runtime facts improperly.

# 32.3 PERSISTENCE FORMAT

Prefer a simple local config file unless architecture already dictates otherwise.

Possible format:

JSON or YAML

Requirements:

- schema version
- atomic write
- human-readable
- validated before apply

Do not add a database solely for Settings.

# 32.4 LOCATION

Choose one explicit dashboard configuration path.

Do not write into Unitree repository.

Do not modify vendor projects.

# 32.5 ATOMIC SAVE

Use:

write temp
→ fsync where practical
→ validate
→ atomic rename

Avoid partially written config.

# 32.6 SCHEMA VERSION

Persist:

`schema_version`

Support:

- current version
- known older migrations if reasonable
- reject unsupported future versions

Do not silently interpret unknown future formats.

# 32.7 IMPORT

Allow import only for configuration data.

Validate:

- schema
- allowed keys
- values
- robot ids/scopes
- protected fields

Imported files must not contain executable behavior.

# 32.8 PROTECTED FIELDS

Reject imported attempts to modify:

- hardware acceptance
- physical execution permission
- runtime-discovered session state
- Unitree armed/initialized fact
- security-sensitive internal state

# 32.9 EXPORT

Export safe configuration only.

Exclude:

- secrets
- runtime credentials
- tokens
- private keys
- hardware session state

# 32.10 BACKUP / ROLLBACK

Before replacing valid persisted config:

- keep previous version or rollback copy where practical

Provide recovery from malformed new config.

# 32.11 STARTUP VALIDATION

On startup:

- load config
- validate
- if invalid, fail safely or use documented fallback

Do not partially apply malformed config.

# 32.12 RESTART-REQUIRED TRACKING

Settings requiring restart should report:

- configured value
- active value
- pending restart

Do not show pending as active.

# 32.13 CONCURRENT UPDATE

Prevent lost updates where practical.

Options:

- revision/version number
- expected version
- last-modified token

Do not over-engineer distributed config management.

# 32.14 IMPORT/EXPORT FRONTEND

Settings page may expose:

- Export configuration
- Import configuration

with clear review/validation results.

Do not expose arbitrary filesystem browsing beyond necessary upload/download.

# 32.15 TESTS

Test:

- default config
- persisted config
- environment precedence
- valid update
- invalid update
- atomic save failure
- malformed persisted file
- older schema migration
- future schema rejection
- protected-field import
- secret exclusion
- export/import round trip
- restart-required pending state
- revision conflict
- rollback

# 32.16 BREAK TESTS

Catch:

- physical policy imported as enabled
- hardware acceptance imported
- secret exported
- invalid config partially applied
- future schema silently accepted
- concurrent update lost
- Unitree repo modified
- corrupted write destroys previous config

# 32.17 DOC

Create:

`dashboard/docs/stage32_configuration_persistence.md`

Document:

- storage sources
- precedence
- file location
- schema
- atomic persistence
- import/export
- protected fields
- restart-required behavior
- rollback
- migration/versioning
- hardware-test-later implications
- Stage 33 entry criteria

# ============================================================
# COMBINED TEST REQUIREMENTS
# ============================================================

Run after each stage and once after Stage 32.

## BACKEND

Run full backend tests with:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

Also run focused:

- Replay
- Logs
- Settings
- config persistence
- robot adapters
- runtime manager
- health
- command policy
- physical policy
- teleop regression
- motions regression
- sensors/safety/perception/navigation regression
- cross-robot isolation
- architecture guards

## BOOSTER PACKAGE

Run full Booster package test suite.

## FRONTEND

Run full vitest plus:

- Replay
- Logs
- Settings
- robot switching
- configuration validation
- protected fields
- import/export UI
- architecture guards

## STATIC

Run:

- pyflakes
- `tsc -b`
- production build
- existing lint/static checks

# VISUAL VALIDATION

If browser is available, inspect:

Replay
Logs
Settings

in:

- dark theme
- light theme
- ~1920px
- ~1366px
- ~1024px

If no browser exists:

`Visual validation: NOT PERFORMED`

Keep G42 open.

# NO-HARDWARE ACCEPTANCE

For every feature classify:

## LEVEL A
Pure software - MUST PASS now.

## LEVEL B
Hardware-absent contract/integration - MUST PASS now.

## LEVEL C
Real hardware - `[IMPLEMENTED - TEST LATER]`.

Stages 29-32 should contain very few Level C items because they are mostly data/configuration features.

# UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end of every stage:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected empty.

# GIT WORKFLOW

Do not push.

One commit per passing stage.

Suggested commits:

Stage 29:
`stage 29. add robot-neutral replay sessions`

Stage 30:
`stage 30. normalize dashboard logs and audit data`

Stage 31:
`stage 31. add robot-neutral settings model`

Stage 32:
`stage 32. add configuration persistence and import export`

If a stage is PARTIAL:
- report it;
- preserve coherent work;
- wait for review before committing unless already instructed otherwise.

# FINAL REPORT

Provide separate sections for Stage 29, 30, 31, and 32.

For each include:

- result
- architecture found
- architecture implemented
- files created
- files modified
- tests
- break tests
- gaps closed/reduced/new
- commit hash
- Unitree repo status

Then provide combined:

- backend total
- Booster package total
- frontend total
- build/typecheck/static
- visual validation
- cross-robot isolation
- security/redaction results
- config persistence results
- remaining gaps
- `[IMPLEMENTED - TEST LATER]`
- Stage 33 readiness
- final `git status --short`
- final `git log -10 --oneline`

Do not start Stage 33.

# OVERALL SUCCESS CRITERION

Stages 29-32 are complete when:

- Replay cannot issue commands and is isolated from live state;
- Logs are robot-neutral, bounded, filterable and safely redacted;
- Settings separate common, robot-specific, read-only and protected state;
- physical/hardware acceptance cannot be enabled through Settings;
- configuration persistence is validated, versioned and atomic;
- import/export cannot alter protected state or expose secrets;
- all robot-specific data remains correctly scoped;
- all hardware-independent tests pass;
- Unitree project remains unchanged.

This set gets the remaining operator/data-management side much closer to production readiness before we move into the later streaming, command-protection, responsive/visual, and hardware-acceptance stages.

## Prompt:
10/3/2026, 8:06:14 PM

Stage 26 is committed as `7b32d3f` on branch `feature/stage26-navigation-page`, so all four stages (23–26) are now committed. All tests and checks pass, nothing was pushed, and I did not start Stage 27.

**About the text you pasted:** your message only asked for the git operation, so I did not start the Stages 29–32 brief. It is also cut off in the middle of "30.12 SENSITIVE DATA", so Stages 31–32 are missing, and it skips Stages 27–28, which haven't been done. If you want that work started, please resend the full brief and tell me what to do about 27–28.

---

## Stage 23 — Sensors page (commit `1615bc7`, PASS in software)
- **What changed:** one common sensor snapshot for both robots, made of optional groups. Each group says whether it is supported, whether it has data and how fresh it is, with a timestamp, the values, a reason and a source. A group only carries values while its data is live or stale, so there are no fake zeros. The IMU units are stated explicitly. Freshness uses the same rules as Stage 11.
- **Booster:** data comes through its adapter, and body groups appear only when the T2 joint layout is recognised.
- **Unitree:** reads data only from a runtime that is already loaded and started, and never starts DDS itself. Otherwise the groups show UNAVAILABLE.
- **Tests:** 38 backend and 21 frontend. 12 break checks were all caught and the code restored after each.
- **Gaps:** G6 and G41 reduced; G48 still open.

## Stage 24 — Safety page (commit `1543c22`, PASS in software)
- **What changed:** a read-only safety snapshot that keeps three kinds of fact apart: the dashboard's own policy, the dashboard runtime, and what the robot reports. Anything not known is shown as UNKNOWN with no value, and there is no overall "safe" verdict.
- **Hazardous actions:** shown as protected, with no switch to enable them.
- **Physical-policy display:** checks after the first refusal now show "not evaluated". The decision itself is unchanged.
- **Unchanged:** STOP; G44 stays for Stage 43.
- **Tests:** 29 backend and 10 frontend. 11 break checks were all caught.

## Stage 25 — Perception page (commit `a6cfe01`, PASS in software)
- **What changed:** a perception model for both robots where a detection only needs a label; extra detector fields go in an `extensions` slot, so nothing YOLO-specific is required. A malformed frame is refused as a whole. Streaming was not redesigned (Stage 40 owns it).
- **Robots:** Booster shows NOT_REPORTED with a reason; Unitree shows UNSUPPORTED. A deterministic fixture source covers the data paths in tests.
- **Tests:** 29 backend and 11 frontend. 8 break checks were all caught.
- **Gaps:** new G51 (neither robot has a perception source).

## Stage 26 — Navigation page (commit `7b32d3f`, PASS in software)
- **What changed:** common navigation, pose and goal models. Goal and cancel commands must name a robot explicitly (`active` is refused). They then go through the Stage 21 guard and, for physical goals, the Stage 22 physical policy.
- **Robots:** neither has a navigation interface, so both refuse goal and cancel (501). Booster shows its odometry pose, labelled "not localization".
- **Navigation stop:** this is the robot's own navigation cancel. The page no longer falls back to the teleop STOP, which closes the navigation part of G14.
- **Kept and removed:** the map UI is kept and now fed by the common pose. There is no planner or controller.
- **Tests:** 23 backend and 17 frontend. 10 break checks were all caught.
- **Gaps:** new G52 (neither robot has a navigation interface).

## Combined

**Test results**

| Check | Result |
|---|---|
| Backend, full suite | 1022 passed |
| Backend, focused suites | all passed (adapter 20, runtime 23, health 17, command-policy 372, physical 37, sensors 38, safety 29, perception 29, navigation 23, teleop 21, motion 180, booster 27, unitree 24, isolation 88, architecture 3) |
| Package suite | 114 passed |
| Frontend | 340 passed |
| `tsc -b`, build, pyflakes | clean |

**Test classes**
- **A (pure software):** the data models and their rules, the backend services and the frontend stores, hooks and pages; checks that one robot's data never shows up for another; the guard order; the architecture checks.
- **B (contract tests, no hardware):** each robot's adapter answers without starting a runtime; Unitree with no runtime loaded or started; refusals while a robot is offline; the fixture perception source; a navigation stand-in for the robot side.
- **C:** listed under "Still to test on hardware" below.

**Other checks**
- **Break checks:** all 14 required cases are covered, with 41 checks caught in total, and the code was restored after each.
- **Visual validation:** NOT PERFORMED (no browser). G42 stays open.
- **Unitree repo:** `git status --short` was empty after every stage.

**Gaps**
- **Reduced:** G6; G41; G14 (navigation part closed, but Manipulation and AI pages still read Booster-shaped data).
- **New:** G51, G52.
- **Still open:** G2, G17, G42, G44, G47, G48, G50.

**Still to test on hardware** `[IMPLEMENTED — TEST LATER]`
- Booster: real T2 joint, IMU, battery and temperature values.
- Booster: fall, recovery and robot-mode safety facts from a real T2.
- Booster: the odometry pose on the Navigation page.
- Unitree: R1 sensors and safety facts, which need a Unitree-owned process running DDS (G48).
- Perception and navigation on real robots can only be tested once a robot provides them (G51, G52).

**Stage 27 readiness:** ready to start, because Stages 23–26 are committed and green. It has not been started.

**Final state**
- `git status --short`: empty (clean)
- `git log -8 --oneline`:
```
7b32d3f stage 26. integrate robot-neutral navigation page
a6cfe01 stage 25. normalize perception data and page
1543c22 stage 24. add robot-neutral safety status page
1615bc7 stage 23. normalize robot sensor data and sensors page
3d95bb0 stage 22. add physical execution policy and acceptance harness
1377935 stage 21. harden runtime command guard
7af5691 stage 20. harden motion lifecycle idempotency and recovery
2697f7c stage 19. integrate Unitree high-level motion path
```

## Response:
10/3/2026, 8:06:18 PM · gpt-5-6-thinking

I’d approve **Stages 23-26 as PASS**.

The results are coherent, the scope stayed clean, and the new gaps are legitimate rather than signs of unfinished software.

Your final committed chain is now:

```text
7b32d3f  stage 26. integrate robot-neutral navigation page
a6cfe01  stage 25. normalize perception data and page
1543c22  stage 24. add robot-neutral safety status page
1615bc7  stage 23. normalize robot sensor data and sensors page
3d95bb0  stage 22. add physical execution policy and acceptance harness
1377935  stage 21. harden runtime command guard
7af5691  stage 20. harden motion lifecycle idempotency and recovery
2697f7c  stage 19. integrate Unitree high-level motion path
```

The gap decisions also look right:

- **G6/G41 reduced**, not falsely closed.
- **G14 navigation portion closed**, while Manipulation/AI still need cleanup.
- **G51** is valid: no real perception source exists yet.
- **G52** is valid: neither robot exposes a navigation interface yet.
- **G42 stays open** because visual validation still has not happened.
- **G48 remains relevant** for Unitree DDS/runtime ownership.

The Navigation STOP decision is especially important: using navigation cancel rather than falling back to Teleop STOP is the correct semantic boundary.

And I agree with the no-hardware classification:

```text
A - pure software: PASS now
B - hardware-absent contracts/integration: PASS now
C - physical observation: [IMPLEMENTED - TEST LATER]
```

So the project is ready for Stage 27.

Since Stages 27-28 have not been done yet, I would **not jump to 29-32**. The clean next sequence should be:

```text
Stage 27 - Manipulation Page + robot-neutral manipulation model
Stage 28 - AI Page + robot-neutral AI/task orchestration boundary
Stage 29 - Replay
Stage 30 - Logs
Stage 31 - Settings
Stage 32 - Config persistence/import-export
```

If you want, I can give you the combined **Stage 27-28 prompt** next.

## Prompt:
10/3/2026, 8:08:21 PM

If you want, I can give you the combined **Stage 27–28 prompt** next.

## Response:
10/3/2026, 8:08:27 PM · gpt-5-6-thinking

Yes. The next clean step is to do **Stages 27 and 28 together**:

- **Stage 27 - Manipulation Page + Robot-Neutral Manipulation Model**
- **Stage 28 - AI Page + Robot-Neutral AI / Task-Orchestration Boundary**

Use this combined prompt:

**document: Stages 27-28 - Manipulation + AI Task-Orchestration Boundary**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Completed and committed through Stage 26:

- Stage 23 - `1615bc7`
- Stage 24 - `1543c22`
- Stage 25 - `a6cfe01`
- Stage 26 - `7b32d3f`

Latest branch:

`feature/stage26-navigation-page`

Current validated state:

- backend full suite: 1022 passed
- Booster package: 114 passed
- frontend: 340 passed
- TypeScript/build/pyflakes: clean
- Unitree repository: unchanged
- working tree: clean
- nothing pushed
- visual validation still not performed

Important current gaps:

- G2 - Unitree initialize/arm integration
- G17 - protected/hazardous Unitree actions
- G42 - visual validation
- G44 - final STOP/operator policy
- G47
- G48
- G50 - hardware acceptance not run
- G51 - no real perception source
- G52 - no real navigation interface
- G14 partially reduced; Manipulation and AI still need robot-neutral cleanup

# GLOBAL NO-DEVICE RULE

There is still:

- no physical Booster T2
- no physical Unitree R1

Complete everything software-testable now.

Use:

- mocks
- deterministic fixtures
- fake adapters
- strict contracts
- failure injection
- fake clocks
- state-machine tests
- cross-robot isolation tests
- architecture guards

Only actual physical observations may remain:

`[IMPLEMENTED - TEST LATER]`

Do not fake hardware PASS.

# PERMANENT CONTROL RULES

Do NOT create:

- custom motion controller
- custom gait controller
- custom balance controller
- direct joint control
- direct motor control
- LowCmd
- arbitrary SDK command execution from common code

All commands must follow:

Browser
→ common robot-scoped API
→ RobotRegistry
→ RobotAdapter
→ robot-specific application/runtime authority
→ approved high-level vendor interface

Do not start Stage 29.

# ============================================================
# STAGE 27 - MANIPULATION PAGE + ROBOT-NEUTRAL MANIPULATION MODEL
# ============================================================

# OBJECTIVE

Make the Manipulation page robot-neutral and define one common manipulation capability/model for both robots without inventing manipulator support that does not exist.

Stage 27 owns:

- manipulation capability modeling
- grasp/action catalog presentation
- arm/hand state presentation
- manipulation request routing if an existing high-level software path exists
- dry-run/simulate behavior
- explicit unsupported/integration-pending states
- robot-scoped isolation

It does NOT own:

- low-level arm trajectories
- joint commands
- Cartesian servo control
- custom grasp planning
- custom IK
- new motion controller logic

# 27.1 AUDIT CURRENT MANIPULATION PAGE

Inspect:

- `ManipulationPage`
- `ManipPanels`
- any grasp/action components
- current API/service calls
- existing Booster-shaped telemetry use
- current arm/hand state
- dry-run controls
- object/manipulation placeholders
- robot-specific text
- current command semantics
- any legacy routes

Identify why G14 still applies to Manipulation.

# 27.2 COMMON MANIPULATION CAPABILITY

Define robot-neutral capability states such as:

- unsupported
- unavailable
- integration_pending
- available
- test_later

Do not infer manipulation support from having arms.

# 27.3 COMMON MANIPULATION SNAPSHOT

Create a common read model capable of representing optional fields such as:

- arm state
- hand/gripper state
- selected target/object
- active manipulation task
- last request
- readiness
- execution mode
- issues
- timestamp/freshness

All fields optional unless truly universal.

# 27.4 ARM STATE MODEL

If arm state exists, normalize at a high level.

Possible fields:

- side
- availability
- state
- joint summary
- end-effector pose if genuinely available
- hand/gripper state
- freshness

Do not require robot-specific joint names or counts in common UI.

# 27.5 MANIPULATION ACTION CATALOG

If existing robot-specific application code exposes high-level actions, normalize them into a common catalog.

Examples conceptually:

- grasp
- release
- reach preset
- hand open
- hand close
- carry posture

But do NOT invent actions.

The catalog must come from adapter/application capabilities.

# 27.6 BOOSTER

Audit actual Booster manipulation support.

If there is no high-level manipulation authority, show:

- unsupported
- unavailable
- integration pending

as appropriate.

Do not create direct arm control to fill the gap.

# 27.7 UNITREE

Audit actual Unitree high-level manipulation support.

If available only through approved high-level command paths, expose only those.

Do not bypass `R1CommandManager` or other established command authority.

# 27.8 REQUEST MODEL

Any manipulation request must use:

- explicit robot id
- explicit high-level action id
- explicit mode

Do not accept `active` for commands.

Use robot-scoped routes.

# 27.9 EXECUTION MODES

Follow existing project conventions:

- dry_run
- simulate
- physical

`physical` remains refused under Stage 22 policy.

Do not invent a new mode taxonomy.

# 27.10 COMMAND GUARD

All manipulation commands must pass:

- Stage 21 runtime/connection policy
- Stage 22 physical execution policy
- capability checks
- robot-specific prerequisites

No second guard.

# 27.11 NO CUSTOM IK / TRAJECTORY

Do not implement:

- IK solver
- trajectory planner
- joint-space interpolation
- servo loop
- collision planner

Stage 27 is dashboard integration, not manipulation research.

# 27.12 OBJECT TARGET MODEL

If the current UI references objects, normalize a lightweight object target:

- id
- label
- source
- confidence optional
- pose optional
- timestamp
- freshness

Do not couple it directly to YOLO or perception vendor internals.

# 27.13 PERCEPTION DEPENDENCY

Manipulation may consume Stage 25 perception outputs only through common data models.

Do not directly import perception implementation classes.

If there is no perception source, manipulation should show that dependency as unavailable rather than fabricate targets.

# 27.14 CROSS-ROBOT ISOLATION

Guarantee:

- Booster manipulation state never appears on Unitree
- Unitree state never appears on Booster
- stale result from robot A cannot update robot B
- robot switch sends no implicit manipulation command
- request ownership remains bound to original robot

# 27.15 PAGE LAYOUT

Recommended:

PageHeader
→ manipulation availability
→ execution mode
→ arm/hand state
→ available high-level actions
→ selected object/target
→ current/last manipulation request
→ issues/warnings

Do not show active controls for unsupported robots.

# 27.16 EMPTY STATES

Handle:

- unsupported
- no arm state
- no object source
- no high-level actions
- runtime unavailable
- integration pending
- stale state
- backend error

No fake arm values.

# 27.17 TESTS

Test at least:

- Booster unsupported/unavailable behavior as actual architecture dictates
- Unitree behavior
- different arm capabilities
- no fake joint values
- action catalog only from adapter
- dry_run
- simulate
- physical refused
- `active` command target rejected
- stale result ignored
- robot switch isolation
- perception dependency absent
- object target normalization
- no custom low-level command path

# 27.18 BREAK TESTS

Catch:

- direct joint command introduced
- direct vendor SDK import
- Booster-shaped manipulation field made common
- physical mode accepted
- old robot manipulation state after switch
- arbitrary action id sent to SDK
- perception implementation imported directly
- unsupported robot shows active manipulation buttons

# 27.19 DOCUMENTATION

Create:

`dashboard/docs/stage27_manipulation_page.md`

Document:

- existing manipulation architecture
- common model
- capability model
- Booster behavior
- Unitree behavior
- action catalog
- request model
- execution modes
- perception dependency
- command guards
- cross-robot isolation
- no-device test matrix
- remaining gaps
- Stage 28 entry criteria

# STAGE 27 SUCCESS

PASS when:

- Manipulation page is robot-neutral
- no direct low-level control exists
- unsupported robots remain honest
- commands are robot-scoped
- software-only modes work where supported
- physical remains denied
- G14 manipulation portion is closed or honestly reduced

# ============================================================
# STAGE 28 - AI PAGE + ROBOT-NEUTRAL AI / TASK ORCHESTRATION BOUNDARY
# ============================================================

# OBJECTIVE

Make the AI page robot-neutral and establish the correct boundary between AI/task planning and robot command authority.

The AI layer may:

- interpret operator intent
- reason about tasks
- produce plans
- inspect capability/state
- request approved high-level actions

The AI layer must NOT:

- call vendor SDK directly
- issue LowCmd
- issue direct joint/motor commands
- bypass RobotAdapter
- bypass Stage 21/22 guards
- become motion authority

# 28.1 AUDIT CURRENT AI PAGE

Inspect:

- AI page
- current AI backend/services
- mock prompts/responses
- task planning
- any robot-specific data access
- any Booster-shaped telemetry usage
- command hooks
- action catalogs
- current model/provider assumptions

Identify G14 AI portion.

# 28.2 DEFINE AI BOUNDARY

The architecture should be:

AI/task planner
→ robot capability/state query
→ high-level task/action proposal
→ common command API
→ RobotAdapter
→ existing robot authority

Never:

AI
→ Booster SDK

or:

AI
→ Unitree SDK

# 28.3 COMMON AI CONTEXT

Define a robot-neutral AI context snapshot containing only approved common state.

Possible fields:

- robot id
- capabilities
- health
- connection
- runtime
- sensors summary
- perception summary
- navigation summary
- manipulation summary
- available high-level actions
- execution policy
- current task
- recent issues

Do not expose raw vendor objects.

# 28.4 TASK MODEL

Define a common task representation.

Possible fields:

- task_id
- robot_id
- user_intent
- status
- plan steps
- current step
- created_at
- updated_at
- result/reason

Use only as much complexity as needed.

# 28.5 TASK STATES

Use truthful states, for example:

- proposed
- validated
- ready
- running
- waiting
- completed
- failed
- rejected
- cancelled

Do not fabricate running if no execution occurred.

# 28.6 PLAN STEP MODEL

Each step should reference an approved common capability/action.

Examples:

- inspect sensor state
- navigate to goal
- request manipulation action
- request high-level motion
- wait for condition
- report result

A step must not contain arbitrary SDK code.

# 28.7 ALLOWLISTED ACTION RESOLUTION

AI may only request actions that already exist in common catalogs/capability models.

No arbitrary string-to-SDK execution.

Validate every AI-proposed action against:

- robot capability
- adapter catalog
- runtime policy
- physical policy
- hazard/protection policy

# 28.8 NO AUTOMATIC PHYSICAL EXECUTION

Even if AI produces a valid task plan:

physical actions remain denied under Stage 22.

AI cannot enable physical mode.

AI cannot mark hardware accepted.

# 28.9 SIMULATION MODE

Allow software-only AI planning/execution against:

- dry_run
- simulate

where existing software paths support them.

This enables end-to-end testing without devices.

# 28.10 UNITREE / BOOSTER DIFFERENCES

The AI context must derive from actual robot capabilities.

Do not give Unitree Booster-only capabilities or vice versa.

The planner must adapt to available capabilities.

# 28.11 HAZARDOUS ACTIONS

Stage 19 hazardous Unitree actions remain protected.

AI must not bypass protection.

Examples such as:

- ZeroTorque
- Damp
- StandToLie

must not become automatic task steps unless current protection policy explicitly permits them.

For now, they should normally resolve to blocked/protected.

# 28.12 CONFIRMATION MODEL

If current architecture includes confirmation requirements, preserve them.

Do not create a superficial "Are you sure?" dialog and claim safety solved.

Stage 43 remains final command-protection/operator policy.

# 28.13 AI DATA ACCESS

AI may read common snapshots.

Do not let AI import:

- Booster feed internals
- Unitree runtime classes
- ROS nodes
- DDS clients
- vendor SDK objects

# 28.14 PROVIDER INDEPENDENCE

Keep AI/task orchestration independent from one specific model provider where practical.

Do not hard-code a vendor-specific chat API into robot architecture.

A mock planner must be available for deterministic tests.

# 28.15 MOCK PLANNER

Implement a deterministic test planner capable of scenarios such as:

- valid one-step plan
- multi-step plan
- unsupported capability
- hazardous action rejected
- runtime unavailable
- stale state
- robot switch
- task failure
- cancellation
- malformed action proposal

# 28.16 TASK EXECUTION SERVICE

If task execution is implemented, it should:

- resolve robot explicitly
- validate every step
- dispatch only through common APIs/services
- record request/task ids
- stop on failed prerequisite
- never switch target silently

Do not add a direct SDK dispatcher.

# 28.17 CROSS-ROBOT ISOLATION

Guarantee:

- task for robot A remains A
- selecting robot B does not migrate task
- stale result from A cannot update B
- AI context is robot-scoped
- no action executes on a different robot

# 28.18 ROBOT SWITCH DURING TASK

Define behavior.

Preferred:

- task remains owned by original robot
- UI selection may change
- no implicit cancel
- switching back restores task visibility if state retained
- commands continue only according to explicit task/run policy

Since physical remains disabled, test in simulate mode.

# 28.19 FRONTEND AI PAGE

Recommended:

PageHeader
→ active robot/context
→ AI availability
→ task/intention input
→ generated plan
→ capability/prerequisite validation
→ task status
→ execution mode
→ issues/reasons
→ recent task history

Do not present AI as having unrestricted robot authority.

# 28.20 READ-ONLY VS COMMAND ACTIONS

Visually distinguish:

- informational reasoning
- proposed task
- software simulation
- physical action unavailable

# 28.21 ERROR MODEL

Normalize:

- unsupported capability
- stale context
- runtime unavailable
- action protected
- physical execution disabled
- invalid plan
- robot switched
- task conflict

Use common error structures.

# 28.22 TESTS

Test:

- Booster AI context
- Unitree AI context
- capability filtering
- valid task proposal
- unsupported capability
- hazardous action blocked
- physical action denied
- simulate mode
- robot switch isolation
- stale state
- malformed plan
- no arbitrary SDK call
- no vendor imports
- task lifecycle
- cancellation if supported
- recent task history
- request/task id correlation

# 28.23 ARCHITECTURE GUARDS

Add guards that ensure:

- AI modules do not import vendor SDK packages
- AI modules do not import robot-specific runtime implementation
- all AI actions resolve through common catalogs/services
- physical enable cannot be set by AI
- no arbitrary SDK method name field exists in task steps

# 28.24 BREAK TESTS

Catch:

- AI directly importing Booster SDK
- AI directly importing Unitree SDK
- arbitrary SDK method name accepted
- physical action allowed
- hazardous action auto-approved
- stale robot context used after switch
- task for A executing on B
- AI bypassing Stage 21 command guard
- AI bypassing Stage 22 physical policy
- unsupported capability silently executed

# 28.25 VISUAL VALIDATION

If browser available, inspect Manipulation and AI pages in:

- dark
- light
- 1920
- 1366
- 1024

If no browser:

`Visual validation: NOT PERFORMED`

Keep G42 open.

# 28.26 DOCUMENTATION

Create:

`dashboard/docs/stage28_ai_task_orchestration.md`

Document:

- AI architecture
- common context model
- task model
- task state machine
- plan-step model
- allowlisted action resolution
- Booster behavior
- Unitree behavior
- hazardous-action policy
- simulate mode
- physical denial
- robot switching
- task isolation
- mock planner
- tests
- gaps closed/reduced
- Stage 29 entry criteria

# STAGE 28 SUCCESS

PASS when:

- AI is robot-neutral
- AI consumes common state only
- AI can propose/execute software-only tasks through approved common services
- AI cannot bypass command/physical policies
- no arbitrary SDK execution exists
- cross-robot isolation holds
- G14 AI portion is closed or honestly reduced

# ============================================================
# COMBINED TEST REQUIREMENTS
# ============================================================

Run after Stage 27 and again after Stage 28.

## BACKEND

Full:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest`

Also focused:

- manipulation
- AI/task orchestration
- robot adapters
- runtime manager
- health
- sensors
- safety
- perception
- navigation
- teleop
- motions
- command policy
- physical policy
- cross-robot isolation
- architecture tests

## BOOSTER PACKAGE

Run all Booster package tests.

## FRONTEND

Run full vitest and focused:

- Manipulation
- AI
- robot switching
- unsupported state
- task lifecycle
- architecture guards

## STATIC / BUILD

Run:

- pyflakes
- `tsc -b`
- production build
- existing lint/static checks

# HARDWARE-ABSENT ACCEPTANCE LEVELS

## LEVEL A - PURE SOFTWARE
Must PASS now.

## LEVEL B - CONTRACT / HARDWARE-ABSENT
Must PASS now.

## LEVEL C - PHYSICAL
Mark:

`[IMPLEMENTED - TEST LATER]`

Do not leave A/B incomplete because robots are unavailable.

# REQUIRED BREAK TESTS

Across Stages 27-28 verify detection of at least:

1. direct joint manipulation command
2. vendor SDK import in common manipulation code
3. fake manipulation capability
4. physical manipulation accepted
5. stale robot A manipulation result shown on B
6. AI vendor SDK import
7. arbitrary SDK action from AI
8. AI physical mode enable
9. hazardous action auto-approved
10. AI task A executes on B
11. Stage 21 guard bypass
12. Stage 22 policy bypass
13. unsupported capability executed
14. Unitree metadata/runtime accidentally initialized during read-only AI/manipulation view

Restore code after every break test.

# UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end of each stage:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected empty.

# GIT WORKFLOW

Do not push.

One commit per passing stage.

Recommended:

Stage 27:
`stage 27. normalize manipulation page and capability model`

Stage 28:
`stage 28. add robot-neutral AI task orchestration`

If PARTIAL:

- preserve coherent work
- report exact blocker
- wait for review before commit unless already instructed otherwise

# FINAL REPORT

Return separate sections.

## Stage 27

1. result
2. architecture found
3. common manipulation model
4. Booster behavior
5. Unitree behavior
6. action catalog
7. execution modes
8. perception dependency
9. command-policy integration
10. cross-robot isolation
11. tests
12. break tests
13. G14 manipulation status
14. commit

## Stage 28

15. result
16. existing AI architecture
17. common AI context
18. task model
19. lifecycle/state model
20. plan-step model
21. allowlisted action resolution
22. Booster behavior
23. Unitree behavior
24. hazardous-action behavior
25. simulate mode
26. physical mode
27. robot switch/task isolation
28. tests
29. break tests
30. G14 AI status
31. commit

## Combined

32. backend full result
33. Booster package result
34. frontend result
35. typecheck/build/static
36. visual-validation status
37. Unitree repo status
38. gaps closed
39. gaps reduced
40. gaps remaining
41. `[IMPLEMENTED - TEST LATER]`
42. Stage 29 readiness
43. final `git status --short`
44. final `git log -8 --oneline`

Do not start Stage 29.

# OVERALL SUCCESS CRITERION

Stages 27-28 are complete when:

- Manipulation is robot-neutral and exposes no fake low-level control
- AI is robot-neutral and consumes common state/capabilities only
- all requests use explicit robot identity
- software-only dry-run/simulate paths work where supported
- physical remains denied
- hazardous actions remain protected
- AI cannot call vendor SDKs directly
- no task/action crosses robot boundaries
- all hardware-independent tests pass
- only actual device validation remains `[IMPLEMENTED - TEST LATER]`

After these two pass, then you can move cleanly into **Stages 29-32**.

## Prompt:
10/3/2026, 9:45:49 PM

Stages 27 and 28 both pass in software and are committed: Stage 27 as `b504cdd`, Stage 28 as `c31524a`. Final checks: backend 1102 passed, package 114, frontend 376; `tsc`, the build and pyflakes are clean. Nothing was pushed, Stage 29 was not started, and visual validation was NOT PERFORMED (no browser).

One thing to know first. In the first full Stage 28 run, an existing Stage 21 test (`test_stale_boundaries_follow_the_stage11_thresholds`) failed once. It ages data to 0.8 s against a 1.0 s threshold using the real clock, so under machine load the 200 ms margin can run out. It passed on re-run and again in the final full run (1102 passed). I left it unchanged; making it use a fake clock would be a small, separate fix.

## Stage 27 — Manipulation

1. **Result:** PASS (software). G14's manipulation part is closed.
2. **What I found:** the page was built for the Booster. It read the T2 joint layout from the Booster telemetry, called Booster action ids through the Motions client, showed Booster images, and had disabled placeholders for grasp, arm presets, Cartesian control and sequences.
   - **Booster:** its hand and gripper SDK actions are real, but they are not approved in its action port, so they can only be dry-run.
   - **Unitree:** the R1 project (read-only audit) has an arm-action service, but only through its own C++ gates. Its action catalog file is a sample, and its arm-state topic has no allowed subscriber.
3. **Common model** (`GET /api/robots/{id}/manipulation`):
   - capability: available, test_later, integration_pending, unavailable or unsupported — never inferred from the robot having arms;
   - arm, hand and activity state (values only when live or stale), object targets and the perception dependency;
   - the action catalog, offered modes, the robot's last request, and issues.
   - Validators forbid controls without the capability and a last request from another robot.
4. **Booster:** "available", dry run only. Arm joints come from the Stage 23 sensor data, by side. Hand state is not reported, since the hand data is not bridged to ROS 2.
5. **Unitree:** changed from "unsupported" to "integration_pending" (new gap G53). It has no catalog, no arm state and no requests (501), and a read builds no runtime.
6. **Action catalog:** only from the adapter. Booster has 10 requestable hand/gripper actions; 4 arm entries are listed with their reason but no control. No actions were invented.
7. **Execution modes:** dry run, simulate and physical. The page can only send dry run or simulate. Physical requests are refused by the Stage 22 policy.
8. **Perception:** targets come only from the common perception detections. With no source there are no targets and the reason is shown; no pose is ever invented.
9. **Command checks:** a request needs an explicit robot, the robot must offer manipulation, the action must be in that robot's catalog (`mode_damping` or `LowCmd` gets 404), and the mode must be offered. It then goes through the existing motion path, which runs the Stage 21 guard and the Stage 22 policy. There is no second guard.
10. **Isolation:** results are bound to their robot, a robot switch sends nothing, and late results for another robot are dropped or refused in the UI.
11. **Tests:** backend 35; frontend 11 (page) + 4 (requests) + 4 (architecture) + 4 (isolation rows).
12. **Break checks:** all 15 caught, with the code restored after each.
13. **G14:** manipulation part closed.
14. **Commit:** `b504cdd`.

## Stage 28 — AI

15. **Result:** PASS (software). G14's AI part and G27 (no robot-scoped AI route) are closed.
16. **What I found:** a read-only Booster subtitle feed on a legacy, non-robot-scoped route, and disabled LLM/VLM/voice/planner placeholders. There was no planner, no task model and no provider.
17. **AI context** (`GET /api/robots/{id}/ai/context`): built only from common services — health, sensors, safety, perception, navigation, manipulation, catalog actions, the Stage 21 permissions, simulation availability and Stage 22 status. It contains no vendor fields.
18. **Task model:** each task belongs to a fixed robot and records its intent, mode, status, reason, steps, current step and times. Step request ids follow `{task}-s{n}` and match the motion, manipulation or navigation request records.
19. **Task states:** proposed, validated, ready, running, waiting, completed, failed, rejected, cancelled. The model enforces that "running" needs a step actually in progress, "completed" needs every step done, and a physical task can only be rejected.
20. **Plan steps:** inspect state, motion, manipulation, navigate, wait, report. The schema is strict: extra fields are forbidden and there is no field for SDK methods, code, joints or a robot id.
21. **Action resolution:** every step is checked against the task robot's own catalogs and policies, both when proposed and again when run. Reasons are normalized: unsupported capability, stale context, runtime unavailable, action protected, physical disabled, invalid plan, robot switched, task conflict, mode not offered. Commands then go through the existing motion, manipulation and navigation services.
22. **Booster:** its own catalogs. Simulate runs through its action port (tested on a fake clock).
23. **Unitree:** its own catalog. Manipulation and the AI conversation are integration-pending, and a read builds no runtime.
24. **Hazardous actions:** `mode_damping`, `zero_torque`, `damp` and `stand_to_lie` are always rejected as protected.
25. **Simulate:** works end to end. Runs proceed step by step (running, then observed on read, then continued on the next run), and failure, stale data, runtime unavailable and cancellation are all tested.
26. **Physical:** always rejected. The AI cannot enable it — the request body forbids extra fields (422) and there is no code path to the policy.
27. **Robot switch:** the task stays with its robot. Another robot's routes never find it (404). Running it while another robot is selected makes it wait as `robot_switched` with nothing sent; selecting its robot again and running it continues the task.
28. **Tests:** backend 45; frontend 10 (page) + 4 (task commands) + 3 (architecture) + 4 (isolation rows).
29. **Break checks:** all 16 caught, with the code restored after each.
30. **G14:** AI part closed.
31. **Commit:** `c31524a`.

## Combined

32. **Backend full:** 1102 passed. One intermittent failure in the timing test described at the top.

    Focused suites:

    | Suite | Passed |
    |---|---|
    | manipulation | 35 |
    | AI | 45 |
    | adapter | 20 |
    | runtime | 23 |
    | health | 17 |
    | sensors | 38 |
    | safety | 29 |
    | perception | 29 |
    | navigation | 23 |
    | teleop | 21 |
    | motions | 196 |
    | command-policy | 372 |
    | physical | 37 |
    | isolation | 84 |
    | architecture | 3 |

33. **Booster package:** 114 passed.
34. **Frontend:** 376 passed; the focused set passed 87.
35. **Static checks:** `tsc -b` clean, production build OK, pyflakes clean. The frontend has no lint script.
36. **Visual validation:** NOT PERFORMED (no browser). G42 stays open.
37. **Unitree repo:** `git status --short` was empty after each stage.
38. **Gaps closed:** G14 manipulation and AI parts; G27.
39. **Gaps reduced:** G14 overall. Overview, Teleop, the Motions robot-model panel and Settings still read Booster-shaped telemetry.
40. **Gaps remaining:** G2, G6, G17, G41, G42, G44, G47, G48, G50, G51, G52. New: G53 (R1 arm actions not integrated; Booster hand state not bridged) and G54 (no LLM/VLM planner; tasks kept in memory only; no operator confirmation step).
41. **`[IMPLEMENTED — TEST LATER]`:** Booster arm joint values and end-effector actions on a real T2, including which end effector is installed. The AI layer adds no hardware items of its own.
42. **Stage 29 readiness:** ready; Stages 23–28 are committed and green.
43. **`git status --short`:** empty (clean).
44. **`git log -8 --oneline`:**
    ```
    c31524a stage 28. add robot-neutral AI task orchestration
    b504cdd stage 27. normalize manipulation page and capability model
    7b32d3f stage 26. integrate robot-neutral navigation page
    a6cfe01 stage 25. normalize perception data and page
    1543c22 stage 24. add robot-neutral safety status page
    1615bc7 stage 23. normalize robot sensor data and sensors page
    3d95bb0 stage 22. add physical execution policy and acceptance harness
    1377935 stage 21. harden runtime command guard
    ```

The backend on port 8000 is still running Stage 26 code, so the new Manipulation and AI pages won't work in your browser until it is restarted. Want me to restart it?

## Response:
10/3/2026, 9:45:57 PM · gpt-5-6-thinking

Yes - restart the dashboard now so the browser loads the **Stage 28 code**.

I also accept **Stages 27 and 28 as PASS in software**:

- Stage 27: `b504cdd`
- Stage 28: `c31524a`
- Backend: **1102 passed**
- Booster package: **114 passed**
- Frontend: **376 passed**
- Build/typecheck/pyflakes: PASS
- Unitree repo: unchanged
- G14 Manipulation + AI portions: closed
- G27: closed
- G53/G54: correctly left open
- G42: correctly remains open

The one flaky real-clock test is not a Stage 28 blocker. I agree with leaving its semantics unchanged, but before the project gets much larger I recommend a small separate test-stability fix using an injected/fake clock.

### Restart the current dashboard

Use this **single block** in WSL. It identifies the old backend on port 8000, stops only that process, verifies your Stage 28 commit, then starts the current backend locally:

```bash
cd /home/member1/robot_project/booster_t2

export GIT_PAGER=cat
export PAGER=cat

echo
echo "============================================================"
echo " RESTART DASHBOARD - CURRENT STAGE 28 CODE"
echo "============================================================"
echo

echo "------------------------------------------------------------"
echo " 1. VERIFY SOURCE VERSION"
echo "------------------------------------------------------------"

git branch --show-current
git log -3 --oneline
git status --short

if git merge-base --is-ancestor c31524a HEAD; then
  echo "[PASS] Stage 28 commit c31524a is present"
else
  echo "[FAIL] Current HEAD does not contain Stage 28 commit c31524a"
fi

echo
echo "------------------------------------------------------------"
echo " 2. CHECK OLD BACKEND ON PORT 8000"
echo "------------------------------------------------------------"

BACKEND_PID="$(lsof -tiTCP:8000 -sTCP:LISTEN 2>/dev/null | head -n 1)"

if [ -n "$BACKEND_PID" ]; then
  echo "Existing backend PID: $BACKEND_PID"
  ps -fp "$BACKEND_PID"

  echo
  echo "Stopping old dashboard backend..."
  kill "$BACKEND_PID"
  sleep 2

  if lsof -tiTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then
    echo "[FAIL] Port 8000 is still in use"
    lsof -nP -iTCP:8000 -sTCP:LISTEN
  else
    echo "[PASS] Old backend stopped"
  fi
else
  echo "[PASS] No existing backend is listening on port 8000"
fi

echo
echo "------------------------------------------------------------"
echo " 3. START CURRENT BACKEND"
echo "------------------------------------------------------------"

cd /home/member1/robot_project/booster_t2/dashboard/backend

export PYTHONPATH=/home/member1/robot_project/booster_t2/dashboard/backend

python3 -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Leave that terminal running.

Then in a **second WSL terminal**, start/restart the frontend:

```bash
cd /home/member1/robot_project/booster_t2/dashboard/frontend

npm run dev -- --host 127.0.0.1
```

Open the Vite URL, normally:

```text
http://localhost:5173
```

Now you should be able to inspect the new:

```text
Manipulation
AI
```

pages from Stages 27-28.

For the visual pass, I would specifically check:

```text
Manipulation
- Booster: dry-run/simulate availability only
- Unitree: Integration Pending
- no fake hand/arm values
- no physical action controls
- no LowCmd/direct-joint controls

AI
- robot identity correct
- task belongs to one explicit robot
- simulate mode clearly nonphysical
- physical mode disabled
- hazardous Unitree actions shown protected
- no unrestricted "AI controls robot" presentation
```

After that, you are ready for **Stage 29 - Replay Page**.

## Prompt:
10/3/2026, 9:47:09 PM

After that, you are ready for **Stage 29\~32 — Replay Page**.

## Response:
10/3/2026, 9:47:13 PM · gpt-5-6-thinking

Yes. After the Stage 28 visual check, the next block is:

- **Stage 29 — Replay Page + Recorded Session Playback**
- **Stage 30 — Logs Page + Robot-Neutral Audit Model**
- **Stage 31 — Settings Page + Robot-Neutral Configuration Model**
- **Stage 32 — Configuration Persistence, Validation, Import/Export**

You should do these in order, with one commit per passing stage and no push until review. Since Stages 27–28 are already committed and green, this is the correct next sequence.

## Prompt:
10/3/2026, 9:47:40 PM

1. **Stage 29 — Replay Page + Recorded Session Playback**
2. **Stage 30 — Logs Page + Robot-Neutral Audit Model**
3. **Stage 31 — Settings Page + Robot-Neutral Configuration Model**
4. **Stage 32 — Configuration Persistence, Validation, Import/Export**

give me prompt

## Response:
10/3/2026, 9:47:42 PM · gpt-5-6-thinking

Use this combined prompt for **Stages 29-32**.

**document: Stages 29-32 - Replay, Logs, Settings, and Configuration Persistence**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# CURRENT BASELINE

Stages 01-28 are complete in software.

Latest completed stages:

- Stage 27 - Manipulation
  - commit: `b504cdd`
- Stage 28 - AI task orchestration
  - commit: `c31524a`

Current validated state:

- backend full suite: 1102 passed
- Booster package: 114 passed
- frontend: 376 passed
- `tsc -b`: clean
- production build: PASS
- pyflakes: clean
- Unitree repository: unchanged
- working tree: clean
- nothing pushed
- visual validation: NOT PERFORMED

Important open gaps include:

- G2 - Unitree initialize/arm integration
- G6 - remaining Booster-shaped telemetry assumptions
- G17 - protected/hazardous Unitree actions
- G41 - remaining Booster-shaped telemetry in some pages
- G42 - visual validation
- G44 - final STOP/operator policy
- G47
- G48
- G50 - physical hardware acceptance not performed
- G51 - no real perception source
- G52 - no real navigation interface
- G53 - Unitree arm actions not integrated / Booster hand state not bridged
- G54 - no real LLM/VLM planner; AI tasks are in-memory and no final operator-confirmation layer

Before changing anything:

1. verify current branch and HEAD;
2. verify HEAD contains `c31524a`;
3. inspect the existing Replay, Logs, Settings and config code;
4. inspect current persistence/storage assumptions;
5. inspect Stage 01 architecture rules;
6. inspect Stage 21/22 command/physical policies;
7. do not start Stage 33.

# GLOBAL NO-DEVICE RULE

There is currently:

- NO physical Booster T2
- NO physical Unitree R1

Complete every software feature possible without devices.

Use:

- deterministic fixtures;
- fake clocks;
- mock adapters;
- contract tests;
- failure injection;
- strict schema validation;
- file corruption tests;
- cross-robot isolation tests;
- architecture guards.

Only actual hardware observations may remain:

`[IMPLEMENTED - TEST LATER]`

Do not fake hardware PASS.

# PERMANENT ARCHITECTURE RULES

Preserve:

Browser
→ common frontend
→ common robot-scoped API
→ RobotRegistry
→ RobotAdapter
→ robot-specific application/runtime
→ approved vendor/high-level interface

Do not introduce:

- direct Booster SDK imports in common code
- direct Unitree SDK imports in common code
- LowCmd
- direct joint/motor control
- custom motion/safety/controller authority

Stages 29-32 are operator-data/configuration stages.

They must not weaken Stage 21 or Stage 22.

# ============================================================
# STAGE 29 - REPLAY PAGE + RECORDED SESSION PLAYBACK
# ============================================================

# OBJECTIVE

Build a robot-neutral Replay system that can inspect recorded sessions and synchronize recorded robot state without issuing any command to a robot.

Replay is observational.

Replay must NEVER accidentally execute:

- Teleop commands
- motions
- manipulation
- navigation
- AI task actions
- vendor SDK calls

# 29.1 AUDIT EXISTING REPLAY

Inspect:

- Replay page
- existing replay components
- existing fixtures
- telemetry history
- motion/action logs
- health history
- event history
- current recording/session files if any
- ROS bag support if any
- Unitree recording/state support if any
- any existing replay API

Document what exists.

# 29.2 REPLAY SESSION MODEL

Create a common replay session metadata model.

Suggested fields:

- session_id
- robot_id
- robot_display_name
- robot_type/model
- schema_version
- created_at
- started_at
- ended_at
- duration_ms
- source_type
- streams
- event_count
- application_version
- notes optional

Do not require Booster-specific fields.

# 29.3 REPLAY STREAMS

Allow optional streams such as:

- health
- runtime/connection
- sensors
- safety
- perception
- navigation
- manipulation
- motions
- teleop events
- AI/task events
- logs

A session may contain only some streams.

# 29.4 TIMESTAMPED RECORD MODEL

Define a common timestamped replay entry.

At minimum:

- timestamp
- stream
- robot_id
- payload
- source
- schema version where useful

Do not permit arbitrary executable objects.

# 29.5 REPLAY TIMELINE STATE

Implement deterministic playback state:

- stopped
- playing
- paused
- seeking
- ended
- error

Maintain:

- position_ms
- duration_ms
- playback_rate
- selected event/time

Use fake clock/time injection in tests.

Do not rely on wall-clock sleeps.

# 29.6 PLAYBACK RATES

Support reasonable rates, e.g.:

- 0.25x
- 0.5x
- 1x
- 2x
- 4x

Playback speed affects only replay presentation.

It must not affect robot runtime.

# 29.7 SEEK

Support seek by timestamp/position.

Seeking should restore state from the nearest valid recorded records.

Do not interpolate fields such as:

- safety state
- command state
- task result
- discrete motion state

unless interpolation is explicitly valid.

# 29.8 LIVE VS REPLAY ISOLATION

Replay state must not overwrite the live robot state store.

Use a separate replay state boundary.

The UI must clearly distinguish:

- LIVE
- REPLAY

# 29.9 COMMAND EVENTS

Recorded commands are historical facts only.

Example historical event:

`StandUp requested`

must be rendered as an event, never dispatched.

Add architecture tests proving Replay code cannot call command APIs.

# 29.10 ROBOT SCOPE

A replay session belongs to the recorded robot.

Selecting another live robot must not rewrite replay ownership.

A Booster session remains Booster.

A Unitree session remains Unitree.

# 29.11 SESSION IMPORT

If replay supports uploaded/imported sessions:

validate:

- schema version
- session id
- robot id
- timestamps
- stream names
- payload structure
- maximum reasonable size
- malformed data
- unsupported future schema

Do not execute embedded content.

# 29.12 UNKNOWN STREAMS

Unknown optional streams should be ignored or surfaced as unsupported, not crash the whole session.

# 29.13 CORRUPTED RECORDS

Define behavior for:

- malformed record
- missing timestamp
- wrong robot id
- timestamp regression
- invalid payload

Fail safely and report the issue.

# 29.14 SESSION FIXTURES

Create deterministic fixtures for:

- Booster normal session
- Unitree normal session
- empty session
- partial stream session
- stale sensor event
- command history
- corrupted session
- out-of-order timestamps
- unsupported future schema
- unknown optional stream

# 29.15 FRONTEND PAGE

Recommended layout:

PageHeader
→ LIVE / REPLAY badge
→ session selector/import
→ session metadata
→ timeline
→ play/pause/seek/rate controls
→ synchronized replay snapshot
→ event list
→ issues

# 29.16 NO ROBOT COMMAND CONTROLS

Replay page must not expose active command buttons.

Historical command events may be displayed but not executable.

# 29.17 API

Create/normalize robot-neutral replay APIs only if needed.

Examples:

- list sessions
- session metadata
- session records/chunks

Avoid loading an entire huge session into memory if not necessary.

# 29.18 PAGINATION / CHUNKING

If sessions can become large, use bounded reads.

Do not create an unbounded endpoint.

# 29.19 TESTS

Test at least:

1. Booster replay loads
2. Unitree replay loads
3. empty session
4. partial streams
5. play
6. pause
7. seek
8. rate change
9. end state
10. corrupted record
11. timestamp disorder
12. unknown stream
13. unsupported future schema
14. live store unchanged
15. robot switch does not change session owner
16. recorded command never executes
17. no command API imported by replay
18. no physical policy bypass

# 29.20 BREAK TESTS

Ensure tests catch:

- replay dispatching command
- replay mutating live store
- Booster session relabeled Unitree
- malformed timestamps accepted silently
- embedded script/code executed
- seek leaks previous robot state
- unbounded session read

# 29.21 DOCUMENTATION

Create:

`dashboard/docs/stage29_replay_page.md`

Document:

- current architecture
- session schema
- stream schema
- timeline model
- live/replay isolation
- command-event policy
- import validation
- error behavior
- test matrix
- Stage 30 entry criteria

# STAGE 29 SUCCESS

PASS when:

- replay is robot-neutral
- replay and live state are isolated
- recorded commands cannot execute
- deterministic playback works
- corrupt data fails safely
- no hardware is required

# ============================================================
# STAGE 30 - LOGS PAGE + ROBOT-NEUTRAL AUDIT MODEL
# ============================================================

# OBJECTIVE

Normalize all dashboard/runtime/operator logs into a robot-neutral structured audit model.

The Logs page should let operators trace:

- runtime
- connection
- commands
- motion
- manipulation
- navigation
- AI tasks
- safety
- sensors
- configuration
- replay
- backend events

without exposing secrets or unbounded raw output.

# 30.1 AUDIT CURRENT LOG SOURCES

Inspect:

- Logs page
- Python logging
- Booster logs
- Unitree audit logs
- motion records
- manipulation records
- AI task records
- health issues
- runtime transition logs
- API errors
- startup/shutdown logs

Document every source.

# 30.2 COMMON LOG ENTRY

Define a common structured record.

Suggested fields:

- timestamp
- level
- robot_id optional
- subsystem
- category
- code
- message
- request_id optional
- task_id optional
- session_id optional
- execution_mode optional
- source
- structured details

Do not require vendor-specific fields.

# 30.3 LEVEL MODEL

Normalize:

- DEBUG
- INFO
- WARNING
- ERROR
- CRITICAL

Preserve original severity when possible.

Offline must not automatically become ERROR unless source semantics say so.

# 30.4 CATEGORY MODEL

Reasonable categories include:

- backend
- runtime
- connection
- health
- teleop
- motion
- manipulation
- sensor
- safety
- perception
- navigation
- AI
- replay
- configuration

Keep taxonomy manageable.

# 30.5 ROBOT OWNERSHIP

Every robot-specific log entry must retain explicit robot id.

Global/backend entries may have no robot id.

Do not infer robot from current selection.

# 30.6 REQUEST CORRELATION

Use existing:

- request_id
- task_id
- session_id

where available.

Allow an operator to trace:

request
→ validation
→ dispatch/simulation
→ result

without claiming distributed tracing where none exists.

# 30.7 UNITREE AUDIT INPUT

Read/normalize Unitree audit information if accessible without modifying the Unitree project.

Do not alter its native format.

Do not require runtime construction merely to render static audit data.

# 30.8 BOOSTER LOG INPUT

Normalize Booster action/runtime logs.

Preserve useful metadata in extensions/details.

# 30.9 BOUNDED QUERY API

Support filters such as:

- robot id
- level
- category/subsystem
- request id
- task id
- time range
- text search

Use bounded queries.

Include:

- limit
- offset/cursor

Do not return unlimited logs.

# 30.10 ORDERING

Choose and document ordering, preferably newest-first for UI.

Ensure stable ordering for equal timestamps using a secondary key.

# 30.11 REDACTION

Redact/exclude sensitive fields including:

- passwords
- tokens
- API keys
- private keys
- authorization headers
- secrets
- sensitive environment values

Do not rely only on frontend masking.

Redaction must happen server-side.

# 30.12 SENSITIVE DATA

Audit:

- environment variables
- config dumps
- exception details
- SDK errors
- network/auth structures

Ensure secrets are not written to common log entries.

# 30.13 RAW EXCEPTIONS

Do not expose raw stack traces to normal frontend users.

Store/display normalized error information.

Developer/debug logs may preserve stack traces server-side if appropriate.

# 30.14 FRONTEND PAGE

Recommended:

PageHeader
→ filters
→ severity counts
→ structured list/table
→ selected record details
→ correlation links/context

Avoid dumping giant raw JSON blobs by default.

# 30.15 PAGINATION

Implement proper pagination or cursoring.

Test large synthetic log sets.

# 30.16 RETENTION

Document current retention behavior.

If logs are memory-only, say so.

Do not add complex persistence unless needed.

# 30.17 LOG INJECTION SAFETY

Treat message content as text.

Do not render HTML/script from log messages.

# 30.18 TESTS

Test:

1. Booster normalization
2. Unitree normalization
3. global backend entry
4. severity mapping
5. robot filter
6. category filter
7. request-id filter
8. task-id filter
9. time filtering
10. pagination
11. stable ordering
12. malformed source record
13. secret redaction
14. auth-header redaction
15. script-like message rendered as text
16. cross-robot isolation
17. no Unitree runtime construction for static reads

# 30.19 BREAK TESTS

Catch:

- secret shown
- password shown
- Unitree log assigned Booster id
- unbounded query
- wrong request correlation
- HTML/script rendering
- harmless offline event promoted to ERROR
- cross-robot log leakage

# 30.20 DOCUMENTATION

Create:

`dashboard/docs/stage30_logs_audit.md`

Document:

- log sources
- common model
- severity/category
- robot ownership
- correlation
- query/pagination
- redaction
- retention
- frontend design
- tests
- Stage 31 entry criteria

# STAGE 30 SUCCESS

PASS when:

- logs are robot-neutral
- all robot ownership is explicit
- queries are bounded
- correlation works
- sensitive data is protected
- cross-robot leakage is prevented

# ============================================================
# STAGE 31 - SETTINGS PAGE + ROBOT-NEUTRAL CONFIGURATION MODEL
# ============================================================

# OBJECTIVE

Make Settings robot-neutral and divide configuration cleanly into:

- dashboard settings
- common robot policy
- Booster-specific settings
- Unitree-specific settings
- protected/read-only runtime facts

Address remaining Booster-specific Settings debt, including G25 if still open.

# 31.1 AUDIT CURRENT SETTINGS

Inspect:

- Settings page
- `/api/config`
- current config models
- environment variables
- Booster hard-coded topic names
- speed limits
- stale thresholds
- network/interface values
- Unitree DDS settings
- UI/theme preferences
- logging settings
- physical execution status
- hardware acceptance status

Document every setting and source.

# 31.2 CONFIG DOMAINS

Define explicit domains.

## Dashboard

Examples:

- display preferences
- polling/refresh intervals
- log display defaults

## Common policy

Examples:

- common stale thresholds if truly shared
- software simulation behavior
- non-dangerous operator defaults

## Booster

Examples:

- Booster-specific topic mappings
- Booster runtime/software limits
- Booster action backend diagnostics

## Unitree

Examples:

- network interface configuration
- DDS ownership/config
- Unitree root/runtime paths

## Protected/read-only

Examples:

- hardware acceptance
- physical execution allowed
- Unitree armed
- Unitree initialized
- discovered runtime state

# 31.3 CONFIG FIELD METADATA

Create a common schema describing each field:

- key
- label
- description
- type
- value
- default
- source
- robot scope
- editable
- restart_required
- sensitive
- allowed enum/range
- units where relevant

# 31.4 MUTABILITY

Explicitly distinguish:

- editable live
- editable but restart required
- environment-controlled
- read-only runtime fact
- protected

Do not expose runtime-discovered facts as editable.

# 31.5 PHYSICAL POLICY

These must remain non-editable:

- hardware acceptance
- physical execution allowed
- project physical policy
- robot armed
- robot initialized
- hardware safety acceptance

No enable toggle.

# 31.6 BOOSTER CONFIG

Move remaining Booster-specific config out of the common literal model.

Close/reduce G25.

Booster-specific topic names or robot-specific limits must live in Booster scope.

# 31.7 UNITREE CONFIG

Expose current configuration truthfully.

Examples:

- configured interface
- initialize DDS policy
- Unitree root
- runtime/DDS ownership

Reading settings must not instantiate `R1Robot`.

# 31.8 SERVER-SIDE VALIDATION

Validate every mutable setting server-side.

Examples:

- integer/float range
- enum
- timeout
- rate
- interface-name format
- path format where appropriate

Frontend validation is only convenience.

# 31.9 APPLY SEMANTICS

For live-applicable config:

- validate
- apply atomically
- return effective normalized value

For restart-required:

- clearly distinguish configured value from active value

Do not pretend it took effect immediately.

# 31.10 SENSITIVE CONFIG

Never return raw secrets.

Fields should be:

- redacted
- write-only
- absent

as appropriate.

# 31.11 FRONTEND SETTINGS PAGE

Recommended:

PageHeader
→ Dashboard
→ Common Policy
→ Booster T2
→ Unitree R1
→ Protected/Runtime Status
→ Restart Required notices

Use schema metadata rather than hardcoding repetitive forms where practical.

# 31.12 ROBOT SWITCHING

Settings for one robot must not appear applied to another.

Robot-specific settings remain scoped explicitly.

# 31.13 TESTS

Test:

1. dashboard config
2. common setting
3. Booster-only setting
4. Unitree-only setting
5. read-only runtime fact
6. protected hardware acceptance
7. physical execution mutation rejected
8. Unitree arm/init mutation rejected
9. invalid numeric
10. invalid enum
11. restart-required behavior
12. secret redaction
13. Unitree settings read does not build runtime
14. cross-robot config isolation

# 31.14 BREAK TESTS

Catch:

- physical enable switch
- hardware acceptance editable
- Booster topic globally editable
- Unitree config read constructs runtime
- invalid value accepted
- secret rendered
- settings leak across robots

# 31.15 DOCUMENTATION

Create:

`dashboard/docs/stage31_settings_configuration.md`

Document:

- previous config architecture
- domain model
- field schema
- mutability/source
- Booster config
- Unitree config
- protected fields
- server validation
- restart behavior
- security
- G25 status
- Stage 32 entry criteria

# STAGE 31 SUCCESS

PASS when:

- Settings is robot-neutral
- robot-specific configuration is scoped
- protected values cannot be changed
- G25 is closed/reduced honestly
- reads cause no runtime side effects

# ============================================================
# STAGE 32 - CONFIGURATION PERSISTENCE, VALIDATION, IMPORT/EXPORT
# ============================================================

# OBJECTIVE

Add durable, validated configuration persistence without introducing unnecessary infrastructure.

This stage owns:

- persistence
- precedence
- schema versioning
- atomic writes
- import/export
- rollback
- restart-required pending values
- conflict detection

Do not add a database unless the existing architecture genuinely requires one.

# 32.1 AUDIT CONFIG SOURCES

Determine every source currently used:

- compiled/default values
- hard-coded config
- environment variables
- persisted files if any
- runtime discovered values
- frontend local state

Document precedence.

# 32.2 PRECEDENCE MODEL

Define one deterministic precedence.

Example:

defaults
→ persisted configuration
→ environment override
→ runtime/read-only discovered fact

Use actual project semantics.

Protected runtime facts must not be overridden by persisted values.

# 32.3 STORAGE FORMAT

Prefer a simple local JSON or YAML file.

Requirements:

- human-readable
- explicit schema version
- validated before application
- atomic update

Avoid adding a database only for Settings.

# 32.4 STORAGE PATH

Choose a clear project/runtime config path.

Do not write into:

`/home/member1/robot_project/unitree_r1`

Do not write into vendor SDK trees.

# 32.5 SCHEMA VERSION

Persist:

`schema_version`

Support:

- current schema
- known older migration where reasonable
- reject unsupported future schema

Do not silently guess future formats.

# 32.6 ATOMIC WRITE

Implement safe persistence:

new content
→ temporary file
→ flush/fsync where practical
→ atomic replace

Do not truncate the active config before successful validation/write.

# 32.7 BACKUP / ROLLBACK

Keep at least one previous valid version if practical.

If new config fails validation/application:

- previous active config remains valid
- no partial mutation

# 32.8 IMPORT FORMAT

Import configuration data only.

Validate:

- schema version
- known keys
- types
- scopes
- ranges
- protected fields
- robot ids

Reject unknown dangerous/protected mutations.

# 32.9 PROTECTED IMPORT

Import must never modify:

- physical execution allowed
- hardware acceptance
- Unitree initialized
- Unitree armed
- discovered runtime status
- current connection state
- security credentials unless explicitly designed as write-only secret fields

# 32.10 EXPORT FORMAT

Export only safe persistent configuration.

Exclude:

- passwords
- tokens
- API keys
- private keys
- authorization headers
- current session state
- hardware acceptance
- current armed/initialized status

# 32.11 ROUND TRIP

A safe exported configuration should:

export
→ import
→ validate
→ produce equivalent configurable values

excluding deliberately non-exported fields.

# 32.12 STARTUP LOAD

At backend startup:

- find persisted config
- validate
- migrate known old schema if required
- apply according to precedence

If invalid:

use documented safe fallback or fail clearly.

Do not partially apply malformed config.

# 32.13 ENVIRONMENT OVERRIDES

Environment values should override persisted values only where explicitly defined.

The Settings API/UI should show:

- configured persisted value
- active/effective value
- source

when they differ.

# 32.14 RESTART-REQUIRED VALUES

Track:

- configured value
- active value
- pending_restart

Do not call configured-but-not-active value "current."

# 32.15 REVISION / CONCURRENCY

Prevent lost updates.

Use a simple mechanism such as:

- revision integer
- configuration hash
- expected revision

If stale client attempts update:

return conflict rather than silently overwrite.

# 32.16 IMPORT PREVIEW

Prefer:

upload/import
→ validate
→ show proposed changes
→ apply

Do not immediately replace configuration before validation.

# 32.17 IMPORT FILE SAFETY

Treat imported file strictly as data.

No code execution.

No shell expansion.

No arbitrary include directives.

No path traversal.

# 32.18 SIZE LIMITS

Put a reasonable size limit on config import.

# 32.19 FRONTEND

Settings page may provide:

- Export
- Import
- validation results
- pending restart status
- source/effective value

Do not provide unrestricted filesystem browsing.

# 32.20 TESTS

Test:

1. no persisted file
2. valid persisted file
3. environment override
4. valid mutation
5. invalid mutation
6. atomic write
7. simulated write failure
8. malformed persisted file
9. backup/rollback
10. older schema migration
11. future schema rejection
12. protected-field import
13. secret exclusion
14. export/import round trip
15. pending restart
16. stale revision conflict
17. import preview
18. oversized import
19. path traversal-like content
20. Unitree repository remains untouched

# 32.21 BREAK TESTS

Catch:

- imported physical policy enables hardware
- imported hardware acceptance
- secret exported
- invalid config partially applied
- future schema silently accepted
- stale update overwrites newer config
- corrupted write destroys valid file
- import executes content
- config writes into Unitree repo
- configured value shown as active before restart

# 32.22 DOCUMENTATION

Create:

`dashboard/docs/stage32_configuration_persistence.md`

Document:

- sources
- precedence
- storage location
- schema
- migration
- atomic write
- rollback
- environment override
- protected fields
- import/export
- revision conflicts
- restart-required semantics
- security
- Stage 33 entry criteria

# ============================================================
# COMBINED TEST REQUIREMENTS
# ============================================================

Run after EVERY stage and once again after Stage 32.

## BACKEND

Run full:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest`

Also focused suites for:

- Replay
- Logs
- Settings
- configuration persistence
- runtime manager
- health
- sensors
- safety
- perception
- navigation
- manipulation
- AI
- Teleop regression
- motion regression
- command policy
- physical policy
- cross-robot isolation
- architecture guards

## BOOSTER PACKAGE

Run all Booster package tests.

## FRONTEND

Run full vitest plus focused:

- Replay
- Logs
- Settings
- import/export
- robot switching
- config validation
- security/protected-state
- architecture guards

## STATIC / BUILD

Run:

- pyflakes
- `tsc -b`
- production build
- existing static/lint checks

# BREAK-TEST REQUIREMENT

Across Stages 29-32 deliberately verify detection of at least:

1. replay dispatches a robot command
2. replay overwrites live state
3. replay session changes robot ownership
4. log secret exposed
5. unbounded log query
6. cross-robot log leak
7. physical-enable setting becomes editable
8. hardware acceptance becomes editable
9. Unitree settings read constructs runtime
10. invalid config accepted
11. secret exported
12. physical policy enabled by import
13. malformed config partially applied
14. future schema accepted
15. stale config revision overwrites new config
16. config write modifies Unitree repository

Restore code after every break test.

# VISUAL VALIDATION

If browser tooling exists, inspect:

Stage 29 Replay
Stage 30 Logs
Stage 31 Settings

in:

- dark theme
- light theme
- ~1920px
- ~1366px
- ~1024px

If no browser:

`Visual validation: NOT PERFORMED`

Keep G42 open.

# HARDWARE-ABSENT ACCEPTANCE

Classify all tests:

## LEVEL A - PURE SOFTWARE

Must PASS now.

## LEVEL B - HARDWARE-ABSENT CONTRACT/INTEGRATION

Must PASS now.

## LEVEL C - REAL HARDWARE

Mark:

`[IMPLEMENTED - TEST LATER]`

Stages 29-32 should have almost no new Level C requirements.

# UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

At the end of each stage run:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected:

empty.

# GIT WORKFLOW

Do NOT push.

Use one commit per passing stage.

Recommended commit messages:

Stage 29:

`stage 29. add robot-neutral replay sessions`

Stage 30:

`stage 30. normalize dashboard logs and audit data`

Stage 31:

`stage 31. add robot-neutral settings model`

Stage 32:

`stage 32. add configuration persistence and import export`

If a stage is PARTIAL:

- preserve coherent work
- explain blocker
- do not discard useful work
- wait for review before committing unless explicitly told otherwise

# FINAL REPORT

Provide four explicit sections.

## Stage 29

1. result
2. previous architecture
3. replay session model
4. stream model
5. timeline
6. live/replay isolation
7. command-event policy
8. import validation
9. tests
10. break tests
11. commit

## Stage 30

12. result
13. log sources
14. common log model
15. severity/category
16. robot ownership
17. request/task/session correlation
18. redaction
19. pagination/retention
20. tests
21. break tests
22. commit

## Stage 31

23. result
24. current settings architecture
25. domain model
26. common field schema
27. Booster settings
28. Unitree settings
29. protected/read-only values
30. validation
31. restart-required behavior
32. G25 status
33. tests
34. break tests
35. commit

## Stage 32

36. result
37. config source precedence
38. storage format/path
39. schema versioning
40. atomic persistence
41. migration
42. rollback
43. environment overrides
44. import/export
45. protected fields
46. revision conflicts
47. restart-required persistence
48. tests
49. break tests
50. commit

## Combined

51. backend full result
52. Booster package result
53. frontend result
54. typecheck/build/static
55. cross-robot isolation result
56. security/redaction result
57. visual validation
58. Unitree repo status
59. gaps closed
60. gaps reduced
61. new gaps
62. remaining gaps
63. `[IMPLEMENTED - TEST LATER]`
64. Stage 33 readiness
65. final `git status --short`
66. final `git log -10 --oneline`

Do not start Stage 33.

# OVERALL SUCCESS CRITERION

Stages 29-32 are complete when:

- Replay is fully isolated from live state and cannot execute commands
- Logs are structured, bounded, robot-neutral and redacted
- Settings separates common, robot-specific, runtime and protected state
- no physical/hardware acceptance setting is mutable through normal UI/API
- configuration persistence is atomic and validated
- import/export cannot enable protected state or leak secrets
- schema versioning and rollback work
- stale configuration writes cannot overwrite newer state silently
- all hardware-independent tests pass
- Unitree repository remains unchanged
- only genuine hardware observations remain `[IMPLEMENTED - TEST LATER]`

This gets you through the remaining **Replay / Logs / Settings / persistence** foundation cleanly before moving into later streaming, command-protection, visual-validation, and hardware-acceptance work.

## Prompt:
10/3/2026, 9:54:20 PM

I've done the five pre-change checks and changed nothing. The brief you pasted stops right after "5. inspect Stage 01 architecture rules", so it has no stage definitions or deliverables. Please paste the rest.

**1–2. Branch and HEAD:** you're on `feature/stage28-ai-task-orchestration` at `c31524a`, which is the expected commit. The working tree is clean.

**3. Replay, Logs, Settings and config:**
- **Replay:**
  - **Frontend:** only a placeholder page (`/replay`, described as "Section 31 replay framework").
  - **Backend:** nothing.
  - **Booster C++ core:** has its own replay framework (`replay_loader`, `replay_engine`, `replay_validator`, `replay_formatter`, `replay_data`). A recording is a session with a session id, robot id, start and end times and a frame count; each frame has a sequence number, a nanosecond timestamp, a source and a payload, stored as JSON-like lines.
  - **Recorded data:** `logs/telemetry/` and `docs/section31/` are empty, so there are no recorded sessions on disk. The dashboard has no Unitree recordings either.
- **Logs:**
  - **Frontend:** a placeholder page; only Overview's "Recent Logs" panel shows log entries, from the WebSocket stream.
  - **Backend:** `GET /api/logs` with limit (up to 2000), minimum severity, subsystem, `after_seq` and text-search filters.
  - **Storage:** `LogService` is an in-memory ring buffer of 2000 entries.
  - **Entry format:** sequence, timestamp, severity, subsystem and message. It has no `robot_id`, request id or category (the "logs without robot_id" part of the G27–G33 gaps).
  - **Unitree:** writes its own audit files inside its own project (`data/arm_action_events`, session audit logs); the dashboard doesn't read them.
- **Settings and config:**
  - **Config:** `GET /api/config` is read-only, with no write route. It mixes global settings with the Booster feed's topics and limits (G25).
  - **Settings page:** robot cards are mostly disabled placeholders. The only real controls are the theme selector and a link test button.
  - **Backend settings:** come only from environment variables (`DASHBOARD_*`).

**4. Persistence and storage:**
- The backend persists nothing. Logs, motion records, AI tasks, navigation and manipulation records all live in process memory and are lost on restart.
- The browser stores only the theme and sidebar state in `localStorage`.
- No database or file writes exist in `app/`.

**5. Stage 01 rules that apply:**
- **Layers:** the frontend talks only to the backend's REST and WebSocket. Common services depend only on models and the adapter contract.
- **Safety:** the rules in Stage 01 §7 still hold:
  - no low-level control;
  - no vendor SDK imports in common code (enforced by `test_architecture_rules.py`);
  - every forwarded command is logged;
  - mock and live data are always visibly different;
  - physical execution stays disabled until Stage 43.
- **Telemetry:** the envelope already defines a `REPLAY` source value next to `MOCK` and `LIVE` (§8). The Replay, Logs and Settings routes are always shown in the sidebar (§10).

Your earlier paste for Stages 29–32 was also cut off, at "30.12 SENSITIVE DATA", so I can't take the missing part from there either. Please paste the full brief for the stages you want next, and I'll start with Stage 29.

## Response:
10/3/2026, 9:54:27 PM · gpt-5-6-thinking

Use this full brief. It starts from your verified baseline at `c31524a` and incorporates the exact state you found: Replay has only a placeholder plus an existing Booster C++ replay framework, Logs are in-memory and not robot-scoped, Settings is read-only and Booster-mixed, and the backend has no persistence layer yet.

**document: Stages 29-32 - Replay, Logs, Settings, and Configuration Persistence**

You are continuing the staged shared dashboard project for:

- Booster T2
- Unitree R1

# VERIFIED STARTING STATE

Current branch:

`feature/stage28-ai-task-orchestration`

Current HEAD:

`c31524a`

Working tree:

clean

Stages 01-28 are complete.

Before changing anything, preserve the architecture already established.

# VERIFIED CURRENT ARCHITECTURE

## Replay

Frontend:
- `/replay` exists only as a placeholder page.
- It is described as the Section 31 replay framework.

Backend:
- no Replay API exists.

Booster core:
- existing C++ replay framework already exists:
  - `replay_loader`
  - `replay_engine`
  - `replay_validator`
  - `replay_formatter`
  - `replay_data`

Existing Booster replay session concepts include:
- session id
- robot id
- start time
- end time
- frame count

Existing frame concepts include:
- sequence number
- nanosecond timestamp
- source
- payload

Existing replay data format is JSON-like line records.

Existing recorded-data directories:
- `logs/telemetry/`
- `docs/section31/`

They currently contain no recorded sessions.

There are currently no Unitree recordings in the dashboard.

## Logs

Frontend:
- Logs page is only a placeholder.
- Overview has a Recent Logs panel sourced from WebSocket data.

Backend:
- existing endpoint:
  `GET /api/logs`

Current filters:
- limit, max 2000
- minimum severity
- subsystem
- `after_seq`
- text search

Current storage:
- `LogService`
- process-memory ring buffer
- capacity 2000 entries

Current log fields:
- sequence
- timestamp
- severity
- subsystem
- message

Missing:
- robot_id
- request_id
- task_id
- category

Unitree:
- writes its own audit/session files under its own project
- dashboard does not currently read or modify them

## Settings / Config

Backend:
- `GET /api/config`
- read-only
- no config write endpoint

Current config:
- mixes common/global settings with Booster feed topics/limits
- this is part of G25

Settings page:
- mostly disabled robot-setting placeholders
- only real controls:
  - theme selector
  - link-test button

Backend configuration source:
- environment variables only
- primarily `DASHBOARD_*`

## Persistence

Backend persists nothing.

Current process-memory state includes:
- logs
- motion records
- AI tasks
- navigation state/records
- manipulation records

All are lost on process restart.

Browser persistence only:
- theme
- sidebar state

via `localStorage`.

No database exists.

No backend file-persistence layer currently exists under `app/`.

# STAGE 01 RULES THAT MUST REMAIN TRUE

## Architecture

Frontend talks only to:
- backend REST
- backend WebSocket

Common backend services depend only on:
- common models
- adapter contracts

## Safety

Preserve all Stage 01 §7 rules:

- no low-level control
- no direct vendor SDK imports in common code
- every forwarded command remains logged
- MOCK / LIVE / REPLAY are visibly distinct
- physical execution remains disabled until the later physical-command stage
- do not weaken Stage 21/22 command and physical-execution policy

## Telemetry

The common telemetry envelope already supports:

- MOCK
- LIVE
- REPLAY

Use that existing `REPLAY` source identity.

## Navigation/sidebar

Replay, Logs and Settings remain always-visible routes.

# GLOBAL NO-DEVICE RULE

There is still:

- no physical Booster T2
- no physical Unitree R1

Complete every software feature possible now.

Use:

- deterministic fixtures
- fake clocks
- file fixtures
- failure injection
- schema tests
- architecture tests
- cross-robot isolation tests

Only actual physical observations may remain:

`[IMPLEMENTED - TEST LATER]`

Stages 29-32 should require almost no new physical testing.

# DO NOT START STAGE 33

Complete only Stages 29-32.

# ============================================================
# STAGE 29 - REPLAY PAGE + RECORDED SESSION PLAYBACK
# ============================================================

# OBJECTIVE

Implement the robot-neutral Replay page and backend playback model.

Replay is observational.

It must never issue commands.

Where practical, reuse the existing Booster replay file/session semantics without coupling common dashboard code to Booster C++ implementation details.

# 29.1 AUDIT EXISTING BOOSTER REPLAY CONTRACT

Inspect the actual Booster replay code:

- replay_loader
- replay_engine
- replay_validator
- replay_formatter
- replay_data

Document:

- file/session format
- required fields
- frame format
- timestamp semantics
- validation rules
- ordering rules
- errors
- source fields
- payload representation

Do not rewrite the Booster C++ replay framework.

Do not make common dashboard code depend on C++ classes directly.

# 29.2 COMMON REPLAY SESSION MODEL

Create a robot-neutral dashboard model.

Suggested fields:

- session_id
- robot_id
- robot_display_name optional
- robot_model optional
- schema_version
- source_type
- started_at
- ended_at
- duration_ns or duration_ms
- frame_count
- available_streams
- created_at optional
- notes optional

Do not require Booster-only fields.

# 29.3 COMMON REPLAY FRAME MODEL

Normalize recorded frames.

Suggested fields:

- sequence
- timestamp_ns
- robot_id
- stream/source
- payload
- schema_version optional

Payload must be treated strictly as data.

No executable content.

# 29.4 REPLAY SOURCES

Support:

- existing Booster replay sessions if files exist
- deterministic dashboard test fixtures
- future Unitree replay data

Do not fake Unitree recordings.

If no real session exists:
- return empty session list
- frontend shows explicit empty state

# 29.5 SESSION DISCOVERY

Add a backend replay service capable of discovering sessions from approved replay roots.

Do not scan arbitrary filesystem locations.

Use explicit configured paths.

Default behavior should safely handle:
- missing directory
- empty directory
- malformed file

# 29.6 REPLAY DATA SOURCE IDENTITY

Every replay-produced dashboard snapshot must clearly use:

`source = REPLAY`

Never label replay as LIVE.

# 29.7 REPLAY/LIVE ISOLATION

Replay state must be isolated from live robot state.

Do not write replay values into:
- active live telemetry store
- health store
- runtime store
- robot adapter live state

Use a dedicated replay state/service.

# 29.8 COMMAND EVENTS ARE READ-ONLY

Historical events may include:
- teleop
- motion
- manipulation
- navigation
- AI task activity

They may be displayed.

They must NEVER be re-issued.

No Replay module may call:
- Teleop command client
- motion request service
- manipulation command service
- navigation command service
- AI task execution
- vendor SDK

Add architecture guards.

# 29.9 TIMELINE MODEL

Implement deterministic replay timeline states:

- STOPPED
- PLAYING
- PAUSED
- SEEKING
- ENDED
- ERROR

Track:

- current position
- total duration
- playback rate
- selected timestamp/frame

Use injectable/fake time in tests.

Do not rely on wall-clock sleeps.

# 29.10 PLAYBACK SPEED

Support reasonable rates if useful:

- 0.25x
- 0.5x
- 1x
- 2x
- 4x

This changes playback only.

It must not affect any robot runtime.

# 29.11 SEEK

Support deterministic seek.

On seek:
- locate the nearest valid frame/snapshot
- reconstruct replay-visible state
- clear state from later timestamps

Do not interpolate discrete states unless existing replay semantics explicitly support it.

# 29.12 FRAME ORDERING

Validate:
- sequence ordering
- timestamp ordering

Handle:
- duplicate sequence
- timestamp regression
- missing frame
- malformed payload

Do not silently reorder corrupt input unless the format contract explicitly permits it.

# 29.13 SESSION IMPORT

If file import is exposed:

only accept replay data.

Validate:
- size
- schema
- robot_id
- session_id
- timestamp types
- source/stream names
- payload structure

No code execution.
No shell expansion.
No imports/includes.
No path traversal.

# 29.14 API

Add robot-neutral Replay endpoints as needed.

Possible forms:

- `GET /api/replay/sessions`
- `GET /api/replay/sessions/{session_id}`
- `GET /api/replay/sessions/{session_id}/frames`

Use bounded reads.

Do not return unlimited huge sessions.

# 29.15 PAGINATION / CHUNKING

For frame reads support:
- limit
- after sequence/cursor
or equivalent

Keep memory bounded.

# 29.16 FRONTEND PAGE

Build the actual Replay page.

Recommended layout:

PageHeader
→ REPLAY badge
→ session selector/import
→ session metadata
→ timeline
→ play/pause
→ seek
→ playback rate
→ synchronized replay summary
→ recorded events
→ issues/errors

# 29.17 EMPTY STATE

With the repository currently having no replay sessions, the real default UI should clearly show:

`No recorded sessions`

Do not invent demo sessions in production.

Tests may use fixtures.

# 29.18 FIXTURES

Create deterministic replay fixtures:

- valid Booster-like session
- valid Unitree-generic session
- empty session
- partial-stream session
- command-event session
- stale sensor event
- malformed frame
- out-of-order timestamp
- duplicate sequence
- unknown optional stream
- unsupported future schema

# 29.19 TESTS

Cover at least:

1. empty replay directory
2. valid Booster session discovery
3. generic Unitree session discovery
4. metadata
5. frame pagination
6. play
7. pause
8. seek
9. rate change
10. end state
11. malformed frame
12. timestamp regression
13. duplicate sequence
14. unknown stream
15. future schema rejected
16. replay source marked REPLAY
17. live state unchanged
18. active robot switch does not change replay owner
19. recorded command never executes
20. no command API imported by replay
21. bounded frame read
22. import path traversal rejected

# 29.20 BREAK TESTS

Catch:

- replay dispatches command
- replay overwrites live store
- replay gets labeled LIVE
- session ownership changes with active robot
- malformed timestamps accepted
- arbitrary code content executed
- seek retains future state
- unbounded frame endpoint

# 29.21 DOCUMENTATION

Create:

`dashboard/docs/stage29_replay_page.md`

Document:

- Booster replay contract found
- common session model
- common frame model
- discovery roots
- API
- timeline
- live/replay isolation
- command-event policy
- file/import validation
- empty state
- tests
- Stage 30 entry criteria

# STAGE 29 ACCEPTANCE

PASS when:

- Replay page/backend exist
- no command path exists from Replay
- live state is isolated
- empty real data works correctly
- deterministic fixtures cover playback
- bounded reads work
- all software tests pass

# ============================================================
# STAGE 30 - LOGS PAGE + ROBOT-NEUTRAL AUDIT MODEL
# ============================================================

# OBJECTIVE

Replace the placeholder Logs page with a robot-neutral structured log/audit interface and address the current missing robot ownership in `LogService`.

# 30.1 PRESERVE EXISTING LOG SERVICE CAPABILITIES

Existing:

`GET /api/logs`

supports:

- limit <= 2000
- minimum severity
- subsystem
- after_seq
- text search

Preserve backward compatibility where practical.

# 30.2 COMMON LOG MODEL

Extend/normalize common log entries.

Required/common fields should include:

- seq
- timestamp
- severity
- subsystem
- message

Add optional structured ownership/correlation:

- robot_id
- category
- code
- request_id
- task_id
- session_id
- execution_mode
- source
- details

Do not require robot_id for global backend messages.

# 30.3 ROBOT OWNERSHIP

Robot-specific logs must carry explicit `robot_id`.

Do not infer ownership from:
- current selected robot
- feed robot
- active frontend state

This should close the old "logs without robot_id" gap if fully migrated.

# 30.4 CATEGORY

Add a manageable category model.

Examples:

- backend
- runtime
- connection
- health
- teleop
- motion
- manipulation
- sensor
- safety
- perception
- navigation
- AI
- replay
- configuration

Do not require every legacy entry to have a category.

# 30.5 CORRELATION

Propagate where already available:

- request_id
- task_id
- session_id

Do not invent correlation values.

# 30.6 LOGGING FOR COMMANDS

Stage 01 says every forwarded command is logged.

Audit:
- Teleop
- motion
- manipulation
- navigation
- AI task dispatch

Confirm all forwarded commands create structured log/audit entries with robot ownership.

Do not duplicate execution.

# 30.7 UNITREE AUDIT

Do not modify Unitree audit files.

If safe static reads are useful, add a read-only normalization adapter only if this can happen without constructing runtime/DDS.

Otherwise document Unitree native audit as external/not currently ingested.

Do not copy or mutate Unitree audit files.

# 30.8 STORAGE

Current `LogService` remains an in-memory ring buffer of 2000.

Stage 30 does not need to add log persistence unless clearly necessary.

Document:

- in-memory
- lost on restart

Do not silently imply persistence.

# 30.9 QUERY API

Extend existing `/api/logs` carefully.

Support filters where useful:

- robot_id
- category
- request_id
- task_id
- session_id

Preserve:
- severity
- subsystem
- after_seq
- text
- limit

# 30.10 BOUNDED RESULTS

Keep result limits.

No unlimited log endpoint.

# 30.11 STABLE ORDERING

Use sequence as stable ordering.

Document whether API returns ascending or descending.

Do not make equal timestamps nondeterministic.

# 30.12 SERVER-SIDE REDACTION

Protect secrets before logs reach frontend.

Redact keys/names matching sensitive patterns such as:

- password
- passwd
- token
- api_key
- secret
- authorization
- private_key
- credential

Inspect nested details recursively if details are logged.

# 30.13 EXCEPTION HANDLING

Normal frontend should receive normalized error/log details.

Do not expose stack traces in ordinary log entries/API.

# 30.14 LOG INJECTION

Messages are plain text.

Do not render log HTML.

Frontend must escape message/details.

# 30.15 FRONTEND LOGS PAGE

Replace placeholder with:

PageHeader
→ filter row
→ severity summary
→ structured log list/table
→ selected-entry details
→ correlation fields

Useful filters:
- robot
- level
- subsystem/category
- search
- request/task/session id

# 30.16 GLOBAL VS ROBOT LOGS

Allow:
- all logs
- Booster
- Unitree
- global/backend

Do not pretend global logs belong to active robot.

# 30.17 TESTS

Cover:

1. legacy log compatibility
2. Booster robot log
3. Unitree robot log
4. global log
5. robot filter
6. category filter
7. severity
8. subsystem
9. after_seq
10. search
11. request id
12. task id
13. session id
14. limit enforcement
15. stable ordering
16. nested secret redaction
17. authorization redaction
18. script-like message escaped
19. command logging carries robot id
20. cross-robot isolation
21. no Unitree runtime creation for static audit read

# 30.18 BREAK TESTS

Catch:

- password visible
- bearer token visible
- robot log missing ownership
- Unitree event assigned Booster
- unbounded query
- wrong correlation
- script rendered as HTML
- harmless offline record forcibly changed to ERROR
- command not logged
- cross-robot leak

# 30.19 DOCUMENTATION

Create:

`dashboard/docs/stage30_logs_audit.md`

Document:

- old model
- new model
- ownership
- categories
- correlation
- command logging
- Unitree audit policy
- storage/retention
- redaction
- API
- frontend
- tests
- Stage 31 entry criteria

# STAGE 30 ACCEPTANCE

PASS when:

- Logs page is functional
- robot logs carry explicit robot ownership
- commands remain logged
- query stays bounded
- sensitive values are redacted server-side
- global and robot logs remain distinct

# ============================================================
# STAGE 31 - SETTINGS PAGE + ROBOT-NEUTRAL CONFIGURATION MODEL
# ============================================================

# OBJECTIVE

Replace the current mixed read-only configuration model with a robot-neutral configuration schema while keeping protected/runtime facts immutable.

Address G25.

# 31.1 AUDIT EVERY CURRENT CONFIG FIELD

Trace:

- `/api/config`
- `DASHBOARD_*`
- frontend Settings page
- Booster feed topics
- Booster limits
- stale thresholds
- polling rates
- Unitree interface
- Unitree initialize-DDS policy
- Unitree root
- logging config
- UI settings

Create a field/source inventory.

# 31.2 CONFIG DOMAINS

Separate into:

## dashboard

Generic dashboard/backend configuration.

## common policy

Values genuinely shared across robots.

## booster_t2

Booster-only configuration:
- topics
- Booster-specific limits
- Booster integration paths

## unitree_r1

Unitree-only configuration:
- interface
- DDS policy
- project/runtime path
- other Unitree-specific software settings

## protected/runtime

Read-only:
- active robot
- runtime state
- connection state
- hardware acceptance
- physical execution permission
- Unitree armed
- Unitree initialized
- DDS actual ownership
- discovered facts

# 31.3 FIELD SCHEMA

Create a common configuration field descriptor.

Suggested fields:

- key
- domain
- robot_id optional
- label
- description
- value
- effective_value optional
- default_value
- source
- type
- units optional
- editable
- restart_required
- sensitive
- enum_values optional
- min/max optional
- validation info

# 31.4 GET CONFIG

Normalize `/api/config` or introduce the smallest clean replacement.

Preserve compatibility if existing tests/frontend rely on old fields.

The frontend must stop depending on literal:

`T2 · 31 DoF`

or Booster-specific identity in common config.

# 31.5 MUTATION API

Stage 31 may add config mutation for fields that are safely runtime-editable.

Use an explicit endpoint such as:

`PATCH /api/config`

or equivalent.

Do not add mutation for every field automatically.

# 31.6 PROTECTED FIELDS

These must reject mutation:

- physical execution policy
- hardware acceptance
- Unitree armed
- Unitree initialized
- current runtime state
- current connection state
- current DDS ownership
- discovered hardware state

# 31.7 ENV-CONTROLLED FIELDS

Current backend uses environment variables.

For environment-owned fields:
- show source = environment
- usually read-only while process is running
or
- mark restart required if a persisted override will be introduced in Stage 32

Do not pretend changing an env-owned field modifies the process environment.

# 31.8 BOOSTER CONFIG

Move Booster topics/limits out of common/global identity.

Close G25 only if common config no longer assumes Booster.

# 31.9 UNITREE CONFIG

Expose truthfully:

- configured interface
- initialize DDS requested
- Unitree root

Reading Settings must not build `R1Robot`.

# 31.10 UI PREFERENCES

Theme may remain browser-local if that is current architecture.

Do not force all UI preference into backend persistence unnecessarily.

Document ownership.

# 31.11 SERVER-SIDE VALIDATION

For editable fields validate:

- type
- ranges
- enums
- sane timeouts/rates
- interface string format
- path constraints where applicable

No arbitrary filesystem paths outside allowed configuration semantics.

# 31.12 APPLY SEMANTICS

For live mutable fields:

validate
→ apply atomically
→ return effective state

For restart-required:
- configured/pending value
- active/effective value
- restart_required = true

Stage 32 handles durable persistence.

# 31.13 FRONTEND SETTINGS PAGE

Replace disabled placeholders with schema-driven rendering where practical.

Recommended sections:

Dashboard
Common Policy
Booster T2
Unitree R1
Protected Runtime Status

Each field shows:
- value
- source
- editability
- restart requirement

# 31.14 NO PHYSICAL ENABLE UI

No:
- "Enable physical"
- "Hardware accepted"
- "Arm robot"
- "Initialize robot"
- safety bypass

These are not ordinary settings.

# 31.15 TESTS

Cover:

1. common dashboard field
2. Booster-specific field
3. Unitree-specific field
4. protected field
5. environment source
6. runtime-discovered source
7. valid mutation
8. invalid numeric
9. invalid enum
10. restart-required semantics
11. physical-policy mutation rejected
12. hardware acceptance rejected
13. Unitree armed mutation rejected
14. Unitree initialized mutation rejected
15. sensitive field redacted
16. Unitree Settings read does not construct runtime
17. Booster config doesn't leak into Unitree
18. no hard-coded Booster common identity

# 31.16 BREAK TESTS

Catch:

- physical toggle added
- hardware acceptance editable
- Unitree armed editable
- Booster-only topic moved to common
- Unitree Settings read loads runtime
- invalid config accepted
- secret shown
- config crosses robot scope

# 31.17 DOCUMENTATION

Create:

`dashboard/docs/stage31_settings_configuration.md`

Document:

- old `/api/config`
- field inventory
- domain model
- schema
- source/mutability
- Booster section
- Unitree section
- protected facts
- validation
- restart semantics
- browser-local preferences
- G25 status
- Stage 32 entry criteria

# STAGE 31 ACCEPTANCE

PASS when:

- Settings page is functional and robot-neutral
- robot-specific config is scoped
- protected runtime/safety state cannot be mutated
- G25 is closed or honestly reduced
- read-only Settings has no robot runtime side effects

# ============================================================
# STAGE 32 - CONFIGURATION PERSISTENCE, VALIDATION & IMPORT/EXPORT
# ============================================================

# OBJECTIVE

Add safe durable configuration persistence for fields that are genuinely configurable.

Do not persist runtime facts.

Do not persist hardware acceptance.

Do not add a database unless existing architecture requires one.

# 32.1 CONFIG SOURCES

Document all sources:

- code defaults
- environment variables
- new persisted configuration
- runtime-discovered facts
- browser-local preferences

# 32.2 PRECEDENCE

Define exact precedence.

Recommended concept:

runtime-discovered protected facts
    highest / authoritative for facts

environment override
    overrides persisted configurable values where explicitly allowed

persisted configuration
    overrides defaults

defaults
    fallback

Do not use persistence to override protected runtime facts.

# 32.3 PERSISTENCE SCOPE

Persist only fields marked persistable/editable.

Do not persist:
- runtime state
- connection state
- physical allowed
- hardware accepted
- armed
- initialized
- current DDS ownership
- current active command/task

# 32.4 STORAGE FORMAT

Prefer JSON unless existing project conventions favor another format.

Require:

- schema_version
- revision
- values grouped/scoped clearly

Human-readable.

# 32.5 STORAGE LOCATION

Choose a dashboard-owned runtime/config path.

Do not write into:
- Unitree repository
- Booster SDK/vendor directories
- source package files

Document the path.

# 32.6 ATOMIC WRITE

Implement:

serialize
→ validate
→ write temp file
→ flush/fsync where practical
→ atomic rename/replace

A failed save must leave previous valid file intact.

# 32.7 REVISION

Maintain configuration revision.

Mutation request should include expected revision where appropriate.

Stale writer:
→ 409 conflict

Do not silently overwrite newer changes.

# 32.8 LOAD ON STARTUP

On startup:

- load persisted file if present
- validate schema
- migrate supported old schema
- apply persisted config
- then environment precedence
- preserve runtime facts separately

# 32.9 INVALID FILE

Define safe behavior.

Preferred:

- do not partially apply
- retain defaults/environment
- surface structured startup/config issue

Do not crash unpredictably.

# 32.10 BACKUP

Keep previous valid config or backup during replacement if practical.

Rollback should restore last valid persistent values.

# 32.11 SCHEMA VERSION

Support:
- current
- explicitly supported old version(s)
- reject unknown future version

Never silently treat future schema as current.

# 32.12 IMPORT

Add import flow:

upload data
→ parse
→ validate
→ preview changes
→ explicitly apply

Do not apply on upload automatically.

# 32.13 IMPORT SAFETY

Reject:
- protected fields
- runtime facts
- unknown dangerous scopes
- path traversal keys/content
- executable constructs
- oversized files

Treat imported config as plain data.

# 32.14 IMPORT PREVIEW

Return:

- valid changes
- rejected/protected changes
- restart-required changes
- effective source implications

No mutation during preview.

# 32.15 EXPORT

Export only safe persistable settings.

Exclude:

- secrets
- credentials
- tokens
- private keys
- hardware acceptance
- physical policy
- runtime state
- armed/initialized
- session state

# 32.16 SECRET FIELDS

If any secret-like setting exists:
- do not export plaintext
- do not return raw value in API
- persistence behavior must be explicitly designed

If no secret persistence is needed, keep secrets env-only.

# 32.17 ENVIRONMENT OVERRIDE DISPLAY

If persisted value differs from active due to env override, Settings should display:

- configured value
- effective value
- source = environment
- pending/restart status as appropriate

# 32.18 RESTART-REQUIRED

Persist pending restart-required values.

Track separately:
- configured value
- effective active value
- pending_restart

Do not call pending value active.

# 32.19 IMPORT/EXPORT FRONTEND

Add to Settings:

- Export
- Import
- Preview
- Apply
- result/error summary

No unrestricted filesystem browser.

# 32.20 FILE SIZE LIMIT

Set a reasonable import size limit.

Test exact boundary.

# 32.21 PATH SAFETY

The configured persistence path itself should be controlled by application configuration, not arbitrary frontend input.

No path traversal via import filename.

# 32.22 NO UNITREE PROJECT WRITES

Add explicit tests proving persistence/import/export never writes under:

`/home/member1/robot_project/unitree_r1`

# 32.23 TESTS

Cover at least:

1. no config file
2. valid config file
3. persisted overrides default
4. environment overrides persisted
5. runtime fact overrides/ignores persisted
6. valid save
7. atomic replacement
8. simulated write failure
9. previous file preserved
10. invalid persisted file
11. supported schema migration
12. future schema rejected
13. revision increments
14. stale revision conflict
15. valid import preview
16. protected field import rejected
17. import apply
18. export/import round trip
19. secret omitted
20. hardware acceptance omitted
21. physical policy omitted
22. pending restart persists
23. configured vs effective shown correctly
24. oversized import rejected
25. path traversal rejected
26. Unitree repo untouched
27. concurrent update conflict
28. rollback

# 32.24 BREAK TESTS

Catch:

- imported physical execution enable
- imported hardware acceptance
- secret exported
- runtime state persisted
- future schema accepted
- bad write destroys old config
- stale revision overwrites current
- import applies before preview
- path traversal
- file writes into Unitree repo
- pending restart shown as active

# 32.25 DOCUMENTATION

Create:

`dashboard/docs/stage32_configuration_persistence.md`

Document:

- source precedence
- persistable scope
- protected scope
- file path
- schema/revision
- startup load
- migration
- atomic write
- backup/rollback
- import preview/apply
- export
- secret handling
- environment override
- restart-required semantics
- conflict handling
- Stage 33 entry criteria

# STAGE 32 ACCEPTANCE

PASS when:

- configuration persistence exists
- writes are atomic
- revision conflicts are handled
- import is previewed/validated
- export excludes protected/secrets
- protected runtime/hardware state cannot be persisted/imported
- Unitree repo remains untouched
- all software tests pass

# ============================================================
# TESTING FOR ALL FOUR STAGES
# ============================================================

Run after EACH stage and once again after Stage 32.

## BACKEND FULL

Use:

`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`

Run complete backend suite.

Also focused:

- replay
- logs
- config/settings
- persistence
- architecture
- adapters
- runtime
- health
- command policy
- physical policy
- isolation
- motions
- teleop
- manipulation
- AI
- sensors
- safety
- perception
- navigation

## BOOSTER PACKAGE

Run all Booster package tests.

## FRONTEND

Run full Vitest.

Also focused:
- Replay
- Logs
- Settings
- import/export
- cross-robot
- architecture

## BUILD / STATIC

Run:

- `tsc -b`
- production build
- pyflakes
- any existing project static checks

# TIMING TEST NOTE

There is an existing intermittent Stage 21 test:

`test_stale_boundaries_follow_the_stage11_thresholds`

It currently uses real time with only about 200 ms margin.

Do not hide a real regression behind this flake.

If it fails once and passes consistently on immediate rerun with no relevant code change:
- document it as existing flaky timing debt.

Do not modify it inside Stages 29-32 unless necessary for the current stage.

If you choose to fix it, do so in a separate clearly documented small test-stability change using an injected/fake clock.

# VISUAL VALIDATION

If browser tooling is available:

inspect:

- Replay
- Logs
- Settings

Dark and light themes.

Widths:
- ~1920
- ~1366
- ~1024

If no browser exists:

`Visual validation: NOT PERFORMED`

Keep G42 open.

# BREAK-TEST MINIMUM

Across the four stages deliberately prove tests catch at least:

1. Replay sends command
2. Replay mutates live state
3. Replay labels REPLAY as LIVE
4. log loses robot ownership
5. secret is exposed
6. log endpoint becomes unbounded
7. physical setting becomes editable
8. hardware acceptance becomes editable
9. Unitree Settings read constructs runtime
10. Booster config leaks globally
11. persisted physical enable is honored
12. imported hardware acceptance is honored
13. secret is exported
14. config write is non-atomic
15. stale revision silently overwrites
16. persistence writes into Unitree repo

Restore code after each break test.

# GIT WORKFLOW

Do not push.

One commit per passing stage.

Recommended messages:

Stage 29:

`stage 29. add robot-neutral replay sessions`

Stage 30:

`stage 30. normalize dashboard logs and audit model`

Stage 31:

`stage 31. add robot-neutral settings model`

Stage 32:

`stage 32. add configuration persistence and import export`

If stage is PARTIAL:
- preserve coherent changes
- explain blocker
- do not discard work
- wait for review before commit unless explicitly instructed otherwise

# UNITREE PROJECT

Do not modify:

`/home/member1/robot_project/unitree_r1`

After each stage:

`git -C /home/member1/robot_project/unitree_r1 status --short`

Expected:
empty

# FINAL REPORT

Return four explicit sections.

## Stage 29

1. PASS/PARTIAL/FAIL
2. Booster replay contract found
3. common replay session model
4. frame model
5. replay API
6. timeline
7. live/replay isolation
8. command-event protection
9. empty real-data behavior
10. tests
11. break tests
12. commit

## Stage 30

13. PASS/PARTIAL/FAIL
14. old logging architecture
15. new log model
16. robot ownership
17. categories
18. correlation
19. command logging
20. retention/storage
21. redaction
22. query/pagination
23. tests
24. break tests
25. commit

## Stage 31

26. PASS/PARTIAL/FAIL
27. old config architecture
28. field inventory
29. domain model
30. field schema
31. Booster config
32. Unitree config
33. protected/runtime fields
34. validation
35. mutability
36. restart-required behavior
37. G25 status
38. tests
39. break tests
40. commit

## Stage 32

41. PASS/PARTIAL/FAIL
42. source precedence
43. storage path/format
44. schema/revision
45. startup load
46. atomic write
47. rollback
48. environment override
49. import preview/apply
50. export
51. protected-field behavior
52. restart-required persistence
53. conflict handling
54. tests
55. break tests
56. commit

## Combined

57. backend full test total
58. Booster package test total
59. frontend test total
60. tsc/build/pyflakes
61. replay safety result
62. log redaction result
63. configuration security result
64. cross-robot isolation
65. visual validation
66. Unitree repository status
67. gaps closed
68. gaps reduced
69. new gaps
70. remaining gaps
71. `[IMPLEMENTED - TEST LATER]`
72. Stage 33 readiness
73. final `git status --short`
74. final `git log -10 --oneline`

Do not start Stage 33.

# OVERALL SUCCESS CRITERION

Stages 29-32 are complete when:

- Replay works and can never issue robot commands
- Replay never contaminates live state
- Logs have explicit robot ownership and safe bounded queries
- every forwarded command remains auditable
- secrets are redacted server-side
- Settings no longer mixes Booster-only values into common config
- protected runtime/hardware facts cannot be edited
- configuration persistence is versioned and atomic
- import cannot enable physical execution or hardware acceptance
- export contains no secrets/protected state
- stale configuration writes are rejected
- no write touches the Unitree repository
- all hardware-independent tests pass
- only genuine physical observations remain `[IMPLEMENTED - TEST LATER]`

This version includes all four stages completely and is aligned with the actual code audit you just performed.

## Prompt:
10/3/2026, 10:10:36 PM

when I  devloped the version 1.0 dashboard of booster T2 amd unitree r1
how to check it withtout the real robot

## Response:
10/3/2026, 10:10:39 PM · gpt-5-6-thinking

Yes. You can check a **Version 1.0 Booster T2 + Unitree R1 dashboard very thoroughly without either real robot**. You just cannot claim that the hardware-facing parts are physically validated.

A good V1.0 acceptance strategy is to test it in **six layers**:

| Layer | What you verify without robot | Can PASS now? |
|---|---|---:|
| 1. Static/architecture | imports, types, forbidden SDK paths, robot isolation | ✅ |
| 2. Backend unit/API | every REST/WebSocket behavior | ✅ |
| 3. Mock robot integration | Booster + Unitree simulated adapters/state | ✅ |
| 4. Failure/state testing | offline, stale, error, reconnect, switching | ✅ |
| 5. Frontend/E2E | every page, button, state, responsive layout | ✅ |
| 6. Physical hardware | real sensors, DDS/SDK transport, motion, STOP | ❌ Test later |

For your project, I would build a dedicated **V1.0 Dashboard Acceptance Mode** rather than manually clicking through random mocks.

### 1. Create two complete virtual robot profiles

Have a deterministic virtual **Booster T2** and **Unitree R1** that feed the same adapter interfaces as the eventual real robots.

For example:

```text
Virtual Booster T2
├── runtime
├── connection
├── health
├── joints
├── IMU
├── battery
├── safety
├── motions
├── manipulation
├── perception state
├── navigation state
└── logs

Virtual Unitree R1
├── runtime
├── connection
├── health
├── joints/state
├── IMU
├── session prerequisites
├── motions
├── manipulation integration-pending
├── perception unsupported/pending
├── navigation unsupported/pending
└── logs
```

The important thing is that these are **not separate fake dashboard implementations**. They should produce data through the same `RobotAdapter` contracts used by the production system.

### 2. Build scenario presets

This is one of the most useful things you can add before calling V1.0 finished.

Create scenarios such as:

```text
booster_healthy
booster_offline
booster_stale
booster_degraded
booster_runtime_failed
booster_sensor_partial
booster_command_rejected

unitree_healthy_mock
unitree_offline
unitree_stale
unitree_uninitialized
unitree_unarmed
unitree_integration_pending
unitree_runtime_failed

backend_disconnected
robot_switching
configuration_error
replay_mode
```

Then you can start the dashboard with a scenario and know exactly what the UI should display.

For example:

```bash
DASHBOARD_TEST_SCENARIO=booster_stale \
python3 -m uvicorn app.main:app --port 8000
```

This should be a **test/mock-only mechanism** and must not accidentally activate physical execution.

### 3. Test all 12 pages for both robots

You now have:

```text
Overview
Teleop
Motions
Sensors
Safety
Perception
Navigation
Manipulation
AI
Replay
Logs
Settings
```

For **every page**, test at least these six states:

```text
Booster + normal
Booster + offline/error
Booster + partial capability

Unitree + normal/mock
Unitree + offline/error
Unitree + unsupported/integration-pending
```

That means at least:

**12 × 6 = 72 major page/state combinations**

before adding responsive/theme testing.

For unsupported functionality, PASS means the page correctly says:

```text
Unsupported
Integration Pending
Not Reported
Unavailable
[IMPLEMENTED — TEST LATER]
```

It does **not** mean that you manufacture data just so the screen looks populated.

### 4. Test robot switching aggressively

This is particularly important for your shared dashboard.

Run:

```text
Booster → Unitree
Unitree → Booster
Booster → Unitree → Booster
```

while:

- telemetry is arriving;
- a request is pending;
- AI simulation is running;
- Replay is open;
- Logs are filtering;
- Sensors are stale;
- Unitree is integration-pending.

Verify:

```text
No Booster state appears under Unitree.
No Unitree state appears under Booster.
No late HTTP response changes the newly selected robot.
No command target changes because the UI selection changed.
Replay remains bound to its recorded robot.
AI tasks remain bound to their original robot.
```

This deserves its own automated suite.

### 5. Test every connection/runtime failure state

Your Stage 21 work already gives you a strong basis.

Inject:

```text
CONNECTED
CONNECTING
RECONNECTING
DEGRADED
STALE
OFFLINE
ERROR
```

and runtime states such as:

```text
UNLOADED
LOADING
RUNNING
STOPPING
FAILED
UNAVAILABLE
```

Verify that **movement only succeeds under the intended state combination**.

Your current policy should effectively preserve:

```text
Movement:
    runtime RUNNING
    command path CONNECTED

STOP:
    runtime RUNNING
    Stage-10 STOP policy

Software:
    dry_run / simulate
    no physical connection required
```

And physical remains:

```text
DENIED
```

for every combination.

### 6. Test the dangerous paths by trying to break them

Do deliberate negative testing.

For example, attempt:

```text
physical=true
execution_mode=physical
robot_id=active
unknown action ID
LowCmd
mode_damping
zero_torque
wrong robot request ID
invalid Unitree action
stale robot request
cross-robot request
hardware_acceptance=true
physical_execution_allowed=true
```

The backend—not merely the frontend—must reject them.

Try direct HTTP requests too. Never assume that a disabled button is protection.

### 7. Test real SDK software interfaces without robots

There is a useful middle ground between pure mocks and hardware.

For Unitree, you already proved that its command chain can be loaded without starting DDS. Continue doing **contract tests** against the real Unitree SDK modules where hardware isn't required.

Likewise for Booster, exercise:

```text
dashboard
→ Booster adapter
→ Booster action interface
→ fake RPC/SDK transport
```

That verifies most of the software path.

The only thing replaced should be the final physical transport/device.

This is much stronger than mocking your entire adapter.

### 8. Simulate sensor data realistically

Don't always feed perfect values.

Generate sequences such as:

```text
IMU:
0° → 2° → 5° → stale

Battery:
82% → 81% → unavailable

Joint:
normal → temperature warning → stale

Connection:
CONNECTED → STALE → RECONNECTING → CONNECTED
```

Also test:

- missing joint;
- different joint count;
- NaN/invalid value rejected;
- timestamp jumps;
- old frame;
- partial sensor group;
- unsupported sensor.

This is how you find dashboard problems that ordinary happy-path tests miss.

### 9. Test Replay as if it were a virtual robot recording

Replay is especially useful for no-hardware development.

Create recordings representing:

```text
standing normally
walking event
sensor degradation
connection loss
recovery
motion request
motion completion
safety warning
```

Then use those fixtures to validate the UI repeatedly.

Once you eventually obtain the robots, replace some synthetic recordings with real captures. Your Replay system can then become a regression-test source.

### 10. Add true browser E2E testing

Your existing Vitest tests are important, but for V1.0 I would also add **Playwright**.

It should automatically launch:

```text
backend
frontend
mock Booster
mock Unitree
```

and open a real Chromium browser.

Then test workflows such as:

```text
open Overview
→ select Booster
→ Sensors
→ Teleop
→ Motions
→ select Unitree
→ verify no Booster telemetry
→ open Manipulation
→ verify Integration Pending
→ AI
→ run simulate task
→ Replay
→ Logs
→ Settings
```

This can also finally attack **G42 visual validation**.

Test at least:

```text
1920×1080
1366×768
1024×768
```

and:

```text
dark theme
light theme
```

Screenshots can be retained as regression artifacts.

### 11. Add an automated V1.0 acceptance runner

I recommend eventually having one command such as:

```bash
./tools/dashboard_v1_acceptance.sh
```

It should run approximately:

```text
[01] Backend full tests
[02] Booster package tests
[03] Frontend tests
[04] TypeScript
[05] Production build
[06] Pyflakes
[07] Architecture guards
[08] Booster mock integration
[09] Unitree mock integration
[10] Connection failure matrix
[11] Runtime failure matrix
[12] Cross-robot isolation
[13] Command protection
[14] Physical-policy truth table
[15] Replay isolation
[16] Config security
[17] Browser E2E
[18] Screenshot/visual regression
[19] Unitree repo unchanged
[20] Working tree clean
```

Final result:

```text
============================================================
 BOOSTER T2 + UNITREE R1 DASHBOARD V1.0 ACCEPTANCE
============================================================

Backend                     PASS
Booster package             PASS
Frontend                    PASS
Production build            PASS
Architecture                PASS
Booster mock                PASS
Unitree mock                PASS
Robot isolation             PASS
Runtime failure injection   PASS
Command guards              PASS
Physical execution policy   PASS
Replay safety               PASS
Configuration safety        PASS
Browser E2E                 PASS
Visual regression           PASS

SOFTWARE ACCEPTANCE: PASS

PHYSICAL ACCEPTANCE:
Booster T2                  TEST LATER
Unitree R1                  TEST LATER
============================================================
```

That distinction is important. You can legitimately declare:

> **Dashboard V1.0 software acceptance: PASS**

without having the robots.

You should **not** declare:

> **Booster T2 hardware integration: PASS**  
> **Unitree R1 hardware integration: PASS**

until those actual devices have been tested.

### What I would require before calling your dashboard V1.0

Given the project you have built so far, my release gate would be:

```text
1. All Stages 01–42 software work complete
2. Zero unresolved critical software defects
3. Full backend suite PASS
4. Booster package suite PASS
5. Full frontend suite PASS
6. Real-browser E2E PASS
7. Cross-robot isolation PASS
8. Runtime/connection failure matrix PASS
9. Physical bypass tests PASS
10. Replay cannot dispatch commands
11. Settings cannot enable physical execution
12. Logs redact secrets
13. Production build PASS
14. Visual validation PASS
15. Mock Booster full workflow PASS
16. Mock Unitree full workflow PASS
17. Unitree repository unchanged
18. Release acceptance report generated

Hardware-only items:
    [IMPLEMENTED — TEST LATER]
```

So, **yes—you can get very close to a genuinely releasable V1.0 without owning either robot**. The main thing I would add to your current development process is a formal **Mock-Robot + Playwright + V1.0 Acceptance Harness**. That turns all the Stage-by-Stage work you've been doing into a repeatable release test rather than a collection of individual test suites.

## Prompt:
10/3/2026, 10:17:07 PM

How can booster t2 go to forward with SDK function at WSL

## Response:
10/3/2026, 10:17:11 PM · gpt-5-6-thinking

> **Searched 1 website**
>
> 
>
> Worked for 4s

Yes. From WSL, the intended high-level way to make a Booster T2 walk forward is to use the Booster locomotion client and call `Move(vx, vy, vyaw)` with a positive forward velocity. The official SDK supports Ubuntu 22.04 on x86_64, so WSL2 can be your development/control side as long as networking to the robot is correct. ([GitHub](https://github.com/BoosterRobotics/booster_robotics_sdk?utm_source=chatgpt.com))

For straight forward motion, the command concept is:

```text
vx   > 0     forward
vy   = 0     no sideways motion
vyaw = 0     no turning
```

A minimal Python example would look like this:

```python
from booster_robotics_sdk_python import (
    B1LocoClient,
    ChannelFactory,
    RobotMode,
)

ROBOT_IP = "192.168.x.x"   # replace with the Booster interface/IP required by your setup

# Initialize Booster SDK communication
ChannelFactory.Instance().Init(0, ROBOT_IP)

client = B1LocoClient()
client.Init()

# Robot must be in a walking-capable mode
client.ChangeMode(RobotMode.kWalking)

# Walk forward slowly
client.Move(0.2, 0.0, 0.0)
```

The SDK reference documents `Move(vx, vy, vyaw)` in m/s, m/s, and rad/s respectively, with `RobotMode.kWalking` as the walking mode. ([GitHub](https://github.com/Autumnpoem/Booster-Robotics-SDK-Community?utm_source=chatgpt.com))

For your first real test, I would **not** start at a large velocity. Use something like:

```python
client.Move(0.1, 0.0, 0.0)
```

then stop with:

```python
client.Move(0.0, 0.0, 0.0)
```

after a short interval.

A complete test script is better written so it always sends zero velocity afterward:

```python
import time

from booster_robotics_sdk_python import (
    B1LocoClient,
    ChannelFactory,
    RobotMode,
)

ROBOT_IP = "192.168.x.x"

ChannelFactory.Instance().Init(0, ROBOT_IP)

client = B1LocoClient()
client.Init()

print("Switching to walking mode...")
client.ChangeMode(RobotMode.kWalking)

time.sleep(1.0)

print("Moving forward...")
client.Move(0.1, 0.0, 0.0)

time.sleep(2.0)

print("Stopping...")
client.Move(0.0, 0.0, 0.0)

print("Done.")
```

The key point for your project is: **do not implement your own gait or joint controller for this**. Let Booster's built-in locomotion controller handle balance and walking; your WSL program should only request high-level velocity through `Move()`. That matches the architecture you've been using for the Booster project.

Your command path should eventually be:

```text
WSL
→ Booster SDK
→ B1LocoClient
→ Move(vx, vy, vyaw)
→ Booster built-in locomotion controller
→ robot walks
```

Before running it against the real T2, first verify the WSL side can actually reach the robot network interface. For example:

```bash
ip addr
ip route
ping <BOOSTER_ROBOT_IP>
```

and confirm the SDK/example client can connect. The official repository also provides a local locomotion example client built from the C++ SDK. ([GitHub](https://github.com/BoosterRobotics/booster_robotics_sdk?utm_source=chatgpt.com))

One important detail: if you're using **WSL2 NAT**, the problem is usually not Python or the SDK-it's whether DDS/network traffic between WSL and the Booster can reach each other correctly. For the robot, a bridged/mirrored networking setup or a route through the Windows host may be necessary depending on how Booster exposes its SDK traffic.

Also, Booster's deployment tools expose keyboard forward/backward control with `w`/`s`, where forward speed maps to `vx`, which confirms the same underlying high-level velocity convention. ([GitHub](https://github.com/BoosterRobotics/booster_deploy/blob/main/README.md?utm_source=chatgpt.com))

For your dashboard project, I would wrap this behind your existing Booster adapter instead of calling `B1LocoClient` directly from the frontend:

```text
Dashboard Teleop
→ backend
→ Booster adapter
→ Booster locomotion service
→ B1LocoClient.Move()
```

That keeps the common dashboard clean and preserves your no-direct-SDK-in-common-code rule.

---

**Sources:**

- [GitHub - BoosterRobotics/booster_robotics_sdk: Booster Robotics SDK aims to provide a simple and easy-to-use interface for developers to control the Booster Robotics products. · GitHub](https://github.com/BoosterRobotics/booster_robotics_sdk?utm_source=chatgpt.com)



---
Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)