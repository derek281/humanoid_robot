#!/usr/bin/env bash

ROOT="${ROOT:-$HOME/robot_project/humanoid_robot}"
BACKEND="$ROOT/dashboard/backend"
FRONTEND="$ROOT/dashboard/frontend"

echo
echo "============================================================"
echo " PREVIOUS PASSED SECTION"
echo " LAYER 09-10.23"
echo " PERSISTENCE / RESTART QUALIFICATION = PASS"
echo "============================================================"

echo
echo "============================================================"
echo " CALIBRATION DASHBOARD"
echo " DIRECTION EDITOR + LIVE CAN/ID RAW POSITION"
echo "============================================================"

FAIL=0

for P in \
  "$BACKEND/app/main.py" \
  "$BACKEND/app/calibration_mapping_api.py" \
  "$BACKEND/app/calibration_yaml_validator.py" \
  "$FRONTEND/src"
do
  if [ -e "$P" ]; then
    echo "[PASS] $P"
  else
    echo "[FAIL] missing $P"
    FAIL=1
  fi
done

if [ "$FAIL" -ne 0 ]; then
  exit 1
fi

FRONTEND_MAIN=""

for P in \
  "$FRONTEND/src/main.tsx" \
  "$FRONTEND/src/main.jsx" \
  "$FRONTEND/src/main.ts" \
  "$FRONTEND/src/index.tsx"
do
  if [ -f "$P" ]; then
    FRONTEND_MAIN="$P"
    break
  fi
done

if [ -z "$FRONTEND_MAIN" ]; then
  echo "[FAIL] frontend entry point not found"
  exit 1
fi

STAMP="$(date +%Y%m%d_%H%M%S)"
BACKUP_DIR="$ROOT/.backup_calibration_direction_live_$STAMP"

mkdir -p \
  "$BACKUP_DIR/backend" \
  "$BACKUP_DIR/frontend"

cp -a \
  "$BACKEND/app/main.py" \
  "$BACKUP_DIR/backend/main.py"

cp -a \
  "$FRONTEND_MAIN" \
  "$BACKUP_DIR/frontend/$(basename "$FRONTEND_MAIN")"

for P in \
  "$BACKEND/app/encos_can_observer.py" \
  "$BACKEND/app/calibration_direction_live_api.py" \
  "$FRONTEND/src/calibrationDirectionLiveEnhancer.ts"
do
  if [ -f "$P" ]; then
    cp -a "$P" "$BACKUP_DIR/$(basename "$P")"
  fi
done

echo
echo "===== 01. BACKUP ====="
echo "[PASS] $BACKUP_DIR"

echo
echo "===== 02. PASSIVE ENCOS CAN OBSERVER ====="

