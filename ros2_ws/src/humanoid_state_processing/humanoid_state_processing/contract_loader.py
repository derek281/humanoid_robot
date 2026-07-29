"""Load and validate Layer 03-01 state-aggregator configuration.

This module performs configuration validation before the future
humanoid_state_aggregator creates any ROS publishers, subscriptions, or timers.

The module intentionally contains no robot-state processing and no actuator
control behavior. It can therefore be unit-tested without running MuJoCo,
controller_manager, joint broadcasters, or IMU broadcasters.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from ament_index_python.packages import (
    PackageNotFoundError,
    get_package_share_directory,
)
import yaml


# The ROS node name must match the key used by state_aggregator.yaml.
NODE_NAME = "humanoid_state_aggregator"


class ContractValidationError(ValueError):
    """Raised when a runtime or architectural contract is invalid."""


@dataclass(frozen=True)
class ContractPaths:
    """Resolved installed paths for the two authoritative contract files."""

    package_share: Path
    joint_order_contract: Path
    aggregator_contract: Path


@dataclass(frozen=True)
class LoadedAggregatorConfiguration:
    """Immutable validated startup configuration for the future ROS node."""

    node_name: str
    parameters: Mapping[str, Any]
    canonical_joint_order: tuple[str, ...]
    state_only_joints: tuple[str, ...]
    contract_paths: ContractPaths


# Each runtime parameter below is bound to an authoritative field in the
# architectural contract. Runtime values may expose these settings to the ROS
# parameter system, but they may not silently redefine their semantics.
CONTRACT_BINDINGS: dict[str, tuple[str, ...]] = {
    "use_sim_time": (
        "publication",
        "use_sim_time_default",
    ),
    "contract_package": (
        "joint_contract",
        "package",
    ),
    "joint_order_contract_relative_path": (
        "joint_contract",
        "relative_path",
    ),
    "joint_state_topic": (
        "topics",
        "joint_state_input",
    ),
    "pelvis_imu_topic": (
        "topics",
        "pelvis_imu_input",
    ),
    "synchronized_state_topic": (
        "topics",
        "synchronized_state_output",
    ),
    "diagnostics_topic": (
        "topics",
        "diagnostics_output",
    ),
    "required_imu_frame_id": (
        "frames",
        "required_imu_frame_id",
    ),
    "output_frame_id": (
        "frames",
        "output_frame_id",
    ),
    "allow_empty_imu_frame_id": (
        "frames",
        "allow_empty_imu_frame_id",
    ),
    "transform_imu_between_frames": (
        "frames",
        "transform_imu_between_frames",
    ),
    "publish_rate_hz": (
        "publication",
        "publish_rate_hz",
    ),
    "startup_grace_period_sec": (
        "publication",
        "startup_grace_period_sec",
    ),
    "publish_during_startup": (
        "publication",
        "publish_during_startup",
    ),
    "publish_invalid_snapshots": (
        "publication",
        "publish_invalid_snapshots",
    ),
    "max_joint_age_sec": (
        "timing_limits",
        "max_joint_age_sec",
    ),
    "max_imu_age_sec": (
        "timing_limits",
        "max_imu_age_sec",
    ),
    "max_source_skew_sec": (
        "timing_limits",
        "max_source_skew_sec",
    ),
    "future_stamp_tolerance_sec": (
        "timing_limits",
        "future_stamp_tolerance_sec",
    ),
    "require_nonzero_joint_stamp": (
        "timing_limits",
        "require_nonzero_joint_stamp",
    ),
    "require_nonzero_imu_stamp": (
        "timing_limits",
        "require_nonzero_imu_stamp",
    ),
    "expected_joint_count": (
        "joint_contract",
        "expected_joint_count",
    ),
    "expected_actuated_joint_count": (
        "joint_contract",
        "expected_actuated_joint_count",
    ),
    "expected_state_only_joint_count": (
        "joint_contract",
        "expected_state_only_joint_count",
    ),
    "reject_duplicate_joint_names": (
        "joint_validation",
        "reject_duplicate_names",
    ),
    "reject_missing_canonical_joint_names": (
        "joint_validation",
        "reject_missing_canonical_names",
    ),
    "reject_unknown_joint_names": (
        "joint_validation",
        "reject_unknown_names",
    ),
    "reject_empty_joint_names": (
        "joint_validation",
        "reject_empty_names",
    ),
    "require_position_for_every_joint": (
        "joint_validation",
        "require_position_for_every_joint",
    ),
    "require_velocity_for_every_joint": (
        "joint_validation",
        "require_velocity_for_every_joint",
    ),
    "require_finite_positions": (
        "joint_validation",
        "require_finite_positions",
    ),
    "require_finite_velocities": (
        "joint_validation",
        "require_finite_velocities",
    ),
    "reject_partial_position_array": (
        "joint_validation",
        "reject_partial_position_array",
    ),
    "reject_partial_velocity_array": (
        "joint_validation",
        "reject_partial_velocity_array",
    ),
    "effort_input_policy": (
        "effort_policy",
        "input_policy",
    ),
    "allow_empty_effort_input": (
        "effort_policy",
        "allow_empty_input",
    ),
    "require_exact_effort_count_when_present": (
        "effort_policy",
        "require_exact_count_when_present",
    ),
    "require_finite_effort_when_present": (
        "effort_policy",
        "require_finite_values_when_present",
    ),
    "invalid_effort_output_policy": (
        "effort_policy",
        "unavailable_output_value",
    ),
    "require_finite_imu_quaternion": (
        "imu_validation",
        "require_finite_quaternion",
    ),
    "require_nonzero_imu_quaternion_norm": (
        "imu_validation",
        "require_nonzero_quaternion_norm",
    ),
    "quaternion_norm_tolerance": (
        "imu_validation",
        "quaternion_norm_tolerance",
    ),
    "normalize_accepted_quaternion": (
        "imu_validation",
        "normalize_accepted_quaternion",
    ),
    "require_finite_angular_velocity": (
        "imu_validation",
        "require_finite_angular_velocity",
    ),
    "require_finite_linear_acceleration": (
        "imu_validation",
        "require_finite_linear_acceleration",
    ),
    "synchronization_method": (
        "synchronization",
        "method",
    ),
    "interpolation_policy": (
        "synchronization",
        "interpolation",
    ),
    "extrapolation_policy": (
        "synchronization",
        "extrapolation",
    ),
    "output_stamp_policy": (
        "synchronization",
        "output_stamp_policy",
    ),
    "source_skew_policy": (
        "synchronization",
        "source_skew_policy",
    ),
    "joint_state_qos_reliability": (
        "qos",
        "joint_state_input",
        "reliability",
    ),
    "joint_state_qos_depth": (
        "qos",
        "joint_state_input",
        "depth",
    ),
    "pelvis_imu_qos_reliability": (
        "qos",
        "pelvis_imu_input",
        "reliability",
    ),
    "pelvis_imu_qos_depth": (
        "qos",
        "pelvis_imu_input",
        "depth",
    ),
    "synchronized_state_qos_reliability": (
        "qos",
        "synchronized_state_output",
        "reliability",
    ),
    "synchronized_state_qos_depth": (
        "qos",
        "synchronized_state_output",
        "depth",
    ),
    "diagnostics_qos_reliability": (
        "qos",
        "diagnostics_output",
        "reliability",
    ),
    "diagnostics_qos_depth": (
        "qos",
        "diagnostics_output",
        "depth",
    ),
    "diagnostics_publish_rate_hz": (
        "diagnostics",
        "publish_rate_hz",
    ),
    "log_throttle_sec": (
        "diagnostics",
        "log_throttle_sec",
    ),
    "report_missing_sources": (
        "diagnostics",
        "report_missing_sources",
    ),
    "report_stale_sources": (
        "diagnostics",
        "report_stale_sources",
    ),
    "report_source_skew": (
        "diagnostics",
        "report_source_skew",
    ),
    "report_malformed_joint_state": (
        "diagnostics",
        "report_malformed_joint_state",
    ),
    "report_invalid_imu": (
        "diagnostics",
        "report_invalid_imu",
    ),
    "report_time_reset": (
        "diagnostics",
        "report_time_reset",
    ),
    "detect_backward_ros_time_jump": (
        "sequence_and_time_reset",
        "detect_backward_ros_time_jump",
    ),
    "backward_time_jump_threshold_sec": (
        "sequence_and_time_reset",
        "backward_jump_reset_threshold_sec",
    ),
    "clear_cached_sources_after_backward_time_jump": (
        "sequence_and_time_reset",
        "clear_cached_sources_after_backward_jump",
    ),
    "require_new_sources_after_backward_time_jump": (
        "sequence_and_time_reset",
        "require_new_sources_after_backward_jump",
    ),
    "initial_output_sequence": (
        "sequence_and_time_reset",
        "initial_sequence",
    ),
    "increment_sequence_per_publication": (
        "sequence_and_time_reset",
        "increment_per_publication",
    ),
}


# The aggregator contract file cannot contain a path to itself. Its runtime
# relative path is therefore validated against this explicit package contract.
AGGREGATOR_CONTRACT_RELATIVE_PATH = (
    "config/asimov_v1_state_aggregator_contract.yaml"
)


EXPECTED_PARAMETER_NAMES = frozenset(CONTRACT_BINDINGS) | {
    "aggregator_contract_relative_path",
}


BOOLEAN_PARAMETERS = {
    "use_sim_time",
    "allow_empty_imu_frame_id",
    "transform_imu_between_frames",
    "publish_during_startup",
    "publish_invalid_snapshots",
    "require_nonzero_joint_stamp",
    "require_nonzero_imu_stamp",
    "reject_duplicate_joint_names",
    "reject_missing_canonical_joint_names",
    "reject_unknown_joint_names",
    "reject_empty_joint_names",
    "require_position_for_every_joint",
    "require_velocity_for_every_joint",
    "require_finite_positions",
    "require_finite_velocities",
    "reject_partial_position_array",
    "reject_partial_velocity_array",
    "allow_empty_effort_input",
    "require_exact_effort_count_when_present",
    "require_finite_effort_when_present",
    "require_finite_imu_quaternion",
    "require_nonzero_imu_quaternion_norm",
    "normalize_accepted_quaternion",
    "require_finite_angular_velocity",
    "require_finite_linear_acceleration",
    "report_missing_sources",
    "report_stale_sources",
    "report_source_skew",
    "report_malformed_joint_state",
    "report_invalid_imu",
    "report_time_reset",
    "detect_backward_ros_time_jump",
    "clear_cached_sources_after_backward_time_jump",
    "require_new_sources_after_backward_time_jump",
    "increment_sequence_per_publication",
}


POSITIVE_NUMBER_PARAMETERS = {
    "publish_rate_hz",
    "startup_grace_period_sec",
    "max_joint_age_sec",
    "max_imu_age_sec",
    "max_source_skew_sec",
    "future_stamp_tolerance_sec",
    "quaternion_norm_tolerance",
    "diagnostics_publish_rate_hz",
    "log_throttle_sec",
    "backward_time_jump_threshold_sec",
}


POSITIVE_INTEGER_PARAMETERS = {
    "expected_joint_count",
    "expected_actuated_joint_count",
    "expected_state_only_joint_count",
    "joint_state_qos_depth",
    "pelvis_imu_qos_depth",
    "synchronized_state_qos_depth",
    "diagnostics_qos_depth",
}


NONNEGATIVE_INTEGER_PARAMETERS = {
    "initial_output_sequence",
}


ABSOLUTE_TOPIC_PARAMETERS = {
    "joint_state_topic",
    "pelvis_imu_topic",
    "synchronized_state_topic",
    "diagnostics_topic",
}


SUPPORTED_POLICY_VALUES = {
    "effort_input_policy": {"all_valid_or_unavailable"},
    "invalid_effort_output_policy": {"nan"},
    "synchronization_method": {"latest_validated_sample_snapshot"},
    "interpolation_policy": {"none"},
    "extrapolation_policy": {"none"},
    "output_stamp_policy": {"latest_source_stamp"},
    "source_skew_policy": {"absolute_difference"},
    "joint_state_qos_reliability": {"best_effort"},
    "pelvis_imu_qos_reliability": {"best_effort"},
    "synchronized_state_qos_reliability": {"reliable"},
    "diagnostics_qos_reliability": {"reliable"},
}


FORBIDDEN_PARAMETER_TOKENS = {
    "foot_ft",
    "force_torque",
    "wrench",
    "force_z",
    "center_of_pressure",
    "contact_truth",
    "contact_state",
    "center_of_mass",
    "support_polygon",
    "dynamic_stability",
    "standing_reference",
    "balance_command",
    "actuator_command",
}


def _require_mapping(value: Any, label: str) -> Mapping[str, Any]:
    """Return a mapping or raise a contract-specific error."""

    if not isinstance(value, Mapping):
        raise ContractValidationError(
            f"{label} must be a mapping, received {type(value).__name__}"
        )

    return value


def _require_string(value: Any, label: str) -> str:
    """Return a nonempty string or reject the value."""

    if not isinstance(value, str) or not value.strip():
        raise ContractValidationError(
            f"{label} must be a nonempty string, received {value!r}"
        )

    return value


def _require_relative_path(value: Any, label: str) -> str:
    """Reject absolute paths and path traversal in installed contract names."""

    text = _require_string(value, label)
    path = Path(text)

    if path.is_absolute():
        raise ContractValidationError(
            f"{label} must be package-relative, received {text!r}"
        )

    if ".." in path.parts:
        raise ContractValidationError(
            f"{label} must not contain '..', received {text!r}"
        )

    return text


def load_yaml_mapping(path: Path, label: str) -> dict[str, Any]:
    """Load one YAML file and require a top-level mapping."""

    if not path.is_file():
        raise ContractValidationError(
            f"{label} does not exist or is not a file: {path}"
        )

    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ContractValidationError(
            f"{label} is not valid YAML: {error}"
        ) from error

    mapping = _require_mapping(loaded, label)

    return dict(mapping)


def load_runtime_parameters(
    runtime_parameter_file: Path,
    node_name: str = NODE_NAME,
) -> dict[str, Any]:
    """Load the ROS parameter mapping for exactly one expected node."""

    document = load_yaml_mapping(
        runtime_parameter_file,
        "runtime parameter file",
    )

    if set(document) != {node_name}:
        raise ContractValidationError(
            "runtime parameter file must contain exactly one top-level "
            f"node key named {node_name!r}; received {sorted(document)}"
        )

    node_mapping = _require_mapping(
        document[node_name],
        f"{node_name} entry",
    )

    if set(node_mapping) != {"ros__parameters"}:
        raise ContractValidationError(
            f"{node_name} must contain exactly ros__parameters; "
            f"received {sorted(node_mapping)}"
        )

    parameters = _require_mapping(
        node_mapping["ros__parameters"],
        "ros__parameters",
    )

    return dict(parameters)


def validate_runtime_parameter_shape(
    parameters: Mapping[str, Any],
) -> None:
    """Validate the exact parameter names, scalar types, and basic policies."""

    actual_names = set(parameters)
    missing = sorted(EXPECTED_PARAMETER_NAMES - actual_names)
    unexpected = sorted(actual_names - EXPECTED_PARAMETER_NAMES)

    if missing or unexpected:
        details = []

        if missing:
            details.append(f"missing={missing}")

        if unexpected:
            details.append(f"unexpected={unexpected}")

        raise ContractValidationError(
            "runtime parameter set is not exact: " + ", ".join(details)
        )

    for name in BOOLEAN_PARAMETERS:
        if not isinstance(parameters[name], bool):
            raise ContractValidationError(
                f"{name} must be bool, received {parameters[name]!r}"
            )

    for name in POSITIVE_NUMBER_PARAMETERS:
        value = parameters[name]

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) <= 0.0
        ):
            raise ContractValidationError(
                f"{name} must be a finite positive number, "
                f"received {value!r}"
            )

    for name in POSITIVE_INTEGER_PARAMETERS:
        value = parameters[name]

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ContractValidationError(
                f"{name} must be a positive integer, received {value!r}"
            )

    for name in NONNEGATIVE_INTEGER_PARAMETERS:
        value = parameters[name]

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
        ):
            raise ContractValidationError(
                f"{name} must be a nonnegative integer, "
                f"received {value!r}"
            )

    typed_nonstring_names = (
        BOOLEAN_PARAMETERS
        | POSITIVE_NUMBER_PARAMETERS
        | POSITIVE_INTEGER_PARAMETERS
        | NONNEGATIVE_INTEGER_PARAMETERS
    )

    for name in EXPECTED_PARAMETER_NAMES - typed_nonstring_names:
        _require_string(parameters[name], name)

    for name in ABSOLUTE_TOPIC_PARAMETERS:
        topic = parameters[name]

        if not topic.startswith("/"):
            raise ContractValidationError(
                f"{name} must be an absolute topic, received {topic!r}"
            )

        if topic == "/":
            raise ContractValidationError(
                f"{name} must not be the ROS root topic"
            )

    for name, supported_values in SUPPORTED_POLICY_VALUES.items():
        value = parameters[name]

        if value not in supported_values:
            raise ContractValidationError(
                f"{name}={value!r} is unsupported; "
                f"supported values are {sorted(supported_values)}"
            )

    for name in parameters:
        lowered_name = name.lower()

        if any(
            token in lowered_name
            for token in FORBIDDEN_PARAMETER_TOKENS
        ):
            raise ContractValidationError(
                f"forbidden dependency entered runtime parameters: {name}"
            )


def resolve_contract_paths(
    parameters: Mapping[str, Any],
) -> ContractPaths:
    """Resolve contract files through the installed ament package index."""

    contract_package = _require_string(
        parameters.get("contract_package"),
        "contract_package",
    )

    joint_relative_path = _require_relative_path(
        parameters.get("joint_order_contract_relative_path"),
        "joint_order_contract_relative_path",
    )

    aggregator_relative_path = _require_relative_path(
        parameters.get("aggregator_contract_relative_path"),
        "aggregator_contract_relative_path",
    )

    if aggregator_relative_path != AGGREGATOR_CONTRACT_RELATIVE_PATH:
        raise ContractValidationError(
            "aggregator_contract_relative_path differs from the frozen "
            f"path: {aggregator_relative_path!r}"
        )

    try:
        package_share = Path(
            get_package_share_directory(contract_package)
        )
    except PackageNotFoundError as error:
        raise ContractValidationError(
            f"contract package is not installed: {contract_package}"
        ) from error

    joint_path = package_share / joint_relative_path
    aggregator_path = package_share / aggregator_relative_path

    if not joint_path.is_file():
        raise ContractValidationError(
            f"joint-order contract is missing: {joint_path}"
        )

    if not aggregator_path.is_file():
        raise ContractValidationError(
            f"aggregator contract is missing: {aggregator_path}"
        )

    return ContractPaths(
        package_share=package_share,
        joint_order_contract=joint_path,
        aggregator_contract=aggregator_path,
    )


def _nested_value(
    mapping: Mapping[str, Any],
    path: Sequence[str],
) -> Any:
    """Read a nested contract value and report the missing path clearly."""

    current: Any = mapping

    for key in path:
        if not isinstance(current, Mapping) or key not in current:
            joined_path = ".".join(path)
            raise ContractValidationError(
                f"aggregator contract is missing {joined_path}"
            )

        current = current[key]

    return current


def _values_match(actual: Any, expected: Any) -> bool:
    """Compare numbers strictly enough for contract-bound configuration."""

    actual_is_number = (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
    )
    expected_is_number = (
        isinstance(expected, (int, float))
        and not isinstance(expected, bool)
    )

    if actual_is_number and expected_is_number:
        return math.isclose(
            float(actual),
            float(expected),
            rel_tol=0.0,
            abs_tol=1.0e-12,
        )

    return actual == expected


def _validate_joint_contract(
    joint_contract: Mapping[str, Any],
    parameters: Mapping[str, Any],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Validate the canonical 25-joint order and state-only membership."""

    if joint_contract.get("contract_version") != 1:
        raise ContractValidationError(
            "joint-order contract_version must be 1"
        )

    if joint_contract.get("robot_model") != "asimov_v1":
        raise ContractValidationError(
            "joint-order robot_model must be asimov_v1"
        )

    canonical_value = joint_contract.get("canonical_joint_order")

    if not isinstance(canonical_value, list):
        raise ContractValidationError(
            "canonical_joint_order must be a YAML list"
        )

    if not all(
        isinstance(name, str) and name
        for name in canonical_value
    ):
        raise ContractValidationError(
            "every canonical joint name must be a nonempty string"
        )

    canonical = tuple(canonical_value)

    if len(canonical) != parameters["expected_joint_count"]:
        raise ContractValidationError(
            "canonical joint count differs from expected_joint_count: "
            f"{len(canonical)} != {parameters['expected_joint_count']}"
        )

    if len(set(canonical)) != len(canonical):
        raise ContractValidationError(
            "canonical_joint_order contains duplicate names"
        )

    invalid_names = [
        name
        for name in canonical
        if not name.endswith("_joint")
    ]

    if invalid_names:
        raise ContractValidationError(
            f"canonical joint names must end with '_joint': {invalid_names}"
        )

    state_only_value = joint_contract.get("state_only_joints")

    if not isinstance(state_only_value, list):
        raise ContractValidationError(
            "state_only_joints must be a YAML list"
        )

    if not all(
        isinstance(name, str) and name
        for name in state_only_value
    ):
        raise ContractValidationError(
            "every state-only joint name must be a nonempty string"
        )

    state_only = tuple(state_only_value)

    if len(state_only) != parameters["expected_state_only_joint_count"]:
        raise ContractValidationError(
            "state-only joint count differs from runtime expectation"
        )

    if len(set(state_only)) != len(state_only):
        raise ContractValidationError(
            "state_only_joints contains duplicate names"
        )

    missing_state_only = sorted(set(state_only) - set(canonical))

    if missing_state_only:
        raise ContractValidationError(
            "state-only joints are absent from canonical order: "
            f"{missing_state_only}"
        )

    expected_state_only = (
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    )

    if state_only != expected_state_only:
        raise ContractValidationError(
            "state_only_joints differs from the frozen wrist-yaw contract"
        )

    if joint_contract.get("joint_count") != len(canonical):
        raise ContractValidationError(
            "joint-order metadata joint_count is inconsistent"
        )

    if (
        joint_contract.get("actuated_joint_count")
        != parameters["expected_actuated_joint_count"]
    ):
        raise ContractValidationError(
            "joint-order actuated_joint_count is inconsistent"
        )

    if (
        joint_contract.get("state_only_joint_count")
        != parameters["expected_state_only_joint_count"]
    ):
        raise ContractValidationError(
            "joint-order state_only_joint_count is inconsistent"
        )

    if (
        joint_contract.get("mapping_policy")
        != "map_by_name_never_source_index"
    ):
        raise ContractValidationError(
            "joint-order mapping_policy is not name-based"
        )

    return canonical, state_only


