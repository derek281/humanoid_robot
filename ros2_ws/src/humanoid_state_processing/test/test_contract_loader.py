"""Unit tests for the Layer 03-01 configuration contract loader."""

from copy import deepcopy
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
import pytest

from humanoid_state_processing.contract_loader import (
    ContractValidationError,
    load_and_validate_configuration,
    load_runtime_parameters,
    load_yaml_mapping,
    resolve_contract_paths,
    validate_configuration_documents,
)


def _installed_runtime_file() -> Path:
    """Return the installed runtime parameter file used by integration tests."""

    return (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )


def _load_documents():
    """Load independent mutable documents for negative validation tests."""

    runtime_file = _installed_runtime_file()
    parameters = load_runtime_parameters(runtime_file)
    paths = resolve_contract_paths(parameters)

    joint_contract = load_yaml_mapping(
        paths.joint_order_contract,
        "joint-order contract",
    )

    aggregator_contract = load_yaml_mapping(
        paths.aggregator_contract,
        "aggregator architecture contract",
    )

    return parameters, paths, joint_contract, aggregator_contract


def test_installed_configuration_passes():
    """The installed production configuration must validate completely."""

    configuration = load_and_validate_configuration(
        _installed_runtime_file()
    )

    assert configuration.node_name == "humanoid_state_aggregator"
    assert len(configuration.canonical_joint_order) == 25

    assert configuration.state_only_joints == (
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    )

    assert configuration.parameters["publish_rate_hz"] == 100.0
    assert configuration.parameters["max_joint_age_sec"] == 0.25
    assert configuration.parameters["max_imu_age_sec"] == 0.25
    assert configuration.parameters["max_source_skew_sec"] == 0.05


def test_relative_joint_topic_is_rejected():
    """A namespace-dependent relative input topic must stop startup."""

    parameters, paths, joint_contract, aggregator_contract = (
        _load_documents()
    )

    parameters["joint_state_topic"] = "joint_states"

    with pytest.raises(
        ContractValidationError,
        match="absolute topic",
    ):
        validate_configuration_documents(
            parameters,
            joint_contract,
            aggregator_contract,
            paths,
        )


def test_runtime_value_different_from_contract_is_rejected():
    """A runtime threshold must not redefine the frozen architecture."""

    parameters, paths, joint_contract, aggregator_contract = (
        _load_documents()
    )

    parameters["max_joint_age_sec"] = 0.50

    with pytest.raises(
        ContractValidationError,
        match="differ from the aggregator contract",
    ):
        validate_configuration_documents(
            parameters,
            joint_contract,
            aggregator_contract,
            paths,
        )


def test_duplicate_canonical_joint_is_rejected():
    """Duplicate canonical names must stop startup before subscriptions exist."""

    parameters, paths, joint_contract, aggregator_contract = (
        _load_documents()
    )

    modified_joint_contract = deepcopy(joint_contract)
    modified_joint_contract["canonical_joint_order"][1] = (
        modified_joint_contract["canonical_joint_order"][0]
    )

    with pytest.raises(
        ContractValidationError,
        match="duplicate",
    ):
        validate_configuration_documents(
            parameters,
            modified_joint_contract,
            aggregator_contract,
            paths,
        )


def test_missing_state_only_wrist_joint_is_rejected():
    """Both wrist-yaw state-only joints must remain in the contract."""

    parameters, paths, joint_contract, aggregator_contract = (
        _load_documents()
    )

    modified_joint_contract = deepcopy(joint_contract)
    modified_joint_contract["state_only_joints"] = [
        "left_wrist_yaw_joint",
        "left_elbow_joint",
    ]

    with pytest.raises(
        ContractValidationError,
        match="frozen wrist-yaw contract",
    ):
        validate_configuration_documents(
            parameters,
            modified_joint_contract,
            aggregator_contract,
            paths,
        )


def test_unexpected_parameter_is_rejected():
    """Unknown parameters must not silently enter the clean Layer 03 node."""

    parameters, paths, joint_contract, aggregator_contract = (
        _load_documents()
    )

    parameters["standing_balance_enabled"] = True

    with pytest.raises(
        ContractValidationError,
        match="unexpected",
    ):
        validate_configuration_documents(
            parameters,
            joint_contract,
            aggregator_contract,
            paths,
        )
