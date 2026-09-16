"""Layer 09-07 position action executor: one action == one JTC trajectory.

Dashboard/FastAPI publishes the selected action as an ordered list of pose steps.
This node validates the whole action before motion, converts every pose to one
JointTrajectoryPoint, and submits ONE FollowJointTrajectory goal to the public
joint-limit-gated action endpoint.

Architecture:

Dashboard Run Action
    -> /dashboard_bridge/position_action/command
    -> dashboard_position_action_client
    -> ONE FollowJointTrajectory goal containing ALL poses
    -> /humanoid/control/follow_joint_trajectory
    -> position_trajectory_safety_gate_node (joint-limit authorization only)
    -> internal JTC action endpoint (owned by safety gate)
    -> JointTrajectoryController

The NanoPC publishes only action/active-pose status. It does not sequence poses.
STOP cancels the active FollowJointTrajectory goal immediately.
"""

from __future__ import annotations

import json
import math
import uuid
from typing import Any

import rclpy
from action_msgs.msg import GoalStatus
from control_msgs.action import FollowJointTrajectory
from rclpy.action import ActionClient
from rclpy.node import Node
from std_msgs.msg import String
from trajectory_msgs.msg import JointTrajectoryPoint

from humanoid_dashboard_bridge.position_trajectory_contract import (
    POSITION_COMMAND_JOINT_COUNT,
    validate_position_trajectory_command,
)


