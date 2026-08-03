"""Runtime health and fault-code watchdog for the humanoid state pipeline."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from enum import Enum, IntEnum
from pathlib import Path
from typing import Optional

import rclpy
from ament_index_python.packages import (
    get_package_share_directory,
)
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from humanoid_control_msgs.msg import (
    FloatingBaseState,
    HumanoidState,
)
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from tf2_msgs.msg import TFMessage


DIAGNOSTIC_SCHEMA_VERSION = "1.0"
WATCHDOG_DIAGNOSTIC_NAME = (
    "humanoid_state_estimation/pipeline_watchdog"
)
WATCHDOG_HARDWARE_ID = "asimov_v1"


class WatchdogState(str, Enum):
    """Operational state of the complete state pipeline."""

    STARTING = "STARTING"
    HEALTHY = "HEALTHY"
    STALE = "STALE"
    RECOVERING = "RECOVERING"


class PipelineHealthCode(IntEnum):
    """Stable machine-readable pipeline health codes."""

    STARTING = 10
    HEALTHY = 20
    STALE = 30
    RECOVERING = 40


class PipelineFaultCode(str, Enum):
    """Stable fault-code contract for required pipeline streams."""

    MISSING_SOURCE = "E1001"
    MISSING_FLOATING_BASE = "E1002"
    MISSING_JOINT_STATE = "E1003"
    MISSING_ODOMETRY = "E1004"
    MISSING_TF = "E1090"

    STALE_SOURCE = "E2001"
    STALE_FLOATING_BASE = "E2002"
    STALE_JOINT_STATE = "E2003"
    STALE_ODOMETRY = "E2004"
    STALE_TF = "E2090"


@dataclass(frozen=True)
class FaultRecord:
    """One structured missing or stale stream fault."""

    code: PipelineFaultCode
    category: str
    resource: str
    timeout_sec: float
    age_sec: Optional[float] = None

    def legacy_text(self) -> str:
        """Return the original compact human-readable fault string."""

        if self.category == "missing":
            return f"missing:{self.resource}"

        if self.age_sec is None:
            return f"stale:{self.resource}"

        return (
            f"stale:{self.resource}:"
            f"{self.age_sec:.3f}s"
        )

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-safe fault record."""

        return {
            "code": self.code.value,
            "category": self.category,
            "resource": self.resource,
            "age_sec": (
                None
                if self.age_sec is None
                else round(self.age_sec, 6)
            ),
            "timeout_sec": round(
                self.timeout_sec,
                6,
            ),
        }


