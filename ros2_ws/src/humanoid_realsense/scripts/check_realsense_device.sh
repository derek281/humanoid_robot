#!/usr/bin/env bash
set -euo pipefail

CAMERA_NODE="${CAMERA_NODE:-/camera}"

COLOR_TOPIC="${COLOR_TOPIC:-/camera/color/image_raw}"
COLOR_INFO_TOPIC="${COLOR_INFO_TOPIC:-/camera/color/camera_info}"

DEPTH_TOPIC="${DEPTH_TOPIC:-/camera/depth/image_raw}"
DEPTH_INFO_TOPIC="${DEPTH_INFO_TOPIC:-/camera/depth/camera_info}"

ALIGNED_TOPIC="${ALIGNED_TOPIC:-/camera/aligned_depth_to_color/image_raw}"
ALIGNED_INFO_TOPIC="${ALIGNED_INFO_TOPIC:-/camera/aligned_depth_to_color/camera_info}"

POINTS_TOPIC="${POINTS_TOPIC:-/camera/depth/points}"

PLAYBACK_MODE="${PLAYBACK_MODE:-0}"


pass() {
  printf '[PASS] %s\n' "$*"
}

warn() {
  printf '[WARN] %s\n' "$*"
}

fail() {
  printf '[FAIL] %s\n' "$*" >&2
  exit 1
}


command -v ros2 >/dev/null 2>&1 || \
  fail 'ros2 command not found; source the ROS 2 environment first'

command -v timeout >/dev/null 2>&1 || \
  fail 'timeout command not available'


echo '=== RealSense environment ==='

if [[ "$PLAYBACK_MODE" == "1" ]]; then
  pass 'playback mode enabled; physical RealSense enumeration skipped'
else
  if command -v rs-enumerate-devices >/dev/null 2>&1; then
    echo '=== RealSense device enumeration ==='

    if rs-enumerate-devices -s; then
      pass 'RealSense physical-device enumeration completed'
    elif rs-enumerate-devices; then
      pass 'RealSense physical-device enumeration completed'
    else
      warn 'rs-enumerate-devices returned non-zero'
    fi
  else
    warn 'rs-enumerate-devices not found; librealsense2-utils may not be installed'
  fi
fi


echo '=== ROS camera node ==='

ros2 node list | grep -Fx "$CAMERA_NODE" >/dev/null || \
  fail "camera node $CAMERA_NODE not found"

pass "camera node $CAMERA_NODE present"


echo '=== Device information ==='

if [[ "$PLAYBACK_MODE" == "1" ]]; then
  pass 'playback mode; physical device_info validation skipped'
else
  if ros2 service list | grep -Fx "$CAMERA_NODE/device_info" >/dev/null; then
    if timeout 8 ros2 service call \
      "$CAMERA_NODE/device_info" \
      realsense2_camera_msgs/srv/DeviceInfo
    then
      pass 'device_info service responded'
    else
      warn 'device_info service call failed'
    fi
  else
    warn "$CAMERA_NODE/device_info service not found"
  fi
fi


echo '=== Required camera topics ==='

REQUIRED_TOPICS=(
  "$COLOR_TOPIC"
  "$COLOR_INFO_TOPIC"
  "$DEPTH_TOPIC"
  "$DEPTH_INFO_TOPIC"
  "$ALIGNED_TOPIC"
  "$ALIGNED_INFO_TOPIC"
)

for topic in "${REQUIRED_TOPICS[@]}"; do
  ros2 topic list | grep -Fx "$topic" >/dev/null || \
    fail "required topic missing: $topic"

  pass "topic present: $topic"
done


echo '=== Project-owned supervisor ==='

ros2 service list | grep -Fx /realsense/get_status >/dev/null || \
  fail '/realsense/get_status not found; supervisor is not running'

STATUS_OUTPUT=''
SUPERVISOR_HEALTHY=0

# Try for a few seconds because the playback supervisor has a startup grace.
for attempt in 1 2 3 4 5 6; do
  STATUS_OUTPUT="$(
    timeout 2 ros2 service call \
      /realsense/get_status \
      std_srvs/srv/Trigger \
      2>&1 ||
      true
  )"

  if printf '%s\n' "$STATUS_OUTPUT" | \
    grep -Eiq 'success[=:][[:space:]]*(true|True)'
  then
    SUPERVISOR_HEALTHY=1
    break
  fi

  sleep 0.25
done

printf '%s\n' "$STATUS_OUTPUT"

if [[ "$SUPERVISOR_HEALTHY" == "1" ]]; then
  pass 'RealSense supervisor reports healthy'
else
  if [[ "$PLAYBACK_MODE" == "1" ]]; then
    fail 'RealSense supervisor unhealthy; playback may already be at EOF/stale — restart non-looping playback and run this checker immediately'
  else
    fail 'RealSense supervisor reports unhealthy or returned no valid success response'
  fi
fi


echo '=== Image encodings ==='

COLOR_ENCODING="$(
  timeout 5 ros2 topic echo \
    "$COLOR_TOPIC" \
    --once \
    --field encoding \
    2>/dev/null |
    sed '/^---$/d' |
    tr -d '[:space:]' ||
    true
)"

DEPTH_ENCODING="$(
  timeout 5 ros2 topic echo \
    "$DEPTH_TOPIC" \
    --once \
    --field encoding \
    2>/dev/null |
    sed '/^---$/d' |
    tr -d '[:space:]' ||
    true
)"

ALIGNED_ENCODING="$(
  timeout 5 ros2 topic echo \
    "$ALIGNED_TOPIC" \
    --once \
    --field encoding \
    2>/dev/null |
    sed '/^---$/d' |
    tr -d '[:space:]' ||
    true
)"

[[ "${COLOR_ENCODING,,}" == "rgb8" ]] || \
  fail "color encoding is '$COLOR_ENCODING', expected rgb8"

[[ "${DEPTH_ENCODING,,}" == "16uc1" ]] || \
  fail "depth encoding is '$DEPTH_ENCODING', expected 16UC1 for Z16"

[[ "${ALIGNED_ENCODING,,}" == "16uc1" ]] || \
  fail "aligned-depth encoding is '$ALIGNED_ENCODING', expected 16UC1"

pass 'RGB encoding = rgb8'
pass 'Depth encoding = 16UC1 (Z16)'
pass 'Aligned-depth encoding = 16UC1'


echo '=== Optional point cloud ==='

if ros2 topic list | grep -Fx "$POINTS_TOPIC" >/dev/null; then
  pass "point cloud enabled: $POINTS_TOPIC"
else
  warn 'point cloud disabled/not present (allowed in production baseline)'
fi


echo '=== TF checks ==='

ros2 topic list | grep -Fx /tf_static >/dev/null || \
  fail '/tf_static topic not found'

pass '/tf_static topic present'


check_tf() {
  local parent="$1"
  local child="$2"
  local output_file

  output_file="$(mktemp)"

  timeout 3 ros2 run tf2_ros tf2_echo \
    "$parent" \
    "$child" \
    >"$output_file" 2>&1 || true

  if grep -q 'Translation:' "$output_file"; then
    pass "$parent -> $child exists"
    rm -f "$output_file"
    return
  fi

  cat "$output_file" || true
  rm -f "$output_file"

  fail "$parent -> $child TF check failed"
}

check_tf camera_link camera_color_optical_frame
check_tf camera_link camera_depth_optical_frame


echo '=== Layer 02-03 checker result ==='
pass 'Layer 02-03 RealSense interface checks completed successfully'
