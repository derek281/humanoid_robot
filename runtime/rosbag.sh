#!/usr/bin/env bash

usage()
{
    cat <<'EOF'
Usage:
  bash runtime/rosbag.sh record BAG_DIR [TOPIC ...]
  bash runtime/rosbag.sh info BAG_DIR
  bash runtime/rosbag.sh play BAG_DIR [TOPIC ...]

Record defaults to the robot's ROS domain 20. Stop it with Ctrl+C.
Playback defaults to localhost on ROS domain 21.
Set ROS_DOMAIN_ID or ROS_LOCALHOST_ONLY to override those defaults.

Without explicit topics, record and play use /joint_states,
/pelvis_imu_broadcaster/imu, /clock, /tf, and /tf_static.
EOF
}

case "${1:-}" in
    -h|--help)
        usage
        exit 0
        ;;
    record|info|play)
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac

if [ "$#" -lt 2 ] || [ -z "$2" ]; then
    usage >&2
    exit 2
fi

mode="$1"
bag_dir="$(realpath -m -- "$2")" || exit 1
shift 2

case "$mode" in
    record)
        if [ -e "$bag_dir" ] || [ -L "$bag_dir" ]; then
            printf 'Bag output already exists: %s\n' "$bag_dir" >&2
            exit 1
        fi
        ;;
    info|play)
        if [ ! -f "$bag_dir/metadata.yaml" ]; then
            printf 'Bag metadata not found: %s/metadata.yaml\n' "$bag_dir" >&2
            exit 1
        fi
        ;;
esac

if [ "$mode" = info ] && [ "$#" -ne 0 ]; then
    usage >&2
    exit 2
fi

topics=("$@")
if [ "${#topics[@]}" -eq 0 ]; then
    topics=(/joint_states /pelvis_imu_broadcaster/imu /clock /tf /tf_static)
fi
for topic in "${topics[@]}"; do
    if [[ ! "$topic" =~ ^/[a-zA-Z0-9_/]+$ ]]; then
        printf 'Expected an absolute ROS topic name: %s\n' "$topic" >&2
        exit 2
    fi
done

source /opt/ros/humble/setup.bash || exit 1
runtime_dir="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
workspace_setup="$runtime_dir/../ros2_ws/install/local_setup.bash"
if [ -f "$workspace_setup" ]; then
    source "$workspace_setup" || exit 1
fi

case "$mode" in
    record)
        export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-20}"
        export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}"
        mkdir -p -- "$(dirname "$bag_dir")" || exit 1
        exec ros2 bag record -s sqlite3 -o "$bag_dir" "${topics[@]}"
        ;;
    info)
        exec ros2 bag info "$bag_dir"
        ;;
    play)
        export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-21}"
        export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-1}"
        exec ros2 bag play "$bag_dir" --delay 1 --topics "${topics[@]}"
        ;;
esac