cat > "$BACKEND/app/encos_can_observer.py" <<'PYEOF'
"""
Passive ENCOS SocketCAN observer.

This receives existing ENCOS Type-1 feedback frames and never transmits
a CAN frame. State is keyed by (can_number, motor_id), which lets the
Calibration Dashboard inspect a draft CAN/ID before saving the mapping.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import os
from pathlib import Path
import socket
import struct
import threading
import time
from typing import Dict, Optional, Tuple


_CAN_FRAME = struct.Struct("=IB3x8s")
_CAN_SFF_MASK = 0x7FF
_ENCOS_TYPE1 = 1

_POSITION_MIN_RAD = -12.5
_POSITION_MAX_RAD = 12.5
_POSITION_RAW_MAX = 65535.0


@dataclass(frozen=True)
class MotorSample:
    can_number: int
    can_interface: str
    motor_id: int
    raw_position_rad: float
    received_monotonic: float
    received_unix: float
    rx_count: int


class EncosCanObserver:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._states: Dict[
            Tuple[int, int],
            MotorSample,
        ] = {}
        self._interfaces: Dict[
            int,
            Optional[str],
        ] = {
            0: None,
            1: None,
        }
        self._errors: Dict[
            int,
            Optional[str],
        ] = {
            0: None,
            1: None,
        }
        self._threads: Dict[
            int,
            threading.Thread,
        ] = {}
        self._started = False

    @staticmethod
    def _interface_exists(
        name: str,
    ) -> bool:
        return Path(
            f"/sys/class/net/{name}"
        ).exists()

    def _select_interface(
        self,
        can_number: int,
    ) -> Optional[str]:
        configured = os.getenv(
            f"ENCOS_CAN{can_number}_INTERFACE",
            "",
        ).strip()

        if configured:
            return (
                configured
                if self._interface_exists(
                    configured
                )
                else None
            )

        # Current development uses actual+VCAN, therefore prefer vcan.
        # A real NanoPC with no vcan automatically falls back to can0/can1.
        for candidate in (
            f"vcan{can_number}",
            f"can{can_number}",
        ):
            if self._interface_exists(
                candidate
            ):
                return candidate

        return None

    @staticmethod
    def _decode_type1_position(
        payload: bytes,
    ) -> Optional[float]:
        if len(payload) != 8:
            return None

        if (
            int(payload[0]) >> 5
        ) != _ENCOS_TYPE1:
            return None

        raw = (
            (int(payload[1]) << 8)
            | int(payload[2])
        )

        return (
            _POSITION_MIN_RAD
            + float(raw)
            * (
                (
                    _POSITION_MAX_RAD
                    - _POSITION_MIN_RAD
                )
                / _POSITION_RAW_MAX
            )
        )

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return

            self._started = True

            selections = {
                0: self._select_interface(0),
                1: self._select_interface(1),
            }

            self._interfaces.update(
                selections
            )

        for can_number, interface in selections.items():
            if not interface:
                with self._lock:
                    self._errors[
                        can_number
                    ] = (
                        "CAN_INTERFACE_NOT_FOUND"
                    )
                continue

            thread = threading.Thread(
                target=self._run_bus,
                args=(
                    can_number,
                    interface,
                ),
                name=(
                    "dashboard-passive-encos-"
                    f"{interface}"
                ),
                daemon=True,
            )

            with self._lock:
                self._threads[
                    can_number
                ] = thread

            thread.start()

    def _run_bus(
        self,
        can_number: int,
        interface: str,
    ) -> None:
        sock: Optional[
            socket.socket
        ] = None

        rx_count = 0

        try:
            sock = socket.socket(
                socket.AF_CAN,
                socket.SOCK_RAW,
                socket.CAN_RAW,
            )

            sock.settimeout(
                0.50
            )

            sock.bind(
                (
                    interface,
                )
            )

            with self._lock:
                self._errors[
                    can_number
                ] = None

            while True:
                try:
                    frame = sock.recv(
                        _CAN_FRAME.size
                    )
                except socket.timeout:
                    continue

                if len(frame) < _CAN_FRAME.size:
                    continue

                (
                    can_id_raw,
                    dlc,
                    data,
                ) = _CAN_FRAME.unpack(
                    frame[
                        :_CAN_FRAME.size
                    ]
                )

                motor_id = (
                    int(can_id_raw)
                    & _CAN_SFF_MASK
                )

                if (
                    motor_id <= 0
                    or motor_id >= 0x7FF
                ):
                    continue

                payload = data[
                    :min(
                        int(dlc),
                        8,
                    )
                ]

                position = (
                    self._decode_type1_position(
                        payload
                    )
                )

                if position is None:
                    continue

                rx_count += 1

                sample = MotorSample(
                    can_number=can_number,
                    can_interface=interface,
                    motor_id=motor_id,
                    raw_position_rad=float(
                        position
                    ),
                    received_monotonic=(
                        time.monotonic()
                    ),
                    received_unix=(
                        time.time()
                    ),
                    rx_count=rx_count,
                )

                with self._lock:
                    self._states[
                        (
                            can_number,
                            motor_id,
                        )
                    ] = sample

        except Exception as exc:
            with self._lock:
                self._errors[
                    can_number
                ] = (
                    f"{type(exc).__name__}: "
                    f"{exc}"
                )

        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

    def get(
        self,
        can_number: int,
        motor_id: int,
    ) -> dict:
        self.ensure_started()

        now = time.monotonic()

        with self._lock:
            sample = self._states.get(
                (
                    int(can_number),
                    int(motor_id),
                )
            )

            interface = (
                self._interfaces.get(
                    int(can_number)
                )
            )

            error = (
                self._errors.get(
                    int(can_number)
                )
            )

        if sample is None:
            return {
                "ok": True,
                "available": False,
                "fresh": False,
                "can_number": int(
                    can_number
                ),
                "can_interface": (
                    interface
                ),
                "motor_id": int(
                    motor_id
                ),
                "raw_position_rad": None,
                "age_sec": None,
                "observer_error": error,
                "source": (
                    "PASSIVE_SOCKETCAN_TYPE1"
                ),
                "can_transmit": False,
                "encos_query_sent": False,
                "motor_command_sent": False,
            }

        age_sec = max(
            0.0,
            now
            - sample.received_monotonic,
        )

        result = asdict(
            sample
        )

        result.pop(
            "received_monotonic",
            None,
        )

        return {
            "ok": True,
            "available": True,
            "fresh": (
                age_sec < 1.0
            ),
            **result,
            "age_sec": age_sec,
            "observer_error": error,
            "source": (
                "PASSIVE_SOCKETCAN_TYPE1"
            ),
            "can_transmit": False,
            "encos_query_sent": False,
            "motor_command_sent": False,
        }

    def status(self) -> dict:
        self.ensure_started()

        with self._lock:
            return {
                "interfaces": dict(
                    self._interfaces
                ),
                "errors": dict(
                    self._errors
                ),
                "sample_count": len(
                    self._states
                ),
                "can_transmit": False,
            }


encos_can_observer = EncosCanObserver()
PYEOF

python3 -m py_compile \
  "$BACKEND/app/encos_can_observer.py"

if [ "$?" -ne 0 ]; then
  echo "[FAIL] passive ENCOS observer syntax"
  exit 1
fi

echo "[PASS] passive ENCOS observer"
echo "[PASS] CAN transmit path absent"

echo
echo "===== 03. DIRECTION + LIVE-MOTOR API ====="

cat > "$BACKEND/app/calibration_direction_live_api.py" <<'PYEOF'
"""
Calibration Dashboard additions.

