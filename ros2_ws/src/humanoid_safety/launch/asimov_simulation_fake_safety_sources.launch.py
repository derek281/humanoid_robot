#!/usr/bin/env python3

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    thermal_scenario = LaunchConfiguration(
        "thermal_scenario"
    )

    thermal_target_source = LaunchConfiguration(
        "thermal_target_source"
    )

    thermal_baseline_temperature_c = LaunchConfiguration(
        "thermal_baseline_temperature_c"
    )

    estop_scenario = LaunchConfiguration(
        "estop_scenario"
    )

    #
    # ---------------------------------------------------------
    # 1. FAKE BATTERY / BMS SOURCE
    # ---------------------------------------------------------
    #
    # Simulation source only.
    #
    # Output:
    #     /battery/status
    #
    # Consumer is NOT started here:
    #     power_monitor_node
    #
    fake_battery_node = Node(
        package="humanoid_battery_sim",
        executable="fake_battery_node",
        name="fake_battery_node",
        output="screen",
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "output_topic":
                    "/battery/status",

                "publish_rate_hz":
                    5.0,

                "publish_enabled":
                    True,

                "voltage_v":
                    48.1,

                "current_a":
                    -3.5,

                "percentage":
                    0.75,

                "temperature_c":
                    30.0,

                "present":
                    True,
            }
        ],
    )

    #
    # ---------------------------------------------------------
    # 2. FAKE THERMAL HARDWARE SOURCE
    # ---------------------------------------------------------
    #
    # Simulation source only.
    #
    # The existing thermal source generates the synthetic actuator /
    # compute thermal telemetry consumed later by thermal_safety_node.
    #
    fake_thermal_sensor_node = Node(
        package="humanoid_safety",
        executable="fake_thermal_sensor_node",
        name="fake_thermal_sensor_node",
        output="screen",
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "scenario":
                    thermal_scenario,

                "target_source":
                    thermal_target_source,

                "baseline_temperature_c":
                    thermal_baseline_temperature_c,
            }
        ],
    )

    #
    # ---------------------------------------------------------
    # 3. FAKE E-STOP HARDWARE SOURCE
    # ---------------------------------------------------------
    #
    # IMPORTANT:
    #
    # This remains a TEST source.
    #
    # Do NOT place it directly on the production
    # /humanoid/hardware/estop_state input.
    #
    # Existing fake E-stop telemetry identifies itself as:
    #
    #     source_class = TEST
    #
    # and historically uses:
    #
    #     /test/estop/state
    #
    # The simulation Layer-04 E-stop supervisor can later be configured
    # explicitly to consume this TEST input.
    #
    fake_estop_hardware_node = Node(
        package="humanoid_safety",
        executable="fake_estop_hardware_node",
        name="fake_estop_hardware_node",
        output="screen",
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "estop_state_topic":
                    "/test/estop/state",

                "scenario":
                    estop_scenario,

                "publish_period_sec":
                    0.05,
            }
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use MuJoCo simulation time where supported."
                ),
            ),

            DeclareLaunchArgument(
                "thermal_scenario",
                default_value="normal",
                description=(
                    "Fake thermal scenario."
                ),
            ),

            DeclareLaunchArgument(
                "thermal_target_source",
                default_value="left_elbow_joint",
                description=(
                    "Thermal source targeted by injected scenarios."
                ),
            ),

            DeclareLaunchArgument(
                "thermal_baseline_temperature_c",
                default_value="35.0",
                description=(
                    "Normal fake thermal baseline temperature."
                ),
            ),

            DeclareLaunchArgument(
                "estop_scenario",
                default_value="clear",
                description=(
                    "TEST E-stop source scenario."
                ),
            ),

            fake_battery_node,
            fake_thermal_sensor_node,
            fake_estop_hardware_node,
        ]
    )
