from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Optional

import rclpy
from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_msgs.msg import String


STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_VIOLATION = 3
STATUS_INVALID = 4


STATUS_NAMES = {
    STATUS_UNKNOWN: "UNKNOWN",
    STATUS_OK: "OK",
    STATUS_WARNING: "WARNING",
    STATUS_VIOLATION: "VIOLATION",
    STATUS_INVALID: "INVALID",
}


STATUS_MEANINGS = {
    "0": (
        "UNKNOWN: no trustworthy result exists; "
        "authorization must remain inhibited."
    ),
    "1": (
        "OK: every joint is valid and outside "
        "its warning margins."
    ),
    "2": (
        "WARNING: a position is legal but near a limit, "
        "or is outside a physical limit only within the "
        "approved observation tolerance."
    ),
    "3": (
        "VIOLATION: a physical position limit is exceeded "
        "beyond the approved observation tolerance."
    ),
    "4": (
        "INVALID: the contract or state is missing, stale, "
        "malformed, unsynchronized, or nonfinite."
    ),
}


class JointLimitCheckerNode(Node):
    """Passive ASIMOV v1 joint-position limit observer."""

    def __init__(self) -> None:
        super().__init__("joint_limit_checker_node")

        defaults = {
            "synchronized_state_topic":
                "/humanoid/state/synchronized",
            "status_topic":
                "/humanoid/safety/joint_limit_status",
            "diagnostics_topic":
                "/diagnostics",
            "joint_contract_path":
                "",
            "publish_rate_hz":
                20.0,
            "state_timeout_sec":
                0.15,
            "expected_joint_count":
                25,
            "position_observation_tolerance_rad":
                0.005,
            "position_warning_margin_rad":
                0.05,
            "require_canonical_order":
                False,
        }

        for name, value in defaults.items():
            self.declare_parameter(name, value)

        self._state_topic = str(
            self.get_parameter(
                "synchronized_state_topic"
            ).value
        )

        self._status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self._diagnostics_topic = str(
            self.get_parameter(
                "diagnostics_topic"
            ).value
        )

        self._rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        self._timeout_sec = float(
            self.get_parameter(
                "state_timeout_sec"
            ).value
        )

        self._joint_count = int(
            self.get_parameter(
                "expected_joint_count"
            ).value
        )

        self._tolerance = float(
            self.get_parameter(
                "position_observation_tolerance_rad"
            ).value
        )

        self._warning_margin = float(
            self.get_parameter(
                "position_warning_margin_rad"
            ).value
        )

        self._require_order = bool(
            self.get_parameter(
                "require_canonical_order"
            ).value
        )

        self._validate_parameters()

        self._contract_path = (
            self._resolve_contract_path()
        )

        (
            self._contract_valid,
            self._contract_errors,
            self._limits,
        ) = self._load_contract()

        self._canonical_names = [
            item["name"]
            for item in self._limits
        ]

        input_qos = QoSProfile(depth=10)
        input_qos.reliability = (
            ReliabilityPolicy.RELIABLE
        )
        input_qos.durability = (
            DurabilityPolicy.VOLATILE
        )

        status_qos = QoSProfile(depth=1)
        status_qos.reliability = (
            ReliabilityPolicy.RELIABLE
        )
        status_qos.durability = (
            DurabilityPolicy.TRANSIENT_LOCAL
        )

        self.create_subscription(
            HumanoidState,
            self._state_topic,
            self._on_state,
            input_qos,
        )

        self._status_publisher = (
            self.create_publisher(
                String,
                self._status_topic,
                status_qos,
            )
        )

        self._diagnostics_publisher = (
            self.create_publisher(
                DiagnosticArray,
                self._diagnostics_topic,
                10,
            )
        )

        self._state: Optional[
            HumanoidState
        ] = None

        self._receive_time: Optional[
            float
        ] = None

        self._message_count = 0
        self._output_sequence = 0
        self._start_time = time.monotonic()

        self.create_timer(
            1.0 / self._rate_hz,
            self._on_timer,
        )

        if self._contract_valid:
            self.get_logger().info(
                "Loaded "
                f"{len(self._limits)} "
                "canonical joint limits."
            )
        else:
            self.get_logger().error(
                "Fail-closed contract error: "
                + ",".join(
                    self._contract_errors
                )
            )

        self.get_logger().warning(
            "Passive observer only: "
            "no command output and no controller "
            "activation."
        )

    def _validate_parameters(self) -> None:
        if self._rate_hz <= 0.0:
            raise ValueError(
                "publish_rate_hz must be positive"
            )

        if self._timeout_sec <= 0.0:
            raise ValueError(
                "state_timeout_sec must be positive"
            )

        if self._joint_count <= 0:
            raise ValueError(
                "expected_joint_count must be positive"
            )

        if self._tolerance < 0.0:
            raise ValueError(
                "observation tolerance must be "
                "nonnegative"
            )

        if (
            self._warning_margin
            <= self._tolerance
        ):
            raise ValueError(
                "warning margin must exceed "
                "observation tolerance"
            )

    def _resolve_contract_path(
        self,
    ) -> Path:
        configured = str(
            self.get_parameter(
                "joint_contract_path"
            ).value
        ).strip()

        if configured:
            return (
                Path(configured)
                .expanduser()
                .resolve()
            )

        return (
            Path(
                get_package_share_directory(
                    "humanoid_description"
                )
            )
            / "config"
            / (
                "asimov_urdf_"
                "joint_frame_contract.json"
            )
        ).resolve()

    def _load_contract(
        self,
    ) -> tuple[
        bool,
        list[str],
        list[dict[str, Any]],
    ]:
        errors: list[str] = []
        limits: list[
            dict[str, Any]
        ] = []

        try:
            document = json.loads(
                self._contract_path.read_text(
                    encoding="utf-8"
                )
            )

        except Exception as error:
            return (
                False,
                [
                    "CONTRACT_READ_FAILED"
                    f"({error})"
                ],
                [],
            )

        joints = document.get(
            "joints",
            [],
        )

        if document.get("valid") is not True:
            errors.append(
                "CONTRACT_VALID_FLAG_FALSE"
            )

        if (
            not isinstance(joints, list)
            or len(joints)
            != self._joint_count
        ):
            errors.append(
                "CONTRACT_JOINT_COUNT_INVALID"
            )

            return (
                False,
                errors,
                [],
            )

        for index, joint in enumerate(joints):
            try:
                position_limit = (
                    joint["position_limit"]
                )

                limited = (
                    position_limit.get(
                        "limited"
                    )
                    is True
                )

                lower = (
                    float(
                        position_limit[
                            "lower_rad"
                        ]
                    )
                    if limited
                    else None
                )

                upper = (
                    float(
                        position_limit[
                            "upper_rad"
                        ]
                    )
                    if limited
                    else None
                )

                record = {
                    "sequence":
                        int(
                            joint[
                                "sequence_index"
                            ]
                        ),
                    "name":
                        str(
                            joint[
                                "joint_name"
                            ]
                        ),
                    "class":
                        str(
                            joint.get(
                                "interface_class",
                                "UNKNOWN",
                            )
                        ),
                    "limited":
                        limited,
                    "lower":
                        lower,
                    "upper":
                        upper,
                }

            except (
                KeyError,
                TypeError,
                ValueError,
            ) as error:
                errors.append(
                    "CONTRACT_RECORD_INVALID"
                    f"({index},{error})"
                )

                continue

            if (
                not record["name"]
                or record["name"]
                != record["name"].strip()
            ):
                errors.append(
                    "CONTRACT_NAME_INVALID"
                    f"({index})"
                )

            elif limited and (
                lower is None
                or upper is None
                or not math.isfinite(lower)
                or not math.isfinite(upper)
                or lower >= upper
            ):
                errors.append(
                    "CONTRACT_LIMIT_INVALID"
                    f"({record['name']})"
                )

            else:
                limits.append(record)

        limits.sort(
            key=lambda item: item["sequence"]
        )

        names = [
            item["name"]
            for item in limits
        ]

        sequences = [
            item["sequence"]
            for item in limits
        ]

        if len(limits) != self._joint_count:
            errors.append(
                "CONTRACT_ACCEPTED_COUNT_INVALID"
            )

        if len(set(names)) != len(names):
            errors.append(
                "CONTRACT_DUPLICATE_JOINT_NAME"
            )

        if (
            len(set(sequences))
            != len(sequences)
        ):
            errors.append(
                "CONTRACT_DUPLICATE_SEQUENCE"
            )

        return (
            not errors,
            errors,
            limits,
        )

    def _on_state(
        self,
        message: HumanoidState,
    ) -> None:
        self._state = message
        self._receive_time = (
            time.monotonic()
        )

        self._message_count += 1

    def _on_timer(self) -> None:
        result = self._evaluate()

        self._output_sequence += 1

        result["output_sequence"] = (
            self._output_sequence
        )

        result["uptime_sec"] = (
            time.monotonic()
            - self._start_time
        )

        status = String()

        status.data = json.dumps(
            result,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )

        self._status_publisher.publish(
            status
        )

        self._publish_diagnostics(
            result
        )

    def _base_result(
        self,
    ) -> dict[str, Any]:
        age = None

        if self._receive_time is not None:
            age = (
                time.monotonic()
                - self._receive_time
            )

        return {
            "schema_version":
                1,

            "node":
                self.get_fully_qualified_name(),

            "limit_status":
                STATUS_UNKNOWN,

            "limit_status_name":
                STATUS_NAMES[
                    STATUS_UNKNOWN
                ],

            "limit_status_value_meanings":
                STATUS_MEANINGS,

            "passive_observer":
                True,

            "command_output_created":
                False,

            "controller_activation_requested":
                False,

            "state_topic":
                self._state_topic,

            "status_topic":
                self._status_topic,

            "state_received":
                self._state is not None,

            "state_message_count":
                self._message_count,

            "state_age_sec":
                age,

            "state_timeout_sec":
                self._timeout_sec,

            "contract_path":
                str(
                    self._contract_path
                ),

            "contract_valid":
                self._contract_valid,

            "contract_errors":
                self._contract_errors,

            "expected_joint_count":
                self._joint_count,

            "position_observation_tolerance_rad":
                self._tolerance,

            "position_warning_margin_rad":
                self._warning_margin,

            "velocity_limit_check_enabled":
                False,

            "effort_limit_check_enabled":
                False,

            "source_sequence":
                None,

            "joint_state_valid":
                False,

            "state_synchronized":
                False,

            "joint_order_matches_contract":
                False,

            "joint_order_reordered_by_name":
                False,

            "ok_joint_count":
                0,

            "warning_joint_count":
                0,

            "violation_joint_count":
                0,

            "warning_joints":
                [],

            "violation_joints":
                [],

            "invalid_reasons":
                [],

            "status_message":
                (
                    "No trustworthy "
                    "joint-limit result "
                    "exists yet."
                ),
        }

    def _invalid(
        self,
        result: dict[str, Any],
        reasons: list[str],
        message: str,
    ) -> dict[str, Any]:
        result["limit_status"] = (
            STATUS_INVALID
        )

        result["limit_status_name"] = (
            STATUS_NAMES[
                STATUS_INVALID
            ]
        )

        result["invalid_reasons"] = (
            reasons
        )

        result["status_message"] = (
            message
        )

        return result

    def _evaluate(
        self,
    ) -> dict[str, Any]:
        result = self._base_result()

        if not self._contract_valid:
            return self._invalid(
                result,
                self._contract_errors,
                (
                    "Canonical joint-limit "
                    "contract is invalid."
                ),
            )

        if self._state is None:
            result["invalid_reasons"] = [
                "NO_STATE_MESSAGE"
            ]

            result["status_message"] = (
                "No HumanoidState has "
                "been received."
            )

            return result

        assert (
            self._receive_time is not None
        )

        age = (
            time.monotonic()
            - self._receive_time
        )

        result["state_age_sec"] = age

        if age > self._timeout_sec:
            return self._invalid(
                result,
                [
                    "STATE_TIMEOUT"
                    f"({age:.6f}>"
                    f"{self._timeout_sec:.6f})"
                ],
                (
                    "HumanoidState input "
                    "is stale."
                ),
            )

        state = self._state

        names = list(
            state.joint_names
        )

        positions = list(
            state.position
        )

        velocities = list(
            state.velocity
        )

        reasons: list[str] = []

        result["source_sequence"] = (
            int(state.sequence)
        )

        result["joint_state_valid"] = (
            bool(
                state.joint_state_valid
            )
        )

        result["state_synchronized"] = (
            bool(
                state.synchronized
            )
        )

        if not state.joint_state_valid:
            reasons.append(
                "JOINT_STATE_INVALID"
            )

        if not state.synchronized:
            reasons.append(
                "STATE_NOT_SYNCHRONIZED"
            )

        if len(names) != self._joint_count:
            reasons.append(
                "JOINT_COUNT_INVALID"
            )

        if (
            len(positions)
            != self._joint_count
        ):
            reasons.append(
                "POSITION_LENGTH_INVALID"
            )

        if (
            len(velocities)
            != self._joint_count
        ):
            reasons.append(
                "VELOCITY_LENGTH_INVALID"
            )

        if len(set(names)) != len(names):
            reasons.append(
                "DUPLICATE_JOINT_NAME"
            )

        if (
            set(names)
            != set(
                self._canonical_names
            )
        ):
            reasons.append(
                "UNKNOWN_OR_MISSING_JOINT"
            )

        order_matches_contract = (
            names == self._canonical_names
            )

        result["joint_order_matches_contract"] = (
            order_matches_contract
        )

        result["joint_order_reordered_by_name"] = (
            not order_matches_contract
        )

        if (
            self._require_order
            and not order_matches_contract
        ):
            reasons.append(
                "JOINT_ORDER_MISMATCH"
            )

        if any(
            not math.isfinite(value)
            for value in positions
        ):
            reasons.append(
                "NONFINITE_POSITION"
            )

        if any(
            not math.isfinite(value)
            for value in velocities
        ):
            reasons.append(
                "NONFINITE_VELOCITY"
            )

        if reasons:
            return self._invalid(
                result,
                reasons,
                (
                    "HumanoidState is "
                    "structurally invalid."
                ),
            )

        state_index_by_name = {
            joint_name: state_index
            for state_index, joint_name
            in enumerate(names)
        }

        warnings: list[
            dict[str, Any]
        ] = []

        violations: list[
            dict[str, Any]
        ] = []

        ok_count = 0

        for contract_index, limit in enumerate(
            self._limits
        ):
            state_index = state_index_by_name[
                limit["name"]
            ]

            if not limit["limited"]:
                ok_count += 1
                continue

            position = float(
                positions[state_index]
            )

            lower = float(
                limit["lower"]
            )

            upper = float(
                limit["upper"]
            )

            distance_lower = (
                position - lower
            )

            distance_upper = (
                upper - position
            )

            detail = {
                "contract_index":
                    contract_index,

                "state_index":
                    state_index,

                "joint_name":
                    limit["name"],

                "interface_class":
                    limit["class"],

                "position_rad":
                    position,

                "lower_rad":
                    lower,

                "upper_rad":
                    upper,

                "distance_to_lower_rad":
                    distance_lower,

                "distance_to_upper_rad":
                    distance_upper,
            }

            if (
                position
                < lower - self._tolerance
            ):
                detail["classification"] = (
                    "POSITION_BELOW_LIMIT"
                )

                violations.append(
                    detail
                )

            elif (
                position
                > upper + self._tolerance
            ):
                detail["classification"] = (
                    "POSITION_ABOVE_LIMIT"
                )

                violations.append(
                    detail
                )

            elif position < lower:
                detail["classification"] = (
                    "BELOW_LIMIT_"
                    "WITHIN_TOLERANCE"
                )

                warnings.append(
                    detail
                )

            elif position > upper:
                detail["classification"] = (
                    "ABOVE_LIMIT_"
                    "WITHIN_TOLERANCE"
                )

                warnings.append(
                    detail
                )

            elif (
                distance_lower
                <= self._warning_margin
            ):
                detail["classification"] = (
                    "NEAR_LOWER_LIMIT"
                )

                warnings.append(
                    detail
                )

            elif (
                distance_upper
                <= self._warning_margin
            ):
                detail["classification"] = (
                    "NEAR_UPPER_LIMIT"
                )

                warnings.append(
                    detail
                )

            else:
                ok_count += 1

        result["ok_joint_count"] = (
            ok_count
        )

        result["warning_joint_count"] = (
            len(warnings)
        )

        result["violation_joint_count"] = (
            len(violations)
        )

        result["warning_joints"] = (
            warnings
        )

        result["violation_joints"] = (
            violations
        )

        if violations:
            result["limit_status"] = (
                STATUS_VIOLATION
            )

            result["status_message"] = (
                f"{len(violations)} "
                "joint limit violation(s) "
                "detected."
            )

        elif warnings:
            result["limit_status"] = (
                STATUS_WARNING
            )

            result["status_message"] = (
                f"{len(warnings)} "
                "joint(s) are near a limit."
            )

        else:
            result["limit_status"] = (
                STATUS_OK
            )

            result["status_message"] = (
                "All joint positions "
                "are within limits."
            )

        result["limit_status_name"] = (
            STATUS_NAMES[
                result["limit_status"]
            ]
        )

        return result

    def _publish_diagnostics(
        self,
        result: dict[str, Any],
    ) -> None:
        value = int(
            result["limit_status"]
        )

        if value == STATUS_OK:
            level = (
                DiagnosticStatus.OK
            )

        elif value in (
            STATUS_UNKNOWN,
            STATUS_WARNING,
        ):
            level = (
                DiagnosticStatus.WARN
            )

        else:
            level = (
                DiagnosticStatus.ERROR
            )

        status = DiagnosticStatus()

        status.level = level

        status.name = (
            "humanoid_safety/"
            "joint_limit_checker"
        )

        status.hardware_id = (
            "asimov_v1_joint_contract"
        )

        status.message = str(
            result["status_message"]
        )

        status.values = [
            KeyValue(
                key="limit_status",
                value=str(value),
            ),

            KeyValue(
                key="limit_status_name",
                value=str(
                    result[
                        "limit_status_name"
                    ]
                ),
            ),

            KeyValue(
                key="contract_valid",
                value=str(
                    result[
                        "contract_valid"
                    ]
                ).lower(),
            ),

            KeyValue(
                key="warning_joint_count",
                value=str(
                    result[
                        "warning_joint_count"
                    ]
                ),
            ),

            KeyValue(
                key="violation_joint_count",
                value=str(
                    result[
                        "violation_joint_count"
                    ]
                ),
            ),

            KeyValue(
                key="invalid_reasons",
                value=",".join(
                    result[
                        "invalid_reasons"
                    ]
                ),
            ),

            KeyValue(
                key="command_output_created",
                value="false",
            ),

            KeyValue(
                key=(
                    "controller_activation_"
                    "requested"
                ),
                value="false",
            ),
        ]

        array = DiagnosticArray()

        array.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        array.status = [status]

        self._diagnostics_publisher.publish(
            array
        )


def main(
    args: Optional[
        list[str]
    ] = None,
) -> None:
    rclpy.init(args=args)

    node = JointLimitCheckerNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
