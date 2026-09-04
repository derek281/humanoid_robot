"""ROS 2 multi-computer node/topic ownership contract.

Dashboard 02-38.

This is a target deployment map.
Physical NanoPC/Jetson DDS operation is not yet validated.
"""

from __future__ import annotations


class DistributedRos2Contract:

    SCHEMA_VERSION = (
        "humanoid.distributed.ros2-map.v1"
    )


    def status(self) -> dict:

        return {
            "schema_version":
                self.SCHEMA_VERSION,

            "ros_distribution":
                "Humble",

            "physical_output":
                False,

            "deployment_validated":
                False,


            "computer_ownership": {

                "NANOPC_T6": {

                    "role":
                        "CONTROL_SAFETY_AND_ROBOT_IO",

                    "node_groups": [

                        {
                            "name":
                                "dashboard_backend_bridge",

                            "status":
                                "PLANNED_PHYSICAL",

                            "responsibility":
                                "FastAPI to ROS 2 robot bridge",
                        },

                        {
                            "name":
                                "robot_safety_supervision",

                            "status":
                                "PLANNED_PHYSICAL",

                            "responsibility":
                                "software safety and physical E-stop feedback supervision",
                        },

                        {
                            "name":
                                "controller_manager_ros2_control",

                            "status":
                                "PLANNED_PHYSICAL",

                            "responsibility":
                                "actuator interface and controller ownership",
                        },

                        {
                            "name":
                                "walking_and_motion_control",

                            "status":
                                "PLANNED_PHYSICAL",

                            "responsibility":
                                "accepted motion command execution",
                        },

                        {
                            "name":
                                "layer02_11_bms",

                            "status":
                                "SOFTWARE_VALIDATED_PHYSICAL_PENDING",

                            "topics": [
                                "/battery/status",
                            ],
                        },

                        {
                            "name":
                                "layer02_05_imu",

                            "status":
                                "SOFTWARE_VALIDATED_PHYSICAL_PENDING",

                            "topics": [
                                "/microstrain/imu/data",
                            ],
                        },

                        {
                            "name":
                                "layer02_13_estop",

                            "status":
                                "ARCHITECTURE_PENDING_PHYSICAL",

                            "responsibility":
                                "independent physical E-stop feedback and hardware-safe motor gate",
                        },
                    ],
                },


                "JETSON_ORIN_NX": {

                    "role":
                        "PERCEPTION_AI_AND_HIGH_LOAD_COMPUTE",

                    "node_groups": [

                        {
                            "name":
                                "layer02_03_realsense",

                            "status":
                                "SOFTWARE_VALIDATED_PHYSICAL_PENDING",

                            "target_device":
                                "Intel RealSense D435i",

                            "responsibility":
                                "RGB/depth/IMU camera acquisition and perception input",
                        },

                        {
                            "name":
                                "layer02_04_lidar",

                            "status":
                                "SOFTWARE_VALIDATED_PHYSICAL_PENDING",

                            "target_device":
                                "SLAMTEC LPX-T1",

                            "topics": [
                                "/lidar/scan",
                            ],
                        },

                        {
                            "name":
                                "slam",

                            "status":
                                "PLANNED",

                            "responsibility":
                                "mapping and localization",
                        },

                        {
                            "name":
                                "vision_ai",

                            "status":
                                "PLANNED",

                            "responsibility":
                                "vision inference and object detection",
                        },

                        {
                            "name":
                                "perception_fusion",

                            "status":
                                "PLANNED",

                            "responsibility":
                                "sensor and perception fusion",
                        },
                    ],


                    "forbidden_node_ownership": [
                        "ros2_control_hardware_interface",
                        "physical_estop_reset",
                        "motor_enable_override",
                        "direct_joint_actuator_command",
                    ],
                },
            },


            "cross_computer_topics": [

                {
                    "name":
                        "/tf",

                    "direction":
                        "BIDIRECTIONAL_AS_REQUIRED",

                    "transport":
                        "ROS2_DDS",
                },

                {
                    "name":
                        "/tf_static",

                    "direction":
                        "BIDIRECTIONAL_AS_REQUIRED",

                    "transport":
                        "ROS2_DDS",
                },

                {
                    "name":
                        "/joint_states",

                    "owner":
                        "NANOPC_T6",

                    "consumers": [
                        "JETSON_ORIN_NX",
                        "DASHBOARD_BRIDGE",
                    ],
                },

                {
                    "name":
                        "/battery/status",

                    "owner":
                        "NANOPC_T6",

                    "consumers": [
                        "DASHBOARD_BRIDGE",
                    ],
                },

                {
                    "name":
                        "/lidar/scan",

                    "target_owner":
                        "JETSON_ORIN_NX",

                    "consumers": [
                        "SLAM",
                        "PERCEPTION",
                    ],
                },

                {
                    "name":
                        "/perception/*",

                    "owner":
                        "JETSON_ORIN_NX",

                    "consumer":
                        "NANOPC_T6",
                },

                {
                    "name":
                        "/navigation/motion_request",

                    "owner":
                        "JETSON_ORIN_NX_OR_NAVIGATION_STACK",

                    "consumer":
                        "NANOPC_T6_COMMAND_ARBITRATION",

                    "direct_actuator_command":
                        False,
                },
            ],


            "forbidden_cross_computer_topics": [

                {
                    "pattern":
                        "JETSON -> direct ros2_control command",

                    "allowed":
                        False,
                },

                {
                    "pattern":
                        "JETSON -> physical motor enable",

                    "allowed":
                        False,
                },

                {
                    "pattern":
                        "BROWSER -> direct ROS actuator command",

                    "allowed":
                        False,
                },
            ],


            "dds": {
                "transport":
                    "Ethernet",

                "middleware":
                    "ROS2_DDS",

                "ros_domain_id":
                    None,

                "middleware_vendor":
                    None,

                "discovery_configuration":
                    "PENDING",

                "nanopc_ip":
                    None,

                "jetson_ip":
                    None,

                "physical_network_validated":
                    False,
            },


            "warning": (
                "Target ROS 2 ownership map only. "
                "Physical computer IP addresses, DDS discovery, "
                "QoS and bandwidth validation remain pending."
            ),
        }


distributed_ros2_contract = (
    DistributedRos2Contract()
)