class HumanoidPipelineWatchdog(Node):
    """Detect, classify and publish state-pipeline health."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_pipeline_watchdog"
        )

        default_contract_path = str(
            Path(
                get_package_share_directory(
                    "humanoid_description"
                )
            )
            / "config"
            / "asimov_urdf_joint_frame_contract.json"
        )

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter(
            "joint_state_topic",
            "/humanoid/state/joint_states_validated",
        )
        self.declare_parameter(
            "odometry_topic",
            "/odom",
        )
        self.declare_parameter(
            "tf_topic",
            "/tf",
        )
        self.declare_parameter(
            "diagnostic_topic",
            "/diagnostics",
        )
        self.declare_parameter(
            "health_state_topic",
            "/humanoid/state/pipeline_health",
        )
        self.declare_parameter(
            "joint_contract_path",
            default_contract_path,
        )
        self.declare_parameter(
            "source_timeout_sec",
            0.350,
        )
        self.declare_parameter(
            "output_timeout_sec",
            0.350,
        )
        self.declare_parameter(
            "startup_grace_sec",
            15.0,
        )
        self.declare_parameter(
            "check_period_sec",
            0.050,
        )
        self.declare_parameter(
            "recovery_check_count",
            10,
        )

        self.source_timeout_sec = float(
            self.get_parameter(
                "source_timeout_sec"
            ).value
        )
        self.output_timeout_sec = float(
            self.get_parameter(
                "output_timeout_sec"
            ).value
        )
        self.startup_grace_sec = float(
            self.get_parameter(
                "startup_grace_sec"
            ).value
        )
        self.check_period_sec = float(
            self.get_parameter(
                "check_period_sec"
            ).value
        )
        self.recovery_check_count = int(
            self.get_parameter(
                "recovery_check_count"
            ).value
        )

        if self.source_timeout_sec <= 0.0:
            raise ValueError(
                "source_timeout_sec must be positive."
            )

        if self.output_timeout_sec <= 0.0:
            raise ValueError(
                "output_timeout_sec must be positive."
            )

        if self.startup_grace_sec <= 0.0:
            raise ValueError(
                "startup_grace_sec must be positive."
            )

        if self.check_period_sec <= 0.0:
            raise ValueError(
                "check_period_sec must be positive."
            )

        if self.recovery_check_count < 1:
            raise ValueError(
                "recovery_check_count must be at least one."
            )

        contract_path = Path(
            str(
                self.get_parameter(
                    "joint_contract_path"
                ).value
            )
        )

        contract = json.loads(
            contract_path.read_text(
                encoding="utf-8"
            )
        )

        if contract.get("valid") is not True:
            raise RuntimeError(
                "Joint-frame contract is not valid."
            )

        joint_records = sorted(
            contract["joints"],
            key=lambda record: int(
                record["sequence_index"]
            ),
        )

        if len(joint_records) != 25:
            raise RuntimeError(
                "Expected exactly 25 articulated joints."
            )

        articulated_pairs = {
            (
                str(record["parent_link"]),
                str(record["child_link"]),
            )
            for record in joint_records
        }

        self.required_tf_pairs = (
            articulated_pairs
            | {
                (
                    "odom",
                    "base_footprint",
                ),
                (
                    "base_footprint",
                    "pelvis_link",
                ),
            }
        )

        if len(self.required_tf_pairs) != 27:
            raise RuntimeError(
                "Expected exactly 27 dynamic TF edges."
            )

        self.last_arrival: dict[str, float] = {}
        self.observed_tf_pairs: set[
            tuple[str, str]
        ] = set()

        self.state = WatchdogState.STARTING
        self.started_monotonic = time.monotonic()
        self.state_entered_monotonic = (
            self.started_monotonic
        )

        self.recovery_checks = 0
        self.transition_count = 0
        self.diagnostic_sequence = 0
        self.has_been_healthy = False
        self.last_faults: list[FaultRecord] = []

        self.state_entry_counts = {
            state: 0
            for state in WatchdogState
        }

        self.state_entry_counts[
            WatchdogState.STARTING
        ] = 1

        reliable_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        tf_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=500,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        health_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        synchronized_topic = str(
            self.get_parameter(
                "synchronized_state_topic"
            ).value
        )
        floating_topic = str(
            self.get_parameter(
                "floating_base_state_topic"
            ).value
        )
        joint_topic = str(
            self.get_parameter(
                "joint_state_topic"
            ).value
        )
        odometry_topic = str(
            self.get_parameter(
                "odometry_topic"
            ).value
        )
        tf_topic = str(
            self.get_parameter(
                "tf_topic"
            ).value
        )
        diagnostic_topic = str(
            self.get_parameter(
                "diagnostic_topic"
            ).value
        )
        health_topic = str(
            self.get_parameter(
                "health_state_topic"
            ).value
        )

        self.source_subscription = (
            self.create_subscription(
                HumanoidState,
                synchronized_topic,
                self.source_callback,
                reliable_qos,
            )
        )

        self.floating_subscription = (
            self.create_subscription(
                FloatingBaseState,
                floating_topic,
                self.floating_callback,
                reliable_qos,
            )
        )

        self.joint_subscription = (
            self.create_subscription(
                JointState,
                joint_topic,
                self.joint_callback,
                reliable_qos,
            )
        )

        self.odometry_subscription = (
            self.create_subscription(
                Odometry,
                odometry_topic,
                self.odometry_callback,
                reliable_qos,
            )
        )

        self.tf_subscription = self.create_subscription(
            TFMessage,
            tf_topic,
            self.tf_callback,
            tf_qos,
        )

        self.diagnostic_publisher = (
            self.create_publisher(
                DiagnosticArray,
                diagnostic_topic,
                reliable_qos,
            )
        )

        self.health_publisher = (
            self.create_publisher(
                String,
                health_topic,
                health_qos,
            )
        )

        self.timer = self.create_timer(
            self.check_period_sec,
            self.check_pipeline,
        )

        self.get_logger().info(
            "PIPELINE_WATCHDOG STARTING: "
            f"required_tf_edges={len(self.required_tf_pairs)} "
            f"required_streams={len(self.required_streams())} "
            f"source_timeout_sec={self.source_timeout_sec:.3f} "
            f"output_timeout_sec={self.output_timeout_sec:.3f} "
            f"recovery_check_count={self.recovery_check_count} "
            f"diagnostic_schema="
            f"{DIAGNOSTIC_SCHEMA_VERSION}."
        )

    @staticmethod
    def normalize_frame(frame_id: str) -> str:
        """Return a canonical TF frame name."""

        return str(frame_id).lstrip("/")

    def record_stream(
        self,
        stream_name: str,
    ) -> None:
        """Record one stream's local arrival time."""

        self.last_arrival[
            stream_name
        ] = time.monotonic()

    def source_callback(
        self,
        _message: HumanoidState,
    ) -> None:
        """Record synchronized-state arrival."""

        self.record_stream("source")

    def floating_callback(
        self,
        _message: FloatingBaseState,
    ) -> None:
        """Record floating-base-state arrival."""

        self.record_stream("floating_base")

    def joint_callback(
        self,
        _message: JointState,
    ) -> None:
        """Record validated JointState arrival."""

        self.record_stream("joint_state")

    def odometry_callback(
        self,
        _message: Odometry,
    ) -> None:
        """Record standard odometry arrival."""

        self.record_stream("odometry")

    def tf_callback(
        self,
        message: TFMessage,
    ) -> None:
        """Record each required dynamic transform."""

        arrival = time.monotonic()

        for transform in message.transforms:
            pair = (
                self.normalize_frame(
                    transform.header.frame_id
                ),
                self.normalize_frame(
                    transform.child_frame_id
                ),
            )

            if pair not in self.required_tf_pairs:
                continue

            self.observed_tf_pairs.add(pair)

            self.last_arrival[
                self.tf_stream_name(pair)
            ] = arrival

    @staticmethod
    def tf_stream_name(
        pair: tuple[str, str],
    ) -> str:
        """Create a stable stream name for one TF edge."""

        return f"tf:{pair[0]}->{pair[1]}"

    def required_streams(
        self,
    ) -> dict[str, float]:
        """Return required streams and freshness limits."""

        streams = {
            "source":
                self.source_timeout_sec,

            "floating_base":
                self.output_timeout_sec,

            "joint_state":
                self.output_timeout_sec,

            "odometry":
                self.output_timeout_sec,
        }

        for pair in self.required_tf_pairs:
            streams[
                self.tf_stream_name(pair)
            ] = self.output_timeout_sec

        return streams

    @staticmethod
    def fault_code(
        category: str,
        resource: str,
    ) -> PipelineFaultCode:
        """Return the stable code for one fault."""

        is_tf = resource.startswith("tf:")

        if category == "missing":
            if is_tf:
                return PipelineFaultCode.MISSING_TF

            return {
                "source":
                    PipelineFaultCode.MISSING_SOURCE,

                "floating_base":
                    PipelineFaultCode.MISSING_FLOATING_BASE,

                "joint_state":
                    PipelineFaultCode.MISSING_JOINT_STATE,

                "odometry":
                    PipelineFaultCode.MISSING_ODOMETRY,
            }[resource]

        if category == "stale":
            if is_tf:
                return PipelineFaultCode.STALE_TF

            return {
                "source":
                    PipelineFaultCode.STALE_SOURCE,

                "floating_base":
                    PipelineFaultCode.STALE_FLOATING_BASE,

                "joint_state":
                    PipelineFaultCode.STALE_JOINT_STATE,

                "odometry":
                    PipelineFaultCode.STALE_ODOMETRY,
            }[resource]

        raise ValueError(
            f"Unsupported fault category: {category}"
        )

    def detect_faults(
        self,
        current_time: float,
    ) -> list[FaultRecord]:
        """Return structured missing and stale faults."""

        faults: list[FaultRecord] = []

        for resource, timeout_sec in sorted(
            self.required_streams().items()
        ):
            last_arrival = self.last_arrival.get(
                resource
            )

            if last_arrival is None:
                faults.append(
                    FaultRecord(
                        code=self.fault_code(
                            "missing",
                            resource,
                        ),
                        category="missing",
                        resource=resource,
                        timeout_sec=timeout_sec,
                    )
                )
                continue

            age_sec = current_time - last_arrival

            if age_sec > timeout_sec:
                faults.append(
                    FaultRecord(
                        code=self.fault_code(
                            "stale",
                            resource,
                        ),
                        category="stale",
                        resource=resource,
                        age_sec=age_sec,
                        timeout_sec=timeout_sec,
                    )
                )

        return sorted(
            faults,
            key=lambda fault: (
                fault.code.value,
                fault.resource,
            ),
        )

    @staticmethod
    def health_code_for_state(
        state: WatchdogState,
    ) -> PipelineHealthCode:
        """Return the stable health code."""

        return {
            WatchdogState.STARTING:
                PipelineHealthCode.STARTING,

            WatchdogState.HEALTHY:
                PipelineHealthCode.HEALTHY,

            WatchdogState.STALE:
                PipelineHealthCode.STALE,

            WatchdogState.RECOVERING:
                PipelineHealthCode.RECOVERING,
        }[state]

    @staticmethod
    def diagnostic_level_for_state(
        state: WatchdogState,
    ) -> int:
        """Return the numeric ROS diagnostic severity.

        ROS 2 Humble may expose DiagnosticStatus constants as
        one-byte values such as b"\\x01". Returning explicit
        integers avoids invalid int(bytes) conversion.
        """

        if state == WatchdogState.HEALTHY:
            return 0

        if state == WatchdogState.STALE:
            return 2

        return 1

    def transition(
        self,
        new_state: WatchdogState,
        faults: list[FaultRecord],
    ) -> None:
        """Change state and emit one transition marker."""

        if new_state == self.state:
            return

        old_state = self.state
        self.state = new_state
        self.transition_count += 1
        self.state_entered_monotonic = (
            time.monotonic()
        )

        self.state_entry_counts[
            new_state
        ] += 1

        fault_text = (
            ",".join(
                fault.legacy_text()
                for fault in faults
            )
            if faults
            else "none"
        )

        if new_state == WatchdogState.HEALTHY:
            if self.has_been_healthy:
                marker = "PIPELINE_WATCHDOG RECOVERED"
            else:
                marker = "PIPELINE_WATCHDOG HEALTHY"
                self.has_been_healthy = True

            self.get_logger().info(
                f"{marker}: "
                f"previous={old_state.value} "
                f"health_code="
                f"{int(PipelineHealthCode.HEALTHY)} "
                f"transition_count="
                f"{self.transition_count} "
                f"faults={fault_text}."
            )

        elif new_state == WatchdogState.STALE:
            fault_codes = sorted({
                fault.code.value
                for fault in faults
            })

            self.get_logger().error(
                "PIPELINE_WATCHDOG STALE: "
                f"previous={old_state.value} "
                f"health_code="
                f"{int(PipelineHealthCode.STALE)} "
                f"transition_count="
                f"{self.transition_count} "
                f"fault_codes="
                f"{','.join(fault_codes)} "
                f"faults={fault_text}."
            )

        elif new_state == WatchdogState.RECOVERING:
            self.get_logger().warning(
                "PIPELINE_WATCHDOG RECOVERING: "
                f"previous={old_state.value} "
                f"health_code="
                f"{int(PipelineHealthCode.RECOVERING)} "
                f"transition_count="
                f"{self.transition_count} "
                f"required_checks="
                f"{self.recovery_check_count}."
            )

    def build_snapshot(
        self,
        faults: list[FaultRecord],
        current_time: float,
    ) -> dict[str, object]:
        """Build one stable machine-readable health snapshot."""

        required_stream_count = len(
            self.required_streams()
        )

        missing_count = sum(
            fault.category == "missing"
            for fault in faults
        )

        stale_count = sum(
            fault.category == "stale"
            for fault in faults
        )

        unhealthy_resources = {
            fault.resource
            for fault in faults
        }

        healthy_stream_count = (
            required_stream_count
            - len(unhealthy_resources)
        )

        fault_codes = sorted({
            fault.code.value
            for fault in faults
        })

        primary_fault = (
            faults[0]
            if faults
            else None
        )

        health_code = self.health_code_for_state(
            self.state
        )

        diagnostic_level = (
            self.diagnostic_level_for_state(
                self.state
            )
        )

        return {
            "schema_version":
                DIAGNOSTIC_SCHEMA_VERSION,

            "node":
                self.get_name(),

            "hardware_id":
                WATCHDOG_HARDWARE_ID,

            "state":
                self.state.value,

            "health_code":
                int(health_code),

            "diagnostic_level":
                int(diagnostic_level),

            "diagnostic_sequence":
                self.diagnostic_sequence,

            "fault_count":
                len(faults),

            "fault_codes":
                fault_codes,

            "primary_fault_code": (
                "NONE"
                if primary_fault is None
                else primary_fault.code.value
            ),

            "primary_fault_resource": (
                "NONE"
                if primary_fault is None
                else primary_fault.resource
            ),

            "faults": [
                fault.as_dict()
                for fault in faults
            ],

            "legacy_faults": [
                fault.legacy_text()
                for fault in faults
            ],

            "required_stream_count":
                required_stream_count,

            "healthy_stream_count":
                healthy_stream_count,

            "missing_stream_count":
                missing_count,

            "stale_stream_count":
                stale_count,

            "required_tf_pair_count":
                len(self.required_tf_pairs),

            "observed_tf_pair_count":
                len(self.observed_tf_pairs),

            "recovery_checks":
                self.recovery_checks,

            "recovery_check_count":
                self.recovery_check_count,

            "transition_count":
                self.transition_count,

            "state_entry_counts": {
                state.value:
                    self.state_entry_counts[state]
                for state in WatchdogState
            },

            "uptime_sec":
                round(
                    current_time
                    - self.started_monotonic,
                    6,
                ),

            "state_age_sec":
                round(
                    current_time
                    - self.state_entered_monotonic,
                    6,
                ),
        }

    def publish_diagnostic(
        self,
        faults: list[FaultRecord],
    ) -> None:
        """Publish ROS diagnostics and retained JSON health."""

        current_time = time.monotonic()
        self.diagnostic_sequence += 1

        snapshot = self.build_snapshot(
            faults,
            current_time,
        )

        fault_records_json = json.dumps(
            snapshot["faults"],
            separators=(",", ":"),
            sort_keys=True,
        )

        fault_codes_json = json.dumps(
            snapshot["fault_codes"],
            separators=(",", ":"),
        )

        state_entries_json = json.dumps(
            snapshot["state_entry_counts"],
            separators=(",", ":"),
            sort_keys=True,
        )

        legacy_faults = ",".join(
            str(value)
            for value in snapshot[
                "legacy_faults"
            ]
        )

        diagnostic_message = DiagnosticArray()
        diagnostic_message.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()
        status.name = WATCHDOG_DIAGNOSTIC_NAME
        status.hardware_id = WATCHDOG_HARDWARE_ID
        status.message = self.state.value
        status.level = bytes([
            int(
                snapshot["diagnostic_level"]
            )
        ])

        status.values = [
            KeyValue(
                key="schema_version",
                value=str(
                    snapshot["schema_version"]
                ),
            ),
            KeyValue(
                key="health_state",
                value=str(
                    snapshot["state"]
                ),
            ),
            KeyValue(
                key="health_code",
                value=str(
                    snapshot["health_code"]
                ),
            ),
            KeyValue(
                key="diagnostic_sequence",
                value=str(
                    snapshot["diagnostic_sequence"]
                ),
            ),
            KeyValue(
                key="fault_count",
                value=str(
                    snapshot["fault_count"]
                ),
            ),
            KeyValue(
                key="primary_fault_code",
                value=str(
                    snapshot["primary_fault_code"]
                ),
            ),
            KeyValue(
                key="primary_fault_resource",
                value=str(
                    snapshot["primary_fault_resource"]
                ),
            ),
            KeyValue(
                key="fault_codes_json",
                value=fault_codes_json,
            ),
            KeyValue(
                key="fault_records_json",
                value=fault_records_json,
            ),
            KeyValue(
                key="faults",
                value=legacy_faults,
            ),
            KeyValue(
                key="required_stream_count",
                value=str(
                    snapshot["required_stream_count"]
                ),
            ),
            KeyValue(
                key="healthy_stream_count",
                value=str(
                    snapshot["healthy_stream_count"]
                ),
            ),
            KeyValue(
                key="missing_stream_count",
                value=str(
                    snapshot["missing_stream_count"]
                ),
            ),
            KeyValue(
                key="stale_stream_count",
                value=str(
                    snapshot["stale_stream_count"]
                ),
            ),
            KeyValue(
                key="required_tf_pair_count",
                value=str(
                    snapshot["required_tf_pair_count"]
                ),
            ),
            KeyValue(
                key="observed_tf_pair_count",
                value=str(
                    snapshot["observed_tf_pair_count"]
                ),
            ),
            KeyValue(
                key="recovery_checks",
                value=str(
                    snapshot["recovery_checks"]
                ),
            ),
            KeyValue(
                key="recovery_check_count",
                value=str(
                    snapshot["recovery_check_count"]
                ),
            ),
            KeyValue(
                key="transition_count",
                value=str(
                    snapshot["transition_count"]
                ),
            ),
            KeyValue(
                key="state_entry_counts_json",
                value=state_entries_json,
            ),
            KeyValue(
                key="uptime_sec",
                value=str(
                    snapshot["uptime_sec"]
                ),
            ),
            KeyValue(
                key="state_age_sec",
                value=str(
                    snapshot["state_age_sec"]
                ),
            ),
        ]

        diagnostic_message.status = [
            status
        ]

        self.diagnostic_publisher.publish(
            diagnostic_message
        )

        health_message = String()
        health_message.data = json.dumps(
            snapshot,
            separators=(",", ":"),
            sort_keys=True,
        )

        self.health_publisher.publish(
            health_message
        )

    def check_pipeline(self) -> None:
        """Evaluate freshness and update the state machine."""

        current_time = time.monotonic()

        faults = self.detect_faults(
            current_time
        )

        self.last_faults = faults

        startup_elapsed = (
            current_time
            - self.started_monotonic
        )

        if self.state == WatchdogState.STARTING:
            if not faults:
                self.recovery_checks = 0

                self.transition(
                    WatchdogState.HEALTHY,
                    faults,
                )

            elif (
                startup_elapsed
                > self.startup_grace_sec
            ):
                self.recovery_checks = 0

                self.transition(
                    WatchdogState.STALE,
                    faults,
                )

        elif self.state == WatchdogState.HEALTHY:
            if faults:
                self.recovery_checks = 0

                self.transition(
                    WatchdogState.STALE,
                    faults,
                )

        elif self.state == WatchdogState.STALE:
            if not faults:
                self.recovery_checks = 1

                self.transition(
                    WatchdogState.RECOVERING,
                    faults,
                )

        elif self.state == WatchdogState.RECOVERING:
            if faults:
                self.recovery_checks = 0

                self.transition(
                    WatchdogState.STALE,
                    faults,
                )

            else:
                self.recovery_checks += 1

                if (
                    self.recovery_checks
                    >= self.recovery_check_count
                ):
                    self.recovery_checks = 0

                    self.transition(
                        WatchdogState.HEALTHY,
                        faults,
                    )

        self.publish_diagnostic(
            faults
        )


def main(args=None) -> None:
    """Run the pipeline-health watchdog."""

    rclpy.init(args=args)

    node = HumanoidPipelineWatchdog()

    try:
        rclpy.spin(node)

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        pass

    finally:
        print(
            "Shutting down humanoid pipeline watchdog.",
            flush=True,
        )

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