- Persist direction (+1/-1).
- Read transient raw ENCOS position from a selected CAN number + motor ID.

Changing direction invalidates the old adjust_rad/calibrated result because
direction is part of q_calibrated = direction * q_raw + adjust_rad.

No motor command, CAN transmission, controller switch, JTC action, or
/joint_states publisher is created here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from fastapi import HTTPException
from pydantic import BaseModel

from .calibration_mapping_api import (
    _mapping_write_lock,
    _read_yaml,
)
from .calibration_atomic_writer import (
    write_calibration_data,
)
from .calibration_yaml_validator import (
    validate_calibration_data,
)
from .encos_can_observer import (
    encos_can_observer,
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[3]
)

CALIBRATION_FILE = (
    PROJECT_ROOT
    / "data"
    / "calibration"
    / "encos_calibration.yaml"
)

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


class DirectionUpdateRequest(
    BaseModel
):
    direction: int


def _persist(
    path: Path,
    data: Dict[str, Any],
) -> Any:
    """Persist through the already-qualified Layer 09-10.05 writer."""
    return write_calibration_data(
        path,
        data,
    )


def set_calibration_direction(
    joint_name: str,
    request: DirectionUpdateRequest,
) -> Dict[str, Any]:
    direction = int(
        request.direction
    )

    if direction not in (
        -1,
        1,
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "DIRECTION_MUST_BE_PLUS_OR_MINUS_ONE"
            ),
        )

    if joint_name in STATE_ONLY_JOINTS:
        raise HTTPException(
            status_code=404,
            detail=(
                "STATE_ONLY_JOINT_NOT_CALIBRATABLE"
            ),
        )

    if not CALIBRATION_FILE.is_file():
        raise HTTPException(
            status_code=500,
            detail=(
                "CALIBRATION_FILE_NOT_FOUND"
            ),
        )

    with _mapping_write_lock:
        data = _read_yaml(
            CALIBRATION_FILE
        )

        joints = data.get(
            "joints"
        )

        if not isinstance(
            joints,
            dict,
        ):
            raise HTTPException(
                status_code=500,
                detail=(
                    "CALIBRATION_JOINT_TABLE_MISSING"
                ),
            )

        if joint_name not in joints:
            raise HTTPException(
                status_code=404,
                detail=(
                    "UNKNOWN_COMMAND_JOINT"
                ),
            )

        record = joints[
            joint_name
        ]

        if not isinstance(
            record,
            dict,
        ):
            raise HTTPException(
                status_code=500,
                detail=(
                    "CALIBRATION_JOINT_RECORD_MISSING"
                ),
            )

        previous_direction = int(
            record.get(
                "direction",
                1,
            )
        )

        changed = (
            previous_direction
            != direction
        )

        record[
            "direction"
        ] = direction

        if changed:
            record[
                "adjust_rad"
            ] = 0.0

            record[
                "calibrated"
            ] = False

        try:
            validate_calibration_data(
                data
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "CALIBRATION_DIRECTION_CANDIDATE_INVALID: "
                    f"{exc}"
                ),
            ) from exc

        try:
            _persist(
                CALIBRATION_FILE,
                data,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=(
                    "CALIBRATION_DIRECTION_PERSIST_FAILED: "
                    f"{type(exc).__name__}: {exc}"
                ),
            ) from exc

        return {
            "ok": True,
            "joint_name": joint_name,
            "previous_direction": (
                previous_direction
            ),
            "direction": direction,
            "changed": changed,
            "adjust_rad": record.get(
                "adjust_rad"
            ),
            "calibrated": record.get(
                "calibrated"
            ),
            "requires_recalibration": (
                changed
            ),
            "persistent": True,
            "motor_motion": False,
            "direct_can_command": False,
            "jtc_action": False,
            "controller_switch": False,
            "joint_state_publication": False,
        }


def get_live_calibration_motor(
    can_number: int,
    motor_id: int,
) -> Dict[str, Any]:
    if can_number not in (
        0,
        1,
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "CAN_NUMBER_MUST_BE_0_OR_1"
            ),
        )

    if (
        motor_id <= 0
        or motor_id >= 0x7FF
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "MOTOR_ID_MUST_BE_1_TO_2046"
            ),
        )

    return encos_can_observer.get(
        can_number=can_number,
        motor_id=motor_id,
    )


def get_live_calibration_motor_status() -> Dict[str, Any]:
    return {
        "ok": True,
        **encos_can_observer.status(),
        "read_only": True,
        "can_transmit": False,
        "encos_query_sent": False,
        "motor_command_sent": False,
    }
PYEOF

python3 -m py_compile \
  "$BACKEND/app/calibration_direction_live_api.py"