def _validate_aggregator_contract_identity(
    aggregator_contract: Mapping[str, Any],
) -> None:
    """Validate the top-level identity and state-only ownership contract."""

    if aggregator_contract.get("contract_version") != 1:
        raise ContractValidationError(
            "aggregator contract_version must be 1"
        )

    if aggregator_contract.get("robot_model") != "asimov_v1":
        raise ContractValidationError(
            "aggregator robot_model must be asimov_v1"
        )

    if aggregator_contract.get("layer") != "03-01":
        raise ContractValidationError(
            "aggregator contract layer must be 03-01"
        )

    node_identity = _require_mapping(
        aggregator_contract.get("node_identity"),
        "aggregator node_identity",
    )

    expected_identity = {
        "package": "humanoid_state_processing",
        "executable": "humanoid_state_aggregator",
        "node_name": "humanoid_state_aggregator",
        "node_namespace": "/",
        "lifecycle_node": False,
        "state_only": True,
    }

    for name, expected in expected_identity.items():
        actual = node_identity.get(name)

        if actual != expected:
            raise ContractValidationError(
                f"node_identity.{name}={actual!r}, expected {expected!r}"
            )


def _validate_runtime_relationships(
    parameters: Mapping[str, Any],
) -> None:
    """Validate relationships that cannot be checked by scalar types alone."""

    if parameters["expected_joint_count"] != (
        parameters["expected_actuated_joint_count"]
        + parameters["expected_state_only_joint_count"]
    ):
        raise ContractValidationError(
            "actuated and state-only counts do not equal total joint count"
        )

    if parameters["max_source_skew_sec"] > min(
        parameters["max_joint_age_sec"],
        parameters["max_imu_age_sec"],
    ):
        raise ContractValidationError(
            "max_source_skew_sec exceeds a freshness limit"
        )

    if (
        parameters["future_stamp_tolerance_sec"]
        > parameters["max_source_skew_sec"]
    ):
        raise ContractValidationError(
            "future_stamp_tolerance_sec exceeds max_source_skew_sec"
        )

    if (
        parameters["diagnostics_publish_rate_hz"]
        > parameters["publish_rate_hz"]
    ):
        raise ContractValidationError(
            "diagnostics rate exceeds synchronized-state rate"
        )

    if parameters["quaternion_norm_tolerance"] >= 1.0:
        raise ContractValidationError(
            "quaternion_norm_tolerance must be less than 1.0"
        )

    if parameters["required_imu_frame_id"] != parameters["output_frame_id"]:
        raise ContractValidationError(
            "Layer 03-01 performs no TF transform, so required and output "
            "frames must be identical"
        )

    topic_values = [
        parameters[name]
        for name in ABSOLUTE_TOPIC_PARAMETERS
    ]

    if len(set(topic_values)) != len(topic_values):
        raise ContractValidationError(
            "input and output topic names must be unique"
        )


