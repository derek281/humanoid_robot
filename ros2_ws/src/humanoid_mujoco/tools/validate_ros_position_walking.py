#!/usr/bin/env python3
"""Run the qualified forward step pair through the local MuJoCo ROS safety gate."""

import json
import sys
import time

import mujoco
import numpy as np
import rclpy
import yaml
from action_msgs.msg import GoalStatus
from builtin_interfaces.msg import Duration
from control_msgs.action import FollowJointTrajectory
from controller_manager_msgs.srv import ListHardwareComponents
from lifecycle_msgs.msg import State
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from trajectory_msgs.msg import JointTrajectoryPoint

from validate_position_walking import (
    CONTROLLER,
    GAITS,
    MODEL,
    ROS_JOINT_CONTRACT,
    plan_cycle,
    position_margin_conflicts,
    run_walking,
)


def spin_until(node, condition, timeout_sec):
    deadline = time.monotonic() + timeout_sec
    while rclpy.ok() and time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.05)
        if condition():
            return True
    return False


def read_simulation_state(node):
    odom_topic = "/simulator/floating_base_state"
    joint_topic = "/joint_states"
    gate_topic = "/humanoid/safety/position_trajectory_gate_status"
    messages = {}
    subscriptions = [
        node.create_subscription(message_type, topic, lambda msg, key=topic: messages.update({key: msg}), 10)
        for topic, message_type in ((odom_topic, Odometry), (joint_topic, JointState), (gate_topic, String))
    ]
    try:
        if not spin_until(node, lambda: len(messages) == len(subscriptions), 5):
            raise RuntimeError("Waiting for MuJoCo odometry, joint state, and trajectory safety gate status")
        if not all(node.count_publishers(topic) == 1 for topic in messages):
            raise RuntimeError("Walking qualification requires one publisher for each simulation input")
        gate = json.loads(messages[gate_topic].data)
        if gate.get("safety_profile") != "simulation" or not gate.get("effective_authorization"):
            raise RuntimeError(f"Simulation safety gate is unavailable: {gate.get('joint_limit_reason')}")
        if gate.get("active_goal"):
            raise RuntimeError("Another trajectory is already active")
        pose = messages[odom_topic].pose.pose
        p, q = pose.position, pose.orientation
        base = np.array([p.x, p.y, p.z, q.w, q.x, q.y, q.z])
        joint_state = messages[joint_topic]
        return base, dict(zip(joint_state.name, joint_state.position))
    finally:
        for subscription in subscriptions:
            node.destroy_subscription(subscription)


def verify_hardware(node, names):
    client = node.create_client(ListHardwareComponents, "/controller_manager/list_hardware_components")
    if not spin_until(node, client.service_is_ready, 5):
        raise RuntimeError("MuJoCo controller manager is unavailable")
    future = client.call_async(ListHardwareComponents.Request())
    if not spin_until(node, future.done, 5):
        raise RuntimeError("Controller manager hardware inventory timed out")
    components = future.result().component
    if len(components) != 1 or components[0].class_type != "mujoco_ros2_control/MujocoSystemInterface":
        raise RuntimeError("Walking qualification requires an isolated MuJoCo controller manager")
    component = components[0]
    claimed = {interface.name for interface in component.command_interfaces if interface.is_claimed}
    if component.state.id != State.PRIMARY_STATE_ACTIVE or claimed != {f"{name}/position" for name in names}:
        raise RuntimeError("MuJoCo must have all 23 position interfaces claimed")


