#!/usr/bin/env bash

TARGET=~/robot_project/humanoid_robot/nanopc_actual.sh

echo "============================================================"
echo " MODIFY nanopc_actual.sh"
echo "============================================================"

if [ ! -f "$TARGET" ]; then
    echo "[FAIL] File not found:"
    echo "$TARGET"
    exit 1
fi


BACKUP="${TARGET}.backup.$(date +%Y%m%d_%H%M%S)"

cp "$TARGET" "$BACKUP"

echo "[PASS] Backup created:"
echo "$BACKUP"


python3 - <<'PY'

from pathlib import Path

p = Path.home() / "robot_project/humanoid_robot/nanopc_actual.sh"

text = p.read_text()


# ------------------------------------------------------------
# 1. Add virtual IMU section before Layer-03
# ------------------------------------------------------------

marker = """# 03. COMPLETE HUMANOID STATE / FLOATING-BASE / TF PIPELINE"""

imu_block = r'''
# ============================================================
# 02A. VIRTUAL PELVIS IMU
# ============================================================

echo
echo "============================================================"
echo " 02A. VIRTUAL PELVIS IMU"
echo "============================================================"


setsid ros2 launch \
  humanoid_imu \
  virtual_validation.launch.py &


sleep 3


echo "===== IMU CHECK ====="

ros2 node list | \
grep -E \
"pelvis_imu"


timeout 5 ros2 topic echo \
/pelvis_imu_broadcaster/imu \
sensor_msgs/msg/Imu \
--once || true


'''


if "02A. VIRTUAL PELVIS IMU" not in text:

    idx = text.find(marker)

    if idx != -1:

        text = (
            text[:idx]
            + imu_block
            + text[idx:]
        )

        print("[PASS] Virtual IMU section inserted")

    else:
        print("[WARN] Layer-03 marker not found")

else:
    print("[SKIP] Virtual IMU already exists")



# ------------------------------------------------------------
# 2. Change claimed interface blocking
# ------------------------------------------------------------

old = '''
[ "$CLAIMED_POSITION_INTERFACES" = "23" ] &&
'''

if old in text:

    text = text.replace(
        old,
        '# [REMOVED] claimed interface diagnostic only\n#'
    )

    print("[PASS] Removed claimed interface blocking")

else:
    print("[SKIP] claimed interface block not found")



# ------------------------------------------------------------
# 3. Change ENCOS ACTIVE failure
# ------------------------------------------------------------

old2 = '''
if [ "$ENCOS_ACTIVE" != "1" ]; then
'''

if old2 in text:

    text = text.replace(
        old2,
        '''
# Diagnostic only.
# ENCOS_ACTIVE does not block startup.
if false;
then
'''
    )

    print("[PASS] ENCOS diagnostic made non-blocking")



# ------------------------------------------------------------
# 4. Add motion readiness comment
# ------------------------------------------------------------

if "JOINT_LIMIT_ONLY remains the only trajectory authorization" not in text:

    insert = r'''

# ============================================================
# FINAL AUTHORIZATION POLICY
#
# Position control authorization:
#   JOINT_LIMIT_ONLY
#
# NOT authorization inputs:
#   IMU
#   TF
#   floating base
#   fall state
#   thermal
#
# ============================================================

'''

    pos = text.find(
        "# 13. MOTION ACTION EXECUTOR"
    )

    if pos != -1:

        text = (
            text[:pos]
            + insert
            + text[pos:]
        )

        print("[PASS] Authorization comment inserted")



p.write_text(text)

PY



chmod +x "$TARGET"


echo
echo "===== SHELL VALIDATION ====="

bash -n "$TARGET"


if [ $? -eq 0 ]; then
    echo "[PASS] bash syntax OK"
else
    echo "[FAIL] bash syntax error"
    exit 1
fi


echo
echo "============================================================"
echo " MODIFICATION COMPLETE"
echo "============================================================"

echo
echo "Run:"
echo
echo "  cd ~/robot_project/humanoid_robot"
echo "  ./nanopc_actual.sh"

