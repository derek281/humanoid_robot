#!/usr/bin/env python3

"""
ENCOS 23-motor dual-VCAN deterministic feedback simulator.

TEST / QUALIFICATION ONLY.

Mapping:
    vcan0:
        ID  1 left_ankle_pitch_joint
        ID  2 left_ankle_roll_joint
        ID  3 left_elbow_joint
        ID  4 left_hip_pitch_joint
        ID  5 left_hip_roll_joint
        ID  6 left_hip_yaw_joint
        ID  7 left_knee_joint
        ID  8 left_shoulder_pitch_joint
        ID  9 left_shoulder_roll_joint
        ID 10 left_shoulder_yaw_joint
        ID 11 neck_pitch_joint
        ID 12 neck_yaw_joint

    vcan1:
        ID  1 right_ankle_pitch_joint
        ID  2 right_ankle_roll_joint
        ID  3 right_elbow_joint
        ID  4 right_hip_pitch_joint
        ID  5 right_hip_roll_joint
        ID  6 right_hip_yaw_joint
        ID  7 right_knee_joint
        ID  8 right_shoulder_pitch_joint
        ID  9 right_shoulder_roll_joint
        ID 10 right_shoulder_yaw_joint
        ID 11 waist_yaw_joint

Deterministic values:
    position_rad = SAFE_POSE_BY_ADDRESS
    velocity_rad_s = 0
    motor_temperature_C = 2 * CAN ID
    driver_temperature_C = 2 * CAN ID
    error_code = 0

The two wrist-yaw joints are state-only in the humanoid joint contract
and therefore are intentionally not ENCOS motors.
"""

import argparse
import math
import signal
import socket
import struct
import sys
import time
from dataclasses import dataclass
from typing import Dict, List


CAN_FRAME = struct.Struct("=IB3x8s")

TYPE1 = 1
TYPE1_NO_ERROR_BYTE0 = 0x20

POSITION_MIN_RAD = -12.5
POSITION_MAX_RAD = +12.5

SPEED_MIN_RAD_S = -18.0
SPEED_MAX_RAD_S = +18.0


@dataclass(frozen=True)
class VirtualMotor:
    interface: str
    can_id: int
    joint_name: str


MOTORS: List[VirtualMotor] = [
    # ----------------------------------------------------------
    # LEFT BUS — vcan0
    # ----------------------------------------------------------
    VirtualMotor("vcan0", 1,  "left_ankle_pitch_joint"),
    VirtualMotor("vcan0", 2,  "left_ankle_roll_joint"),
    VirtualMotor("vcan0", 3,  "left_elbow_joint"),
    VirtualMotor("vcan0", 4,  "left_hip_pitch_joint"),
    VirtualMotor("vcan0", 5,  "left_hip_roll_joint"),
    VirtualMotor("vcan0", 6,  "left_hip_yaw_joint"),
    VirtualMotor("vcan0", 7,  "left_knee_joint"),
    VirtualMotor("vcan0", 8,  "left_shoulder_pitch_joint"),
    VirtualMotor("vcan0", 9,  "left_shoulder_roll_joint"),
    VirtualMotor("vcan0", 10, "left_shoulder_yaw_joint"),
    VirtualMotor("vcan0", 11, "neck_pitch_joint"),
    VirtualMotor("vcan0", 12, "neck_yaw_joint"),

    # ----------------------------------------------------------
    # RIGHT BUS — vcan1
    # ----------------------------------------------------------
    VirtualMotor("vcan1", 1,  "right_ankle_pitch_joint"),
    VirtualMotor("vcan1", 2,  "right_ankle_roll_joint"),
    VirtualMotor("vcan1", 3,  "right_elbow_joint"),
    VirtualMotor("vcan1", 4,  "right_hip_pitch_joint"),
    VirtualMotor("vcan1", 5,  "right_hip_roll_joint"),
    VirtualMotor("vcan1", 6,  "right_hip_yaw_joint"),
    VirtualMotor("vcan1", 7,  "right_knee_joint"),
    VirtualMotor("vcan1", 8,  "right_shoulder_pitch_joint"),
    VirtualMotor("vcan1", 9,  "right_shoulder_roll_joint"),
    VirtualMotor("vcan1", 10, "right_shoulder_yaw_joint"),
    VirtualMotor("vcan1", 11, "waist_yaw_joint"),
]


running = True


