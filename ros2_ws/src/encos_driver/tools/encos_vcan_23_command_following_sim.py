#!/usr/bin/env python3

"""
ENCOS 23-motor dual-vCAN command-following simulator.

TEST / QUALIFICATION ONLY.

Purpose
-------
Provide a deterministic 23-actuator ENCOS software simulator for the
NanoPC ros2_control + JointTrajectoryController qualification path.

This simulator combines:

1. The validated 23-motor vcan0/vcan1 address mapping.
2. The validated safe-pose startup feedback values.
3. The Stage-2B ENCOS position-command decoder.
4. A simple velocity-limited position response model.

It is NOT a physical motor dynamics model and is NOT evidence of physical
ENCOS hardware performance.

Joint contract
--------------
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

The two wrist-yaw joints remain state-only and are not ENCOS motors.

Response model
--------------
position_error = target_position - current_position

desired_velocity =
    clamp(
        position_error * position_gain,
        -max_velocity_rad_s,
        +max_velocity_rad_s
    )

position += desired_velocity * dt

Default qualification maximum velocity:
    0.50 rad/s

Startup target:
    target_position = initial safe-pose position

Therefore starting this simulator does not intentionally move any joint.
"""

import argparse
import math
import select
import signal
import socket
import struct
import sys
import time

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# SocketCAN frame contract
# ---------------------------------------------------------------------------

CAN_FRAME = struct.Struct("=IB3x8s")


# ---------------------------------------------------------------------------
# ENCOS protocol ranges
# ---------------------------------------------------------------------------

POSITION_MIN_RAD = -12.5
POSITION_MAX_RAD = +12.5

SPEED_MIN_RAD_S = -18.0
SPEED_MAX_RAD_S = +18.0

CURRENT_MIN_A = -30.0
CURRENT_MAX_A = +30.0

TYPE1_NO_ERROR_BYTE0 = 0x20


# ---------------------------------------------------------------------------
# Motor contract
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class VirtualMotor:
    interface: str
    can_id: int
    joint_name: str


@dataclass
class MotorState:
    position_rad: float
    target_rad: float
    velocity_rad_s: float = 0.0
    current_a: float = 0.0

    position_command_count: int = 0
    hybrid_command_count: int = 0
    stop_command_count: int = 0

    last_reported_target_rad: Optional[float] = None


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


# ---------------------------------------------------------------------------
# Exact startup feedback values copied from the validated safe-pose fixture.
#
# IMPORTANT:
# These are raw ENCOS feedback coordinates.
# EncosSystemInterface applies the existing calibration transform.
# ---------------------------------------------------------------------------

SAFE_POSE_BY_ADDRESS: Dict[Tuple[str, int], float] = {

    ("vcan0", 1):  +0.050000000,
    ("vcan0", 2):  +0.000000000,
    ("vcan0", 3):  +0.436332500,
    ("vcan0", 4):  -0.497197500,
    ("vcan0", 5):  +0.000000000,
    ("vcan0", 6):  +0.000000000,
    ("vcan0", 7):  +0.650000000,
    ("vcan0", 8):  -1.134464000,
    ("vcan0", 9):  -0.685398000,
    ("vcan0", 10): +0.000000000,
    ("vcan0", 11): +0.000000000,
    ("vcan0", 12): +0.000000000,

    ("vcan1", 1):  -0.050000000,
    ("vcan1", 2):  +0.000000000,
    ("vcan1", 3):  -0.436332500,
    ("vcan1", 4):  +0.497197500,
    ("vcan1", 5):  +0.000000000,
    ("vcan1", 6):  +0.000000000,
    ("vcan1", 7):  -0.650000000,
    ("vcan1", 8):  +1.134464000,
    ("vcan1", 9):  +0.685398000,
    ("vcan1", 10): +0.000000000,
    ("vcan1", 11): +0.000000000,
}


running = True


def signal_handler(signum, frame):
    del signum
    del frame

    global running
    running = False


def clamp(value, minimum, maximum):
    return max(
        minimum,
        min(
            maximum,
            value,
        ),
    )


# ---------------------------------------------------------------------------
# ENCOS Type-1 feedback encoding
# ---------------------------------------------------------------------------

def encode_position(position_rad: float) -> int:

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

    return int(
        normalized * 65535.0
    )


def encode_speed(speed_rad_s: float) -> int:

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

    return int(
        normalized * 4095.0
    )


def encode_current(current_a: float) -> int:

    current_a = clamp(
        float(current_a),
        CURRENT_MIN_A,
        CURRENT_MAX_A,
    )

    normalized = (
        (current_a - CURRENT_MIN_A)
        /
        (CURRENT_MAX_A - CURRENT_MIN_A)
    )

    return int(
        normalized * 4095.0
    )


