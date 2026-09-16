"""Layer 05-03 sequential synchronized-position action executor.

Architecture:

Dashboard action
    -> /dashboard_bridge/position_action/command
    -> validate ALL pose steps before motion
    -> /dashboard_bridge/position_trajectory/command
    -> existing Layer 05-03 single-pose safety gate
    -> FollowJointTrajectory
    -> wait for SUCCEEDED
    -> next pose

The action is aborted immediately if any step is rejected,
fails, or is aborted.

Loopable metadata is preserved, but this executor intentionally
runs exactly one action cycle for now.
"""

from __future__ import annotations

import json
import uuid

import rclpy

from rclpy.node import Node

from std_msgs.msg import String

from humanoid_dashboard_bridge.position_trajectory_contract import (
    POSITION_COMMAND_JOINT_COUNT,
    validate_position_trajectory_command,
)


class PositionActionClient(Node):

    REQUEST_TOPIC = (
        "/dashboard_bridge/"
        "position_action/command"
    )

    POSITION_CANCEL_TOPIC = (
        "/dashboard_bridge/"
        "position_trajectory/cancel"
    )

    STATE_TOPIC = (
        "/dashboard_bridge/"
        "position_action/state"
    )

    CANCEL_TOPIC = (
        "/dashboard_bridge/"
        "position_action/cancel"
    )

    POSITION_REQUEST_TOPIC = (
        "/dashboard_bridge/"
        "position_trajectory/command"
    )

    POSITION_STATE_TOPIC = (
        "/dashboard_bridge/"
        "position_trajectory/state"
    )

    HANDOFF_DELAY_SEC = 0.10


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_position_action_client"
        )

        self._position_cancel_publisher = (
            self.create_publisher(
                String,
                self.POSITION_CANCEL_TOPIC,
                10,
            )
        )

        self._cancel_subscription = (
            self.create_subscription(
                String,
                self.CANCEL_TOPIC,
                self._cancel_callback,
                10,
            )
        )

        self._cancel_requested = False

        self._state_publisher = (
            self.create_publisher(
                String,
                self.STATE_TOPIC,
                10,
            )
        )


        self._position_request_publisher = (
            self.create_publisher(
                String,
                self.POSITION_REQUEST_TOPIC,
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


        self._position_state_subscription = (
            self.create_subscription(
                String,
                self.POSITION_STATE_TOPIC,
                self._position_state_callback,
                10,
            )
        )


        self._active = False

        self._request_id = None

        self._action_name = None

        self._steps = []

        self._step_index = 0

        self._current_step_request_id = None

        self._sequence = 0

        self._handoff_timer = None


        self.get_logger().info(
            "Layer 05-03 sequential position action client enabled"
        )

        self.get_logger().info(
            "request_topic="
            + self.REQUEST_TOPIC
        )

        self.get_logger().info(
            "state_topic="
            + self.STATE_TOPIC
        )


    # =========================================================
    # State
    # =========================================================

    def _publish_state(
        self,
        *,
        request_id,
        stage,
        accepted,
        reason,
        step_index=None,
        step_count=None,
        pose_id=None,
        pose_name=None,
        step_request_id=None,
    ):

        self._sequence += 1


        payload = {
            "schema_version":
                "humanoid.dashboard.position-action-state.v1",

            "sequence":
                self._sequence,

            "request_id":
                request_id,

            "action_name":
                self._action_name,

            "stage":
                stage,

            "accepted":
                bool(
                    accepted
                ),

            "reason":
                str(
                    reason
                ),

            "step_index":
                step_index,

            "step_count":
                step_count,

            "pose_id":
                pose_id,

            "pose_name":
                pose_name,

            "step_request_id":
                step_request_id,

            "command_joint_count":
                POSITION_COMMAND_JOINT_COUNT,

            "execution_policy":
                "ONE_CYCLE_SEQUENTIAL",

            "controller":
                "position_trajectory_controller",

            "simulation_only":
                True,
        }


        message = String()

        message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
        )


        self._state_publisher.publish(
            message
        )


    # =========================================================
    # Complete action preflight
    # =========================================================

    def _normalize_action(
        self,
        data,
    ):

        steps = data.get(
            "steps",
            []
        )


        if (
            not isinstance(
                steps,
                list,
            )
            or
            len(steps) == 0
        ):

            raise ValueError(
                "position action requires at least one pose step"
            )


        normalized_steps = []


        for index, raw_step in enumerate(
            steps
        ):

            if not isinstance(
                raw_step,
                dict,
            ):

                raise ValueError(
                    f"step {index + 1}: must be a JSON object"
                )


            normalized = (
                validate_position_trajectory_command(
                    joint_names=
                        raw_step.get(
                            "joint_names",
                            [],
                        ),

                    positions=
                        raw_step.get(
                            "positions",
                            [],
                        ),

                    transition_duration_sec=
                        raw_step.get(
                            "transition_duration_sec",
                            0.0,
                        ),
                )
            )


            normalized_steps.append(
                {
                    "sequence":
                        index + 1,

                    "pose_id":
                        raw_step.get(
                            "pose_id"
                        ),

                    "pose_name":
                        str(
                            raw_step.get(
                                "pose_name"
                            )
                            or
                            f"pose_{index + 1}"
                        ),

                    "joint_names":
                        normalized[
                            "joint_names"
                        ],

                    "positions":
                        normalized[
                            "positions"
                        ],

                    "transition_duration_sec":
                        normalized[
                            "transition_duration_sec"
                        ],
                }
            )


        return normalized_steps


    # =========================================================
    # Action request
    # =========================================================

    def _request_callback(
        self,
        message,
    ):

        try:

            data = json.loads(
                message.data
            )

        except Exception as exc:

            self._publish_state(
                request_id=
                    "invalid-json",

                stage=
                    "REJECTED",

                accepted=
                    False,

                reason=
                    "invalid JSON: "
                    + str(
                        exc
                    ),
            )

            return


        if not isinstance(
            data,
            dict,
        ):

            self._publish_state(
                request_id=
                    "invalid-request",

                stage=
                    "REJECTED",

                accepted=
                    False,

                reason=
                    "action request must be a JSON object",
            )

            return


        request_id = str(
            data.get(
                "request_id"
            )
            or
            (
                "position-action-"
                +
                uuid.uuid4().hex
            )
        )


        if self._active:

            self._publish_state(
                request_id=
                    request_id,

                stage=
                    "REJECTED",

                accepted=
                    False,

                reason=
                    "another position action is currently active",

                step_count=
                    len(
                        self._steps
                    ),
            )

            return


        self._action_name = str(
            data.get(
                "action_name"
            )
            or
            "unnamed_position_action"
        )


        # -----------------------------------------------------
        # IMPORTANT:
        # Validate EVERY pose before starting Pose 1.
        # -----------------------------------------------------

        try:

            normalized_steps = (
                self._normalize_action(
                    data
                )
            )

        except (
            TypeError,
            ValueError,
        ) as exc:

            self._publish_state(
                request_id=
                    request_id,

                stage=
                    "REJECTED",

                accepted=
                    False,

                reason=
                    "complete-action preflight rejection: "
                    + str(
                        exc
                    ),
            )

            self._action_name = None

            return


        self._active = True

        self._request_id = (
            request_id
        )

        self._steps = (
            normalized_steps
        )

        self._step_index = 0

        self._current_step_request_id = None


        self._publish_state(
            request_id=
                request_id,

            stage=
                "VALIDATED",

            accepted=
                True,

            reason=
                "all action pose steps passed Layer 05-03 "
                "23-joint preflight validation",

            step_index=
                0,

            step_count=
                len(
                    self._steps
                ),
        )


        self._send_current_step()


    # =========================================================
    # Sequential pose dispatch
    # =========================================================

    def _send_current_step(
        self,
    ):

        if not self._active:

            return


        if (
            self._step_index < 0
            or
            self._step_index >= len(
                self._steps
            )
        ):

            self._abort(
                "internal action step index is invalid"
            )

            return


        step = self._steps[
            self._step_index
        ]


        step_request_id = (
            str(
                self._request_id
            )
            +
            ":step:"
            +
            str(
                self._step_index + 1
            )
        )


        self._current_step_request_id = (
            step_request_id
        )


        payload = {
            "request_id":
                step_request_id,

            "pose_id":
                step[
                    "pose_id"
                ],

            "pose_name":
                step[
                    "pose_name"
                ],

            "source":
                "DASHBOARD_POSITION_ACTION",

            "joint_names":
                step[
                    "joint_names"
                ],

            "positions":
                step[
                    "positions"
                ],

            "transition_duration_sec":
                step[
                    "transition_duration_sec"
                ],

            "simulation_only":
                True,

            "physical_output":
                False,
        }


        message = String()

        message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
        )


        self._position_request_publisher.publish(
            message
        )


        self._publish_state(
            request_id=
                self._request_id,

            stage=
                "STEP_SENT",

            accepted=
                True,

            reason=
                "pose step submitted to Layer 05-03 "
                "single-pose safety gate",

            step_index=
                self._step_index + 1,

            step_count=
                len(
                    self._steps
                ),

            pose_id=
                step[
                    "pose_id"
                ],

            pose_name=
                step[
                    "pose_name"
                ],

            step_request_id=
                step_request_id,
        )


    def _schedule_next_step(
        self,
    ):

        if self._handoff_timer is not None:

            self._handoff_timer.cancel()

            self._handoff_timer = None


        self._handoff_timer = (
            self.create_timer(
                self.HANDOFF_DELAY_SEC,
                self._handoff_callback,
            )
        )


    def _handoff_callback(
        self,
    ):

        timer = self._handoff_timer

        self._handoff_timer = None


        if timer is not None:

            timer.cancel()


        if (
            self._active
            and
            not self._cancel_requested
        ):
            self._send_current_step()


    def _cancel_callback(
        self,
        message,
    ):
        try:
            data = json.loads(
                message.data
            )

            request_id = str(
                data.get(
                    "request_id",
                    "",
                )
            )

        except Exception as exc:
            self.get_logger().error(
                "Invalid position-action cancel request: "
                + str(exc)
            )
            return

        if not self._active:
            self._publish_state(
                request_id=
                    request_id
                    or
                    "none",
                stage="CANCELED",
                accepted=True,
                reason="no active action to cancel",
            )
            return

        if (
            request_id
            and
            self._request_id
            and
            request_id
            !=
            self._request_id
        ):
            self._publish_state(
                request_id=request_id,
                stage="REJECTED",
                accepted=False,
                reason=(
                    "cancel request_id does not match "
                    "active action"
                ),
            )
            return

        self._cancel_requested = True

        if self._handoff_timer is not None:
            self._handoff_timer.cancel()
            self._handoff_timer = None

        self._publish_state(
            request_id=
                self._request_id
                or
                request_id
                or
                "unknown",
            stage="CANCELING",
            accepted=True,
            reason="user requested action cancellation",
            step_index=
                self._step_index + 1
                if self._steps
                else None,
            step_count=
                len(self._steps),
            step_request_id=
                self._current_step_request_id,
        )

        if self._current_step_request_id:
            payload = {
                "request_id":
                    self._current_step_request_id,
                "command":
                    "CANCEL",
                "reason":
                    "USER_CANCEL",
                "source":
                    "DASHBOARD_MOTIONS_POSITION",
                "simulation_only":
                    True,
                "physical_output":
                    False,
            }

            cancel_message = String()

            cancel_message.data = json.dumps(
                payload,
                separators=(
                    ",",
                    ":",
                ),
            )

            self._position_cancel_publisher.publish(
                cancel_message
            )
        else:
            self._publish_state(
                request_id=
                    self._request_id
                    or
                    "unknown",
                stage="CANCELED",
                accepted=True,
                reason="action canceled before pose dispatch",
            )

            self._clear_active()


    # =========================================================
    # Observe single-pose trajectory result
    # =========================================================

    def _position_state_callback(
        self,
        message,
    ):

        if not self._active:

            return


        try:

            state = json.loads(
                message.data
            )

        except Exception:

            return


        if (
            state.get(
                "request_id"
            )
            !=
            self._current_step_request_id
        ):

            return


        stage = str(
            state.get(
                "stage"
            )
            or
            ""
        )


        step = self._steps[
            self._step_index
        ]


        common = {
            "request_id":
                self._request_id,

            "step_index":
                self._step_index + 1,

            "step_count":
                len(
                    self._steps
                ),

            "pose_id":
                step[
                    "pose_id"
                ],

            "pose_name":
                step[
                    "pose_name"
                ],

            "step_request_id":
                self._current_step_request_id,
        }


        if stage == "VALIDATED":

            self._publish_state(
                **common,

                stage=
                    "STEP_VALIDATED",

                accepted=
                    True,

                reason=
                    state.get(
                        "reason"
                    )
                    or
                    "pose step validated",
            )

            return


        if stage == "GOAL_ACCEPTED":

            self._publish_state(
                **common,

                stage=
                    "STEP_ACTIVE",

                accepted=
                    True,

                reason=
                    state.get(
                        "reason"
                    )
                    or
                    "JointTrajectoryController accepted pose step",
            )

            return

        if stage in (
            "CANCELED",
            "CANCELLED",
        ):
            self._publish_state(
                **common,
                stage="CANCELED",
                accepted=True,
                reason=(
                    state.get(
                        "reason"
                    )
                    or
                    "active pose trajectory canceled"
                ),
            )

            self._clear_active()
            return


        if stage == "SUCCEEDED":

            self._publish_state(
                **common,

                stage=
                    "STEP_SUCCEEDED",

                accepted=
                    True,

                reason=
                    state.get(
                        "reason"
                    )
                    or
                    "pose step succeeded",
            )


            if (
                self._step_index + 1
                >=
                len(
                    self._steps
                )
            ):
            
                self._publish_state(
                    request_id=
                        self._request_id,
            
                    stage=
                        "SUCCEEDED",
            
                    accepted=
                        True,
            
                    reason=
                        "all action pose steps completed successfully",
            
                    step_index=
                        len(
                            self._steps
                        ),
            
                    step_count=
                        len(
                            self._steps
                        ),
                )
            
                self._clear_active()
                return
            
            if self._cancel_requested:
            
                self._publish_state(
                    **common,
                    stage=
                        "CANCELED",
                    accepted=
                        True,
                    reason=(
                        "action cancellation requested; "
                        "next pose suppressed"
                    ),
                )
            
                self._clear_active()
                return
            
            self._step_index += 1

            # The single-pose client publishes SUCCEEDED just
            # before clearing its own active flag. A small delay
            # prevents a false overlap rejection during handoff.
            self._schedule_next_step()

            return


        if stage in (
            "REJECTED",
            "ABORTED",
            "FAILED",
        ):

            self._publish_state(
                **common,

                stage=
                    "ABORTED",

                accepted=
                    False,

                reason=(
                    f"pose step {self._step_index + 1} "
                    f"{stage.lower()}: "
                    +
                    str(
                        state.get(
                            "reason"
                        )
                        or
                        state.get(
                            "error_string"
                        )
                        or
                        "unknown trajectory failure"
                    )
                ),
            )


            self._clear_active()


    # =========================================================
    # Lifecycle
    # =========================================================

    def _abort(
        self,
        reason,
    ):

        self._publish_state(
            request_id=
                self._request_id
                or
                "unknown",

            stage=
                "ABORTED",

            accepted=
                False,

            reason=
                reason,

            step_index=
                self._step_index + 1
                if self._steps
                else
                None,

            step_count=
                len(
                    self._steps
                ),
        )


        self._clear_active()


    def _clear_active(
        self,
    ):
        self._cancel_requested = False

        if self._handoff_timer is not None:

            self._handoff_timer.cancel()

            self._handoff_timer = None


        self._active = False

        self._request_id = None

        self._action_name = None

        self._steps = []

        self._step_index = 0

        self._current_step_request_id = None


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node = PositionActionClient()

    try:
        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:
        try:
            node.destroy_node()
        except Exception:
            pass


if __name__ == "__main__":
    main()
