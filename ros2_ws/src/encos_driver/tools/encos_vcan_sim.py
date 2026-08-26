#!/usr/bin/env python3
"""Tiny ENCOS Type-1 feedback simulator for ROS driver software tests only.

It is intentionally not a motor dynamics simulator and must never be used as
protocol proof for physical hardware.  It continuously publishes valid Type-1
feedback on vcan0 so the lifecycle/safe-command/feedback path can be exercised
without energizing an actuator.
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
    # Same bit layout as encos_driver::protocol::encode_hybrid().
    p = (data[3] << 8) | data[4]
    return u_to_f(p, -12.5, 12.5, 0xFFFF)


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
    dt = 1.0 / args.rate
    next_tx = time.monotonic()
    print(f"ENCOS vcan simulator: {args.interface}, motor ID {args.id}, {args.rate:g} Hz")
    print("TEST ONLY: periodic Type-1 feedback; not a physical motor model.")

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
                    if mode == 0 and dlc == 8:  # hybrid
                        target = parse_hybrid_target(payload)
                    elif mode == 3 and dlc >= 3:  # current/torque family
                        status = (payload[0] >> 2) & 0x07
                        raw_i = (payload[1] << 8) | payload[2]
                        if raw_i & 0x8000:
                            raw_i -= 0x10000
                        if status == 0:
                            current = raw_i / 100.0
                # Ignore special/config frames; this simulator is for normal-path testing.

            now = time.monotonic()
            if now >= next_tx:
                # Bounded first-order movement only to make state changes visible.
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
        pass


if __name__ == "__main__":
    main()