def signal_handler(signum, frame):
    del signum
    del frame

    global running
    running = False


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def encode_position(position_rad: float) -> int:
    """
    ENCOS Type-1 normalized uint16:
        -12.5 rad -> 0
        +12.5 rad -> 65535
    """

    position_rad = clamp(
        position_rad,
        POSITION_MIN_RAD,
        POSITION_MAX_RAD,
    )

    normalized = (
        (position_rad - POSITION_MIN_RAD)
        /
        (POSITION_MAX_RAD - POSITION_MIN_RAD)
    )

    return int(normalized * 65535.0)


def encode_speed(speed_rad_s: float) -> int:
    """
    ENCOS Type-1 normalized uint12:
        -18 rad/s -> 0
        +18 rad/s -> 4095

    int() intentionally produces 0x7FF at exactly zero,
    matching the previously validated zero-speed Type-1 frame.
    """

    speed_rad_s = clamp(
        speed_rad_s,
        SPEED_MIN_RAD_S,
        SPEED_MAX_RAD_S,
    )

    normalized = (
        (speed_rad_s - SPEED_MIN_RAD_S)
        /
        (SPEED_MAX_RAD_S - SPEED_MIN_RAD_S)
    )

    return int(normalized * 4095.0)


def encode_current(current_a: float) -> int:
    # ENCOS Type-1 phase-current feedback encoding.
    # Decoder contract: raw 0..4095 -> -30..+30 A.
    # Virtual fixture contract: current_A = CAN_ID / 2.
    # int() is intentional so zero keeps the existing
    # 0x7FF zero-current convention.

    current_a = max(-30.0, min(30.0, float(current_a)))

    raw = int(
        ((current_a - (-30.0)) / 60.0)
        * 4095.0
    )

    return clamp(raw, 0, 4095)

def encode_zero_current() -> int:
    """
    Keep the normalized current field at its neutral midpoint.

    Existing validated zero-feedback frame used:
        ... 7F F7 FF ...
    corresponding to speed=0x7FF and current=0x7FF.
    """

    return 0x7FF


def encode_temperature(temp_c: float) -> int:
    """
    ENCOS temperature rule:
        temp_C = (raw - 50) / 2

    therefore:
        raw = 2 * temp_C + 50
    """

    raw = int(round((2.0 * temp_c) + 50.0))
    return clamp(raw, 0, 255)



# ---------------------------------------------------------------------------
# Layer 09-10.60E.26D.7C
# SAFE IN-LIMIT VCAN FEEDBACK FIXTURE
#
# Test fixture only. These are synthetic feedback positions, not commands.
# Values are midpoint candidates from the audited ASIMOV joint limits.
# Key = (virtual CAN interface, ENCOS CAN ID).
# ---------------------------------------------------------------------------

SAFE_POSE_BY_ADDRESS = {
    ("vcan0", 1):  0.050000000,
    ("vcan0", 2):  0.000000000,
    ("vcan0", 3):  0.436332500,
    ("vcan0", 4): -0.497197500,
    ("vcan0", 5):  0.000000000,
    ("vcan0", 6):  0.000000000,
    ("vcan0", 7):  0.650000000,
    ("vcan0", 8): -1.134464000,
    ("vcan0", 9): -0.685398000,
    ("vcan0", 10): 0.000000000,
    ("vcan0", 11): 0.000000000,
    ("vcan0", 12): 0.000000000,

    ("vcan1", 1): -0.050000000,
    ("vcan1", 2):  0.000000000,
    ("vcan1", 3): -0.436332500,
    ("vcan1", 4):  0.497197500,
    ("vcan1", 5):  0.000000000,
    ("vcan1", 6):  0.000000000,
    ("vcan1", 7): -0.650000000,
    ("vcan1", 8):  1.134464000,
    ("vcan1", 9):  0.685398000,
    ("vcan1", 10): 0.000000000,
    ("vcan1", 11): 0.000000000,
}


def safe_pose_position(
    interface: str,
    can_id: int,
) -> float:
    key = (interface, int(can_id))

    if key not in SAFE_POSE_BY_ADDRESS:
        raise KeyError(
            "No safe-pose feedback value for "
            f"{interface} CAN ID {can_id}"
        )

    return float(SAFE_POSE_BY_ADDRESS[key])