def _validate_runtime_against_contract(
    parameters: Mapping[str, Any],
    aggregator_contract: Mapping[str, Any],
) -> None:
    """Require every contract-bound runtime value to match exactly."""

    failures = []

    for parameter_name, contract_path in CONTRACT_BINDINGS.items():
        runtime_value = parameters[parameter_name]
        contract_value = _nested_value(
            aggregator_contract,
            contract_path,
        )

        if not _values_match(runtime_value, contract_value):
            failures.append(
                f"{parameter_name}={runtime_value!r}, "
                f"contract {'.'.join(contract_path)}="
                f"{contract_value!r}"
            )

    if failures:
        raise ContractValidationError(
            "runtime values differ from the aggregator contract: "
            + "; ".join(failures)
        )


def _validate_forbidden_dependencies(
    aggregator_contract: Mapping[str, Any],
) -> None:
    """Require the complete Layer 03-01 forbidden-dependency set."""

    actual_value = aggregator_contract.get("forbidden_dependencies")

    if not isinstance(actual_value, list):
        raise ContractValidationError(
            "forbidden_dependencies must be a YAML list"
        )

    actual = set(actual_value)

    required = {
        "foot_force_torque",
        "wrench",
        "force_z",
        "center_of_pressure",
        "cop",
        "simulator_contact_truth",
        "contact_state",
        "center_of_mass",
        "support_polygon",
        "dynamic_stability",
        "standing_reference",
        "balance_command",
        "actuator_command",
    }

    if actual != required:
        raise ContractValidationError(
            "aggregator forbidden_dependencies is incomplete or changed"
        )


