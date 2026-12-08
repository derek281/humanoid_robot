"""Tests for the installed humanoid_state_aggregator launch entry."""

import ast
import importlib.util
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch_ros.actions import Node

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)


LAUNCH_FILE = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_state_processing/launch/"
    "humanoid_state_aggregator.launch.py"
)


def _load_launch_module():
    """Load the launch file as a normal Python module."""

    specification = importlib.util.spec_from_file_location(
        "humanoid_state_aggregator_launch",
        LAUNCH_FILE,
    )

    if (
        specification is None
        or specification.loader is None
    ):
        raise RuntimeError(
            f"Unable to load launch file: {LAUNCH_FILE}"
        )

    module = importlib.util.module_from_spec(
        specification
    )

    specification.loader.exec_module(module)

    return module


def _source_tree():
    """Parse the launch source for stable structural checks."""

    return ast.parse(
        LAUNCH_FILE.read_text(encoding="utf-8")
    )


def _node_call():
    """Return the single launch_ros Node constructor call."""

    calls = [
        node
        for node in ast.walk(_source_tree())
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Node"
    ]

    assert len(calls) == 1

    return calls[0]


def test_installed_runtime_config_exists():
    """The launch helper must resolve one installed YAML file."""

    module = _load_launch_module()

    path = module.installed_runtime_config_path()

    assert path.is_file()
    assert path.name == "state_aggregator.yaml"


def test_installed_runtime_config_passes_contract_validation():
    """The default launch parameter file must remain contract-valid."""

    module = _load_launch_module()

    configuration = load_and_validate_configuration(
        module.installed_runtime_config_path()
    )

    assert configuration.node_name == (
        "humanoid_state_aggregator"
    )

    assert len(configuration.canonical_joint_order) == 25


def test_generate_launch_description_returns_expected_type():
    """The public launch entry must return LaunchDescription."""

    module = _load_launch_module()

    description = module.generate_launch_description()

    assert isinstance(description, LaunchDescription)


def test_launch_description_contains_three_arguments_and_one_node():
    """The launch graph must contain only its intended entities."""

    module = _load_launch_module()

    entities = list(
        module.generate_launch_description().entities
    )

    arguments = [
        entity
        for entity in entities
        if isinstance(entity, DeclareLaunchArgument)
    ]

    nodes = [
        entity
        for entity in entities
        if isinstance(entity, Node)
    ]

    assert len(arguments) == 3
    assert len(nodes) == 1
    assert len(entities) == 4


def test_launch_arguments_include_config_logging_and_clock():
    """The launch exposes configuration, logging, and clock selection."""

    calls = [
        node
        for node in ast.walk(_source_tree())
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DeclareLaunchArgument"
    ]

    names = {
        ast.literal_eval(call.args[0])
        for call in calls
    }

    assert names == {
        "config_file",
        "log_level",
        "use_sim_time",
    }


def test_node_identity_is_fixed():
    """The launch file must preserve package, executable, and name."""

    module = _load_launch_module()

    assert module.PACKAGE_NAME == "humanoid_state_processing"
    assert module.EXECUTABLE_NAME == "humanoid_state_aggregator"
    assert module.NODE_NAME == "humanoid_state_aggregator"

    call = _node_call()

    keywords = {
        keyword.arg: keyword.value
        for keyword in call.keywords
    }

    assert isinstance(keywords["package"], ast.Name)
    assert keywords["package"].id == "PACKAGE_NAME"

    assert isinstance(keywords["executable"], ast.Name)
    assert keywords["executable"].id == "EXECUTABLE_NAME"

    assert isinstance(keywords["name"], ast.Name)
    assert keywords["name"].id == "NODE_NAME"

    assert ast.literal_eval(
        keywords["namespace"]
    ) == "/"


def test_node_uses_config_and_clock_launch_configurations():
    """The node receives the selected parameter file and clock override."""

    call = _node_call()

    keywords = {
        keyword.arg: keyword.value
        for keyword in call.keywords
    }

    parameters = keywords["parameters"]

    assert isinstance(parameters, ast.List)
    assert len(parameters.elts) == 2
    assert isinstance(parameters.elts[0], ast.Name)
    assert parameters.elts[0].id == "config_file"
    clock_override = parameters.elts[1]
    assert isinstance(clock_override, ast.Dict)
    assert [ast.literal_eval(key) for key in clock_override.keys] == ["use_sim_time"]
    assert isinstance(clock_override.values[0], ast.Name)
    assert clock_override.values[0].id == "use_sim_time"


def test_launch_disables_respawn_and_remapping():
    """Failures must remain visible and topic names must stay fixed."""

    call = _node_call()

    keywords = {
        keyword.arg: keyword.value
        for keyword in call.keywords
    }

    assert ast.literal_eval(
        keywords["respawn"]
    ) is False

    assert "remappings" not in keywords


def test_launch_contains_no_control_or_estimation_imports():
    """The Layer 03-01 launcher must remain state-aggregation only."""

    tree = _source_tree()

    imported_modules = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.extend(
                alias.name
                for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            imported_modules.append(
                node.module or ""
            )

    forbidden_prefixes = (
        "controller_manager",
        "control_msgs",
        "trajectory_msgs",
        "mujoco",
        "tf2_ros",
        "robot_localization",
    )

    detected = sorted(
        module
        for module in imported_modules
        if any(
            module == prefix
            or module.startswith(prefix + ".")
            for prefix in forbidden_prefixes
        )
    )

    assert detected == []