def make_type1_feedback(
    interface: str,
    can_id: int,
) -> bytes:

    position_rad = safe_pose_position(
        interface,
        can_id,
    )
    velocity_rad_s = 0.0

    temperature_c = float(2 * can_id)

    position_raw = encode_position(position_rad)
    speed_raw = encode_speed(velocity_rad_s)
    current_a = float(can_id) / 2.0
    current_raw = encode_current(current_a)

    motor_temp_raw = encode_temperature(temperature_c)
    driver_temp_raw = encode_temperature(temperature_c)

    data = bytes([
        TYPE1_NO_ERROR_BYTE0,

        (position_raw >> 8) & 0xFF,
        position_raw & 0xFF,

        (speed_raw >> 4) & 0xFF,

        ((speed_raw & 0x0F) << 4)
        |
        ((current_raw >> 8) & 0x0F),

        current_raw & 0xFF,

        motor_temp_raw,
        driver_temp_raw,
    ])

    return data


def open_can(interface: str) -> socket.socket:
    sock = socket.socket(
        socket.AF_CAN,
        socket.SOCK_RAW,
        socket.CAN_RAW,
    )

    sock.bind((interface,))
    return sock


def send_frame(
    sock: socket.socket,
    can_id: int,
    data: bytes,
) -> None:

    frame = CAN_FRAME.pack(
        can_id & 0x7FF,
        len(data),
        data.ljust(8, b"\x00"),
    )

    sock.send(frame)


def print_contract() -> None:
    print()
    print("=" * 72)
    print(" ENCOS 23-MOTOR SAFE-POSE DUAL-VCAN SIMULATOR")
    print("=" * 72)
    print()

    print(
        f"{'BUS':<8}"
        f"{'ID':<5}"
        f"{'JOINT':<34}"
        f"{'POSITION':<12}"
        f"{'CURRENT':<12}"
        f"{'TEMP'}"
    )

    print("-" * 72)

    for motor in MOTORS:
        position = safe_pose_position(
            motor.interface,
            motor.can_id,
        )
        current = float(motor.can_id) / 2.0
        temperature = float(2 * motor.can_id)

        print(
            f"{motor.interface:<8}"
            f"{motor.can_id:<5}"
            f"{motor.joint_name:<34}"
            f"{position:>5.1f} rad   "
            f"{current:>5.1f} A     "
            f"{temperature:>5.1f} C"
        )

    print()
    print("Motor count: 23")
    print("State-only wrists: 2")
    print(
        "left_wrist_yaw_joint and right_wrist_yaw_joint "
        "are intentionally NOT CAN motors."
    )
    print()


def main() -> int:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--rate",
        type=float,
        default=100.0,
        help="Feedback rate per motor in Hz.",
    )

    parser.add_argument(
        "--print-every",
        type=int,
        default=500,
        help="Print aggregate status every N cycles.",
    )

    args = parser.parse_args()

    if not math.isfinite(args.rate) or args.rate <= 0.0:
        print("ERROR: --rate must be positive")
        return 2

    interfaces = sorted({
        motor.interface
        for motor in MOTORS
    })

    sockets: Dict[str, socket.socket] = {}

    try:
        for interface in interfaces:
            sockets[interface] = open_can(interface)

    except OSError as exc:
        print()
        print("ERROR: could not open SocketCAN interface:")
        print(exc)
        print()
        print("Required interfaces:")
        print("  vcan0")
        print("  vcan1")
        return 3

    signal.signal(
        signal.SIGINT,
        signal_handler,
    )

    signal.signal(
        signal.SIGTERM,
        signal_handler,
    )

    print_contract()

    print(
        "Feedback mode: ENCOS Type-1, error=0, "
        f"{args.rate:.1f} Hz per motor"
    )

    print(
        "Expected aggregate feedback rate: "
        f"{args.rate * len(MOTORS):.1f} CAN frames/s"
    )

    print()
    print("TEST ONLY — no physical CAN interfaces are opened.")
    print("Press Ctrl+C to stop this simulator.")
    print()

    period = 1.0 / args.rate
    next_tick = time.monotonic()

    cycle = 0
    tx_count = 0

    try:
        while running:

            now = time.monotonic()

            if now < next_tick:
                time.sleep(next_tick - now)

            next_tick += period

            for motor in MOTORS:
                payload = make_type1_feedback(
                    motor.interface, motor.can_id
                )

                send_frame(
                    sockets[motor.interface],
                    motor.can_id,
                    payload,
                )

                tx_count += 1

            cycle += 1

            if (
                args.print_every > 0
                and
                (
                    cycle == 1
                    or cycle % args.print_every == 0
                )
            ):
                print(
                    "TX:"
                    f" cycle={cycle}"
                    f" frames={tx_count}"
                    f" motors={len(MOTORS)}"
                )

    finally:
        for sock in sockets.values():
            try:
                sock.close()
            except OSError:
                pass

    print()
    print(
        "ENCOS 23-motor simulator stopped cleanly."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