def validate_configuration_documents(
    parameters: Mapping[str, Any],
    joint_contract: Mapping[str, Any],
    aggregator_contract: Mapping[str, Any],
    contract_paths: ContractPaths,
) -> LoadedAggregatorConfiguration:
    """Validate already loaded runtime and architectural documents."""

    validate_runtime_parameter_shape(parameters)
    _validate_aggregator_contract_identity(aggregator_contract)
    _validate_runtime_relationships(parameters)
    _validate_runtime_against_contract(
        parameters,
        aggregator_contract,
    )
    _validate_forbidden_dependencies(aggregator_contract)

    canonical, state_only = _validate_joint_contract(
        joint_contract,
        parameters,
    )

    # Copy runtime parameters into a read-only mapping so the future node
    # cannot mutate accepted startup configuration accidentally.
    readonly_parameters = MappingProxyType(dict(parameters))

    return LoadedAggregatorConfiguration(
        node_name=NODE_NAME,
        parameters=readonly_parameters,
        canonical_joint_order=canonical,
        state_only_joints=state_only,
        contract_paths=contract_paths,
    )


def load_and_validate_configuration(
    runtime_parameter_file: Path,
    node_name: str = NODE_NAME,
) -> LoadedAggregatorConfiguration:
    """Load all files, validate them, and return immutable configuration."""

    parameters = load_runtime_parameters(
        runtime_parameter_file,
        node_name=node_name,
    )

    # Validate parameter names and primitive types before using any values to
    # resolve files through the package index.
    validate_runtime_parameter_shape(parameters)

    contract_paths = resolve_contract_paths(parameters)

    joint_contract = load_yaml_mapping(
        contract_paths.joint_order_contract,
        "joint-order contract",
    )

    aggregator_contract = load_yaml_mapping(
        contract_paths.aggregator_contract,
        "aggregator architecture contract",
    )

    return validate_configuration_documents(
        parameters=parameters,
        joint_contract=joint_contract,
        aggregator_contract=aggregator_contract,
        contract_paths=contract_paths,
    )


__all__ = [
    "ContractPaths",
    "ContractValidationError",
    "LoadedAggregatorConfiguration",
    "load_and_validate_configuration",
    "load_runtime_parameters",
    "load_yaml_mapping",
    "resolve_contract_paths",
    "validate_configuration_documents",
    "validate_runtime_parameter_shape",
]