def encode_temperature(temp_c: float) -> int:

    raw = int(
        round(
            (2.0 * temp_c)
            + 50.0
        )
    )

    return int(
        clamp(
            raw,
            0,
            255,
        )
    )


def make_type1_feedback(
    position_rad: float,
    velocity_rad_s: float,
    current_a: float,
    motor_temp_c: float,
    mos_temp_c: float,
) -> bytes:

    position_raw = encode_position(
        position_rad
    )

    speed_raw = encode_speed(
        velocity_rad_s
    )

    current_raw = encode_current(
        current_a
    )

    motor_temp_raw = encode_temperature(
        motor_temp_c
    )

    mos_temp_raw = encode_temperature(
        mos_temp_c
    )

    return bytes([
        TYPE1_NO_ERROR_BYTE0,

        (position_raw >> 8) & 0xFF,
        position_raw & 0xFF,

        (speed_raw >> 4) & 0xFF,

        (
            ((speed_raw & 0x0F) << 4)
            |
            ((current_raw >> 8) & 0x0F)
        ),

        current_raw & 0xFF,

        motor_temp_raw,
        mos_temp_raw,
    ])


# ---------------------------------------------------------------------------
# Command decoding
#
# These functions follow the previously validated Stage-2B vCAN simulator.
# ---------------------------------------------------------------------------

def uint_to_float(
    raw: int,
    minimum: float,
    maximum: float,
    raw_maximum: int,
) -> float:

    return (
        minimum
        +
        raw
        *
        (maximum - minimum)
        /
        raw_maximum
    )


def parse_hybrid_target(data: bytes) -> float:

    if len(data) != 8:
        raise ValueError(
            "hybrid position command must have DLC 8"
        )

    raw_position = (
        (data[3] << 8)
        |
        data[4]
    )

    return uint_to_float(
        raw_position,
        POSITION_MIN_RAD,
        POSITION_MAX_RAD,
        0xFFFF,
    )


def parse_position_target(data: bytes) -> float:
    """
    Inverse of encos_driver::protocol::encode_position().
    """

    if len(data) != 8:
        raise ValueError(
            "position command must have DLC 8"
        )

    bits = (
        ((data[0] & 0x1F) << 27)
        |
        (data[1] << 19)
        |
        (data[2] << 11)
        |
        (data[3] << 3)
        |
        ((data[4] >> 5) & 0x07)
    )

    pos_deg = struct.unpack(
        "=f",
        struct.pack(
            "=I",
            bits,
        ),
    )[0]

    if not math.isfinite(pos_deg):
        raise ValueError(
            "non-finite ENCOS position target"
        )

    position_rad = math.radians(
        pos_deg
    )

    if not math.isfinite(position_rad):
        raise ValueError(
            "non-finite ENCOS position target"
        )

    return float(position_rad)


def parse_zero_current_stop(
    payload: bytes,
) -> bool:
    """
    Reproduce the previously validated Stage-2B zero-current stop behavior.

    Mode 3:
        status = bits 4..2 of byte 0
        current = signed int16 from bytes 1..2

    status == 0 and current == 0 means hold the current simulated position.
    """

    if len(payload) < 3:
        return False

    status = (
        (payload[0] >> 2)
        &
        0x07
    )

    raw_current = (
        (payload[1] << 8)
        |
        payload[2]
    )

    if raw_current & 0x8000:
        raw_current -= 0x10000

    current_a = (
        raw_current
        /
        100.0
    )

    return (
        status == 0
        and
        abs(current_a) < 1.0e-9
    )


# ---------------------------------------------------------------------------
# Socket helpers
# ---------------------------------------------------------------------------

def open_can(interface: str) -> socket.socket:

    sock = socket.socket(
        socket.AF_CAN,
        socket.SOCK_RAW,
        socket.CAN_RAW,
    )

    sock.bind(
        (interface,)
    )

    sock.setblocking(
        False
    )

    return sock


def send_frame(
    sock: socket.socket,
    can_id: int,
    data: bytes,
) -> None:

    frame = CAN_FRAME.pack(
        can_id & 0x7FF,
        len(data),
        data.ljust(
            8,
            b"\x00",
        ),
    )

    sock.send(
        frame
    )


# ---------------------------------------------------------------------------
# Contract / state construction
# ---------------------------------------------------------------------------