def execute_forward(node):
    if not run_walking("forward", 1, require_ros_margin=True)["qualified"]:
        raise RuntimeError("Forward walking failed the standalone MuJoCo preflight")

    model = mujoco.MjModel.from_xml_path(str(MODEL))
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, model.key("standing").id)
    names = yaml.safe_load(CONTROLLER.read_text())["/**/position_trajectory_controller"]["ros__parameters"]["joints"]
    limits = {
        joint["joint_name"]: joint["position_limit"]
        for joint in json.loads(ROS_JOINT_CONTRACT.read_text())["joints"]
    }
    actuator_ids = np.array([model.actuator(f"motor_{name}").id for name in names])
    joint_addresses = model.jnt_qposadr[model.actuator_trnid[actuator_ids, 0]]
    ankles = [model.body(f"{side}_ankle_roll_link").id for side in ("left", "right")]
    verify_hardware(node, names)
    base, joints = read_simulation_state(node)
    measured_positions = np.array([joints[name] for name in names])
    if not np.isfinite(base).all() or not np.isfinite(measured_positions).all():
        raise RuntimeError("MuJoCo starting pose is invalid")
    if np.max(np.abs(measured_positions - data.qpos[joint_addresses])) > 0.02 or base[2] < 0.60:
        raise RuntimeError("Walking qualification requires a fresh MuJoCo standing pose")
    data.qpos[:7] = base
    data.qpos[joint_addresses] = measured_positions
    mujoco.mj_kinematics(model, data)
    initial_ankles = data.xpos[ankles, :2].copy()
    times, positions, _ = plan_cycle(
        model, data.qpos.copy(), names, actuator_ids, ankles, np.array([1, 0]), GAITS["forward"], limits,
    )
    conflicts = position_margin_conflicts(names, positions.min(axis=0), positions.max(axis=0), limits)
    if conflicts:
        raise RuntimeError(f"Planned positions enter the ROS joint-limit warning margin: {conflicts}")
    client = ActionClient(node, FollowJointTrajectory, "/humanoid/control/follow_joint_trajectory")
    if not spin_until(node, client.server_is_ready, 5):
        raise RuntimeError("Public position trajectory safety gate is unavailable")

    verify_hardware(node, names)
    current_base, current_joints = read_simulation_state(node)
    if (
        np.linalg.norm(current_base - base) > 0.01
        or np.max(np.abs([current_joints[name] - joints[name] for name in names])) > 0.01
    ):
        raise RuntimeError("Measured starting pose changed during planning")
    goal = FollowJointTrajectory.Goal()
    goal.trajectory.joint_names = names
    for timestamp, position in zip(times, positions):
        sec, nanosec = divmod(round(timestamp * 1e9), 10**9)
        goal.trajectory.points.append(JointTrajectoryPoint(
            positions=position.tolist(),
            time_from_start=Duration(sec=sec, nanosec=nanosec),
        ))
    response = client.send_goal_async(goal)
    if not spin_until(node, response.done, 5) or not response.result().accepted:
        raise RuntimeError("Public walking trajectory was not accepted")
    handle = response.result()
    result = handle.get_result_async()
    try:
        if not spin_until(node, result.done, 30):
            raise RuntimeError("Walking trajectory result timed out")
    finally:
        if not result.done() and rclpy.ok():
            cancel = handle.cancel_goal_async()
            spin_until(node, cancel.done, 5)
    response = result.result()
    if response.status != GoalStatus.STATUS_SUCCEEDED or response.result.error_code != 0:
        raise RuntimeError(f"Walking trajectory ended with status {response.status}: {response.result.error_string}")
    final_base, final_joints = read_simulation_state(node)
    displacement = final_base[:2] - current_base[:2]
    data.qpos[:7] = final_base
    data.qpos[joint_addresses] = [final_joints[name] for name in names]
    mujoco.mj_kinematics(model, data)
    ankle_displacement = data.xpos[ankles, :2] - initial_ankles
    if (
        not np.isfinite(displacement).all() or not np.isfinite(ankle_displacement).all()
        or displacement[0] <= 0.012 or abs(displacement[1]) >= displacement[0]
        or np.any(ankle_displacement[:, 0] <= 0.012)
    ):
        raise RuntimeError("The pelvis and both feet must advance in the requested direction")
    print(json.dumps({
        "direction": "forward",
        "status": "passed",
        "pelvis_displacement_xy_m": displacement.tolist(),
        "ankle_displacement_xy_m": ankle_displacement.tolist(),
    }))


def main():
    rclpy.init()
    node = rclpy.create_node("validate_ros_position_walking")
    try:
        execute_forward(node)
    except (RuntimeError, ValueError, KeyError) as error:
        print(f"Walking qualification failed: {error}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
