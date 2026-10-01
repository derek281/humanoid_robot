#!/usr/bin/env python3

import asyncio
import json
import math
import time
import threading

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.task import Future

from action_msgs.msg import GoalStatus

from control_msgs.action import (
    FollowJointTrajectory,
)

from rclpy.action import (
    ActionClient,
    ActionServer,
    CancelResponse,
    GoalResponse,
)

from rclpy.callback_groups import (
    ReentrantCallbackGroup,
)

from rclpy.executors import (
    MultiThreadedExecutor,
)

from rclpy.node import Node

from std_msgs.msg import String
from std_srvs.srv import SetBool


CANONICAL_JOINTS = [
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


class PositionTrajectorySafetyGate(Node):

    def __init__(self):

        super().__init__(
            "position_trajectory_safety_gate_node"
        )

        self._callback_group = (
            ReentrantCallbackGroup()
        )

        self.declare_parameter(
            "public_action_name",
            "/humanoid/control/"
            "follow_joint_trajectory",
        )

        self.declare_parameter(
            "controller_action_name",
            "/position_trajectory_controller/"
            "follow_joint_trajectory",
        )

        self.declare_parameter(
            "status_topic",
            "/humanoid/safety/"
            "position_trajectory_gate_status",
        )

        self.declare_parameter(
            "authorization_service",
            "/humanoid/safety/"
            "set_position_command_authorization",
        )

        self.declare_parameter(
            "safety_profile",
            "simulation",
        )

        self.declare_parameter(
            "controller_wait_timeout_sec",
            2.0,
        )

        self.declare_parameter(
            "require_exact_joint_order",
            True,
        )

        # Joint-position limit status is intentionally the ONLY
        # ROS safety-state input used for motor trajectory gating.
        #
        # E-stop:
        #   physical actuator-power cut; observation only here.
        #
        # Fall:
        #   observation only; not trusted for motor authorization.
        #
        # Thermal:
        #   dashboard observation/manual power-off only.
        #
        # Power / effort / shutdown:
        #   not motor trajectory authorization inputs.
        self.declare_parameter(
            "joint_limit_status_topic",
            "/humanoid/safety/joint_limit_status",
        )

        self.declare_parameter(
            "joint_limit_status_timeout_sec",
            1.0,
        )

        self._public_action_name = str(
            self.get_parameter(
                "public_action_name"
            ).value
        )

        self._controller_action_name = str(
            self.get_parameter(
                "controller_action_name"
            ).value
        )

        self._status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self._authorization_service_name = str(
            self.get_parameter(
                "authorization_service"
            ).value
        )

        self._safety_profile = str(
            self.get_parameter(
                "safety_profile"
            ).value
        ).strip().lower()

        self._controller_wait_timeout_sec = float(
            self.get_parameter(
                "controller_wait_timeout_sec"
            ).value
        )

        self._require_exact_joint_order = bool(
            self.get_parameter(
                "require_exact_joint_order"
            ).value
        )

        self._joint_limit_status_topic = str(
            self.get_parameter(
                "joint_limit_status_topic"
            ).value
        )

        self._joint_limit_status_timeout_sec = float(
            self.get_parameter(
                "joint_limit_status_timeout_sec"
            ).value
        )

        if self._safety_profile not in (
            "simulation",
            "production",
        ):
            raise RuntimeError(
                "safety_profile must be "
                "'simulation' or 'production'"
            )

        self.declare_parameter(
            "command_authorized_on_startup",
            True,
        )

        self._command_authorized = bool(
            self.get_parameter(
                "command_authorized_on_startup"
            ).value
        )

        # Fail closed until a valid, fresh joint-limit status
        # explicitly reports OK.
        self._joint_limit_ok = False
        self._joint_limit_reason = (
            "NO_JOINT_LIMIT_STATUS"
        )
        self._joint_limit_receive_monotonic = None
        self._joint_limit_message_count = 0

        self._active_goal = False

        self._last_decision = (
            "STARTUP_DISARMED"
        )

        self._start_monotonic = (
            time.monotonic()
        )

        # Keep a single timer alive for the node lifetime. Destroying a timer
        # after every action poll races the multithreaded executor wait set.
        self._sleep_lock = threading.Lock()
        self._sleep_waiters = []
        self._poll_clock = Clock(clock_type=ClockType.STEADY_TIME)
        self._sleep_timer = self.create_timer(
            0.01, self._wake_sleepers, clock=self._poll_clock,
        )

        self._status_publisher = (
            self.create_publisher(
                String,
                self._status_topic,
                10,
            )
        )

        self._authorization_service = (
            self.create_service(
                SetBool,
                self._authorization_service_name,
                self._on_set_authorization,
                callback_group=
                    self._callback_group,
            )
        )

        self._joint_limit_subscription = (
            self.create_subscription(
                String,
                self._joint_limit_status_topic,
                self._on_joint_limit_status,
                10,
                callback_group=
                    self._callback_group,
            )
        )

        self._controller_client = (
            ActionClient(
                self,
                FollowJointTrajectory,
                self._controller_action_name,
                callback_group=
                    self._callback_group,
            )
        )

        self._action_server = (
            ActionServer(
                self,
                FollowJointTrajectory,
                self._public_action_name,
                execute_callback=
                    self._execute_callback,
                goal_callback=
                    self._goal_callback,
                cancel_callback=
                    self._cancel_callback,
                callback_group=
                    self._callback_group,
            )
        )

        self._status_timer = self.create_timer(
            0.5,
            self._publish_status,
            callback_group=self._callback_group,
            clock=self._poll_clock,
        )

        self.get_logger().info(
            "Position trajectory safety gate ready."
        )

        self.get_logger().info(
            "PUBLIC action: "
            + self._public_action_name
        )

        self.get_logger().info(
            "JTC action: "
            + self._controller_action_name
        )

        self.get_logger().warning(
            "Command authorization starts DISABLED."
        )

    def _on_joint_limit_status(
        self,
        message,
    ):

        import json

        self._joint_limit_message_count += 1

        self._joint_limit_receive_monotonic = (
            time.monotonic()
        )

        try:
            payload = json.loads(
                message.data
            )

            limit_status = int(
                payload.get(
                    "limit_status",
                    0,
                )
            )

            contract_valid = bool(
                payload.get(
                    "contract_valid",
                    False,
                )
            )

            warning_count = int(
                payload.get(
                    "warning_joint_count",
                    0,
                )
            )

            violation_count = int(
                payload.get(
                    "violation_joint_count",
                    0,
                )
            )

            # ONLY exact OK passes.
            #
            # UNKNOWN / WARNING / VIOLATION / INVALID all
            # fail closed.
            self._joint_limit_ok = (
                contract_valid
                and
                limit_status == 1
                and
                warning_count == 0
                and
                violation_count == 0
            )

            if self._joint_limit_ok:
                self._joint_limit_reason = (
                    "JOINT_LIMIT_OK"
                )
            else:
                self._joint_limit_reason = (
                    "JOINT_LIMIT_NOT_OK: "
                    + str(payload.get("status_message", "No detail provided"))
                )
                details = payload.get("warning_joints", []) + payload.get("violation_joints", [])
                for joint in details:
                    if not isinstance(joint, dict):
                        continue
                    self._joint_limit_reason += (
                        f"; {joint.get('joint_name', 'unknown')}"
                        f" position={joint.get('position_rad')} rad"
                        f" limits=[{joint.get('lower_rad')}, {joint.get('upper_rad')}]"
                        f" {joint.get('classification', '')}"
                    )

        except (
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ):

            self._joint_limit_ok = False

            self._joint_limit_reason = (
                "JOINT_LIMIT_STATUS_INVALID"
            )


        # Layer 09-07 position-command policy:
        #
        # command_authorized remains TRUE during normal runtime.
        # Joint-limit status itself is the dynamic software interlock.
        #
        # Therefore a temporary joint-limit fault must NOT latch
        # command authorization OFF. effective_authorization becomes
        # false while joint_limit_ok is false and automatically
        # recovers when joint_limit_ok returns true.
        if not self._joint_limit_ok:

            self._last_decision = (
                "JOINT_LIMIT_NOT_OK"
            )

        else:

            self._last_decision = (
                "AUTHORIZED_JOINT_LIMIT_OK"
            )


    def _joint_limit_gate_ok(
        self,
    ):

        if (
            self._joint_limit_receive_monotonic
            is None
        ):
            return (
                False,
                "NO_JOINT_LIMIT_STATUS",
            )

        age_sec = (
            time.monotonic()
            -
            self._joint_limit_receive_monotonic
        )

        if (
            age_sec
            >
            self._joint_limit_status_timeout_sec
        ):
            return (
                False,
                "JOINT_LIMIT_STATUS_STALE",
            )

        if not self._joint_limit_ok:
            return (
                False,
                self._joint_limit_reason,
            )

        return (
            True,
            "JOINT_LIMIT_OK",
        )


    def _effective_authorization(
        self,
    ):

        joint_ok, _ = (
            self._joint_limit_gate_ok()
        )

        # Layer 09-07 policy:
        # joint-limit status is the only dynamic software
        # authorization/interlock for position trajectories.
        return bool(joint_ok)


    def _on_set_authorization(
        self,
        request,
        response,
    ):

        # Layer 09-07 policy:
        #
        # Position command authorization is permanently enabled.
        # Joint-limit status is the only dynamic software
        # trajectory interlock.
        self._command_authorized = True

        if request.data:

            self._last_decision = (
                "AUTHORIZATION_ALREADY_ENABLED"
            )

            response.success = True

            response.message = (
                "Position trajectory authorization is "
                "permanently enabled by Layer 09-07 policy."
            )

        else:

            self._last_decision = (
                "DISABLE_REQUEST_IGNORED_BY_POLICY"
            )

            response.success = False

            response.message = (
                "Position trajectory authorization cannot "
                "be disabled by software service. "
                "Joint-limit status is the only trajectory "
                "software interlock."
            )

        self._publish_status()

        return response


    def _validate_goal(
        self,
        request,
    ):

        reasons = []

        trajectory = request.trajectory

        names = list(
            trajectory.joint_names
        )

        if self._require_exact_joint_order:

            if names != CANONICAL_JOINTS:

                reasons.append(
                    "JOINT_ORDER_INVALID"
                )

        else:

            if (
                len(names)
                !=
                len(CANONICAL_JOINTS)
                or
                set(names)
                !=
                set(CANONICAL_JOINTS)
            ):

                reasons.append(
                    "JOINT_SET_INVALID"
                )

        if not trajectory.points:

            reasons.append(
                "NO_TRAJECTORY_POINTS"
            )

            return reasons

        previous_time_sec = None

        for index, point in enumerate(
            trajectory.points
        ):

            positions = list(
                point.positions
            )

            velocities = list(
                point.velocities
            )

            accelerations = list(
                point.accelerations
            )

            efforts = list(
                point.effort
            )

            if (
                len(positions)
                !=
                len(CANONICAL_JOINTS)
            ):

                reasons.append(
                    f"POINT_{index}_"
                    "POSITION_SIZE_INVALID"
                )

            if velocities and (
                len(velocities)
                !=
                len(CANONICAL_JOINTS)
            ):

                reasons.append(
                    f"POINT_{index}_"
                    "VELOCITY_SIZE_INVALID"
                )

            if accelerations and (
                len(accelerations)
                !=
                len(CANONICAL_JOINTS)
            ):

                reasons.append(
                    f"POINT_{index}_"
                    "ACCELERATION_SIZE_INVALID"
                )

            if efforts and (
                len(efforts)
                !=
                len(CANONICAL_JOINTS)
            ):

                reasons.append(
                    f"POINT_{index}_"
                    "EFFORT_SIZE_INVALID"
                )

            numeric_values = (
                positions
                +
                velocities
                +
                accelerations
                +
                efforts
            )

            if not all(
                math.isfinite(
                    float(value)
                )
                for value
                in numeric_values
            ):

                reasons.append(
                    f"POINT_{index}_"
                    "NONFINITE_VALUE"
                )

            time_sec = (
                float(
                    point.time_from_start.sec
                )
                +
                float(
                    point.time_from_start.nanosec
                )
                / 1e9
            )

            if time_sec < 0.0:

                reasons.append(
                    f"POINT_{index}_"
                    "NEGATIVE_TIME"
                )

            if (
                previous_time_sec is not None
                and
                time_sec <= previous_time_sec
            ):

                reasons.append(
                    f"POINT_{index}_"
                    "TIME_NOT_STRICTLY_INCREASING"
                )

            previous_time_sec = time_sec

        return reasons

    def _goal_callback(
        self,
        goal_request,
    ):

        if not self._effective_authorization():

            self._last_decision = (
                "GOAL_REJECTED_NOT_AUTHORIZED"
            )

            _, reason = self._joint_limit_gate_ok()
            self._last_goal_callback_decision = "REJECT"
            self._last_goal_callback_reason = reason
            self.get_logger().warning(
                "Trajectory rejected: " + reason
            )

            return GoalResponse.REJECT

        if self._active_goal:

            self._last_decision = (
                "GOAL_REJECTED_ACTIVE_GOAL_EXISTS"
            )

            self.get_logger().warning(
                "Trajectory rejected: "
                "another trajectory is active."
            )

            return GoalResponse.REJECT

        reasons = self._validate_goal(
            goal_request
        )

        if reasons:

            self._last_decision = (
                "GOAL_REJECTED:"
                +
                ",".join(
                    reasons
                )
            )

            self._last_goal_callback_decision = (
                "REJECT"
            )

            self._last_goal_callback_reason = (
                ",".join(reasons)
            )

            self.get_logger().error(
                "Trajectory rejected: "
                +
                ",".join(
                    reasons
                )
            )

            return GoalResponse.REJECT

        self._last_decision = (
            "GOAL_ACCEPTED_FOR_FORWARDING"
        )

        self._last_goal_callback_decision = (
            "ACCEPT"
        )

        self._last_goal_callback_reason = (
            "goal accepted for forwarding"
        )

        return GoalResponse.ACCEPT

    def _cancel_callback(
        self,
        goal_handle,
    ):

        del goal_handle

        self._last_decision = (
            "CANCEL_REQUEST_ACCEPTED"
        )

        return CancelResponse.ACCEPT

    def _wake_sleepers(self):
        now = time.monotonic()
        with self._sleep_lock:
            ready = [future for deadline, future in self._sleep_waiters if deadline <= now]
            self._sleep_waiters = [
                (deadline, future) for deadline, future in self._sleep_waiters
                if deadline > now
            ]
        for future in ready:
            if not future.done():
                future.set_result(True)

    async def _executor_sleep(self, duration_sec: float) -> None:
        """Yield to the ROS executor without creating or destroying timers."""
        future = Future()
        with self._sleep_lock:
            self._sleep_waiters.append((time.monotonic() + duration_sec, future))
        try:
            await future
        finally:
            with self._sleep_lock:
                self._sleep_waiters = [
                    item for item in self._sleep_waiters if item[1] is not future
                ]


    async def _execute_callback(
        self,
        goal_handle,
    ):

        self._active_goal = True

        self._last_execution_stage = "ENTER_EXECUTE"
        self._last_execution_exception = ""

        try:

            if not self._effective_authorization():

                self._last_decision = (
                    "ABORTED_AUTHORIZATION_LOST"
                )

                goal_handle.abort()

                result = (
                    FollowJointTrajectory.Result()
                )

                result.error_code = (
                    FollowJointTrajectory.Result.INVALID_GOAL
                )

                result.error_string = (
                    "Command authorization lost "
                    "before forwarding."
                )

                return result

            self._last_execution_stage = (
                "AUTHORIZATION_OK"
            )

            available = (
                self._controller_client.wait_for_server(
                    timeout_sec=
                        self._controller_wait_timeout_sec
                )
            )

            if not available:

                self._last_decision = (
                    "ABORTED_JTC_UNAVAILABLE"
                )

                goal_handle.abort()

                result = (
                    FollowJointTrajectory.Result()
                )

                result.error_code = (
                    FollowJointTrajectory.Result.INVALID_GOAL
                )

                result.error_string = (
                    "JTC action server unavailable."
                )

                return result

            def feedback_callback(
                feedback_message,
            ):

                try:

                    goal_handle.publish_feedback(
                        feedback_message.feedback
                    )

                except Exception:

                    pass

            self._last_execution_stage = (
                "SENDING_TO_JTC"
            )

            send_future = (
                self._controller_client.send_goal_async(
                    goal_handle.request,
                    feedback_callback=
                        feedback_callback,
                )
            )

            downstream_goal = (
                await send_future
            )

            if not downstream_goal.accepted:

                self._last_decision = (
                    "ABORTED_JTC_REJECTED_GOAL"
                )

                goal_handle.abort()

                result = (
                    FollowJointTrajectory.Result()
                )

                result.error_code = (
                    FollowJointTrajectory.Result.INVALID_GOAL
                )

                result.error_string = (
                    "JTC rejected forwarded goal."
                )

                return result

            self._last_decision = (
                "FORWARDED_TO_JTC"
            )

            self._last_execution_stage = (
                "JTC_GOAL_ACCEPTED"
            )

            result_future = (
                downstream_goal.get_result_async()
            )

            while not result_future.done():

                if goal_handle.is_cancel_requested:

                    await (
                        downstream_goal.cancel_goal_async()
                    )

                    self._last_decision = (
                        "CLIENT_CANCELLED"
                    )

                    goal_handle.canceled()

                    result = (
                        FollowJointTrajectory.Result()
                    )

                    result.error_code = (
                        FollowJointTrajectory.Result.SUCCESSFUL
                    )

                    result.error_string = (
                        "Goal canceled."
                    )

                    return result

                if not self._effective_authorization():
                    rejection_reason = self._joint_limit_gate_ok()[1]

                    await (
                        downstream_goal.cancel_goal_async()
                    )

                    self._last_decision = (
                        "ABORTED_AUTHORIZATION_REVOKED"
                    )

                    goal_handle.abort()

                    result = (
                        FollowJointTrajectory.Result()
                    )

                    result.error_code = (
                        FollowJointTrajectory.Result.INVALID_GOAL
                    )

                    result.error_string = (
                        "Command authorization revoked: "
                        + rejection_reason
                    )

                    return result

                await self._executor_sleep(
                    0.02
                )

            self._last_execution_stage = (
                "JTC_RESULT_READY"
            )

            wrapped_result = (
                result_future.result()
            )

            self._last_execution_stage = (
                "JTC_RESULT_RECEIVED"
            )

            downstream_result = (
                wrapped_result.result
            )

            self._last_downstream_status = int(
                wrapped_result.status
            )

            self._last_downstream_error_code = int(
                downstream_result.error_code
            )

            self._last_downstream_error_string = str(
                downstream_result.error_string
            )

            status_names = {
                GoalStatus.STATUS_UNKNOWN:
                    "UNKNOWN",
                GoalStatus.STATUS_ACCEPTED:
                    "ACCEPTED",
                GoalStatus.STATUS_EXECUTING:
                    "EXECUTING",
                GoalStatus.STATUS_CANCELING:
                    "CANCELING",
                GoalStatus.STATUS_SUCCEEDED:
                    "SUCCEEDED",
                GoalStatus.STATUS_CANCELED:
                    "CANCELED",
                GoalStatus.STATUS_ABORTED:
                    "ABORTED",
            }

            downstream_status_name = (
                status_names.get(
                    wrapped_result.status,
                    f"UNRECOGNIZED_{wrapped_result.status}",
                )
            )

            self.get_logger().info(
                "DOWNSTREAM_JTC_RESULT "
                f"status={wrapped_result.status} "
                f"status_name={downstream_status_name} "
                f"error_code={downstream_result.error_code} "
                f"error_string={downstream_result.error_string!r}"
            )

            if (
                wrapped_result.status
                ==
                GoalStatus.STATUS_SUCCEEDED
            ):

                self._last_decision = (
                    "JTC_GOAL_SUCCEEDED"
                )

                goal_handle.succeed()

            elif (
                wrapped_result.status
                ==
                GoalStatus.STATUS_CANCELED
            ):

                self._last_decision = (
                    "JTC_GOAL_CANCELED"
                )

                goal_handle.canceled()

            else:

                self._last_decision = (
                    "JTC_GOAL_ABORTED"
                )

                goal_handle.abort()

            self._last_execution_stage = (
                "PUBLIC_RESULT_RETURNED"
            )

            return downstream_result

        except Exception as exc:

            self._last_execution_stage = (
                "EXECUTE_EXCEPTION"
            )

            self._last_execution_exception = (
                repr(exc)
            )

            self._last_decision = (
                "ABORTED_EXECUTE_EXCEPTION"
            )

            self.get_logger().error(
                "Trajectory gate execute exception: "
                + repr(exc)
            )

            try:
                goal_handle.abort()
            except Exception:
                pass

            result = (
                FollowJointTrajectory.Result()
            )

            result.error_code = (
                FollowJointTrajectory.Result.INVALID_GOAL
            )

            result.error_string = (
                "Position trajectory safety gate "
                "execution exception: "
                + repr(exc)
            )

            return result

        finally:

            self._active_goal = False

            self._publish_status()

    def _publish_status(
        self,
    ):

        message = String()

        payload = {
            "schema_version":
                "humanoid.position_trajectory_gate.v1",

            "node":
                self.get_fully_qualified_name(),

            "safety_profile":
                self._safety_profile,

            "command_authorized":
                self._command_authorized,

            "effective_authorization":
                self._effective_authorization(),

            "authorization_policy":
                "JOINT_LIMIT_ONLY",

            "joint_limit_status_topic":
                self._joint_limit_status_topic,

            "joint_limit_ok":
                self._joint_limit_gate_ok()[0],

            "joint_limit_reason":
                self._joint_limit_gate_ok()[1],

            "joint_limit_message_count":
                self._joint_limit_message_count,

            "estop_affects_authorization":
                False,

            "fall_affects_authorization":
                False,

            "thermal_affects_authorization":
                False,

            "power_affects_authorization":
                False,

            "effort_affects_authorization":
                False,

            "shutdown_affects_authorization":
                False,

            "active_goal":
                self._active_goal,

            "last_downstream_status":
                getattr(
                    self,
                    "_last_downstream_status",
                    None,
                ),

            "last_downstream_error_code":
                getattr(
                    self,
                    "_last_downstream_error_code",
                    None,
                ),

            "last_downstream_error_string":
                getattr(
                    self,
                    "_last_downstream_error_string",
                    "",
                ),

            "last_execution_stage":
                getattr(
                    self,
                    "_last_execution_stage",
                    "NONE",
                ),

            "last_execution_exception":
                getattr(
                    self,
                    "_last_execution_exception",
                    "",
                ),

            "last_goal_callback_decision":
                getattr(
                    self,
                    "_last_goal_callback_decision",
                    "NONE",
                ),

            "last_goal_callback_reason":
                getattr(
                    self,
                    "_last_goal_callback_reason",
                    "",
                ),

            "public_action":
                self._public_action_name,

            "controller_action":
                self._controller_action_name,

            "expected_joint_count":
                len(
                    CANONICAL_JOINTS
                ),

            "require_exact_joint_order":
                self._require_exact_joint_order,

            "controller_activation_requested":
                False,

            "physical_estop_power_control":
                False,

            "physical_output_control":
                False,

            "last_decision":
                self._last_decision,

            "uptime_sec":
                max(
                    0.0,
                    time.monotonic()
                    -
                    self._start_monotonic,
                ),
        }

        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
        )

        self._status_publisher.publish(
            message
        )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = (
        PositionTrajectorySafetyGate()
    )

    executor = (
        MultiThreadedExecutor(
            num_threads=4
        )
    )

    executor.add_node(
        node
    )

    try:

        executor.spin()

    except KeyboardInterrupt:

        pass

    finally:

        executor.shutdown()

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