if [ "$?" -ne 0 ]; then
  echo "[FAIL] direction/live API syntax"
  exit 1
fi

echo "[PASS] direction/live API"

echo
echo "===== 04. REGISTER FASTAPI ROUTES ====="

python3 - "$BACKEND/app/main.py" <<'PYEOF'
from pathlib import Path
import sys

path = Path(
    sys.argv[1]
)

text = path.read_text(
    encoding="utf-8",
)

marker = (
    "# CALIBRATION_DIRECTION_LIVE_API_V1"
)

if marker in text:
    print(
        "[PASS] routes already registered"
    )
    raise SystemExit(0)

block = r"""

# CALIBRATION_DIRECTION_LIVE_API_V1
# Persistent direction + passive live ENCOS feedback only.
from .calibration_direction_live_api import (
    get_live_calibration_motor,
    get_live_calibration_motor_status,
    set_calibration_direction,
)

app.add_api_route(
    "/api/calibration/live-motor",
    get_live_calibration_motor,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/live-motor/status",
    get_live_calibration_motor_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/joints/{joint_name}/direction",
    set_calibration_direction,
    methods=["PUT"],
)
"""

path.write_text(
    text.rstrip()
    + block
    + "\n",
    encoding="utf-8",
)

print(
    "[PASS] routes registered"
)
PYEOF

python3 -m py_compile \
  "$BACKEND/app/main.py"

if [ "$?" -ne 0 ]; then
  echo "[FAIL] main.py syntax"
  cp -a \
    "$BACKUP_DIR/backend/main.py" \
    "$BACKEND/app/main.py"
  exit 1
fi

echo
echo "===== 05. BACKEND ROUTE DISCOVERY ====="

(
  cd "$BACKEND" || exit 1

  python3 - <<'PYEOF'
from app.main import app

paths = app.openapi().get(
    "paths",
    {},
)

required = {
    "/api/calibration/live-motor":
        "get",

    "/api/calibration/live-motor/status":
        "get",

    "/api/calibration/joints/{joint_name}/direction":
        "put",
}

ok = True

for path, method in required.items():
    passed = (
        path in paths
        and method in paths[path]
    )

    print(
        f"{method.upper():4s} {path:62s}",
        "PASS"
        if passed
        else "FAIL",
    )

    ok = (
        ok
        and passed
    )

if not ok:
    raise SystemExit(1)
PYEOF
)

if [ "$?" -ne 0 ]; then
  echo "[FAIL] backend route discovery"
  exit 1
fi

echo
echo "===== 06. FRONTEND DIRECTION + LIVE POSITION ENHANCER ====="

cat > "$FRONTEND/src/calibrationDirectionLiveEnhancer.ts" <<'TSEOF'
/*
 * Calibration Dashboard enhancement:
 *
 * 01 · CAN / Motor Mapping:
 *   - editable Direction +1 / -1
 *
 * 02 · CALIBRATE Adjustment:
 *   - RAW ENCOS POSITION automatically follows the currently selected
 *     CAN number + Motor ID.
 *
 * The backend source is passive receive-only CAN feedback.
 */

type MappingControls = {
  card: HTMLElement;
  canSelect: HTMLSelectElement;
  motorInput: HTMLInputElement;
};

type LiveMotorResponse = {
  ok: boolean;
  available: boolean;
  fresh: boolean;
  can_number: number;
  can_interface?: string | null;
  motor_id: number;
  raw_position_rad?: number | null;
  age_sec?: number | null;
  observer_error?: string | null;
};

const API_BASE =
  `${window.location.protocol}//${window.location.hostname}:8000`;

const STYLE_ID =
  'calibration-direction-live-style-v1';

let pollingBusy = false;
let lastDirectionJoint = '';

function compactText(
  node: Element | null,
): string {
  return (
    node?.textContent
    ?? ''
  )
    .replace(
      /\s+/g,
      ' ',
    )
    .trim();
}

function findSmallestCard(
  phrase: string,
): HTMLElement | null {
  const upper =
    phrase.toUpperCase();

  const candidates =
    Array.from(
      document.querySelectorAll<HTMLElement>(
        'section, article, div',
      ),
    )
      .filter(
        (node) =>
          compactText(
            node,
          )
            .toUpperCase()
            .includes(
              upper,
            ),
      )
      .sort(
        (a, b) =>
          a.querySelectorAll('*').length
          - b.querySelectorAll('*').length,
      );

  return candidates[0] ?? null;
}

function findSelectedJoint(): string {
  const candidates =
    Array.from(
      document.querySelectorAll<HTMLElement>(
        'h1, h2, h3, strong, code',
      ),
    );

  for (const node of candidates) {
    const value =
      compactText(
        node,
      );

    if (
      /^[a-z][a-z0-9_]*_joint$/.test(
        value,
      )
    ) {
      const parent =
        node.closest(
          'section, article, div',
        );

      if (
        parent
        && compactText(
          parent,
        )
          .toUpperCase()
          .includes(
            'SELECTED-JOINT CALIBRATION',
          )
      ) {
        return value;
      }
    }
  }

  return '';
}