class PositionActionClient(Node):
    REQUEST_TOPIC = "/dashboard_bridge/position_action/command"
    CANCEL_TOPIC = "/dashboard_bridge/position_action/cancel"
    STATE_TOPIC = "/dashboard_bridge/position_action/state"

    # IMPORTANT: public safety-gated endpoint. Never point this node directly at
    # the internal JTC action endpoint.
    ACTION_NAME = "/humanoid/control/follow_joint_trajectory"

    STATUS_RATE_HZ = 10.0

    def __init__(self) -> None:
        super().__init__("dashboard_position_action_client")

        self._state_publisher = self.create_publisher(
            String,
            self.STATE_TOPIC,
            10,
        )

        self._request_subscription = self.create_subscription(
            String,
            self.REQUEST_TOPIC,
            self._request_callback,
            10,
        )

        self._cancel_subscription = self.create_subscription(
            String,
            self.CANCEL_TOPIC,
            self._cancel_callback,
            10,
        )

        self._action_client = ActionClient(
            self,
            FollowJointTrajectory,
            self.ACTION_NAME,
        )

        self._status_timer = self.create_timer(
            1.0 / self.STATUS_RATE_HZ,
            self._status_tick,
        )

        self._sequence = 0
        self._active = False
        self._cancel_requested = False
        self._request_id: str | None = None
        self._action_name: str | None = None
        self._steps: list[dict[str, Any]] = []
        self._cumulative_times: list[float] = []
        self._goal_handle = None
        self._goal_future = None
        self._result_future = None
        self._start_time_ns: int | None = None
        self._current_step_index: int | None = None
        self._last_running_state_key: tuple[int, str] | None = None

        self.get_logger().info(
            "Position action client enabled: one action -> one multi-point FJT goal"
        )
        self.get_logger().info(f"action_server={self.ACTION_NAME}")

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------

    def _publish_state(
        self,
        *,
        stage: str,
        accepted: bool,
        reason: str,
        step_index: int | None = None,
        pose_id: Any = None,
        pose_name: str | None = None,
    ) -> None:
        self._sequence += 1

        step_count = len(self._steps) if self._steps else 0

        payload = {
            "schema_version": "humanoid.dashboard.position-action-state.v2",
            "sequence": self._sequence,
            "request_id": self._request_id,
            "action_name": self._action_name,
            "stage": stage,
            "accepted": bool(accepted),
            "reason": str(reason),
            "step_index": step_index,
            "step_count": step_count,
            "pose_id": pose_id,
            "pose_name": pose_name,
            "step_request_id": None,
            "command_joint_count": POSITION_COMMAND_JOINT_COUNT,
            "execution_policy": "ONE_GOAL_MULTI_POINT_JTC",
            "controller": "position_trajectory_controller",
            "public_action": self.ACTION_NAME,
            "active": self._active,
            "cancel_requested": self._cancel_requested,
        }

        msg = String()
        msg.data = json.dumps(payload, separators=(",", ":"))
        self._state_publisher.publish(msg)

    def _step_fields(self, zero_based_index: int) -> dict[str, Any]:
        if zero_based_index < 0 or zero_based_index >= len(self._steps):
            return {
                "step_index": None,
                "pose_id": None,
                "pose_name": None,
            }

        step = self._steps[zero_based_index]
        return {
            # Existing Dashboard status UI uses one-based pose progress.
            "step_index": zero_based_index + 1,
            "pose_id": step.get("pose_id"),
            "pose_name": step.get("pose_name"),
        }

    def _clear_active(self) -> None:
        self._active = False
        self._cancel_requested = False
        self._goal_handle = None
        self._goal_future = None
        self._result_future = None
        self._start_time_ns = None
        self._current_step_index = None
        self._last_running_state_key = None
        self._steps = []
        self._cumulative_times = []

    # ------------------------------------------------------------------
    # Validation / goal construction
    # ------------------------------------------------------------------

    def _normalize_action(self, data: dict[str, Any]) -> tuple[list[dict[str, Any]], list[float]]:
        raw_steps = data.get("steps")
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ValueError("position action requires at least one pose step")

        normalized: list[dict[str, Any]] = []
        cumulative_times: list[float] = []
        reference_joint_names: list[str] | None = None
        cumulative = 0.0

        for index, raw_step in enumerate(raw_steps):
            if not isinstance(raw_step, dict):
                raise ValueError(f"step {index + 1} is not an object")

            joint_names = raw_step.get("joint_names")
            positions = raw_step.get("positions")
            duration = raw_step.get("transition_duration_sec")

            if not isinstance(joint_names, list):
                raise ValueError(f"step {index + 1} joint_names is not a list")
            if not isinstance(positions, list):
                raise ValueError(f"step {index + 1} positions is not a list")
            if len(joint_names) != POSITION_COMMAND_JOINT_COUNT:
                raise ValueError(
                    f"step {index + 1} joint count {len(joint_names)} != "
                    f"{POSITION_COMMAND_JOINT_COUNT}"
                )
            if len(positions) != POSITION_COMMAND_JOINT_COUNT:
                raise ValueError(
                    f"step {index + 1} position count {len(positions)} != "
                    f"{POSITION_COMMAND_JOINT_COUNT}"
                )

            joint_names = [str(name) for name in joint_names]
            positions = [float(value) for value in positions]
            duration = float(duration)

            if not all(math.isfinite(value) for value in positions):
                raise ValueError(f"step {index + 1} contains non-finite position")
            if not math.isfinite(duration) or duration <= 0.0:
                raise ValueError(f"step {index + 1} duration must be finite and > 0")

            if reference_joint_names is None:
                reference_joint_names = joint_names
            elif joint_names != reference_joint_names:
                raise ValueError(
                    f"step {index + 1} joint order differs from step 1"
                )

            # Reuse the project's current per-pose 23-joint contract. This
            # validates every pose before the first JTC goal is sent.
            validate_position_trajectory_command(
                joint_names=joint_names,
                positions=positions,
                transition_duration_sec=duration,
            )

            cumulative += duration
            cumulative_times.append(cumulative)

            normalized.append(
                {
                    "sequence": index + 1,
                    "pose_id": raw_step.get("pose_id"),
                    "pose_name": str(
                        raw_step.get("pose_name")
                        or f"Pose {index + 1}"
                    ),
                    "joint_names": joint_names,
                    "positions": positions,
                    "transition_duration_sec": duration,
                    "time_from_start_sec": cumulative,
                }
            )

        return normalized, cumulative_times

    @staticmethod
    def _duration_fields(seconds: float) -> tuple[int, int]:
        sec = int(seconds)
        nanosec = int(round((seconds - sec) * 1_000_000_000.0))
        if nanosec >= 1_000_000_000:
            sec += 1
            nanosec -= 1_000_000_000
        return sec, nanosec

    def _build_goal(self) -> FollowJointTrajectory.Goal:
        goal = FollowJointTrajectory.Goal()
        goal.trajectory.joint_names = list(self._steps[0]["joint_names"])

        for step in self._steps:
            point = JointTrajectoryPoint()
            point.positions = list(step["positions"])
            sec, nanosec = self._duration_fields(step["time_from_start_sec"])
            point.time_from_start.sec = sec
            point.time_from_start.nanosec = nanosec
            goal.trajectory.points.append(point)

        return goal

    # ------------------------------------------------------------------
    # Run action
    # ------------------------------------------------------------------

    def _request_callback(self, message: String) -> None:
        try:
            data = json.loads(message.data)
        except Exception as exc:
            self._request_id = "invalid-json"
            self._action_name = None
            self._publish_state(
                stage="REJECTED",
                accepted=False,
                reason=f"invalid JSON: {exc}",
            )
            return

        if not isinstance(data, dict):
            self._request_id = "invalid-request"
            self._action_name = None
            self._publish_state(
                stage="REJECTED",
                accepted=False,
                reason="action command must be a JSON object",
            )
            return

        request_id = str(data.get("request_id") or uuid.uuid4())
        action_name = str(data.get("action_name") or "unnamed_action")

        if self._active:
            previous_request = self._request_id
            previous_action_name = self._action_name
            self._request_id = request_id
            self._action_name = action_name
            self._publish_state(
                stage="REJECTED",
                accepted=False,
                reason=f"another action is already active: {previous_request}",
            )
            self._request_id = previous_request
            self._action_name = previous_action_name
            return

        self._request_id = request_id
        self._action_name = action_name

        try:
            self._steps, self._cumulative_times = self._normalize_action(data)
        except Exception as exc:
            self._publish_state(
                stage="REJECTED",
                accepted=False,
                reason=f"complete action preflight failed: {exc}",
            )
            self._steps = []
            self._cumulative_times = []
            return

        self._publish_state(
            stage="VALIDATED",
            accepted=True,
            reason=f"validated {len(self._steps)} poses before motion",
            **self._step_fields(0),
        )

        if not self._action_client.server_is_ready():
            self._publish_state(
                stage="REJECTED",
                accepted=False,
                reason=f"FollowJointTrajectory server unavailable: {self.ACTION_NAME}",
            )
            self._steps = []
            self._cumulative_times = []
            return

        self._active = True
        self._cancel_requested = False
        self._current_step_index = 0

        goal = self._build_goal()

        self._publish_state(
            stage="SUBMITTING",
            accepted=True,
            reason=f"submitting one trajectory goal with {len(goal.trajectory.points)} poses",
            **self._step_fields(0),
        )

        self._goal_future = self._action_client.send_goal_async(
            goal,
            feedback_callback=self._feedback_callback,
        )
        self._goal_future.add_done_callback(self._goal_response_callback)

    def _goal_response_callback(self, future) -> None:
        try:
            goal_handle = future.result()
        except Exception as exc:
            self._publish_state(
                stage="FAILED",
                accepted=False,
                reason=f"goal submission failed: {exc}",
            )
            self._clear_active()
            return

        if not goal_handle.accepted:
            self._publish_state(
                stage="REJECTED",
                accepted=False,
                reason="joint-limit safety gate / JTC rejected the action trajectory",
            )
            self._clear_active()
            return

        self._goal_handle = goal_handle
        self._start_time_ns = self.get_clock().now().nanoseconds

        self._publish_state(
            stage="RUNNING",
            accepted=True,
            reason="JTC accepted complete multi-pose trajectory",
            **self._step_fields(0),
        )

        # Always attach the result callback first so cancellation has a terminal
        # CANCELED result to report even when STOP arrived during send_goal_async.
        self._result_future = goal_handle.get_result_async()
        self._result_future.add_done_callback(self._result_callback)

        # If STOP arrived while send_goal_async was still in flight, cancel as
        # soon as the goal handle becomes available.
        if self._cancel_requested:
            self._cancel_active_goal("cancel requested before goal acceptance")

    def _feedback_callback(self, _feedback_message) -> None:
        # Pose-status progression is driven by the same cumulative
        # time_from_start values sent to JTC. No new motor command is emitted.
        self._update_current_pose_from_time()

    # ------------------------------------------------------------------
    # Pose/status tracking only
    # ------------------------------------------------------------------

    def _elapsed_sec(self) -> float | None:
        if self._start_time_ns is None:
            return None
        delta_ns = self.get_clock().now().nanoseconds - self._start_time_ns
        return max(0.0, delta_ns / 1_000_000_000.0)

    def _pose_index_for_elapsed(self, elapsed: float) -> int:
        for index, end_time in enumerate(self._cumulative_times):
            if elapsed < end_time:
                return index
        return max(0, len(self._cumulative_times) - 1)

    def _update_current_pose_from_time(self) -> None:
        if not self._active or not self._steps or self._start_time_ns is None:
            return

        elapsed = self._elapsed_sec()
        if elapsed is None:
            return

        index = self._pose_index_for_elapsed(elapsed)
        self._current_step_index = index

        fields = self._step_fields(index)
        key = (index, "RUNNING")
        if key == self._last_running_state_key:
            return

        self._last_running_state_key = key
        self._publish_state(
            stage="RUNNING",
            accepted=True,
            reason=(
                f"JTC executing pose {index + 1}/{len(self._steps)}; "
                "NanoPC status only"
            ),
            **fields,
        )

    def _status_tick(self) -> None:
        self._update_current_pose_from_time()

    # ------------------------------------------------------------------
    # Stop / cancellation
    # ------------------------------------------------------------------

    def _cancel_callback(self, message: String) -> None:
        try:
            data = json.loads(message.data)
        except Exception:
            data = {}

        requested_id = data.get("request_id") if isinstance(data, dict) else None

        if not self._active:
            return

        if requested_id and str(requested_id) != str(self._request_id):
            return

        self._cancel_requested = True

        self._publish_state(
            stage="CANCELING",
            accepted=True,
            reason="STOP received; canceling active JTC trajectory goal",
            **self._step_fields(self._current_step_index or 0),
        )

        if self._goal_handle is not None:
            self._cancel_active_goal("Dashboard STOP")

    def _cancel_active_goal(self, reason: str) -> None:
        if self._goal_handle is None:
            return

        future = self._goal_handle.cancel_goal_async()
        future.add_done_callback(
            lambda cancel_future: self._cancel_response_callback(
                cancel_future,
                reason,
            )
        )

    def _cancel_response_callback(self, future, reason: str) -> None:
        try:
            response = future.result()
            accepted = bool(response.goals_canceling)
        except Exception as exc:
            self._publish_state(
                stage="FAILED",
                accepted=False,
                reason=f"JTC cancel request failed: {exc}",
                **self._step_fields(self._current_step_index or 0),
            )
            return

        if accepted:
            self._publish_state(
                stage="CANCELING",
                accepted=True,
                reason=f"{reason}; JTC cancellation accepted",
                **self._step_fields(self._current_step_index or 0),
            )
        else:
            self._publish_state(
                stage="FAILED",
                accepted=False,
                reason="JTC did not accept cancellation request",
                **self._step_fields(self._current_step_index or 0),
            )

    # ------------------------------------------------------------------
    # Final result
    # ------------------------------------------------------------------

    def _result_callback(self, future) -> None:
        try:
            wrapped = future.result()
            status = wrapped.status
            result = wrapped.result
        except Exception as exc:
            self._publish_state(
                stage="FAILED",
                accepted=False,
                reason=f"trajectory result failed: {exc}",
                **self._step_fields(self._current_step_index or 0),
            )
            self._clear_active()
            return

        fields = self._step_fields(self._current_step_index or 0)

        # Terminal states must be published only AFTER the action has been
        # marked inactive. Otherwise Dashboard receives e.g.
        # stage=SUCCEEDED with active=true and incorrectly keeps showing RUNNING.
        self._clear_active()

        if status == GoalStatus.STATUS_SUCCEEDED:
            final_fields = self._step_fields(max(0, len(self._steps) - 1))
            self._publish_state(
                stage="SUCCEEDED",
                accepted=True,
                reason="all action poses completed by one JTC trajectory goal",
                **final_fields,
            )
        elif status == GoalStatus.STATUS_CANCELED:
            self._publish_state(
                stage="CANCELED",
                accepted=True,
                reason="active action trajectory canceled by STOP",
                **fields,
            )
        elif status == GoalStatus.STATUS_ABORTED:
            error_string = (
                getattr(result, "error_string", "")
                or "controller aborted trajectory"
            )
            self._publish_state(
                stage="ABORTED",
                accepted=False,
                reason=error_string,
                **fields,
            )
        else:
            self._publish_state(
                stage="FAILED",
                accepted=False,
                reason=f"unexpected FollowJointTrajectory terminal status={status}",
                **fields,
            )


def main(args=None) -> None:
    rclpy.init(args=args)
    node = PositionActionClient()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node._active and node._goal_handle is not None:
            try:
                node._goal_handle.cancel_goal_async()
            except Exception:
                pass
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
