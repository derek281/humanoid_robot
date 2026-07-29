"""Constructor tests for the Layer 03-01 ROS 2 aggregator node."""

from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from humanoid_control_msgs.msg import HumanoidState
import pytest
import rclpy
from rclpy.context import Context
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    ReliabilityPolicy,
)
from sensor_msgs.msg import Imu, JointState

from humanoid_state_processing.aggregator_diagnostics import (
    AggregatorDiagnosticStatusBuilder,
    AggregatorDiagnosticsTracker,
)
from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.humanoid_state_aggregator import (
    HumanoidStateAggregator,
    main,
)
from humanoid_state_processing.humanoid_state_snapshot_builder import (
    HumanoidStateSnapshotBuilder,
)
from humanoid_state_processing.joint_state_mapper import (
    JointStateMapper,
)
from humanoid_state_processing.pelvis_imu_validator import (
    PelvisImuValidator,
)
from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecider,
)
from humanoid_state_processing.validated_source_cache import (
    ValidatedSourceCache,
)


def _configuration():
    """Load the installed validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


@pytest.fixture(scope="module")
def node():
    """Create one isolated ROS context and constructor-only node."""

    context = Context()
    rclpy.init(args=[], context=context)

    created_node = HumanoidStateAggregator(
        configuration=_configuration(),
        context=context,
    )

    yield created_node

    created_node.destroy_node()
    rclpy.shutdown(context=context)


def test_node_identity(node):
    """The ROS node identity must match the frozen contract."""

    assert node.get_name() == "humanoid_state_aggregator"
    assert node.get_namespace() == "/"
    assert node.constructor_complete is True


def test_all_contract_parameters_are_declared(node):
    """Every validated configuration parameter must be visible in ROS."""

    for name, expected in node.configuration.parameters.items():
        assert node.has_parameter(name)

        actual = node.get_parameter(name).value

        if (
            isinstance(expected, (int, float))
            and not isinstance(expected, bool)
        ):
            assert math.isclose(
                float(actual),
                float(expected),
                rel_tol=0.0,
                abs_tol=1.0e-12,
            )
        else:
            assert actual == expected


def test_runtime_topics_match_contract(node):
    """All endpoint topics must come from the validated configuration."""

    parameters = node.configuration.parameters

    assert node.joint_state_topic == parameters[
        "joint_state_topic"
    ]

    assert node.pelvis_imu_topic == parameters[
        "pelvis_imu_topic"
    ]

    assert node.synchronized_state_topic == parameters[
        "synchronized_state_topic"
    ]

    assert node.diagnostics_topic == parameters[
        "diagnostics_topic"
    ]


def test_runtime_entities_use_expected_topics(node):
    """Subscriptions and publishers must be connected to exact topics."""

    assert (
        node.joint_state_subscription.topic_name
        == node.joint_state_topic
    )

    assert (
        node.pelvis_imu_subscription.topic_name
        == node.pelvis_imu_topic
    )

    assert (
        node.state_publisher.topic_name
        == node.synchronized_state_topic
    )

    assert (
        node.diagnostics_publisher.topic_name
        == node.diagnostics_topic
    )


def test_input_qos_profiles_are_best_effort(node):
    """High-rate JointState and IMU inputs must use best-effort QoS."""

    for profile in (
        node.joint_state_qos_profile,
        node.pelvis_imu_qos_profile,
    ):
        assert (
            profile.reliability
            == ReliabilityPolicy.BEST_EFFORT
        )

        assert profile.history == HistoryPolicy.KEEP_LAST
        assert profile.durability == DurabilityPolicy.VOLATILE


def test_output_qos_profiles_are_reliable(node):
    """Processed state and diagnostics must use reliable QoS."""

    for profile in (
        node.synchronized_state_qos_profile,
        node.diagnostics_qos_profile,
    ):
        assert (
            profile.reliability
            == ReliabilityPolicy.RELIABLE
        )

        assert profile.history == HistoryPolicy.KEEP_LAST
        assert profile.durability == DurabilityPolicy.VOLATILE


def test_qos_depths_match_contract(node):
    """Every QoS queue depth must match its runtime contract value."""

    parameters = node.configuration.parameters

    assert node.joint_state_qos_profile.depth == parameters[
        "joint_state_qos_depth"
    ]

    assert node.pelvis_imu_qos_profile.depth == parameters[
        "pelvis_imu_qos_depth"
    ]

    assert (
        node.synchronized_state_qos_profile.depth
        == parameters["synchronized_state_qos_depth"]
    )

    assert node.diagnostics_qos_profile.depth == parameters[
        "diagnostics_qos_depth"
    ]


def test_timer_periods_match_rates(node):
    """Timer periods must be exact reciprocals of configured rates."""

    assert math.isclose(
        node.state_publish_period_sec,
        1.0 / node.publish_rate_hz,
        rel_tol=0.0,
        abs_tol=1.0e-12,
    )

    assert math.isclose(
        node.diagnostics_publish_period_sec,
        1.0 / node.diagnostics_publish_rate_hz,
        rel_tol=0.0,
        abs_tol=1.0e-12,
    )

    assert node.state_timer.timer_period_ns == round(
        node.state_publish_period_sec * 1_000_000_000
    )

    assert node.diagnostics_timer.timer_period_ns == round(
        node.diagnostics_publish_period_sec
        * 1_000_000_000
    )


def test_callback_groups_are_distinct(node):
    """Each callback class must have an independent callback group."""

    groups = {
        id(node.joint_callback_group),
        id(node.imu_callback_group),
        id(node.state_timer_callback_group),
        id(node.diagnostics_timer_callback_group),
    }

    assert len(groups) == 4


def test_all_pure_components_are_constructed(node):
    """The node must own exactly one instance of every pure component."""

    assert isinstance(node.joint_state_mapper, JointStateMapper)
    assert isinstance(
        node.pelvis_imu_validator,
        PelvisImuValidator,
    )
    assert isinstance(node.source_cache, ValidatedSourceCache)
    assert isinstance(
        node.synchronization_decider,
        SynchronizationDecider,
    )
    assert isinstance(
        node.snapshot_builder,
        HumanoidStateSnapshotBuilder,
    )
    assert isinstance(
        node.diagnostics_tracker,
        AggregatorDiagnosticsTracker,
    )
    assert isinstance(
        node.diagnostic_status_builder,
        AggregatorDiagnosticStatusBuilder,
    )


def test_initial_cache_and_sequence_state(node):
    """Constructor initialization must create one empty time epoch."""

    snapshot = node.source_cache.snapshot()

    assert snapshot.epoch_id == 0
    assert snapshot.joint_state is None
    assert snapshot.pelvis_imu is None
    assert snapshot.reset_count == 0

    assert node.next_output_sequence == int(
        node.configuration.parameters[
            "initial_output_sequence"
        ]
    )

    assert (
        node.increment_sequence_per_publication
        == node.configuration.parameters[
            "increment_sequence_per_publication"
        ]
    )


def test_all_runtime_callbacks_are_callable(node):
    """All four runtime callbacks must now be implemented callables."""

    assert callable(node._on_joint_state)
    assert callable(node._on_pelvis_imu)
    assert callable(node._on_state_timer)
    assert callable(node._on_diagnostics_timer)
    assert callable(main)

    # Import references also ensure endpoint message contracts remain
    # available to the installed package.
    assert JointState is not None
    assert Imu is not None
    assert HumanoidState is not None
    assert DiagnosticArray is not None
