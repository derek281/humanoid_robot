#!/usr/bin/env python3
"""ENCOS vCAN simulator for Stage 2A/2B software qualification only.

This is intentionally not a motor dynamics model and is not protocol proof for
physical ENCOS hardware. It publishes Type-1 feedback and understands the
subset of command frames used by the Stage 2A/2B software tests:
  - hybrid target position
  - servo position target
  - zero-current stop
"""

import argparse
import math
import select
import socket
import struct
import time

CAN_FRAME = struct.Struct("=IB3x8s")


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def f_to_u(x, lo, hi, max_raw):
    x = clamp(x, lo, hi)
    return int((x - lo) * max_raw / (hi - lo))


def u_to_f(raw, lo, hi, max_raw):
    return lo + raw * (hi - lo) / max_raw


def temp_byte(c):
    return int(clamp(round(c * 2.0 + 50.0), 0, 255))


def type1_payload(position, velocity, current, fault=0, motor_temp=25.0, mos_temp=25.0):
    p = f_to_u(position, -12.5, 12.5, 0xFFFF)
    v = f_to_u(velocity, -18.0, 18.0, 0xFFF)
    c = f_to_u(current, -30.0, 30.0, 0xFFF)
    return bytes([
        0x20 | (fault & 0x1F),
        (p >> 8) & 0xFF,
        p & 0xFF,
        (v >> 4) & 0xFF,
        ((v & 0x0F) << 4) | ((c >> 8) & 0x0F),
        c & 0xFF,
        temp_byte(motor_temp),
        temp_byte(mos_temp),
    ])


def parse_hybrid_target(data):
    p = (data[3] << 8) | data[4]
    return u_to_f(p, -12.5, 12.5, 0xFFFF)


def parse_position_target(data):
    """Inverse of encos_driver::protocol::encode_position()."""
    if len(data) != 8:
        raise ValueError("position command must have DLC 8")
    bits = (
        ((data[0] & 0x1F) << 27)
        | (data[1] << 19)
        | (data[2] << 11)
        | (data[3] << 3)
        | ((data[4] >> 5) & 0x07)
    )
    pos_deg = struct.unpack("=f", struct.pack("=I", bits))[0]
    if not math.isfinite(pos_deg):
        raise ValueError("non-finite position command")
    return math.radians(pos_deg)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interface", default="vcan0")
    parser.add_argument("--id", type=int, default=1)
    parser.add_argument("--rate", type=float, default=100.0)
    args = parser.parse_args()

    if args.id <= 0 or args.id >= 0x7FF:
        raise SystemExit("motor ID must be in 1..0x7FE")
    if not math.isfinite(args.rate) or args.rate <= 0:
        raise SystemExit("rate must be > 0")

    s = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
    s.bind((args.interface,))
    s.setblocking(False)

    position = 0.0
    target = 0.0
    velocity = 0.0
    current = 0.0
    position_command_count = 0
    last_reported_target = None

    dt = 1.0 / args.rate
    next_tx = time.monotonic()

    print(f"ENCOS vCAN simulator: {args.interface}, motor ID {args.id}, {args.rate:g} Hz")
    print("TEST ONLY: Type-1 feedback + Stage 2B position-command parsing; not a physical motor model.")

    try:
        while True:
            now = time.monotonic()
            timeout = max(0.0, min(dt, next_tx - now))
            readable, _, _ = select.select([s], [], [], timeout)

            if readable:
                raw = s.recv(CAN_FRAME.size)
                can_id, dlc, payload = CAN_FRAME.unpack(raw)
                can_id &= 0x7FF
                payload = payload[:dlc]

                if can_id == args.id and dlc:
                    mode = payload[0] >> 5

                    if mode == 0 and dlc == 8:
                        target = parse_hybrid_target(payload)

                    elif mode == 1 and dlc == 8:
                        # This socket does not receive its own Type-1 feedback,
                        # so a mode-1/DLC8 frame seen here is the driver's servo
                        # position command, not the simulator's feedback frame.
                        target = parse_position_target(payload)
                        position_command_count += 1

                        if (
                            position_command_count == 1
                            or last_reported_target is None
                            or abs(target - last_reported_target) >= 0.01
                            or position_command_count % 100 == 0
                        ):
                            print(
                                "RX position command:",
                                f"count={position_command_count}",
                                f"target={target:+.6f} rad",
                            )
                            last_reported_target = target

                    elif mode == 3 and dlc >= 3:
                        status = (payload[0] >> 2) & 0x07
                        raw_i = (payload[1] << 8) | payload[2]
                        if raw_i & 0x8000:
                            raw_i -= 0x10000
                        if status == 0:
                            current = raw_i / 100.0
                            if abs(current) < 1e-9:
                                target = position
                                velocity = 0.0

            now = time.monotonic()
            if now >= next_tx:
                error = target - position
                velocity = clamp(error * 5.0, -0.5, 0.5)
                position += velocity * dt
                if abs(error) < 1e-5:
                    position = target
                    velocity = 0.0
                data = type1_payload(position, velocity, current)
                s.send(CAN_FRAME.pack(args.id, 8, data))
                next_tx += dt
                if next_tx < now - dt:
                    next_tx = now + dt

    except KeyboardInterrupt:
        print()
        print("Stage 2B simulator summary:")
        print("  position commands received:", position_command_count)
        print("  final target rad:", target)
        print("  final position rad:", position)


if __name__ == "__main__":
    main()
