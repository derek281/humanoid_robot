"""Humanoid robot distributed-computer architecture contract.

Dashboard 02-37.

Target physical architecture:

Browser
    |
    | HTTP / WebSocket
    v
NanoPC T6
    |
    | ROS 2 DDS / Ethernet
    v
Jetson Orin NX

NanoPC T6 is the control/safety authority.
Jetson Orin NX is the perception/AI compute node.

Neither the browser nor Jetson may directly enable actuators.
"""

from __future__ import annotations


class DistributedSystemContract:

    SCHEMA_VERSION = (
        "humanoid.distributed.architecture.v1"
    )


    def status(self) -> dict:

        return {
            "schema_version":
                self.SCHEMA_VERSION,

            "deployment_state":
                "SOFTWARE_SIMULATION",

            "physical_output":
                False,

            "computers": {

                "BROWSER": {
                    "role":
                        "SUPERVISORY_USER_INTERFACE",

                    "responsibilities": [
                        "dashboard visualization",
                        "operator command requests",
                        "MuJoCo browser visualization",
                        "software safety status display",
                    ],

                    "direct_motor_authority":
                        False,

                    "physical_estop_clear_authority":
                        False,

                    "physical_estop_reset_authority":
                        False,
                },


                "NANOPC_T6": {
                    "role":
                        "CONTROL_AND_SAFETY_AUTHORITY",

                    "responsibilities": [
                        "FastAPI dashboard backend",
                        "dashboard ROS 2 bridge",
                        "command arbitration",
                        "operating-mode management",
                        "software safety supervision",
                        "physical E-stop feedback supervision",
                        "motion ownership",
                        "ros2_control",
                        "joint and actuator command routing",
                        "BMS supervision",
                        "low-level robot-state aggregation",
                    ],

                    "target_ros_distribution":
                        "ROS 2 Humble",

                    "actuator_command_authority":
                        True,

                    "physical_estop_clear_from_dashboard":
                        False,

                    "physical_deployment_validated":
                        False,
                },


                "JETSON_ORIN_NX": {
                    "role":
                        "PERCEPTION_AND_AI_COMPUTE",

                    "responsibilities": [
                        "RealSense processing",
                        "LiDAR processing",
                        "SLAM",
                        "vision processing",
                        "object detection",
                        "AI inference",
                        "perception fusion",
                        "future high-load navigation computation",
                    ],

                    "target_ros_distribution":
                        "ROS 2 Humble",

                    "direct_motor_authority":
                        False,

                    "direct_ros2_control_authority":
                        False,

                    "physical_estop_clear_authority":
                        False,

                    "physical_deployment_validated":
                        False,
                },
            },


            "communication": {

                "browser_to_nanopc": {
                    "transport": [
                        "HTTP",
                        "WebSocket",
                    ],

                    "purpose": [
                        "dashboard API",
                        "telemetry",
                        "operator requests",
                    ],
                },


                "nanopc_to_jetson": {
                    "transport": [
                        "Ethernet",
                        "ROS2_DDS",
                    ],

                    "purpose": [
                        "robot state distribution",
                        "sensor/perception coordination",
                        "health monitoring",
                        "high-level request exchange",
                    ],

                    "physically_validated":
                        False,
                },
            },


            "command_path": [
                "BROWSER_OR_AUTONOMY_REQUEST",
                "NANOPC_T6_COMMAND_ARBITRATION",
                "NANOPC_T6_SAFETY_INTERLOCK",
                "NANOPC_T6_OPERATING_MODE",
                "ROS2_CONTROL",
                "ACTUATOR_HARDWARE",
            ],


            "forbidden_paths": [
                "BROWSER_DIRECT_TO_ACTUATOR",
                "JETSON_DIRECT_TO_ACTUATOR",
                "JETSON_DIRECT_TO_ROS2_CONTROL_HARDWARE_COMMAND",
                "DASHBOARD_CLEAR_PHYSICAL_ESTOP",
                "DASHBOARD_RESET_PHYSICAL_ESTOP_LATCH",
            ],


            "authority": {
                "control_authority":
                    "NANOPC_T6",

                "software_safety_authority":
                    "NANOPC_T6",

                "motion_arbitration_authority":
                    "NANOPC_T6",

                "perception_authority":
                    "JETSON_ORIN_NX",

                "operator_interface":
                    "BROWSER",

                "physical_estop_authority":
                    "INDEPENDENT_LAYER02_13_HARDWARE_SAFETY_CHAIN",
            },


            "validation": {
                "software_contract_validated":
                    True,

                "nanopc_physical_validated":
                    False,

                "jetson_physical_validated":
                    False,

                "ethernet_validated":
                    False,

                "ros2_dds_multicomputer_validated":
                    False,

                "physical_motor_output_validated":
                    False,
            },


            "warning": (
                "Distributed architecture contract only. "
                "NanoPC T6 and Jetson Orin NX physical "
                "network integration remains pending."
            ),
        }


distributed_system_contract = (
    DistributedSystemContract()
)
