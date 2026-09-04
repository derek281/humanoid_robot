"""Virtual multi-pose action execution backend.

Dashboard 02-58.

Each action:
- acquires ACTION motion ownership,
- executes saved pose steps sequentially,
- sends every step through the existing 02-52 safety gate,
- waits for the correlated safety decision,
- releases ACTION ownership after completion or failure.

No physical output exists.
"""

from __future__ import annotations

import json
import math
import time
import uuid

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class DashboardActionExecutionBackend:

    REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/action/execute_request"
    )

    STATE_TOPIC=(
        "/dashboard_bridge/virtual/action/execution_state"
    )

    JOINT_REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/joint_command_request"
    )

    SAFETY_DECISION_TOPIC=(
        "/dashboard_bridge/virtual/safety/joint_command_decision"
    )

    CANCEL_TOPIC=(
        "/dashboard_bridge/virtual/action/cancel_request"
    )


    POSITION_LIMIT=3.2

    DECISION_TIMEOUT_SEC=1.5

    MAX_STEP_DURATION_SEC=60.0


    def __init__(
        self,
        node,
        arbitrator,
    ):

        self._node=node
        self._arbitrator=arbitrator

        self._sequence=0

        self._active=False

        self._action_request_id=None
        self._action_id=None
        self._action_name=""
        self._steps=[]

        self._step_index=0

        self._pending_step_request_id=None
        self._pending_started=None

        self._step_delay_deadline=None


        self._state_publisher=(
            node.create_publisher(
                String,
                self.STATE_TOPIC,
                10,
            )
        )


        self._joint_request_publisher=(
            node.create_publisher(
                String,
                self.JOINT_REQUEST_TOPIC,
                10,
            )
        )


        self._request_subscription=(
            node.create_subscription(
                String,
                self.REQUEST_TOPIC,
                self._request_callback,
                10,
            )
        )


        self._decision_subscription=(
            node.create_subscription(
                String,
                self.SAFETY_DECISION_TOPIC,
                self._decision_callback,
                10,
            )
        )

        self._cancel_subscription=(
            node.create_subscription(
                String,
                self.CANCEL_TOPIC,
                self._cancel_callback,
                10,
            )
        )


        self._timer=(
            node.create_timer(
                0.05,
                self._timer_callback,
            )
        )


        node.get_logger().info(
            "Virtual action execution backend enabled"
        )

        node.get_logger().info(
            "action_request_topic="
            + self.REQUEST_TOPIC
        )

        node.get_logger().info(
            "every action step uses 02-52 safety gate"
        )

        node.get_logger().info(
            "action_cancel_topic="
            + self.CANCEL_TOPIC
        )

        node.get_logger().info(
            "physical_output=false"
        )


    # =========================================================
    # State
    # =========================================================

    def _publish_state(
        self,
        *,
        accepted,
        reason,
        active,
        step_index=None,
        step_count=None,
        step_request_id="",
    ):

        self._sequence += 1


        message=String()


        message.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.action-execution-state.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "accepted":
                    bool(
                        accepted
                    ),

                "reason":
                    str(
                        reason
                    ),

                "active":
                    bool(
                        active
                    ),

                "action_request_id":
                    (
                        self._action_request_id
                        or
                        ""
                    ),

                "action_id":
                    self._action_id,

                "action_name":
                    self._action_name,

                "step_index":
                    step_index,

                "step_count":
                    (
                        step_count
                        if step_count is not None
                        else len(
                            self._steps
                        )
                    ),

                "step_request_id":
                    str(
                        step_request_id
                    ),

                "motion_owner":
                    (
                        self._arbitrator.owner
                        or
                        "NONE"
                    ),

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "physical_estop_authority":
                    False,
                "stop_behavior":
                    "HOLD_LAST_VIRTUAL_TARGET",

            },
            separators=(
                ",",
                ":",
            ),
        )


        self._state_publisher.publish(
            message
        )


    # =========================================================
    # Validation
    # =========================================================

    def _normalize_step(
        self,
        raw,
    ):

        names=raw.get(
            "joint_names",
            [],
        )


        positions=raw.get(
            "positions",
            [],
        )


        if names != list(
            CANONICAL_JOINTS
        ):

            raise ValueError(
                "canonical joint order required"
            )


        if len(
            positions
        ) != JOINT_COUNT:

            raise ValueError(
                "20 positions required"
            )


        normalized=[
            float(
                value
            )

            for value
            in positions
        ]


        if not all(
            math.isfinite(
                value
            )
            and
            abs(
                value
            )
            <=
            self.POSITION_LIMIT

            for value
            in normalized
        ):

            raise ValueError(
                "invalid joint position"
            )


        duration=float(
            raw.get(
                "duration",
                0.0,
            )
        )


        if (
            not math.isfinite(
                duration
            )
            or
            duration < 0.0
            or
            duration >
            self.MAX_STEP_DURATION_SEC
        ):

            raise ValueError(
                "invalid step duration"
            )


        return {
            "joint_names":
                list(
                    CANONICAL_JOINTS
                ),

            "positions":
                normalized,

            "duration":
                duration,

            "pose_id":
                raw.get(
                    "pose_id"
                ),

            "pose_name":
                str(
                    raw.get(
                        "pose_name",
                        "",
                    )
                ),
        }


    # =========================================================
    # Ownership / lifecycle
    # =========================================================

    def _release_owner(
        self,
    ):

        if (
            self._arbitrator.owner
            ==
            "ACTION"
        ):

            self._arbitrator.release(
                "ACTION"
            )


    def _clear(
        self,
    ):

        self._active=False

        self._action_request_id=None
        self._action_id=None
        self._action_name=""

        self._steps=[]

        self._step_index=0

        self._pending_step_request_id=None
        self._pending_started=None

        self._step_delay_deadline=None


    def _fail(
        self,
        reason,
    ):

        request_id=(
            self._action_request_id
            or
            ""
        )

        action_id=(
            self._action_id
        )

        action_name=(
            self._action_name
        )

        step_index=(
            self._step_index
        )

        step_count=len(
            self._steps
        )


        self._release_owner()


        self._active=False

        self._pending_step_request_id=None
        self._pending_started=None
        self._step_delay_deadline=None


        self._publish_state(
            accepted=False,
            reason=reason,
            active=False,
            step_index=step_index,
            step_count=step_count,
        )


        self._clear()


    def _complete(
        self,
    ):

        step_count=len(
            self._steps
        )


        self._release_owner()

        self._active=False


        self._publish_state(
            accepted=True,
            reason="ACTION_COMPLETED",
            active=False,
            step_index=(
                step_count - 1
                if step_count
                else None
            ),
            step_count=step_count,
        )


        self._clear()


    # =========================================================
    # Step submission
    # =========================================================

    def _submit_current_step(
        self,
    ):

        if not self._active:

            return


        if (
            self._step_index
            >=
            len(
                self._steps
            )
        ):

            self._complete()

            return


        step=self._steps[
            self._step_index
        ]


        step_request_id=(
            f"{self._action_request_id}"
            f":step:{self._step_index}"
            ":"
            +
            uuid.uuid4().hex[
                :8
            ]
        )


        self._pending_step_request_id=(
            step_request_id
        )

        self._pending_started=(
            time.monotonic()
        )


        command=String()


        command.data=json.dumps(
            {
                "request_id":
                    step_request_id,

                "source":
                    "ACTION_EXECUTION",

                "joint_names":
                    step[
                        "joint_names"
                    ],

                "positions":
                    step[
                        "positions"
                    ],

                "simulation_only":
                    True,

                "physical_output":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._joint_request_publisher.publish(
            command
        )


        self._publish_state(
            accepted=True,
            reason="ACTION_STEP_SUBMITTED_TO_SAFETY_GATE",
            active=True,
            step_index=self._step_index,
            step_request_id=step_request_id,
        )


    # =========================================================
    # Action request
    # =========================================================

    def _request_callback(
        self,
        message,
    ):

        try:

            data=json.loads(
                message.data
            )


            if self._active:

                self._publish_state(
                    accepted=False,
                    reason="ACTION_EXECUTION_BUSY",
                    active=True,
                    step_index=self._step_index,
                )

                return


            if (
                data.get(
                    "simulation_only"
                )
                is not True
            ):

                raise ValueError(
                    "simulation_only must be true"
                )


            if (
                data.get(
                    "physical_output"
                )
                is not False
            ):

                raise ValueError(
                    "physical_output must be false"
                )


            raw_steps=data.get(
                "steps",
                [],
            )


            if (
                not isinstance(
                    raw_steps,
                    list,
                )
                or
                len(
                    raw_steps
                )
                == 0
            ):

                raise ValueError(
                    "action must contain at least one step"
                )


            steps=[

                self._normalize_step(
                    step
                )

                for step
                in raw_steps
            ]


            acquired,reason=(
                self._arbitrator.acquire(
                    "ACTION"
                )
            )


            if not acquired:

                self._publish_state(
                    accepted=False,
                    reason=reason,
                    active=False,
                )

                return


            self._action_request_id=str(
                data.get(
                    "request_id"
                )
                or
                (
                    "action-"
                    +
                    uuid.uuid4().hex
                )
            )


            self._action_id=data.get(
                "action_id"
            )


            self._action_name=str(
                data.get(
                    "action_name",
                    "",
                )
            )


            self._steps=steps

            self._step_index=0
            self._active=True


            self._publish_state(
                accepted=True,
                reason="ACTION_STARTED",
                active=True,
                step_index=0,
            )


            self._submit_current_step()


        except Exception as exc:

            self._release_owner()


            self._publish_state(
                accepted=False,
                reason=(
                    "ACTION_REQUEST_REJECTED:"
                    +
                    type(
                        exc
                    ).__name__
                ),
                active=False,
            )


            self._clear()


    # =========================================================
    # Safety decision
    # =========================================================

    def _decision_callback(
        self,
        message,
    ):

        if (
            not self._active
            or
            self._pending_step_request_id
            is None
        ):

            return


        try:

            data=json.loads(
                message.data
            )


            if (
                data.get(
                    "request_id"
                )
                !=
                self._pending_step_request_id
            ):

                return


            if (
                data.get(
                    "source"
                )
                !=
                "ACTION_EXECUTION"
            ):

                return


            accepted=(
                data.get(
                    "accepted"
                )
                is True
            )


            gate_reason=str(
                data.get(
                    "reason",
                    "UNKNOWN",
                )
            )


            step_request_id=(
                self._pending_step_request_id
            )


            self._pending_step_request_id=None
            self._pending_started=None


            if not accepted:

                self._fail(
                    "ACTION_BLOCKED_BY_SAFETY_GATE:"
                    +
                    gate_reason
                )

                return


            step=self._steps[
                self._step_index
            ]


            self._publish_state(
                accepted=True,
                reason=(
                    "ACTION_STEP_FORWARDED_TO_"
                    "VIRTUAL_ROS2_CONTROL"
                ),
                active=True,
                step_index=self._step_index,
                step_request_id=step_request_id,
            )


            self._step_delay_deadline=(
                time.monotonic()
                +
                step[
                    "duration"
                ]
            )


        except Exception:

            self._fail(
                "ACTION_DECISION_PROCESSING_ERROR"
            )


    # =========================================================
    # Cancellation / software STOP
    # =========================================================

    def _cancel_callback(
        self,
        message,
    ):

        try:

            data=json.loads(
                message.data
            )


            if (
                data.get(
                    "simulation_only"
                )
                is not True
            ):

                raise ValueError(
                    "simulation_only must be true"
                )


            if (
                data.get(
                    "physical_output"
                )
                is not False
            ):

                raise ValueError(
                    "physical_output must be false"
                )


            command=str(
                data.get(
                    "command",
                    "",
                )
            ).upper()


            if command != "CANCEL":

                raise ValueError(
                    "unsupported action control command"
                )


            cancel_reason=str(
                data.get(
                    "reason",
                    "USER_CANCEL",
                )
            ).upper()


            if not self._active:

                self._publish_state(
                    accepted=True,
                    reason="NO_ACTIVE_ACTION_TO_CANCEL",
                    active=False,
                    step_index=None,
                )

                return


            current_step=(
                self._step_index
            )

            step_count=len(
                self._steps
            )


            # Immediately invalidate all pending sequencing.
            self._pending_step_request_id=None
            self._pending_started=None
            self._step_delay_deadline=None

            self._active=False


            # Cancellation stops future commands.
            # We deliberately do NOT command all joints to zero.
            # The virtual controller keeps its last commanded target.
            self._release_owner()


            self._publish_state(
                accepted=True,
                reason=(
                    "ACTION_CANCELLED:"
                    +
                    cancel_reason
                ),
                active=False,
                step_index=current_step,
                step_count=step_count,
            )


            self._clear()


        except Exception as exc:

            self._publish_state(
                accepted=False,
                reason=(
                    "ACTION_CANCEL_REQUEST_REJECTED:"
                    +
                    type(
                        exc
                    ).__name__
                ),
                active=self._active,
                step_index=(
                    self._step_index
                    if self._active
                    else None
                ),
            )


    # =========================================================
    # Timer
    # =========================================================

    def _timer_callback(
        self,
    ):

        if not self._active:

            return


        now=time.monotonic()


        # Safety decision timeout.
        if (
            self._pending_step_request_id
            is not None
            and
            self._pending_started
            is not None
        ):

            if (
                now
                -
                self._pending_started
                >
                self.DECISION_TIMEOUT_SEC
            ):

                self._fail(
                    "ACTION_SAFETY_DECISION_TIMEOUT"
                )

            return


        # Waiting for current pose duration.
        if (
            self._step_delay_deadline
            is not None
        ):

            if now < self._step_delay_deadline:

                return


            self._step_delay_deadline=None

            self._step_index += 1


            if (
                self._step_index
                >=
                len(
                    self._steps
                )
            ):

                self._complete()

                return


            self._submit_current_step()
