"""Profile-based HumanoidState input router."""

from __future__ import annotations

import json
import time
from enum import Enum
from typing import Optional

import rclpy
from humanoid_control_msgs.msg import HumanoidState
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_msgs.msg import String


ROUTER_SCHEMA_VERSION = "1.0"

PROFILE_MUJOCO = "mujoco"
PROFILE_REAL = "real"
PROFILE_AUTO_FAILOVER = "auto_failover"

SOURCE_MUJOCO = "mujoco"
SOURCE_REAL = "real"

VALID_PROFILES = {
    PROFILE_MUJOCO,
    PROFILE_REAL,
    PROFILE_AUTO_FAILOVER,
}


class RouterState(str, Enum):
    """Operational state of the source router."""

    WAITING = "WAITING"
    ACTIVE_MUJOCO = "ACTIVE_MUJOCO"
    ACTIVE_REAL = "ACTIVE_REAL"
    DEGRADED_SIMULATION_FALLBACK = (
        "DEGRADED_SIMULATION_FALLBACK"
    )


class HumanoidStateInputRouter(Node):
    """Route one selected HumanoidState source to the canonical topic."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_state_input_router"
        )

        self.declare_parameter(
            "input_profile",
            PROFILE_REAL,
        )
        self.declare_parameter(
            "mujoco_input_topic",
            "/humanoid/state/synchronized/mujoco",
        )
        self.declare_parameter(
            "real_input_topic",
            "/humanoid/state/synchronized/real",
        )
        self.declare_parameter(
            "canonical_output_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "status_topic",
            "/humanoid/state/input_router_status",
        )
        self.declare_parameter(
            "mujoco_timeout_sec",
            0.350,
        )
        self.declare_parameter(
            "real_timeout_sec",
            0.350,
        )
        self.declare_parameter(
            "failback_stable_sec",
            1.000,
        )
        self.declare_parameter(
            "minimum_switch_interval_sec",
            0.500,
        )
        self.declare_parameter(
            "check_period_sec",
            0.050,
        )

        self.input_profile = str(
            self.get_parameter(
                "input_profile"
            ).value
        ).strip().lower()

        if self.input_profile not in VALID_PROFILES:
            raise ValueError(
                "input_profile must be one of "
                "'mujoco', 'real', or 'auto_failover'; "
                f"received {self.input_profile!r}."
            )

        self.mujoco_input_topic = str(
            self.get_parameter(
                "mujoco_input_topic"
            ).value
        )
        self.real_input_topic = str(
            self.get_parameter(
                "real_input_topic"
            ).value
        )
        self.canonical_output_topic = str(
            self.get_parameter(
                "canonical_output_topic"
            ).value
        )
        self.status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self.source_timeouts = {
            SOURCE_MUJOCO: float(
                self.get_parameter(
                    "mujoco_timeout_sec"
                ).value
            ),
            SOURCE_REAL: float(
                self.get_parameter(
                    "real_timeout_sec"
                ).value
            ),
        }

        self.failback_stable_sec = float(
            self.get_parameter(
                "failback_stable_sec"
            ).value
        )
        self.minimum_switch_interval_sec = float(
            self.get_parameter(
                "minimum_switch_interval_sec"
            ).value
        )
        self.check_period_sec = float(
            self.get_parameter(
                "check_period_sec"
            ).value
        )

        for source_name, timeout_sec in (
            self.source_timeouts.items()
        ):
            if timeout_sec <= 0.0:
                raise ValueError(
                    f"{source_name}_timeout_sec "
                    "must be positive."
                )

        if self.failback_stable_sec < 0.0:
            raise ValueError(
                "failback_stable_sec must be nonnegative."
            )

        if self.minimum_switch_interval_sec < 0.0:
            raise ValueError(
                "minimum_switch_interval_sec "
                "must be nonnegative."
            )

        if self.check_period_sec <= 0.0:
            raise ValueError(
                "check_period_sec must be positive."
            )

        self.last_arrival: dict[
            str,
            Optional[float],
        ] = {
            SOURCE_MUJOCO: None,
            SOURCE_REAL: None,
        }

        self.last_input_sequence: dict[
            str,
            Optional[int],
        ] = {
            SOURCE_MUJOCO: None,
            SOURCE_REAL: None,
        }

        self.selected_source: Optional[str]

        if self.input_profile == PROFILE_MUJOCO:
            self.selected_source = SOURCE_MUJOCO
        elif self.input_profile == PROFILE_REAL:
            self.selected_source = SOURCE_REAL
        else:
            self.selected_source = None

        self.output_sequence = 0
        self.output_count = 0
        self.status_sequence = 0
        self.switch_count = 0
        self.failover_count = 0

        self.last_output_monotonic: Optional[
            float
        ] = None

        self.last_switch_monotonic: Optional[
            float
        ] = None

        self.last_switch_reason = "startup"
        self.real_fresh_since: Optional[
            float
        ] = None

        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        status_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        self.output_publisher = self.create_publisher(
            HumanoidState,
            self.canonical_output_topic,
            QoSProfile(
                history=HistoryPolicy.KEEP_LAST,
                depth=20,
                reliability=ReliabilityPolicy.RELIABLE,
                durability=DurabilityPolicy.VOLATILE,
            ),
        )

        self.get_logger().info(
            "INPUT_ROUTER QOS_CONTRACT: "
            "input=BEST_EFFORT "
            "canonical=RELIABLE "
            "canonical_durability=VOLATILE "
            "status=RELIABLE_TRANSIENT_LOCAL."
        )

        self.status_publisher = self.create_publisher(
            String,
            self.status_topic,
            status_qos,
        )

        self.mujoco_subscription = (
            self.create_subscription(
                HumanoidState,
                self.mujoco_input_topic,
                self.mujoco_callback,
                state_qos,
            )
        )

        self.real_subscription = (
            self.create_subscription(
                HumanoidState,
                self.real_input_topic,
                self.real_callback,
                state_qos,
            )
        )

        self.timer = self.create_timer(
            self.check_period_sec,
            self.timer_callback,
        )

        self.get_logger().info(
            "INPUT_ROUTER STARTING: "
            f"profile={self.input_profile} "
            f"mujoco_topic={self.mujoco_input_topic} "
            f"real_topic={self.real_input_topic} "
            f"output_topic={self.canonical_output_topic} "
            f"status_topic={self.status_topic}."
        )

        if self.input_profile == PROFILE_AUTO_FAILOVER:
            self.get_logger().warning(
                "INPUT_ROUTER DEVELOPMENT_PROFILE: "
                "auto_failover can route MuJoCo state "
                "when real state is unavailable; it is "
                "not a production real-robot profile."
            )

        self.publish_status(
            time.monotonic()
        )

    def mujoco_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Process one MuJoCo synchronized state."""

        self.process_message(
            SOURCE_MUJOCO,
            message,
        )

    def real_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Process one real synchronized state."""

        self.process_message(
            SOURCE_REAL,
            message,
        )

    def process_message(
        self,
        source_name: str,
        message: HumanoidState,
    ) -> None:
        """Record and route one source message."""

        now = time.monotonic()

        original_sequence = int(
            message.sequence
        )

        self.last_arrival[
            source_name
        ] = now

        self.last_input_sequence[
            source_name
        ] = original_sequence

        self.update_selection(
            now
        )

        if source_name != self.selected_source:
            return

        # The router owns canonical sequence numbering.
        # Sensor timestamps and all state values remain unchanged.
        message.sequence = int(
            self.output_sequence
        )

        self.output_sequence += 1
        self.output_count += 1
        self.last_output_monotonic = now

        self.output_publisher.publish(
            message
        )

    def source_age(
        self,
        source_name: str,
        now: float,
    ) -> Optional[float]:
        """Return local arrival age for one source."""

        last_arrival = self.last_arrival[
            source_name
        ]

        if last_arrival is None:
            return None

        return max(
            0.0,
            now - last_arrival,
        )

    def source_is_fresh(
        self,
        source_name: str,
        now: float,
    ) -> bool:
        """Return whether one source is currently fresh."""

        age_sec = self.source_age(
            source_name,
            now,
        )

        if age_sec is None:
            return False

        return (
            age_sec
            <= self.source_timeouts[
                source_name
            ]
        )

    def switch_allowed(
        self,
        now: float,
    ) -> bool:
        """Enforce the minimum source-switch interval."""

        if self.last_switch_monotonic is None:
            return True

        return (
            now
            - self.last_switch_monotonic
            >= self.minimum_switch_interval_sec
        )

    def switch_source(
        self,
        new_source: str,
        reason: str,
        now: float,
    ) -> None:
        """Select a new source and emit a stable marker."""

        previous_source = self.selected_source

        if previous_source == new_source:
            return

        self.selected_source = new_source
        self.last_switch_monotonic = now
        self.last_switch_reason = reason
        self.switch_count += 1

        if previous_source is not None:
            self.failover_count += 1

        if previous_source is None:
            marker = "INPUT_ROUTER SOURCE_SELECTED"

        elif (
            previous_source == SOURCE_REAL
            and new_source == SOURCE_MUJOCO
        ):
            marker = "INPUT_ROUTER FAILOVER"

        elif (
            previous_source == SOURCE_MUJOCO
            and new_source == SOURCE_REAL
        ):
            marker = "INPUT_ROUTER FAILBACK"

        else:
            marker = "INPUT_ROUTER SOURCE_SELECTED"

        self.get_logger().warning(
            f"{marker}: "
            f"previous={previous_source or 'NONE'} "
            f"new={new_source} "
            f"reason={reason} "
            f"switch_count={self.switch_count} "
            f"failover_count={self.failover_count} "
            f"next_output_sequence="
            f"{self.output_sequence}."
        )

    def update_selection(
        self,
        now: float,
    ) -> None:
        """Evaluate the configured source-selection policy."""

        if self.input_profile != PROFILE_AUTO_FAILOVER:
            return

        real_fresh = self.source_is_fresh(
            SOURCE_REAL,
            now,
        )

        mujoco_fresh = self.source_is_fresh(
            SOURCE_MUJOCO,
            now,
        )

        if real_fresh:
            if self.real_fresh_since is None:
                self.real_fresh_since = now
        else:
            self.real_fresh_since = None

        if self.selected_source is None:
            if real_fresh:
                self.switch_source(
                    SOURCE_REAL,
                    "initial_real_available",
                    now,
                )

            elif mujoco_fresh:
                self.switch_source(
                    SOURCE_MUJOCO,
                    "initial_mujoco_available",
                    now,
                )

            return

        if self.selected_source == SOURCE_REAL:
            if (
                not real_fresh
                and mujoco_fresh
                and self.switch_allowed(now)
            ):
                self.switch_source(
                    SOURCE_MUJOCO,
                    "real_stale_failover",
                    now,
                )

            return

        if self.selected_source == SOURCE_MUJOCO:
            if (
                not mujoco_fresh
                and real_fresh
                and self.switch_allowed(now)
            ):
                self.switch_source(
                    SOURCE_REAL,
                    "mujoco_stale_real_available",
                    now,
                )

                return

            real_stable = (
                real_fresh
                and self.real_fresh_since is not None
                and (
                    now
                    - self.real_fresh_since
                    >= self.failback_stable_sec
                )
            )

            if (
                real_stable
                and self.switch_allowed(now)
            ):
                self.switch_source(
                    SOURCE_REAL,
                    "real_stable_failback",
                    now,
                )

    def router_state(
        self,
        now: float,
    ) -> RouterState:
        """Return the current router state."""

        if self.selected_source is None:
            return RouterState.WAITING

        if not self.source_is_fresh(
            self.selected_source,
            now,
        ):
            return RouterState.WAITING

        if self.selected_source == SOURCE_REAL:
            return RouterState.ACTIVE_REAL

        if self.input_profile == PROFILE_AUTO_FAILOVER:
            return (
                RouterState
                .DEGRADED_SIMULATION_FALLBACK
            )

        return RouterState.ACTIVE_MUJOCO

    def build_status(
        self,
        now: float,
    ) -> dict[str, object]:
        """Build one machine-readable router snapshot."""

        source_ages = {
            source_name: (
                None
                if self.source_age(
                    source_name,
                    now,
                ) is None
                else round(
                    float(
                        self.source_age(
                            source_name,
                            now,
                        )
                    ),
                    6,
                )
            )
            for source_name in (
                SOURCE_MUJOCO,
                SOURCE_REAL,
            )
        }

        source_fresh = {
            source_name:
                self.source_is_fresh(
                    source_name,
                    now,
                )
            for source_name in (
                SOURCE_MUJOCO,
                SOURCE_REAL,
            )
        }

        output_age = (
            None
            if self.last_output_monotonic is None
            else round(
                max(
                    0.0,
                    now
                    - self.last_output_monotonic,
                ),
                6,
            )
        )

        state = self.router_state(
            now
        )

        return {
            "schema_version":
                ROUTER_SCHEMA_VERSION,

            "node":
                self.get_name(),

            "profile":
                self.input_profile,

            "router_state":
                state.value,

            "selected_source":
                self.selected_source,

            "production_safe":
                self.input_profile
                == PROFILE_REAL,

            "simulation_fallback_active":
                (
                    self.input_profile
                    == PROFILE_AUTO_FAILOVER
                    and self.selected_source
                    == SOURCE_MUJOCO
                ),

            "status_sequence":
                self.status_sequence,

            "next_output_sequence":
                self.output_sequence,

            "output_count":
                self.output_count,

            "switch_count":
                self.switch_count,

            "failover_count":
                self.failover_count,

            "last_switch_reason":
                self.last_switch_reason,

            "last_input_sequence": {
                source_name:
                    self.last_input_sequence[
                        source_name
                    ]
                for source_name in (
                    SOURCE_MUJOCO,
                    SOURCE_REAL,
                )
            },

            "source_age_sec":
                source_ages,

            "source_fresh":
                source_fresh,

            "output_age_sec":
                output_age,

            "topics": {
                "mujoco_input":
                    self.mujoco_input_topic,

                "real_input":
                    self.real_input_topic,

                "canonical_output":
                    self.canonical_output_topic,

                "status":
                    self.status_topic,
            },

            "timeouts_sec": {
                "mujoco":
                    self.source_timeouts[
                        SOURCE_MUJOCO
                    ],

                "real":
                    self.source_timeouts[
                        SOURCE_REAL
                    ],

                "failback_stable":
                    self.failback_stable_sec,

                "minimum_switch_interval":
                    self.minimum_switch_interval_sec,
            },

            "ros_time_ns":
                int(
                    self.get_clock()
                    .now()
                    .nanoseconds
                ),
        }

    def publish_status(
        self,
        now: float,
    ) -> None:
        """Publish retained JSON router status."""

        self.status_sequence += 1

        snapshot = self.build_status(
            now
        )

        message = String()
        message.data = json.dumps(
            snapshot,
            separators=(",", ":"),
            sort_keys=True,
        )

        self.status_publisher.publish(
            message
        )

    def timer_callback(self) -> None:
        """Evaluate source freshness and publish status."""

        now = time.monotonic()

        self.update_selection(
            now
        )

        self.publish_status(
            now
        )


def main(args=None) -> None:
    """Run the profile-based state input router."""

    rclpy.init(args=args)

    node = HumanoidStateInputRouter()

    try:
        rclpy.spin(node)

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        pass

    finally:
        print(
            "Shutting down humanoid state input router.",
            flush=True,
        )

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