def create_states() -> Dict[Tuple[str, int], MotorState]:

    states: Dict[
        Tuple[str, int],
        MotorState,
    ] = {}

    for motor in MOTORS:

        key = (
            motor.interface,
            motor.can_id,
        )

        if key not in SAFE_POSE_BY_ADDRESS:
            raise RuntimeError(
                "Missing safe-pose startup value for "
                f"{motor.interface} ID {motor.can_id} "
                f"{motor.joint_name}"
            )

        initial = float(
            SAFE_POSE_BY_ADDRESS[key]
        )

        states[key] = MotorState(
            position_rad=initial,
            target_rad=initial,
            velocity_rad_s=0.0,
            current_a=0.0,
        )

    return states


def build_motor_lookup():
    return {
        (
            motor.interface,
            motor.can_id,
        ): motor
        for motor in MOTORS
    }


def print_contract(
    max_velocity_rad_s: float,
    position_gain: float,
    rate_hz: float,
) -> None:

    print()
    print("=" * 86)
    print(
        " ENCOS 23-MOTOR DUAL-VCAN COMMAND-FOLLOWING SIMULATOR"
    )
    print("=" * 86)

    print()
    print(
        f"{'BUS':<8}"
        f"{'ID':<5}"
        f"{'JOINT':<34}"
        f"{'START(rad)':>13}"
    )

    print("-" * 60)

    for motor in MOTORS:

        initial = SAFE_POSE_BY_ADDRESS[
            (
                motor.interface,
                motor.can_id,
            )
        ]

        print(
            f"{motor.interface:<8}"
            f"{motor.can_id:<5}"
            f"{motor.joint_name:<34}"
            f"{initial:>+13.6f}"
        )

    print()
    print(
        "motor_count =",
        len(MOTORS),
    )

    print(
        "state_only_wrists = 2"
    )

    print(
        "feedback_rate_hz_per_motor =",
        rate_hz,
    )

    print(
        "position_gain =",
        position_gain,
    )

    print(
        "max_velocity_rad_s =",
        max_velocity_rad_s,
    )

    print()
    print(
        "Startup contract: target == current safe-pose position."
    )

    print(
        "Therefore startup alone does not intentionally move a motor."
    )

    print()


def validate_contract() -> None:

    if len(MOTORS) != 23:
        raise RuntimeError(
            f"Expected 23 ENCOS motors; found {len(MOTORS)}"
        )

    keys = [
        (
            motor.interface,
            motor.can_id,
        )
        for motor in MOTORS
    ]

    if len(keys) != len(set(keys)):
        raise RuntimeError(
            "Duplicate CAN interface / motor ID address"
        )

    names = [
        motor.joint_name
        for motor in MOTORS
    ]

    if len(names) != len(set(names)):
        raise RuntimeError(
            "Duplicate joint name in motor contract"
        )

    if set(keys) != set(
        SAFE_POSE_BY_ADDRESS.keys()
    ):
        raise RuntimeError(
            "Motor map and SAFE_POSE_BY_ADDRESS differ"
        )

    if "left_wrist_yaw_joint" in names:
        raise RuntimeError(
            "left_wrist_yaw_joint must remain state-only"
        )

    if "right_wrist_yaw_joint" in names:
        raise RuntimeError(
            "right_wrist_yaw_joint must remain state-only"
        )


# ---------------------------------------------------------------------------
# Command handling
# ---------------------------------------------------------------------------

