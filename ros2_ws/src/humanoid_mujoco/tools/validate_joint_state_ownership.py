#!/usr/bin/env python3

"""Validate ROS 2 joint state ownership for the Asimov Mujoco stack.

This script checks that exactly one controller manager, one joint state
broadcaster, and one MuJoCo ros2_control node exist. It also validates
that the `/joint_states` and `/dynamic_joint_states` topics each have a
single publisher and that the publisher is `joint_state_broadcaster`.
"""

import subprocess
import sys


# Expected counts for critical ROS 2 nodes involved in joint state ownership
REQUIRED_NODE_COUNTS = {
    "/controller_manager": 1,
    "/joint_state_broadcaster": 1,
    "/mujoco_ros2_control_node": 1,
}


def run_command(command):
    """Run a command and return stdout, raising on nonzero exit status."""
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10.0,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(command)}\n"
            f"{result.stderr.strip()}"
        )

    return result.stdout


def get_node_list():
    """Return a list of active ROS 2 node names."""
    output = run_command(
        [
            "ros2",
            "node",
            "list",
        ]
    )

    return [
        line.strip()
        for line in output.splitlines()
        if line.strip()
    ]


def get_topic_info(topic):
    """Return verbose topic information for the given ROS 2 topic."""
    return run_command(
        [
            "ros2",
            "topic",
            "info",
            topic,
            "--verbose",
        ]
    )


def extract_publisher_count(text):
    """Parse the publisher count from `ros2 topic info --verbose` output."""
    for line in text.splitlines():
        line = line.strip()

        if line.startswith("Publisher count:"):
            return int(
                line.split(":", 1)[1].strip()
            )

    return None


def extract_publisher_nodes(text):
    """Collect publisher node names from the verbose topic info output."""
    nodes = []

    in_publisher = False

    for raw_line in text.splitlines():
        line = raw_line.strip()

        # Track the section between publisher and subscription entries.
        if line.startswith("Publisher count:"):
            in_publisher = True
            continue

        if line.startswith("Subscription count:"):
            in_publisher = False
            continue

        if in_publisher and line.startswith("Node name:"):
            nodes.append(
                line.split(":", 1)[1].strip()
            )

    return nodes


def main():
    """Run the joint state ownership validation and print a summary."""
    print("=" * 68)
    print(
        "LAYER 05-02.05 — JOINT STATE OWNERSHIP VALIDATION"
    )
    print("=" * 68)

    errors = []

    try:
        nodes = get_node_list()
    except Exception as exc:
        print(f"RESULT: FAIL — {exc}")
        return 1

    for node_name, expected_count in REQUIRED_NODE_COUNTS.items():
        actual_count = nodes.count(node_name)

        print(
            f"{node_name:<36}"
            f"{actual_count}"
        )

        if actual_count != expected_count:
            errors.append(
                f"{node_name}: expected "
                f"{expected_count}, got {actual_count}"
            )

    topics = [
        "/joint_states",
        "/dynamic_joint_states",
    ]

    for topic in topics:
        try:
            info = get_topic_info(topic)
        except Exception as exc:
            errors.append(
                f"{topic}: unable to query topic: {exc}"
            )
            continue

        publisher_count = extract_publisher_count(info)
        publisher_nodes = extract_publisher_nodes(info)

        print(
            f"{topic:<36}"
            f"publishers={publisher_count}"
        )

        print(
            f"{'':<36}"
            f"nodes={publisher_nodes}"
        )

        if publisher_count != 1:
            errors.append(
                f"{topic}: expected 1 publisher, "
                f"got {publisher_count}"
            )

        if publisher_nodes != [
            "joint_state_broadcaster"
        ]:
            errors.append(
                f"{topic}: unexpected publisher nodes: "
                f"{publisher_nodes}"
            )

    print("-" * 68)

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  FAIL: {error}")

        print("=" * 68)

        return 1

    print("ONE CONTROLLER MANAGER:              PASS")
    print("ONE JOINT STATE BROADCASTER:         PASS")
    print("ONE MUJOCO ROS2 CONTROL NODE:        PASS")
    print("ONE /joint_states PUBLISHER:         PASS")
    print("ONE /dynamic_joint_states PUBLISHER: PASS")
    print("PUBLISHER OWNERSHIP:                 PASS")
    print("RESULT: PASS")
    print("=" * 68)

    return 0


if __name__ == "__main__":
    sys.exit(main())