function getMappingControls():
  | MappingControls
  | null {
  const card =
    findSmallestCard(
      'CAN / MOTOR MAPPING',
    );

  if (!card) {
    return null;
  }

  const canSelect =
    card.querySelector<HTMLSelectElement>(
      'select',
    );

  const inputs =
    Array.from(
      card.querySelectorAll<HTMLInputElement>(
        'input',
      ),
    );

  const motorInput =
    inputs.find(
      (input) =>
        compactText(
          input.parentElement,
        )
          .toUpperCase()
          .includes(
            'MOTOR ID',
          ),
    )
    ?? inputs.find(
      (input) =>
        input.type === 'number',
    )
    ?? inputs[0];

  if (
    !canSelect
    || !motorInput
  ) {
    return null;
  }

  return {
    card,
    canSelect,
    motorInput,
  };
}

function getRawPositionInput():
  | HTMLInputElement
  | null {
  const card =
    findSmallestCard(
      'CALIBRATE ADJUSTMENT',
    );

  if (!card) {
    return null;
  }

  return (
    Array.from(
      card.querySelectorAll<HTMLInputElement>(
        'input',
      ),
    )
      .find(
        (input) =>
          input.type === 'number',
      )
    ?? null
  );
}

function parseCanNumber(
  select: HTMLSelectElement,
): number | null {
  const text =
    select.value
    || compactText(
      select.options[
        select.selectedIndex
      ],
    );

  const match =
    text.match(
      /(\d+)/,
    );

  if (!match) {
    return null;
  }

  const value =
    Number(
      match[1],
    );

  return Number.isInteger(
    value,
  )
    ? value
    : null;
}

function parseMotorId(
  input: HTMLInputElement,
): number | null {
  const value =
    Number(
      input.value,
    );

  return (
    Number.isInteger(
      value,
    )
    && value > 0
  )
    ? value
    : null;
}

function setReactNumberInput(
  input: HTMLInputElement,
  value: number,
): void {
  const setter =
    Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      'value',
    )?.set;

  setter?.call(
    input,
    value.toFixed(
      6,
    ),
  );

  input.dispatchEvent(
    new Event(
      'input',
      {
        bubbles: true,
      },
    ),
  );

  input.dispatchEvent(
    new Event(
      'change',
      {
        bubbles: true,
      },
    ),
  );
}

function extractDirection(
  value: unknown,
  depth = 0,
): number | null {
  if (
    depth > 5
    || !value
    || typeof value !== 'object'
  ) {
    return null;
  }

  const record =
    value as Record<
      string,
      unknown
    >;

  if (
    record.direction === 1
    || record.direction === -1
  ) {
    return record.direction;
  }

  for (
    const child
    of Object.values(
      record,
    )
  ) {
    const result =
      extractDirection(
        child,
        depth + 1,
      );

    if (
      result !== null
    ) {
      return result;
    }
  }

  return null;
}

function ensureStyles(): void {
  if (
    document.getElementById(
      STYLE_ID,
    )
  ) {
    return;
  }

  const style =
    document.createElement(
      'style',
    );

  style.id =
    STYLE_ID;

  style.textContent = `
.calibration-live-direction-field {
  display: grid;
  gap: 7px;
  margin-top: 14px;
}

.calibration-live-direction-field > label {
  color: #8ea4b8;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: .04em;
}

.calibration-live-direction-control {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 9px;
}

.calibration-live-direction-control select {
  width: 100%;
  min-height: 38px;
  padding: 0 12px;
  border: 1px solid #225d7d;
  border-radius: 8px;
  background: #071725;
  color: #edf8ff;
}

.calibration-live-direction-help {
  color: #8298aa;
  font-size: 10px;
  line-height: 1.45;
}

.calibration-live-motor-status {
  margin-top: 8px;
  padding: 8px 10px;
  border: 1px solid #29404f;
  border-radius: 7px;
  background: rgba(7, 20, 31, .75);
  color: #91a8ba;
  font-size: 10px;
}

.calibration-live-motor-status.is-live {
  border-color: rgba(74, 203, 151, .45);
  color: #74deb2;
}

.calibration-live-motor-status.is-waiting {
  border-color: rgba(255, 193, 73, .38);
  color: #e7bd65;
}

.calibration-live-motor-status.is-error {
  border-color: rgba(255, 104, 104, .42);
  color: #ff9b9b;
}

[data-live-encos-position="true"] {
  border-color: #2b769d !important;
}
`;

  document.head.appendChild(
    style,
  );
}

async function loadDirection(
  jointName: string,
  select: HTMLSelectElement,
): Promise<void> {
  try {
    const response =
      await fetch(
        `${API_BASE}/api/calibration/joints/${
          encodeURIComponent(
            jointName,
          )
        }`,
        {
          cache: 'no-store',
        },
      );

    if (!response.ok) {
      return;
    }

    const data =
      await response.json();

    const direction =
      extractDirection(
        data,
      );

    if (
      direction === 1
      || direction === -1
    ) {
      select.value =
        String(
          direction,
        );
    }
  } catch {
    // Keep current UI value when backend is temporarily unavailable.
  }
}

