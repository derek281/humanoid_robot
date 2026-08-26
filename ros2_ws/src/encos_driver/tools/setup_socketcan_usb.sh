#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-can0}"
BITRATE="${2:-1000000}"

if [[ "$BITRATE" != "1000000" ]]; then
  echo "ERROR: ENCOS V1.19EAP Classic CAN requires 1,000,000 bit/s." >&2
  echo "Reduce ROS command rate, not the physical CAN bitrate." >&2
  exit 2
fi

sudo ip link set "$IFACE" down 2>/dev/null || true
# Manual V1.19EAP section 7.1 specifies 1 Mbit/s and 76.5% sampling point.
# Some USB-CAN drivers do not accept an explicit sample point, so fall back cleanly.
if ! sudo ip link set "$IFACE" type can bitrate 1000000 sample-point 0.765 restart-ms 100; then
  echo "Adapter/driver rejected sample-point=0.765; retrying with bitrate only."
  sudo ip link set "$IFACE" type can bitrate 1000000 restart-ms 100
fi
sudo ip link set "$IFACE" txqueuelen 100
sudo ip link set "$IFACE" up

ip -details -statistics link show "$IFACE"