def handle_received_frame(
    interface: str,
    raw: bytes,
    states: Dict[Tuple[str, int], MotorState],
    motor_lookup,
) -> None:

    can_id, dlc, padded_payload = CAN_FRAME.unpack(
        raw
    )

    can_id &= 0x7FF

    payload = padded_payload[
        :dlc
    ]

    key = (
        interface,
        can_id,
    )

    if key not in states:
        return

    if not payload:
        return

    state = states[key]
    motor = motor_lookup[key]

    mode = (
        payload[0]
        >>
        5
    )

    try:

        # ------------------------------------------------------
        # Mode 0 — ENCOS hybrid position target
        # ------------------------------------------------------

        if mode == 0 and dlc == 8:

            target = parse_hybrid_target(
                payload
            )

            state.target_rad = target
            state.hybrid_command_count += 1

        # ------------------------------------------------------
        # Mode 1 — ENCOS servo position command
        #
        # A raw SocketCAN socket does not receive its own
        # transmitted Type-1 feedback by default. Therefore a
        # mode-1/DLC8 frame received here is from the driver.
        # ------------------------------------------------------

        elif mode == 1 and dlc == 8:

            target = parse_position_target(
                payload
            )

            state.target_rad = target
            state.position_command_count += 1

            should_report = (
                state.position_command_count == 1
                or
                state.last_reported_target_rad is None
                or
                abs(
                    target
                    -
                    state.last_reported_target_rad
                ) >= 0.05
                or
                state.position_command_count % 500 == 0
            )

            if should_report:

                print(
                    "RX position command:"
                    f" bus={interface}"
                    f" id={can_id}"
                    f" joint={motor.joint_name}"
                    f" count={state.position_command_count}"
                    f" target={target:+.6f}"
                    f" current={state.position_rad:+.6f}"
                )

                state.last_reported_target_rad = (
                    target
                )

        # ------------------------------------------------------
        # Mode 3 — zero-current stop / hold
        # ------------------------------------------------------

        elif mode == 3:

            if parse_zero_current_stop(
                payload
            ):

                state.target_rad = (
                    state.position_rad
                )

                state.velocity_rad_s = 0.0

                state.stop_command_count += 1

    except ValueError as exc:

        print(
            "WARNING: rejected command frame:"
            f" bus={interface}"
            f" id={can_id}"
            f" joint={motor.joint_name}"
            f" error={exc}",
            file=sys.stderr,
        )


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> int:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--rate",
        type=float,
        default=100.0,
        help=(
            "Type-1 feedback rate per motor in Hz. "
            "Default: 100."
        ),
    )

    parser.add_argument(
        "--max-velocity",
        type=float,
        default=0.50,
        help=(
            "Maximum simulated motor velocity in rad/s. "
            "Default qualification cap: 0.50."
        ),
    )

    parser.add_argument(
        "--position-gain",
        type=float,
        default=5.0,
        help=(
            "Proportional target tracking gain. "
            "Velocity remains capped by --max-velocity."
        ),
    )

    parser.add_argument(
        "--snap-tolerance",
        type=float,
        default=1.0e-5,
        help=(
            "Position error below which target is snapped exactly."
        ),
    )

    parser.add_argument(
        "--print-every",
        type=int,
        default=500,
        help=(
            "Print aggregate status every N feedback cycles."
        ),
    )

    args = parser.parse_args()

    if (
        not math.isfinite(args.rate)
        or
        args.rate <= 0.0
    ):
        print(
            "ERROR: --rate must be finite and positive",
            file=sys.stderr,
        )
        return 2

    if (
        not math.isfinite(args.max_velocity)
        or
        args.max_velocity <= 0.0
    ):
        print(
            "ERROR: --max-velocity must be finite and positive",
            file=sys.stderr,
        )
        return 2

    if (
        not math.isfinite(args.position_gain)
        or
        args.position_gain <= 0.0
    ):
        print(
            "ERROR: --position-gain must be finite and positive",
            file=sys.stderr,
        )
        return 2

    if (
        not math.isfinite(args.snap_tolerance)
        or
        args.snap_tolerance < 0.0
    ):
        print(
            "ERROR: --snap-tolerance must be finite and nonnegative",
            file=sys.stderr,
        )
        return 2

    validate_contract()

    states = create_states()
    motor_lookup = build_motor_lookup()

    interfaces = sorted({
        motor.interface
        for motor in MOTORS
    })

    sockets: Dict[
        str,
        socket.socket,
    ] = {}

    socket_to_interface: Dict[
        socket.socket,
        str,
    ] = {}

    try:

        for interface in interfaces:

            sock = open_can(
                interface
            )

            sockets[interface] = sock

            socket_to_interface[sock] = (
                interface
            )

    except OSError as exc:

        print()
        print(
            "ERROR: could not open required SocketCAN interface:",
            file=sys.stderr,
        )

        print(
            exc,
            file=sys.stderr,
        )

        print(
            "Required interfaces:",
            file=sys.stderr,
        )

        for interface in interfaces:
            print(
                f"  {interface}",
                file=sys.stderr,
            )

        for sock in sockets.values():
            sock.close()

        return 3

    signal.signal(
        signal.SIGINT,
        signal_handler,
    )

    signal.signal(
        signal.SIGTERM,
        signal_handler,
    )

    print_contract(
        max_velocity_rad_s=args.max_velocity,
        position_gain=args.position_gain,
        rate_hz=args.rate,
    )

    period = (
        1.0
        /
        args.rate
    )

    next_tick = time.monotonic()

    cycle = 0
    feedback_tx_count = 0

    print(
        "Listening for ENCOS position commands on:"
    )

    for interface in interfaces:
        print(
            f"  {interface}"
        )

    print()
    print(
        "TEST ONLY — virtual CAN qualification simulator."
    )

    print(
        "Press Ctrl+C to stop this simulator."
    )

    print()

    try:

        while running:

            now = time.monotonic()

            timeout = max(
                0.0,
                min(
                    period,
                    next_tick - now,
                ),
            )

            readable, _, _ = select.select(
                list(
                    sockets.values()
                ),
                [],
                [],
                timeout,
            )

            # --------------------------------------------------
            # Consume all immediately available CAN commands.
            # --------------------------------------------------

            for sock in readable:

                interface = (
                    socket_to_interface[
                        sock
                    ]
                )

                while True:

                    try:

                        raw = sock.recv(
                            CAN_FRAME.size
                        )

                    except BlockingIOError:
                        break

                    if len(raw) != CAN_FRAME.size:
                        continue

                    handle_received_frame(
                        interface=interface,
                        raw=raw,
                        states=states,
                        motor_lookup=motor_lookup,
                    )

            now = time.monotonic()

            if now < next_tick:
                continue

            dt = period

            # --------------------------------------------------
            # Simulate all 23 motors.
            # --------------------------------------------------

            for motor in MOTORS:

                key = (
                    motor.interface,
                    motor.can_id,
                )

                state = states[key]

                error = (
                    state.target_rad
                    -
                    state.position_rad
                )

                if abs(error) <= args.snap_tolerance:

                    state.position_rad = (
                        state.target_rad
                    )

                    state.velocity_rad_s = 0.0

                else:

                    desired_velocity = (
                        error
                        *
                        args.position_gain
                    )

                    state.velocity_rad_s = clamp(
                        desired_velocity,
                        -args.max_velocity,
                        +args.max_velocity,
                    )

                    step = (
                        state.velocity_rad_s
                        *
                        dt
                    )

                    # Prevent numerical overshoot.
                    if abs(step) >= abs(error):

                        state.position_rad = (
                            state.target_rad
                        )

                        state.velocity_rad_s = 0.0

                    else:

                        state.position_rad += (
                            step
                        )

                # Preserve deterministic test telemetry style
                # used by the safe-pose fixture.
                motor_temp_c = float(
                    2 * motor.can_id
                )

                mos_temp_c = motor_temp_c

                current_a = float(
                    motor.can_id
                ) / 2.0

                feedback = make_type1_feedback(
                    position_rad=state.position_rad,
                    velocity_rad_s=state.velocity_rad_s,
                    current_a=current_a,
                    motor_temp_c=motor_temp_c,
                    mos_temp_c=mos_temp_c,
                )

                send_frame(
                    sockets[
                        motor.interface
                    ],
                    motor.can_id,
                    feedback,
                )

                feedback_tx_count += 1

            cycle += 1

            next_tick += period

            if next_tick < now - period:
                next_tick = now + period

            if (
                args.print_every > 0
                and
                cycle % args.print_every == 0
            ):

                total_position_commands = sum(
                    state.position_command_count
                    for state in states.values()
                )

                total_hybrid_commands = sum(
                    state.hybrid_command_count
                    for state in states.values()
                )

                total_stop_commands = sum(
                    state.stop_command_count
                    for state in states.values()
                )

                moving_count = sum(
                    1
                    for state in states.values()
                    if abs(
                        state.velocity_rad_s
                    ) > 1.0e-6
                )

                print(
                    "status:"
                    f" cycles={cycle}"
                    f" feedback_tx={feedback_tx_count}"
                    f" position_cmd={total_position_commands}"
                    f" hybrid_cmd={total_hybrid_commands}"
                    f" stop_cmd={total_stop_commands}"
                    f" moving={moving_count}"
                )

    finally:

        for sock in sockets.values():

            try:
                sock.close()
            except OSError:
                pass

    print()
    print("=" * 86)
    print(
        " ENCOS 23-MOTOR COMMAND-FOLLOWING SIMULATOR STOPPED"
    )
    print("=" * 86)

    print()

    total_position_commands = sum(
        state.position_command_count
        for state in states.values()
    )

    total_hybrid_commands = sum(
        state.hybrid_command_count
        for state in states.values()
    )

    total_stop_commands = sum(
        state.stop_command_count
        for state in states.values()
    )

    print(
        "position_commands_received =",
        total_position_commands,
    )

    print(
        "hybrid_commands_received =",
        total_hybrid_commands,
    )

    print(
        "stop_commands_received =",
        total_stop_commands,
    )

    print()

    for motor in MOTORS:

        state = states[
            (
                motor.interface,
                motor.can_id,
            )
        ]

        print(
            f"{motor.interface} "
            f"ID={motor.can_id:02d} "
            f"{motor.joint_name:<32} "
            f"position={state.position_rad:+.6f} "
            f"target={state.target_rad:+.6f} "
            f"commands={state.position_command_count}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
