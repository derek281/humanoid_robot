"""Layer 05-03 safety-gated position trajectory client.

This node is NOT a controller.

It:
1. receives a Dashboard position-trajectory request,
2. validates it using the Layer 05-03 23-joint safety contract,
3. constructs FollowJointTrajectory only after validation passes,
4. sends the goal to position_trajectory_controller,
5. publishes execution state.

The historical Dashboard 02 20-joint virtual command path is not used.
"""

from __future__ import annotations

import json
import time
import uuid

import rclpy

from control_msgs.action import (
    FollowJointTrajectory,
)

from rclpy.action import ActionClient

from rclpy.node import Node

from std_msgs.msg import String

from trajectory_msgs.msg import JointTrajectory
from trajectory_msgs.msg import (
    JointTrajectoryPoint,
)

from .position_trajectory_contract import (
    validate_position_trajectory_command,
)


class PositionTrajectoryClient(Node):

    REQUEST_TOPIC = (
        "/dashboard_bridge/"
        "position_trajectory/command"
    )

    STATE_TOPIC = (
        "/dashboard_bridge/"
        "position_trajectory/state"
    )

    # Public command entry point.
    #
    # Dashboard commands must never connect directly to the internal
    # JointTrajectoryController action. All FollowJointTrajectory goals
    # pass through the NanoPC position trajectory safety gate first.
    ACTION_NAME = (
        "/humanoid/control/"
        "follow_joint_trajectory"
    )


    NOMINAL_CANDIDATE_TOPIC = (
        "/humanoid/control/"
        "dashboard_position_nominal_candidate"
    )



    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_position_trajectory_client"
        )


        # Layer 05-06.03.17:
        #
        # Startup-exclusive command ownership mode.
        #
        # direct_jtc:
        #     existing validated behavior; this node owns
        #     the JTC FollowJointTrajectory ActionClient.
        #
        # nominal_only:
        #     this node publishes only the validated Dashboard
        #     nominal candidate and creates NO JTC ActionClient.
        self.declare_parameter(
            "ownership_mode",
            "direct_jtc",
        )

        self._ownership_mode = str(
            self.get_parameter(
                "ownership_mode"
            ).value
        ).strip().lower()

        if self._ownership_mode not in (
            "direct_jtc",
            "nominal_only",
        ):
            raise ValueError(
                "ownership_mode must be "
                "direct_jtc or nominal_only"
            )


        self._state_publisher = (
            self.create_publisher(
                String,
                self.STATE_TOPIC,
                10,
            )
        )


        self._request_subscription = (
            self.create_subscription(
                String,
                self.REQUEST_TOPIC,
                self._request_callback,
                10,
            )
        )


        self._nominal_candidate_publisher = (
            self.create_publisher(
                JointTrajectory,
                self.NOMINAL_CANDIDATE_TOPIC,
                10,
            )
        )

        self._action_client = None

        if self._ownership_mode == "direct_jtc":

            self._action_client = ActionClient(
                self,
                FollowJointTrajectory,
                self.ACTION_NAME,
            )


        self._active = False

        self._active_request_id = None

        # Layer 09-07:
        # Keep explicit references to asynchronous action
        # futures so their lifecycle can be diagnosed and
        # cannot become detached from the active request.
        self._goal_send_future = None
        self._goal_result_future = None

        # Layer 05-06:
        # A validated nominal trajectory is retained here until
        # the JTC action server explicitly accepts its goal.
        self._pending_nominal_candidate = None

        self._sequence = 0


        self.get_logger().info(
            "Layer 05-03 safety-gated "
            "position trajectory client enabled"
        )

        self.get_logger().info(
            "request_topic="
            + self.REQUEST_TOPIC
        )

        self.get_logger().info(
            "state_topic="
            + self.STATE_TOPIC
        )

        self.get_logger().info(
            "ownership_mode="
            + self._ownership_mode
        )

        if self._action_client is None:

            self.get_logger().info(
                "No direct JTC ActionClient created; "
                "Dashboard nominal-only mode."
            )

        else:

            self.get_logger().info(
                "action="
                + self.ACTION_NAME
            )


    # =========================================================
    # State publication
    # =========================================================

    def _publish_state(
        self,
        *,
        request_id,
        stage,
        accepted,
        reason,
        action_status=None,
        error_code=None,
        error_string="",
    ):

        self._sequence += 1


        msg = String()


        msg.data = json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard."
                    "position-trajectory-state.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "request_id":
                    str(
                        request_id
                    ),

                "stage":
                    str(
                        stage
                    ),

                "accepted":
                    bool(
                        accepted
                    ),

                "reason":
                    str(
                        reason
                    ),

                "action_status":
                    action_status,

                "error_code":
                    error_code,

                "error_string":
                    str(
                        error_string
                    ),

                "controller":
                    "position_trajectory_controller",

                "command_joint_count":
                    23,

                "simulation_only":
                    True,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._state_publisher.publish(
            msg
        )


    # =========================================================
    # Request handling
    # =========================================================

    def _request_callback(
        self,
        msg,
    ):

        # -----------------------------------------------------
        # Parse JSON
        # -----------------------------------------------------

        try:

            data = json.loads(
                msg.data
            )

        except Exception as exc:

            self._publish_state(
                request_id="",
                stage="REJECTED",
                accepted=False,
                reason=(
                    "invalid JSON: "
                    + str(exc)
                ),
            )

            return


        if not isinstance(
            data,
            dict,
        ):

            self._publish_state(
                request_id="",
                stage="REJECTED",
                accepted=False,
                reason=(
                    "request must be "
                    "a JSON object"
                ),
            )

            return


        request_id = str(
            data.get(
                "request_id"
            )
            or
            uuid.uuid4()
        )


        # -----------------------------------------------------
        # Ownership mode is startup-exclusive.
        #
        # Changing the parameter at runtime does NOT create or
        # destroy an ActionClient. Reject requests until restart
        # if the visible parameter differs from the startup mode.
        # -----------------------------------------------------

        configured_ownership_mode = str(
            self.get_parameter(
                "ownership_mode"
            ).value
        ).strip().lower()

        if configured_ownership_mode != self._ownership_mode:

            self._publish_state(
                request_id=request_id,
                stage="REJECTED",
                accepted=False,
                reason=(
                    "ownership_mode is startup-only; "
                    "restart node to change ownership"
                ),
            )

            return


        # -----------------------------------------------------
        # Do not allow overlapping pose transitions yet.
        # -----------------------------------------------------

        if self._active:

            self._publish_state(
                request_id=request_id,
                stage="REJECTED",
                accepted=False,
                reason=(
                    "another position trajectory "
                    "is currently active"
                ),
            )

            return


        # -----------------------------------------------------
        # Layer 05-03 preflight safety gate.
        #
        # IMPORTANT:
        # The ROS action goal is NOT created before this passes.
        # -----------------------------------------------------

        try:

            normalized = (
                validate_position_trajectory_command(
                    joint_names=data.get(
                        "joint_names",
                        [],
                    ),

                    positions=data.get(
                        "positions",
                        [],
                    ),

                    transition_duration_sec=
                        data.get(
                            "transition_duration_sec",
                            0.0,
                        ),
                )
            )

        except (
            TypeError,
            ValueError,
        ) as exc:

            self._publish_state(
                request_id=request_id,
                stage="REJECTED",
                accepted=False,
                reason=(
                    "preflight safety rejection: "
                    + str(exc)
                ),
            )

            return


        # -----------------------------------------------------
        # Controller/action availability
        # -----------------------------------------------------

        if self._ownership_mode == "direct_jtc":

            if (
                self._action_client is None
                or
                not self._action_client.server_is_ready()
            ):

                self._publish_state(
                    request_id=request_id,
                    stage="REJECTED",
                    accepted=False,
                    reason=(
                        "FollowJointTrajectory "
                        "action server is unavailable"
                    ),
                )

                return


        # -----------------------------------------------------
        # Build goal only AFTER safety validation.
        # -----------------------------------------------------

        goal = (
            FollowJointTrajectory.Goal()
        )


        goal.trajectory.joint_names = list(
            normalized[
                "joint_names"
            ]
        )


        point = JointTrajectoryPoint()


        point.positions = list(
            normalized[
                "positions"
            ]
        )


        duration = float(
            normalized[
                "transition_duration_sec"
            ]
        )


        seconds = int(
            duration
        )


        nanoseconds = int(
            round(
                (
                    duration
                    -
                    seconds
                )
                *
                1_000_000_000
            )
        )


        if nanoseconds >= 1_000_000_000:

            seconds += 1

            nanoseconds -= (
                1_000_000_000
            )


        point.time_from_start.sec = (
            seconds
        )

        point.time_from_start.nanosec = (
            nanoseconds
        )


        goal.trajectory.points = [
            point
        ]


        # -----------------------------------------------------
        # Layer 05-06 shadow nominal handoff.
        #
        # This is NOT an actuator command and has no JTC
        # connection. It mirrors the fully validated Dashboard
        # trajectory for position-reference coordination
        # development.
        # -----------------------------------------------------

        nominal_candidate = JointTrajectory()

        nominal_candidate.header.stamp = (
            self.get_clock().now().to_msg()
        )

        nominal_candidate.joint_names = list(
            goal.trajectory.joint_names
        )

        nominal_point = JointTrajectoryPoint()

        nominal_point.positions = list(
            point.positions
        )

        nominal_point.time_from_start.sec = (
            point.time_from_start.sec
        )

        nominal_point.time_from_start.nanosec = (
            point.time_from_start.nanosec
        )

        nominal_candidate.points = [
            nominal_point
        ]

        # -----------------------------------------------------
        # Ownership-mode split.
        # -----------------------------------------------------

        if self._ownership_mode == "nominal_only":

            # The Dashboard's responsibility ends after local
            # 23-joint validation and nominal publication.
            #
            # Do NOT publish SUCCEEDED here. Execution completion
            # must eventually come from the coordinator/JTC path.
            nominal_candidate.header.stamp = (
                self.get_clock().now().to_msg()
            )

            self._nominal_candidate_publisher.publish(
                nominal_candidate
            )

            self._publish_state(
                request_id=request_id,
                stage="NOMINAL_PUBLISHED",
                accepted=True,
                reason=(
                    "validated Dashboard nominal published; "
                    "no direct JTC goal sent"
                ),
            )

            return


        # direct_jtc keeps the previously validated semantics:
        # publish the nominal only after JTC accepts the goal.
        self._pending_nominal_candidate = (
            nominal_candidate
        )

        self._active = True

        self._active_request_id = (
            request_id
        )


        self._publish_state(
            request_id=request_id,
            stage="VALIDATED",
            accepted=True,
            reason=(
                "23-joint Layer 05-03 "
                "preflight safety validation passed"
            ),
        )


        self.get_logger().info(
            "Layer09-07 goal send begin: "
            + request_id
        )

        self._goal_send_future = (
            self._action_client.send_goal_async(
                goal
            )
        )

        self.get_logger().info(
            "Layer09-07 goal future created: "
            + request_id
        )

        self._goal_send_future.add_done_callback(
            self._goal_response_callback
        )


    # =========================================================
    # Action callbacks
    # =========================================================

    def _goal_response_callback(
        self,
        future,
    ):

        self.get_logger().info(
            "Layer09-07 goal response callback entered"
        )

        request_id = (
            self._active_request_id
            or
            ""
        )


        try:

            goal_handle = (
                future.result()
            )

        except Exception as exc:

            self._publish_state(
                request_id=request_id,
                stage="FAILED",
                accepted=False,
                reason=(
                    "goal send failed: "
                    + str(exc)
                ),
            )

            self._clear_active()

            return


        if not goal_handle.accepted:

            self._publish_state(
                request_id=request_id,
                stage="REJECTED",
                accepted=False,
                reason=(
                    "JointTrajectoryController "
                    "rejected the goal"
                ),
            )

            self._clear_active()

            return


        # -----------------------------------------------------
        # Layer 05-06 accepted nominal handoff.
        #
        # Reaching this point means:
        #
        #   goal_handle.accepted == True
        #
        # Therefore the shadow nominal now represents a
        # trajectory accepted by the active JTC command path.
        # -----------------------------------------------------

        if self._pending_nominal_candidate is None:

            self._publish_state(
                request_id=request_id,
                stage="FAILED",
                accepted=False,
                reason=(
                    "JTC accepted the goal but no pending "
                    "Dashboard nominal candidate exists"
                ),
            )

            self._clear_active()

            return


        self._pending_nominal_candidate.header.stamp = (
            self.get_clock().now().to_msg()
        )


        self._nominal_candidate_publisher.publish(
            self._pending_nominal_candidate
        )


        self._pending_nominal_candidate = None


        self.get_logger().info(
            "Layer09-07 goal accepted: "
            + request_id
        )

        self._publish_state(
            request_id=request_id,
            stage="GOAL_ACCEPTED",
            accepted=True,
            reason=(
                "JointTrajectoryController "
                "accepted the goal"
            ),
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

        self.get_logger().info(
            "Layer09-07 result callback entered"
        )

        request_id = (
            self._active_request_id
            or
            ""
        )


        try:

            wrapper = (
                future.result()
            )

            result = (
                wrapper.result
            )


            error_code = int(
                result.error_code
            )


            error_string = str(
                result.error_string
            )


            action_status = int(
                wrapper.status
            )


            if error_code == 0:

                stage = "SUCCEEDED"

                accepted = True

                reason = (
                    "position trajectory completed"
                )

            else:

                stage = "ABORTED"

                accepted = False

                reason = (
                    "position trajectory controller "
                    "reported an error"
                )


            self._publish_state(
                request_id=request_id,
                stage=stage,
                accepted=accepted,
                reason=reason,
                action_status=action_status,
                error_code=error_code,
                error_string=error_string,
            )


        except Exception as exc:

            self._publish_state(
                request_id=request_id,
                stage="FAILED",
                accepted=False,
                reason=(
                    "result handling failed: "
                    + str(exc)
                ),
            )


        finally:

            self._clear_active()


    def _clear_active(
        self,
    ):

        previous_request_id = (
            self._active_request_id
        )

        self._active = False

        self._active_request_id = None

        self._goal_send_future = None
        self._goal_result_future = None

        self.get_logger().info(
            "Layer09-07 active request cleared: "
            + str(previous_request_id)
        )

        self._pending_nominal_candidate = None


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = (
        PositionTrajectoryClient()
    )


    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:

        pass


    node.destroy_node()

    rclpy.shutdown()


if __name__ == "__main__":

    main()
