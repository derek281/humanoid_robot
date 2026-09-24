#!/usr/bin/env python3

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

import yaml

import rclpy
from rclpy.executors import ExternalShutdownException

from rclpy.action import ActionClient
from rclpy.node import Node
from action_msgs.msg import GoalStatus
from std_msgs.msg import String

from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import (
    JointTrajectory,
    JointTrajectoryPoint,
)

from humanoid_motion_interfaces.srv import (
    StartAction,
    StopAction,
)

from humanoid_motion_library.friction_compensation import (
    FrictionCompensationConfig,
    compensate_position_velocity_only,
)




COMMAND_JOINTS = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    "waist_yaw_joint",

    "neck_yaw_joint",
    "neck_pitch_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
]


class ActionExecutor(Node):

    def __init__(self):

        super().__init__(
            "motion_action_executor"
        )

        self.declare_parameter(
            "database_path",
            "/home/member1/robot_project/"
            "humanoid_robot/data/motion_library.db",
        )

        self.declare_parameter(
            "public_action",
            "/humanoid/control/follow_joint_trajectory",
        )

        self._database_path = str(
            self.get_parameter(
                "database_path"
            ).value
        )

        self._public_action = str(
            self.get_parameter(
                "public_action"
            ).value
        )

        # Layer 09-07.07.07C:
        # low-speed friction compensation.
        #
        # Disabled by default. With bias_max_rad=0.0 this path
        # cannot modify trajectory positions.
        self.declare_parameter(
            "friction_compensation_config_path",
            (
                "/home/member1/robot_project/"
                "humanoid_robot/ros2_ws/src/"
                "humanoid_motion_library/config/"
                "friction_compensation.yaml"
            ),
        )

        self.declare_parameter(
            "friction_compensation_enabled",
            False,
        )

        self.declare_parameter(
            "friction_compensation_joint",
            "left_elbow_joint",
        )

        self.declare_parameter(
            "friction_compensation_bias_max_rad",
            0.0,
        )

        self.declare_parameter(
            "friction_compensation_velocity_scale_rad_s",
            0.01,
        )

        self.declare_parameter(
            "friction_compensation_velocity_deadband_rad_s",
            0.0005,
        )

        self._friction_compensation_joint = str(
            self.get_parameter(
                "friction_compensation_joint"
            ).value
        )

        self._friction_compensation_config = (
            FrictionCompensationConfig(
                enabled=bool(
                    self.get_parameter(
                        "friction_compensation_enabled"
                    ).value
                ),
                bias_max_rad=float(
                    self.get_parameter(
                        "friction_compensation_bias_max_rad"
                    ).value
                ),
                velocity_scale_rad_s=float(
                    self.get_parameter(
                        "friction_compensation_velocity_scale_rad_s"
                    ).value
                ),
                velocity_deadband_rad_s=float(
                    self.get_parameter(
                        "friction_compensation_velocity_deadband_rad_s"
                    ).value
                ),
                position_deadband_rad=0.0005,
            )
        )

        self._load_friction_compensation_config()

        self._lock = threading.RLock()

        self._goal_handle = None

        # Action execution state.
        #
        # IDLE
        #   No trajectory is being submitted/executed.
        #
        # SUBMITTING
        #   send_goal_async() has been called but the
        #   FollowJointTrajectory goal handle is not available yet.
        #
        # RUNNING
        #   The public trajectory goal has been accepted.
        #
        # CANCELING
        #   STOP has been accepted and cancellation is in progress.
        self._execution_state = "IDLE"

        # True while waiting for the asynchronous goal response.
        self._submission_pending = False

        # STOP may arrive before _goal_handle exists.
        # Remember it here and apply it immediately after the
        # trajectory goal is accepted.
        self._pending_cancel = False

        self._active_request_id = None
        self._active_action_id = None
        self._active_action_name = None
        self._active_source = None

        self._sequence = 0

        self._state_pub = self.create_publisher(
            String,
            "/humanoid/motion/action/state",
            10,
        )

        self._client = ActionClient(
            self,
            FollowJointTrajectory,
            self._public_action,
        )

        self.create_service(
            StartAction,
            "/humanoid/motion/action/start",
            self._start_action,
        )

        self.create_service(
            StopAction,
            "/humanoid/motion/action/stop",
            self._stop_action,
        )

        self.get_logger().info(
            "NanoPC motion action executor started"
        )

        self.get_logger().info(
            f"database={self._database_path}"
        )

        self.get_logger().info(
            f"public_action={self._public_action}"
        )


    def _publish_state(
        self,
        *,
        stage,
        reason="",
        active=False,
        accepted=True,
    ):

        self._sequence += 1

        msg = String()

        msg.data = json.dumps(
            {
                "schema_version":
                    "humanoid.motion-action-state.v1",

                "sequence":
                    self._sequence,

                "request_id":
                    self._active_request_id,

                "source":
                    self._active_source,

                "action_id":
                    self._active_action_id,

                "action_name":
                    self._active_action_name,

                "stage":
                    stage,

                "accepted":
                    bool(accepted),

                "active":
                    bool(active),

                "reason":
                    str(reason),

                "controller":
                    "position_trajectory_controller",

                "public_action":
                    self._public_action,

                "database_path":
                    self._database_path,
            },
            separators=(",", ":"),
        )

        self._state_pub.publish(msg)


    def _connect_db(self):

        db = sqlite3.connect(
            self._database_path,
            timeout=5.0,
        )

        db.row_factory = sqlite3.Row

        db.execute(
            "PRAGMA foreign_keys=ON"
        )

        return db


    def _load_action(
        self,
        action_id: int,
    ):

        with self._connect_db() as db:

            action = db.execute(
                """
                SELECT *
                FROM actions
                WHERE id=?
                """,
                (
                    action_id,
                ),
            ).fetchone()

            if action is None:
                raise ValueError(
                    f"action {action_id} not found"
                )

            initial_rows = db.execute(
                """
                SELECT
                    id,
                    name,
                    transition_duration_sec,
                    joint_names_json,
                    positions_json
                FROM poses
                WHERE is_initial = 1
                """
            ).fetchall()

            if len(initial_rows) != 1:
                raise ValueError(
                    "motion library must contain exactly "
                    f"one initial pose; found {len(initial_rows)}"
                )

            initial_row = initial_rows[0]

            steps = db.execute(
                """
                SELECT
                    s.sequence,
                    s.pose_id,
                    s.transition_duration_sec,
                    p.name AS pose_name,
                    p.joint_names_json,
                    p.positions_json

                FROM action_steps s

                JOIN poses p
                    ON p.id=s.pose_id

                WHERE s.action_id=?

                ORDER BY s.sequence
                """,
                (
                    action_id,
                ),
            ).fetchall()

        if not steps:
            raise ValueError(
                f"action '{action['name']}' has no configured steps"
            )

        result_steps = []

        initial_names = json.loads(
            initial_row["joint_names_json"]
        )

        initial_positions = json.loads(
            initial_row["positions_json"]
        )

        if initial_names != COMMAND_JOINTS:
            raise ValueError(
                "canonical initial pose does not match "
                "23-joint command order"
            )

        if len(initial_positions) != 23:
            raise ValueError(
                "canonical initial pose does not contain "
                "23 positions"
            )

        initial_duration = float(
            initial_row["transition_duration_sec"]
        )

        if initial_duration <= 0.0:
            raise ValueError(
                "canonical initial pose has invalid duration"
            )

        result_steps.append(
            {
                "sequence": 0,
                "pose_id": int(
                    initial_row["id"]
                ),
                "pose_name": str(
                    initial_row["name"]
                ),
                "positions": [
                    float(v)
                    for v in initial_positions
                ],
                "duration": initial_duration,
                "implicit_initial_pose": True,
            }
        )

        for row in steps:

            names = json.loads(
                row["joint_names_json"]
            )

            positions = json.loads(
                row["positions_json"]
            )

            if names != COMMAND_JOINTS:
                raise ValueError(
                    f"pose '{row['pose_name']}' "
                    "does not match canonical "
                    "23-joint order"
                )

            if len(positions) != 23:
                raise ValueError(
                    f"pose '{row['pose_name']}' "
                    "does not contain 23 positions"
                )

            duration = float(
                row["transition_duration_sec"]
            )

            if duration <= 0.0:
                raise ValueError(
                    f"pose '{row['pose_name']}' "
                    "has invalid duration"
                )

            result_steps.append(
                {
                    "sequence":
                        int(row["sequence"]),

                    "pose_id":
                        int(row["pose_id"]),

                    "pose_name":
                        str(row["pose_name"]),

                    "positions":
                        [
                            float(v)
                            for v
                            in positions
                        ],

                    "duration":
                        duration,

                    "implicit_initial_pose":
                        False,
                }
            )

        return (
            dict(action),
            result_steps,
        )


    def _load_friction_compensation_config(
        self,
    ):

        config_path = str(
            self.get_parameter(
                "friction_compensation_config_path"
            ).value
        )

        path = Path(
            config_path
        )

        if not path.is_file():
            raise ValueError(
                "friction compensation config "
                f"does not exist: {config_path}"
            )

        with path.open(
            "r",
            encoding="utf-8",
        ) as stream:
            data = yaml.safe_load(
                stream
            )

        if not isinstance(data, dict):
            raise ValueError(
                "friction compensation config "
                "must be a mapping"
            )

        if (
            data.get("schema")
            !=
            "humanoid.friction-compensation.v1"
        ):
            raise ValueError(
                "invalid friction compensation schema"
            )

        global_enabled = bool(
            data.get(
                "enabled",
                False,
            )
        )

        defaults = data.get(
            "defaults",
            {},
        )

        joints = data.get(
            "joints",
            {},
        )

        if not isinstance(joints, dict):
            raise ValueError(
                "friction compensation joints "
                "must be a mapping"
            )

        missing = [
            name
            for name in COMMAND_JOINTS
            if name not in joints
        ]

        extra = [
            name
            for name in joints
            if name not in COMMAND_JOINTS
        ]

        if missing:
            raise ValueError(
                "friction compensation config "
                f"missing joints: {missing}"
            )

        if extra:
            raise ValueError(
                "friction compensation config "
                f"contains unexpected joints: {extra}"
            )

        configs = {}

        for joint_name in COMMAND_JOINTS:

            joint_cfg = joints[
                joint_name
            ]

            if not isinstance(
                joint_cfg,
                dict,
            ):
                raise ValueError(
                    f"invalid config for {joint_name}"
                )

            joint_enabled = bool(
                joint_cfg.get(
                    "enabled",
                    defaults.get(
                        "enabled",
                        False,
                    ),
                )
            )

            configs[joint_name] = (
                FrictionCompensationConfig(
                    enabled=(
                        global_enabled
                        and
                        joint_enabled
                    ),
                    bias_max_rad=float(
                        joint_cfg.get(
                            "bias_max_rad",
                            defaults.get(
                                "bias_max_rad",
                                0.0,
                            ),
                        )
                    ),
                    velocity_scale_rad_s=float(
                        joint_cfg.get(
                            "velocity_scale_rad_s",
                            defaults.get(
                                "velocity_scale_rad_s",
                                0.01,
                            ),
                        )
                    ),
                    velocity_deadband_rad_s=float(
                        joint_cfg.get(
                            "velocity_deadband_rad_s",
                            defaults.get(
                                "velocity_deadband_rad_s",
                                0.0005,
                            ),
                        )
                    ),
                    position_deadband_rad=float(
                        joint_cfg.get(
                            "position_deadband_rad",
                            defaults.get(
                                "position_deadband_rad",
                                0.0005,
                            ),
                        )
                    ),
                )
            )

        self._friction_compensation_configs = (
            configs
        )

        enabled_joints = [
            name
            for name, cfg
            in configs.items()
            if cfg.enabled
        ]

        self.get_logger().info(
            "friction compensation config loaded: "
            f"joint_count={len(configs)} "
            f"global_enabled={global_enabled} "
            f"enabled_joint_count="
            f"{len(enabled_joints)}"
        )


    def _build_trajectory(
        self,
        steps,
    ):

        trajectory = JointTrajectory()

        trajectory.joint_names = list(
            COMMAND_JOINTS
        )

        cumulative = 0.0

        previous_positions = None

        for step_index, step in enumerate(steps):

            duration = float(
                step["duration"]
            )

            cumulative += duration

            original_positions = list(
                step["positions"]
            )

            output_positions = list(
                original_positions
            )

            # The first point is intentionally left
            # uncompensated because no previous trajectory
            # point exists from which to calculate dq_des.
            if previous_positions is not None:

                for joint_index, joint_name in enumerate(
                    COMMAND_JOINTS
                ):

                    dq_des_rad_s = (
                        (
                            original_positions[
                                joint_index
                            ]
                            -
                            previous_positions[
                                joint_index
                            ]
                        )
                        /
                        duration
                    )

                    config = (
                        self._friction_compensation_configs[
                            joint_name
                        ]
                    )

                    result = (
                        compensate_position_velocity_only(
                            q_des_rad=(
                                original_positions[
                                    joint_index
                                ]
                            ),
                            dq_des_rad_s=(
                                dq_des_rad_s
                            ),
                            config=config,
                        )
                    )

                    output_positions[
                        joint_index
                    ] = (
                        result.q_compensated_rad
                    )

            point = JointTrajectoryPoint()

            point.positions = (
                output_positions
            )

            seconds = int(
                cumulative
            )

            nanoseconds = int(
                round(
                    (
                        cumulative
                        -
                        seconds
                    )
                    *
                    1_000_000_000
                )
            )

            if nanoseconds >= 1_000_000_000:
                seconds += 1
                nanoseconds -= 1_000_000_000

            point.time_from_start.sec = (
                seconds
            )

            point.time_from_start.nanosec = (
                nanoseconds
            )

            trajectory.points.append(
                point
            )

            # Always use original database positions for
            # calculating the next segment velocity.
            # Never accumulate friction bias.
            previous_positions = (
                original_positions
            )

        return trajectory


    def _start_action(
        self,
        request,
        response,
    ):

        with self._lock:

            if (
                self._goal_handle is not None
                or self._submission_pending
            ):

                response.accepted = False
                response.request_id = ""
                response.reason = (
                    "another action is already active"
                )

                return response

            try:

                action, steps = (
                    self._load_action(
                        int(
                            request.action_id
                        )
                    )
                )

                trajectory = (
                    self._build_trajectory(
                        steps
                    )
                )

            except Exception as exc:

                response.accepted = False
                response.request_id = ""
                response.reason = str(exc)

                return response

            if not self._client.wait_for_server(
                timeout_sec=2.0
            ):

                response.accepted = False
                response.request_id = ""
                response.reason = (
                    "public trajectory action "
                    "server unavailable"
                )

                return response

            request_id = (
                uuid.uuid4().hex
            )

            goal = (
                FollowJointTrajectory.Goal()
            )

            goal.trajectory = (
                trajectory
            )

            self._active_request_id = request_id

            self._active_action_id = int(
                request.action_id
            )

            self._active_action_name = str(
                action["name"]
            )

            self._active_source = (
                str(request.source)
                if request.source
                else "UNKNOWN"
            )

            self._publish_state(
                stage="VALIDATED",
                reason=(
                    f"loaded {len(steps)} pose steps "
                    "from NanoPC database"
                ),
                active=False,
                accepted=True,
            )

            self._execution_state = "SUBMITTING"
            self._submission_pending = True
            self._pending_cancel = False

            self._publish_state(
                stage="SUBMITTING",
                reason=(
                    f"submitting one trajectory "
                    f"with {len(steps)} poses"
                ),
                active=True,
                accepted=True,
            )

            self.get_logger().info(
                "START "
                f"request_id={request_id} "
                f"source={request.source} "
                f"action_id={request.action_id} "
                f"name={action['name']} "
                f"steps={len(steps)}"
            )

            future = (
                self._client.send_goal_async(
                    goal
                )
            )

            future.add_done_callback(
                self._goal_response_callback
            )

            response.accepted = True
            response.request_id = request_id
            response.reason = (
                "action accepted for submission"
            )

            return response


    def _goal_response_callback(
        self,
        future,
    ):

        try:

            goal_handle = (
                future.result()
            )

        except Exception as exc:

            self.get_logger().error(
                "goal submission failed: "
                + str(exc)
            )

            self._clear_active()

            return

        if not goal_handle.accepted:

            self._submission_pending = False
            self._execution_state = "IDLE"

            self.get_logger().error(
                "trajectory goal rejected by "
                "joint-limit safety gate"
            )

            self._publish_state(
                stage="REJECTED",
                reason=(
                    "trajectory goal rejected by "
                    "joint-limit safety gate"
                ),
                active=False,
                accepted=False,
            )

            self._clear_active()

            return

        self._goal_handle = (
            goal_handle
        )

        self.get_logger().info(
            "trajectory goal accepted by "
            "joint-limit safety gate"
        )

        self._submission_pending = False

        if self._pending_cancel:
            self._pending_cancel = False
            self._execution_state = "CANCELING"

            self._publish_state(
                stage="CANCELING",
                accepted=True,
                active=True,
                reason=(
                    "pending STOP applied immediately "
                    "after trajectory goal acceptance"
                ),
            )

            # The goal handle now exists, so the previously
            # requested STOP can finally be forwarded.
            self._goal_handle.cancel_goal_async()

        else:
            self._execution_state = "RUNNING"

            self._publish_state(
                stage="RUNNING",
                reason=(
                    "trajectory accepted by "
                    "joint-limit safety gate"
                ),
                active=True,
                accepted=True,
            )

        result_future = (
            goal_handle.get_result_async()
        )

        result_future.add_done_callback(
            self._result_callback
        )


    def _result_callback(
        self,
        future,
    ):

        try:

            wrapped = future.result()

            status = wrapped.status
            result = wrapped.result

            error_code = int(
                result.error_code
            )

            error_string = str(
                result.error_string
            )

            if status == GoalStatus.STATUS_SUCCEEDED:

                stage = "SUCCEEDED"
                accepted = True

                reason = (
                    "trajectory completed successfully; "
                    f"error_code={error_code}; "
                    f"error_string={error_string!r}"
                )

            elif status == GoalStatus.STATUS_CANCELED:

                stage = "CANCELED"
                accepted = True

                reason = (
                    "trajectory canceled; "
                    f"error_code={error_code}; "
                    f"error_string={error_string!r}"
                )

            elif status == GoalStatus.STATUS_ABORTED:

                stage = "ABORTED"
                accepted = False

                reason = (
                    "controller aborted trajectory; "
                    f"error_code={error_code}; "
                    f"error_string={error_string!r}"
                )

            else:

                stage = "FAILED"
                accepted = False

                reason = (
                    f"unexpected action status={status}; "
                    f"error_code={error_code}; "
                    f"error_string={error_string!r}"
                )

            self.get_logger().info(
                "trajectory finished "
                f"stage={stage} "
                f"status={status} "
                f"error_code={error_code} "
                f"error_string={error_string!r}"
            )

            self._publish_state(
                stage=stage,
                reason=reason,
                active=False,
                accepted=accepted,
            )

        except Exception as exc:

            self.get_logger().error(
                "trajectory result processing failed: "
                + repr(exc)
            )

            self._publish_state(
                stage="FAILED",
                reason=(
                    "trajectory result processing failed: "
                    + repr(exc)
                ),
                active=False,
                accepted=False,
            )

        finally:

            self._clear_active()


    def _stop_action(
        self,
        request,
        response,
    ):

        with self._lock:

            if self._goal_handle is None:
                if self._submission_pending:
                    self._pending_cancel = True
                    self._execution_state = "CANCELING"

                    self._publish_state(
                        stage="CANCELING",
                        accepted=True,
                        active=True,
                        reason=(
                            f"STOP requested by "
                            f"{request.source} while "
                            "trajectory submission is pending"
                        ),
                    )

                    response.accepted = True
                    response.reason = (
                        "STOP accepted while trajectory "
                        "submission is pending"
                    )

                    return response


                response.accepted = False
                response.reason = (
                    "no active trajectory goal"
                )

                return response

            self.get_logger().warning(
                "STOP requested "
                f"source={request.source}"
            )

            self._execution_state = "CANCELING"

            self._publish_state(
                stage="CANCELING",
                reason=(
                    "STOP requested by "
                    + str(request.source)
                ),
                active=True,
                accepted=True,
            )

            cancel_future = (
                self._goal_handle.cancel_goal_async()
            )

            cancel_future.add_done_callback(
                self._cancel_callback
            )

            response.accepted = True
            response.reason = (
                "cancel requested"
            )

            return response


    def _cancel_callback(
        self,
        future,
    ):

        try:

            response = (
                future.result()
            )

            self.get_logger().info(
                "cancel response "
                f"goals_canceling="
                f"{len(response.goals_canceling)}"
            )

        except Exception as exc:

            self.get_logger().error(
                "cancel request failed: "
                + str(exc)
            )


    def _clear_active(self):

        with self._lock:

            self._goal_handle = None
            self._execution_state = "IDLE"
            self._submission_pending = False
            self._pending_cancel = False
            self._active_request_id = None
            self._active_action_id = None
            self._active_action_name = None
            self._active_source = None


def main(args=None):

    rclpy.init(
        args=args
    )

    node = ActionExecutor()

    try:

        try:
            rclpy.spin(
            node
            )
        except (KeyboardInterrupt, ExternalShutdownException):
            pass
    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