function ensureDirectionEditor(
  controls: MappingControls,
): void {
  ensureStyles();

  let wrapper =
    controls.card.querySelector<HTMLElement>(
      '[data-calibration-direction-editor="true"]',
    );

  if (!wrapper) {
    wrapper =
      document.createElement(
        'div',
      );

    wrapper.className =
      'calibration-live-direction-field';

    wrapper.dataset.calibrationDirectionEditor =
      'true';

    wrapper.innerHTML = `
      <label>DIRECTION</label>
      <div class="calibration-live-direction-control">
        <select
          data-calibration-direction-select="true"
          aria-label="Calibration direction"
        >
          <option value="1">+1 — motor positive = ROS positive</option>
          <option value="-1">-1 — motor positive = ROS negative</option>
        </select>
        <button
          type="button"
          data-calibration-direction-save="true"
        >Save direction</button>
      </div>
      <div class="calibration-live-direction-help">
        q = direction × q_raw + adjust. Changing direction resets the previous adjustment and requires CALIBRATE again.
      </div>
    `;

    const buttonArea =
      Array.from(
        controls.card.querySelectorAll<HTMLElement>(
          'div',
        ),
      )
        .find(
          (node) =>
            compactText(
              node,
            )
              .includes(
                'Save mapping',
              )
            && node.querySelector(
              'button',
            ),
        );

    if (buttonArea) {
      buttonArea.insertAdjacentElement(
        'beforebegin',
        wrapper,
      );
    } else {
      controls.card.appendChild(
        wrapper,
      );
    }
  }

  const select =
    wrapper.querySelector<HTMLSelectElement>(
      '[data-calibration-direction-select="true"]',
    );

  const save =
    wrapper.querySelector<HTMLButtonElement>(
      '[data-calibration-direction-save="true"]',
    );

  if (
    !select
    || !save
  ) {
    return;
  }

  const selectedJoint =
    findSelectedJoint();

  if (
    selectedJoint
    && selectedJoint !== lastDirectionJoint
  ) {
    lastDirectionJoint =
      selectedJoint;

    void loadDirection(
      selectedJoint,
      select,
    );
  }

  if (
    save.dataset.handlerInstalled
    === 'true'
  ) {
    return;
  }

  save.dataset.handlerInstalled =
    'true';

  save.addEventListener(
    'click',
    async () => {
      const jointName =
        findSelectedJoint();

      if (!jointName) {
        window.alert(
          'Selected joint could not be determined.',
        );
        return;
      }

      const direction =
        Number(
          select.value,
        );

      const original =
        save.textContent
        ?? 'Save direction';

      save.disabled =
        true;

      save.textContent =
        'Saving...';

      try {
        const response =
          await fetch(
            `${API_BASE}/api/calibration/joints/${
              encodeURIComponent(
                jointName,
              )
            }/direction`,
            {
              method: 'PUT',
              headers: {
                'Content-Type':
                  'application/json',
              },
              body: JSON.stringify(
                {
                  direction,
                },
              ),
            },
          );

        const data =
          await response.json();

        if (!response.ok) {
          throw new Error(
            typeof data?.detail === 'string'
              ? data.detail
              : JSON.stringify(
                  data?.detail
                  ?? data,
                ),
          );
        }

        save.textContent =
          data.changed
            ? 'Saved · recalibrate'
            : 'Saved';

        window.setTimeout(
          () => {
            save.textContent =
              original;
          },
          1800,
        );

      } catch (error) {
        save.textContent =
          'Save failed';

        window.alert(
          `Direction save failed: ${
            error instanceof Error
              ? error.message
              : String(error)
          }`,
        );

        window.setTimeout(
          () => {
            save.textContent =
              original;
          },
          1800,
        );

      } finally {
        save.disabled =
          false;
      }
    },
  );
}

function ensureLiveStatus(
  rawInput: HTMLInputElement,
): HTMLElement {
  const existing =
    document.querySelector<HTMLElement>(
      '[data-calibration-live-motor-status="true"]',
    );

  if (existing) {
    return existing;
  }

  const status =
    document.createElement(
      'div',
    );

  status.className =
    'calibration-live-motor-status is-waiting';

  status.dataset.calibrationLiveMotorStatus =
    'true';

  status.textContent =
    'Select CAN number and motor ID to read raw ENCOS position.';

  const holder =
    rawInput.parentElement
    ?? rawInput;

  holder.insertAdjacentElement(
    'afterend',
    status,
  );

  return status;
}

