#!/usr/bin/env python3
"""ROS 2 runtime shell for the Layer 03-01 humanoid state aggregator.

This section creates the node constructor and runtime entities only.

The node owns:
- contract-bound ROS parameters;
- source subscriptions;
- synchronized-state and diagnostic publishers;
- state and diagnostic timers;
- callback groups;
- pure processing components;
- validated source cache;
- diagnostics counters;
- process-lifetime output sequence.

The callback bodies intentionally remain inert in Section 03-01.15. Later
sections will connect them to the already tested pure-processing pipeline.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Mapping, Optional

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from humanoid_control_msgs.msg import HumanoidState
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.context import Context
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import Imu, JointState

from humanoid_state_processing.aggregator_diagnostics import (
    AggregatorDiagnosticStatusBuilder,
    AggregatorDiagnosticsTracker,
)
from humanoid_state_processing.contract_loader import (
    LoadedAggregatorConfiguration,
    load_and_validate_configuration,
)
from humanoid_state_processing.humanoid_state_snapshot_builder import (
    HumanoidStateSnapshotBuilder,
    SnapshotBuildError,
    UINT64_MAX,
)
from humanoid_state_processing.joint_state_mapper import (
    JointStateMapper,
    JointStateValidationError,
)
from humanoid_state_processing.pelvis_imu_validator import (
    PelvisImuValidationError,
    PelvisImuValidator,
)
from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecider,
)
from humanoid_state_processing.validated_source_cache import (
    ValidatedSourceCache,
)


PACKAGE_NAME = "humanoid_state_processing"
RUNTIME_CONFIG_RELATIVE_PATH = Path("config/state_aggregator.yaml")


class AggregatorNodeStartupError(RuntimeError):
    """Report a constructor-time contract or runtime-wiring failure."""


def load_installed_configuration() -> LoadedAggregatorConfiguration:
    """Load the installed production configuration and both contracts."""

    package_share = Path(
        get_package_share_directory(PACKAGE_NAME)
    )

    runtime_file = package_share / RUNTIME_CONFIG_RELATIVE_PATH

    return load_and_validate_configuration(runtime_file)


class HumanoidStateAggregator(Node):
    """ROS 2 owner of the Layer 03-01 synchronized-state pipeline."""

    def __init__(
        self,
        *,
        configuration: Optional[
            LoadedAggregatorConfiguration
        ] = None,
        context: Optional[Context] = None,
    ) -> None:
        """Construct the node and all runtime entities.

        The constructor performs no source processing and publishes no message.
        It creates deterministic wiring around the pure modules developed in
        Sections 03-01.08 through 03-01.14.
        """

        accepted_configuration = (
            load_installed_configuration()
            if configuration is None
            else configuration
        )

        if not isinstance(
            accepted_configuration,
            LoadedAggregatorConfiguration,
        ):
            raise TypeError(
                "configuration must be LoadedAggregatorConfiguration "
                "or None"
            )

        # use_sim_time is intentionally not forced from the frozen
        # aggregator configuration.  It is a ROS runtime clock selector:
        #
        #   MuJoCo       -> true
        #   actual/ENCOS -> false
        #
        # Launch/CLI parameter overrides therefore own its effective value.
        super().__init__(
            accepted_configuration.node_name,
            namespace="/",
            context=context,
            allow_undeclared_parameters=False,
            automatically_declare_parameters_from_overrides=False,
            enable_rosout=True,
            start_parameter_services=True,
        )

        self._configuration = accepted_configuration

        # Declare the validated application parameters.  All application
        # parameters remain frozen except use_sim_time, whose effective value
        # is selected by the runtime environment.
        self._declare_and_validate_parameters()

        # Process-lifetime sequence ownership belongs to the ROS node rather
        # than to the pure snapshot builder or cache epoch.
        self._next_output_sequence = int(
            self._configuration.parameters[
                "initial_output_sequence"
            ]
        )

        self._increment_sequence_per_publication = bool(
            self._configuration.parameters[
                "increment_sequence_per_publication"
            ]
        )

        # Instantiate all pure components exactly once. The callbacks will
        # delegate to these objects in subsequent sections.
        self._joint_state_mapper = JointStateMapper(
            self._configuration.canonical_joint_order,
            self._configuration.parameters,
        )

        self._pelvis_imu_validator = PelvisImuValidator(
            self._configuration.parameters
        )

        self._source_cache = ValidatedSourceCache(
            self._configuration.parameters
        )

        self._synchronization_decider = SynchronizationDecider(
            self._configuration.parameters
        )

        self._snapshot_builder = HumanoidStateSnapshotBuilder(
            self._configuration.canonical_joint_order,
            self._configuration.parameters,
        )

        self._diagnostics_tracker = AggregatorDiagnosticsTracker()

        self._diagnostic_status_builder = (
            AggregatorDiagnosticStatusBuilder(
                self._configuration.parameters
            )
        )

        # Separate mutually exclusive groups prevent self-overlap while still
        # allowing different callback classes to execute concurrently under a
        # future MultiThreadedExecutor.
        self._joint_callback_group = (
            MutuallyExclusiveCallbackGroup()
        )
        self._imu_callback_group = (
            MutuallyExclusiveCallbackGroup()
        )
        self._state_timer_callback_group = (
            MutuallyExclusiveCallbackGroup()
        )
        self._diagnostics_timer_callback_group = (
            MutuallyExclusiveCallbackGroup()
        )

        self._joint_state_qos = self._build_qos_profile(
            reliability_name=self._configuration.parameters[
                "joint_state_qos_reliability"
            ],
            depth=self._configuration.parameters[
                "joint_state_qos_depth"
            ],
        )

        self._pelvis_imu_qos = self._build_qos_profile(
            reliability_name=self._configuration.parameters[
                "pelvis_imu_qos_reliability"
            ],
            depth=self._configuration.parameters[
                "pelvis_imu_qos_depth"
            ],
        )

        self._synchronized_state_qos = self._build_qos_profile(
            reliability_name=self._configuration.parameters[
                "synchronized_state_qos_reliability"
            ],
            depth=self._configuration.parameters[
                "synchronized_state_qos_depth"
            ],
        )

        self._diagnostics_qos = self._build_qos_profile(
            reliability_name=self._configuration.parameters[
                "diagnostics_qos_reliability"
            ],
            depth=self._configuration.parameters[
                "diagnostics_qos_depth"
            ],
        )

        self._state_publish_period_sec = (
            1.0
            / float(
                self._configuration.parameters[
                    "publish_rate_hz"
                ]
            )
        )

        self._diagnostics_publish_period_sec = (
            1.0
            / float(
                self._configuration.parameters[
                    "diagnostics_publish_rate_hz"
                ]
            )
        )

        # Output publishers use reliable QoS according to the frozen contract.
        self._state_publisher = self.create_publisher(
            HumanoidState,
            self._configuration.parameters[
                "synchronized_state_topic"
            ],
            self._synchronized_state_qos,
        )

        self._diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            self._configuration.parameters[
                "diagnostics_topic"
            ],
            self._diagnostics_qos,
        )

        # Raw high-rate state inputs use best-effort QoS. The newest source
        # sample is preferred over retransmission of an old sample.
        self._joint_state_subscription = self.create_subscription(
            JointState,
            self._configuration.parameters[
                "joint_state_topic"
            ],
            self._on_joint_state,
            self._joint_state_qos,
            callback_group=self._joint_callback_group,
        )

        self._pelvis_imu_subscription = self.create_subscription(
            Imu,
            self._configuration.parameters[
                "pelvis_imu_topic"
            ],
            self._on_pelvis_imu,
            self._pelvis_imu_qos,
            callback_group=self._imu_callback_group,
        )

        # Establish the first cache epoch from the node's configured ROS clock.
        # With use_sim_time=true and no /clock message yet, this can be zero.
        initial_observation = self._source_cache.observe_ros_time(
            self.get_clock().now().nanoseconds
        )

        self._diagnostics_tracker.record_time_observation(
            initial_observation
        )

        self._state_timer = self.create_timer(
            self._state_publish_period_sec,
            self._on_state_timer,
            callback_group=self._state_timer_callback_group,
        )

        self._diagnostics_timer = self.create_timer(
            self._diagnostics_publish_period_sec,
            self._on_diagnostics_timer,
            callback_group=(
                self._diagnostics_timer_callback_group
            ),
        )

        self._constructor_complete = True

        self.get_logger().info(
            "Constructed Layer 03-01 humanoid_state_aggregator: "
            f"{len(self._configuration.canonical_joint_order)} joints, "
            f"joint input={self.joint_state_topic}, "
            f"IMU input={self.pelvis_imu_topic}, "
            f"state output={self.synchronized_state_topic}, "
            f"state rate={self.publish_rate_hz:.3f} Hz, "
            f"diagnostics rate="
            f"{self.diagnostics_publish_rate_hz:.3f} Hz"
        )

    def _declare_and_validate_parameters(self) -> None:
        """Expose all accepted contract parameters through ROS parameters."""

        failures: list[str] = []

        for name, expected in (
            self._configuration.parameters.items()
        ):
            # use_sim_time is a ROS environment/runtime selector rather than
            # an immutable aggregator algorithm parameter.  Keep the YAML
            # value as the validated baseline/default, but allow launch/CLI
            # to select the effective runtime clock.
            if name == "use_sim_time":
                if not self.has_parameter(name):
                    self.declare_parameter(
                        name,
                        expected,
                    )

                actual = self.get_parameter(name).value

                if not isinstance(actual, bool):
                    failures.append(
                        f"{name}: runtime value must be bool; "
                        f"received {actual!r}"
                    )

                continue

            if not self.has_parameter(name):
                self.declare_parameter(name, expected)

            actual = self.get_parameter(name).value

            if not self._parameter_values_match(
                actual,
                expected,
            ):
                failures.append(
                    f"{name}: runtime={actual!r}, "
                    f"contract={expected!r}"
                )

        if failures:
            raise AggregatorNodeStartupError(
                "ROS parameter values differ from the validated "
                "Layer 03-01 contract: "
                + "; ".join(failures)
            )

    @staticmethod
    def _parameter_values_match(
        actual: Any,
        expected: Any,
    ) -> bool:
        """Compare contract values without treating bool as numeric."""

        actual_numeric = (
            isinstance(actual, (int, float))
            and not isinstance(actual, bool)
        )

        expected_numeric = (
            isinstance(expected, (int, float))
            and not isinstance(expected, bool)
        )

        if actual_numeric and expected_numeric:
            return math.isclose(
                float(actual),
                float(expected),
                rel_tol=0.0,
                abs_tol=1.0e-12,
            )

        return actual == expected

    @staticmethod
    def _build_qos_profile(
        *,
        reliability_name: str,
        depth: int,
    ) -> QoSProfile:
        """Convert one validated textual QoS policy into a ROS profile."""

        reliability_map = {
            "best_effort": ReliabilityPolicy.BEST_EFFORT,
            "reliable": ReliabilityPolicy.RELIABLE,
        }

        if reliability_name not in reliability_map:
            raise AggregatorNodeStartupError(
                "unsupported QoS reliability policy: "
                f"{reliability_name!r}"
            )

        if (
            isinstance(depth, bool)
            or not isinstance(depth, int)
            or depth <= 0
        ):
            raise AggregatorNodeStartupError(
                f"QoS depth must be a positive integer: {depth!r}"
            )

        return QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=depth,
            reliability=reliability_map[
                reliability_name
            ],
            durability=DurabilityPolicy.VOLATILE,
        )

    # ------------------------------------------------------------------
    # Constructor-only callback placeholders
    # ------------------------------------------------------------------

    def _on_joint_state(self, message: JointState) -> None:
        """Validate, canonicalize, and cache one JointState callback.

        Expected source-data failures are recorded through the diagnostics
        tracker. A rejected message never replaces the most recent validated
        joint record.

        Freshness and joint/IMU timestamp skew are intentionally not evaluated
        here. Those decisions belong to the fixed-rate state timer.
        """

        try:
            validated_record = self._joint_state_mapper.validate_and_map(
                message
            )

        except JointStateValidationError as error:
            self._diagnostics_tracker.record_joint_rejected(
                error
            )

            self.get_logger().debug(
                "Rejected JointState message: "
                f"{error.code.value}: {error.detail}"
            )

        else:
            self._source_cache.store_joint_state(
                validated_record
            )

            self._diagnostics_tracker.record_joint_accepted()

    def _on_pelvis_imu(self, message: Imu) -> None:
        """Validate, normalize, and cache one pelvis IMU callback.

        Expected source-data failures are recorded through the diagnostics
        tracker. A rejected message never replaces the most recent validated
        pelvis IMU record.

        No attitude estimation, gravity removal, bias estimation, TF
        transformation, contact processing, or F/T processing occurs here.
        """

        try:
            validated_record = self._pelvis_imu_validator.validate(
                message
            )

        except PelvisImuValidationError as error:
            self._diagnostics_tracker.record_imu_rejected(
                error
            )

            self.get_logger().debug(
                "Rejected pelvis IMU message: "
                f"{error.code.value}: {error.detail}"
            )

        else:
            self._source_cache.store_pelvis_imu(
                validated_record
            )

            self._diagnostics_tracker.record_imu_accepted()

    def _on_state_timer(self) -> None:
        """Run one complete fixed-rate synchronized-state publication cycle.

        The timer owns temporal evaluation. Input callbacks only validate and
        cache source records; they do not calculate age, source skew, startup
        grace, future tolerance, or synchronized validity.
        """

        current_time_nanoseconds = (
            self._current_ros_time_nanoseconds()
        )

        time_observation = self._source_cache.observe_ros_time(
            current_time_nanoseconds
        )

        self._diagnostics_tracker.record_time_observation(
            time_observation
        )

        # The snapshot is taken only after clock-reset handling. A backward
        # time jump therefore clears both pre-reset records before they can be
        # considered for this publication cycle.
        cache_snapshot = self._source_cache.snapshot()

        decision = self._synchronization_decider.decide(
            joint_state=cache_snapshot.joint_state,
            pelvis_imu=cache_snapshot.pelvis_imu,
            current_time_nanoseconds=(
                cache_snapshot.effective_time_nanoseconds
            ),
            startup_epoch_nanoseconds=(
                cache_snapshot.epoch_start_nanoseconds
            ),
        )

        self._diagnostics_tracker.record_synchronization_decision(
            decision
        )

        if not decision.should_publish:
            self._diagnostics_tracker.record_suppressed_publication(
                decision
            )
            return

        try:
            message = self._snapshot_builder.build(
                sequence=self._next_output_sequence,
                cache_snapshot=cache_snapshot,
                decision=decision,
            )

        except SnapshotBuildError as error:
            self._diagnostics_tracker.record_snapshot_build_error(
                error
            )

            self.get_logger().error(
                "HumanoidState snapshot construction failed: "
                f"{error.code.value}: {error.detail}"
            )
            return

        # Publication counters and sequence advancement occur only after the
        # ROS publisher accepts the completed message.
        self._state_publisher.publish(message)
        self._diagnostics_tracker.record_publication(message)
        self._advance_output_sequence_after_publication()

    def _current_ros_time_nanoseconds(self) -> int:
        """Return the node's current ROS-clock value in nanoseconds.

        Keeping this access behind one method permits deterministic unit tests
        without replacing rclpy Clock internals.
        """

        return int(self.get_clock().now().nanoseconds)

    def _advance_output_sequence_after_publication(self) -> None:
        """Advance the process-lifetime uint64 sequence after publication."""

        if not self._increment_sequence_per_publication:
            return

        if self._next_output_sequence == UINT64_MAX:
            self._next_output_sequence = 0
        else:
            self._next_output_sequence += 1

    def _on_diagnostics_timer(self) -> None:
        """Re-evaluate current health and publish one DiagnosticArray.

        Diagnostics are evaluated independently of HumanoidState publication.
        This callback does not build robot state, consume output sequence
        values, or change HumanoidState publication counters.
        """

        current_time_nanoseconds = (
            self._current_ros_time_nanoseconds()
        )

        time_observation = self._source_cache.observe_ros_time(
            current_time_nanoseconds
        )

        self._diagnostics_tracker.record_time_observation(
            time_observation
        )

        # Take the cache snapshot only after reset processing so that a
        # backward ROS-time jump cannot expose pre-reset records as healthy.
        cache_snapshot = self._source_cache.snapshot()

        decision = self._synchronization_decider.decide(
            joint_state=cache_snapshot.joint_state,
            pelvis_imu=cache_snapshot.pelvis_imu,
            current_time_nanoseconds=(
                cache_snapshot.effective_time_nanoseconds
            ),
            startup_epoch_nanoseconds=(
                cache_snapshot.epoch_start_nanoseconds
            ),
        )

        self._diagnostics_tracker.record_synchronization_decision(
            decision
        )

        # Include the current diagnostic evaluation in the counters exported
        # by this same DiagnosticStatus message.
        counters_snapshot = self._diagnostics_tracker.snapshot()

        status = self._diagnostic_status_builder.build(
            counters=counters_snapshot,
            cache_snapshot=cache_snapshot,
            decision=decision,
        )

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp.sec = (
            current_time_nanoseconds // 1_000_000_000
        )

        diagnostic_array.header.stamp.nanosec = (
            current_time_nanoseconds % 1_000_000_000
        )

        diagnostic_array.status = [status]

        self._diagnostics_publisher.publish(
            diagnostic_array
        )

    # ------------------------------------------------------------------
    # Read-only inspection properties used by tests and later sections
    # ------------------------------------------------------------------

    @property
    def configuration(self) -> LoadedAggregatorConfiguration:
        """Return the immutable accepted startup configuration."""

        return self._configuration

    @property
    def constructor_complete(self) -> bool:
        """Report whether all constructor wiring completed."""

        return self._constructor_complete

    @property
    def joint_state_topic(self) -> str:
        """Return the exact JointState input topic."""

        return str(
            self._configuration.parameters[
                "joint_state_topic"
            ]
        )

    @property
    def pelvis_imu_topic(self) -> str:
        """Return the exact pelvis IMU input topic."""

        return str(
            self._configuration.parameters[
                "pelvis_imu_topic"
            ]
        )

    @property
    def synchronized_state_topic(self) -> str:
        """Return the exact synchronized-state output topic."""

        return str(
            self._configuration.parameters[
                "synchronized_state_topic"
            ]
        )

    @property
    def diagnostics_topic(self) -> str:
        """Return the exact diagnostics output topic."""

        return str(
            self._configuration.parameters[
                "diagnostics_topic"
            ]
        )

    @property
    def publish_rate_hz(self) -> float:
        """Return the synchronized-state timer frequency."""

        return float(
            self._configuration.parameters[
                "publish_rate_hz"
            ]
        )

    @property
    def diagnostics_publish_rate_hz(self) -> float:
        """Return the diagnostics timer frequency."""

        return float(
            self._configuration.parameters[
                "diagnostics_publish_rate_hz"
            ]
        )

    @property
    def state_publish_period_sec(self) -> float:
        """Return the synchronized-state timer period."""

        return self._state_publish_period_sec

    @property
    def diagnostics_publish_period_sec(self) -> float:
        """Return the diagnostics timer period."""

        return self._diagnostics_publish_period_sec

    @property
    def next_output_sequence(self) -> int:
        """Return the next process-lifetime output sequence."""

        return self._next_output_sequence

    @property
    def increment_sequence_per_publication(self) -> bool:
        """Return the frozen sequence increment policy."""

        return self._increment_sequence_per_publication

    @property
    def joint_state_qos_profile(self) -> QoSProfile:
        """Return the JointState subscription QoS profile."""

        return self._joint_state_qos

    @property
    def pelvis_imu_qos_profile(self) -> QoSProfile:
        """Return the pelvis IMU subscription QoS profile."""

        return self._pelvis_imu_qos

    @property
    def synchronized_state_qos_profile(self) -> QoSProfile:
        """Return the synchronized-state publisher QoS profile."""

        return self._synchronized_state_qos

    @property
    def diagnostics_qos_profile(self) -> QoSProfile:
        """Return the diagnostics publisher QoS profile."""

        return self._diagnostics_qos

    @property
    def joint_state_subscription(self):
        """Return the JointState subscription entity."""

        return self._joint_state_subscription

    @property
    def pelvis_imu_subscription(self):
        """Return the pelvis IMU subscription entity."""

        return self._pelvis_imu_subscription

    @property
    def state_publisher(self):
        """Return the HumanoidState publisher entity."""

        return self._state_publisher

    @property
    def diagnostics_publisher(self):
        """Return the DiagnosticArray publisher entity."""

        return self._diagnostics_publisher

    @property
    def state_timer(self):
        """Return the synchronized-state timer entity."""

        return self._state_timer

    @property
    def diagnostics_timer(self):
        """Return the diagnostics timer entity."""

        return self._diagnostics_timer

    @property
    def joint_callback_group(self):
        """Return the joint input callback group."""

        return self._joint_callback_group

    @property
    def imu_callback_group(self):
        """Return the IMU input callback group."""

        return self._imu_callback_group

    @property
    def state_timer_callback_group(self):
        """Return the state timer callback group."""

        return self._state_timer_callback_group

    @property
    def diagnostics_timer_callback_group(self):
        """Return the diagnostics timer callback group."""

        return self._diagnostics_timer_callback_group

    @property
    def joint_state_mapper(self) -> JointStateMapper:
        """Return the pure JointState mapper."""

        return self._joint_state_mapper

    @property
    def pelvis_imu_validator(self) -> PelvisImuValidator:
        """Return the pure pelvis IMU validator."""

        return self._pelvis_imu_validator

    @property
    def source_cache(self) -> ValidatedSourceCache:
        """Return the validated source cache."""

        return self._source_cache

    @property
    def synchronization_decider(self) -> SynchronizationDecider:
        """Return the pure synchronization decider."""

        return self._synchronization_decider

    @property
    def snapshot_builder(self) -> HumanoidStateSnapshotBuilder:
        """Return the pure HumanoidState snapshot builder."""

        return self._snapshot_builder

    @property
    def diagnostics_tracker(self) -> AggregatorDiagnosticsTracker:
        """Return the process-lifetime diagnostics tracker."""

        return self._diagnostics_tracker

    @property
    def diagnostic_status_builder(
        self,
    ) -> AggregatorDiagnosticStatusBuilder:
        """Return the pure DiagnosticStatus builder."""

        return self._diagnostic_status_builder


def main(args: Optional[list[str]] = None) -> None:
    """Create and spin the ROS 2 node.

    Full callback behavior is added in later Layer 03-01 sections.
    """

    rclpy.init(args=args)
    node: Optional[HumanoidStateAggregator] = None

    try:
        node = HumanoidStateAggregator()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


__all__ = [
    "AggregatorNodeStartupError",
    "HumanoidStateAggregator",
    "load_installed_configuration",
    "main",
]