function replaceManualNote(): void {
  const card =
    findSmallestCard(
      'CALIBRATE ADJUSTMENT',
    );

  if (!card) {
    return;
  }

  const candidates =
    Array.from(
      card.querySelectorAll<HTMLElement>(
        'p, small, div',
      ),
    )
      .filter(
        (node) =>
          node.children.length === 0,
      );

  const note =
    candidates.find(
      (node) =>
        compactText(
          node,
        )
          .toLowerCase()
          .includes(
            'entered manually because',
          ),
    );

  if (note) {
    note.textContent =
      'Raw ENCOS position is read automatically from the selected CAN + motor ID using passive feedback only.';
  }
}

async function updateLivePosition(): Promise<void> {
  if (pollingBusy) {
    return;
  }

  const controls =
    getMappingControls();

  const rawInput =
    getRawPositionInput();

  if (
    !controls
    || !rawInput
  ) {
    return;
  }

  ensureDirectionEditor(
    controls,
  );

  replaceManualNote();

  const status =
    ensureLiveStatus(
      rawInput,
    );

  const canNumber =
    parseCanNumber(
      controls.canSelect,
    );

  const motorId =
    parseMotorId(
      controls.motorInput,
    );

  if (
    canNumber === null
    || motorId === null
  ) {
    status.className =
      'calibration-live-motor-status is-waiting';

    status.textContent =
      'Select a valid CAN number and motor ID.';

    return;
  }

  pollingBusy =
    true;

  try {
    const response =
      await fetch(
        `${API_BASE}/api/calibration/live-motor`
        + `?can_number=${encodeURIComponent(canNumber)}`
        + `&motor_id=${encodeURIComponent(motorId)}`,
        {
          cache: 'no-store',
        },
      );

    const data =
      await response.json()
      as LiveMotorResponse;

    if (!response.ok) {
      throw new Error(
        JSON.stringify(
          data,
        ),
      );
    }

    rawInput.readOnly =
      true;

    rawInput.dataset.liveEncosPosition =
      'true';

    if (
      data.available
      && typeof data.raw_position_rad === 'number'
      && Number.isFinite(
        data.raw_position_rad,
      )
    ) {
      setReactNumberInput(
        rawInput,
        data.raw_position_rad,
      );

      const ageMs =
        typeof data.age_sec === 'number'
          ? Math.round(
              data.age_sec
              * 1000,
            )
          : null;

      status.className =
        data.fresh
          ? 'calibration-live-motor-status is-live'
          : 'calibration-live-motor-status is-waiting';

      status.textContent =
        `${
          data.fresh
            ? 'LIVE'
            : 'STALE'
        } · CAN ${canNumber}`
        + ` · ${data.can_interface ?? 'interface ?'}`
        + ` · ID ${motorId}`
        + ` · ${data.raw_position_rad.toFixed(6)} rad`
        + (
          ageMs === null
            ? ''
            : ` · age ${ageMs} ms`
        );

    } else {
      status.className =
        data.observer_error
          ? 'calibration-live-motor-status is-error'
          : 'calibration-live-motor-status is-waiting';

      status.textContent =
        `NO LIVE FEEDBACK · CAN ${canNumber}`
        + ` · ${data.can_interface ?? 'no interface'}`
        + ` · ID ${motorId}`
        + (
          data.observer_error
            ? ` · ${data.observer_error}`
            : ''
        );
    }

  } catch (error) {
    status.className =
      'calibration-live-motor-status is-error';

    status.textContent =
      `LIVE POSITION ERROR · ${
        error instanceof Error
          ? error.message
          : String(error)
      }`;

  } finally {
    pollingBusy =
      false;
  }
}

function installSelectionTriggers(): void {
  const controls =
    getMappingControls();

  if (!controls) {
    return;
  }

  ensureDirectionEditor(
    controls,
  );

  if (
    controls.canSelect.dataset.liveCanHandler
    !== 'true'
  ) {
    controls.canSelect.dataset.liveCanHandler =
      'true';

    controls.canSelect.addEventListener(
      'change',
      () => {
        void updateLivePosition();
      },
    );
  }

  if (
    controls.motorInput.dataset.liveMotorHandler
    !== 'true'
  ) {
    controls.motorInput.dataset.liveMotorHandler =
      'true';

    controls.motorInput.addEventListener(
      'input',
      () => {
        void updateLivePosition();
      },
    );

    controls.motorInput.addEventListener(
      'change',
      () => {
        void updateLivePosition();
      },
    );
  }
}

function tick(): void {
  installSelectionTriggers();

  void updateLivePosition();
}

function start(): void {
  ensureStyles();

  tick();

  window.setInterval(
    tick,
    250,
  );
}

if (
  document.readyState
  === 'loading'
) {
  document.addEventListener(
    'DOMContentLoaded',
    start,
    {
      once: true,
    },
  );
} else {
  start();
}
TSEOF

echo "[PASS] frontend enhancer written"

echo
echo "===== 07. IMPORT FRONTEND ENHANCER ====="

python3 - "$FRONTEND_MAIN" <<'PYEOF'
from pathlib import Path
import sys

path = Path(
    sys.argv[1]
)

text = path.read_text(
    encoding="utf-8",
)

line = (
    "import './calibrationDirectionLiveEnhancer';\n"
)

if line in text:
    print(
        "[PASS] import already present"
    )
else:
    path.write_text(
        line
        + text,
        encoding="utf-8",
    )

    print(
        "[PASS] import inserted"
    )
PYEOF

echo
echo "===== 08. FRONTEND STATIC CONTRACT ====="

python3 - "$FRONTEND/src/calibrationDirectionLiveEnhancer.ts" <<'PYEOF'
from pathlib import Path
import sys

text = Path(
    sys.argv[1]
).read_text(
    encoding="utf-8",
)

checks = {
    "direction +1 and -1":
        'value="1"'
        in text
        and 'value="-1"'
        in text,

    "direction save API":
        "/direction"
        in text
        and "method: 'PUT'"
        in text,

    "live CAN/ID endpoint":
        "/api/calibration/live-motor"
        in text,

    "CAN selector trigger":
        "controls.canSelect.addEventListener"
        in text,

    "motor ID trigger":
        "controls.motorInput.addEventListener"
        in text,

    "raw position autofill":
        "setReactNumberInput"
        in text
        and "raw_position_rad"
        in text,

    "manual note replaced":
        "read automatically"
        in text,
}

ok = True

for name, passed in checks.items():
    print(
        f"{name:34s}",
        "PASS"
        if passed
        else "FAIL",
    )

    ok = (
        ok
        and passed
    )

if not ok:
    raise SystemExit(1)
PYEOF

if [ "$?" -ne 0 ]; then
  echo "[FAIL] frontend static contract"
  exit 1
fi

echo
echo "===== 09. FRONTEND BUILD ====="

(
  cd "$FRONTEND" || exit 1

  export PATH="$HOME/.local/opt/node/bin:$PATH"

  npm run build
)

BUILD_RC=$?

if [ "$BUILD_RC" -ne 0 ]; then
  echo "[FAIL] frontend build"
  echo "Backup: $BACKUP_DIR"
  exit 1
fi

echo
echo "===== 10. PASSIVE CAN SAFETY AUDIT ====="

python3 - "$BACKEND/app/encos_can_observer.py" <<'PYEOF'
from pathlib import Path
import sys

text = Path(
    sys.argv[1]
).read_text(
    encoding="utf-8",
)

checks = {
    "CAN receive exists":
        ".recv("
        in text,

    "CAN send absent":
        ".send("
        not in text
        and ".sendto("
        not in text,

    "ENCOS query absent":
        "encode_query"
        not in text,

    "JTC absent":
        "JointTrajectory"
        not in text
        and "FollowJointTrajectory"
        not in text,

    "Type1 position decode":
        "_decode_type1_position"
        in text
        and "65535.0"
        in text
        and "-12.5"
        in text
        and "12.5"
        in text,
}

ok = True

for name, passed in checks.items():
    print(
        f"{name:34s}",
        "PASS"
        if passed
        else "FAIL",
    )

    ok = (
        ok
        and passed
    )

if not ok:
    raise SystemExit(1)
PYEOF

if [ "$?" -ne 0 ]; then
  echo "[FAIL] passive CAN safety audit"
  exit 1
fi

echo
echo "===== 11. SOURCE HYGIENE ====="

cd "$ROOT"

git diff --check

if [ "$?" -ne 0 ]; then
  echo "[FAIL] git diff --check"
  exit 1
fi

echo "[PASS] git diff --check"

echo
echo "===== 12. CHANGED FILES ====="

git status --short -- \
  dashboard/backend/app/main.py \
  dashboard/backend/app/encos_can_observer.py \
  dashboard/backend/app/calibration_direction_live_api.py \
  "$FRONTEND_MAIN" \
  dashboard/frontend/src/calibrationDirectionLiveEnhancer.ts

echo
echo "============================================================"
echo " CALIBRATION DIRECTION + LIVE CAN/ID POSITION = PASS"
echo "============================================================"

echo
echo "DIRECTION UI:"
echo "  location           = 01 · CAN / Motor Mapping"
echo "  values             = +1 / -1"
echo "  persistent         = YES"
echo "  changed direction  = adjust_rad reset + calibrated=false"
echo
echo "RAW POSITION UI:"
echo "  source             = selected CAN number + Motor ID"
echo "  value              = live Type-1 raw position [rad]"
echo "  update             = 4 Hz dashboard polling"
echo "  CAN transmit       = NONE"
echo "  ENCOS query        = NONE"
echo "  motor command      = NONE"
echo
echo "AUTHORIZATION:"
echo "  policy             = JOINT_LIMIT_ONLY"
echo "  changed            = NO"
echo
echo "BACKUP_DIR=$BACKUP_DIR"
echo
echo "NEXT:"
echo "  1. Restart the FastAPI backend in its owning terminal."
echo "  2. Hard-refresh the Dashboard with Ctrl+F5."
echo "  3. Select CAN 0/1 and Motor ID."
echo "  4. RAW ENCOS POSITION should update automatically."
