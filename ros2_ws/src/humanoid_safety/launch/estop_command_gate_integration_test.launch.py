from launch import LaunchDescription

from launch_ros.actions import Node


def generate_launch_description():
    test_root = "/test/layer_04_05_06"

    return LaunchDescription(
        [
            Node(
                package="humanoid_safety",
                executable="command_safety_gate_node",
                name="command_safety_gate_test_node",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": False,

                        "synchronized_state_topic":
                            f"{test_root}/state/synchronized",

                        "contact_state_topic":
                            f"{test_root}/state/contact",

                        "power_state_topic":
                            f"{test_root}/state/power",

                        "fall_state_topic":
                            f"{test_root}/state/fall",

                        "joint_limit_status_topic":
                            f"{test_root}/safety/joint_limit_status",

                        "effort_limit_status_topic":
                            f"{test_root}/safety/effort_limit_status",

                        "thermal_status_topic":
                            f"{test_root}/safety/thermal_status",

                        "estop_status_topic":
                            f"{test_root}/safety/estop_status",

                        "candidate_command_topic":
                            f"{test_root}/control/effort_candidate",

                        "final_command_topic":
                            f"{test_root}/final_commands",

                        "status_topic":
                            f"{test_root}/command_gate_status",

                        "diagnostics_topic":
                            f"{test_root}/diagnostics",

                        "authorization_service":
                            f"{test_root}/set_command_authorization",

                        "fault_reset_service":
                            f"{test_root}/reset_faults",

                        "publish_rate_hz":
                            20.0,

                        "synchronized_state_timeout_sec":
                            0.15,

                        "contact_state_timeout_sec":
                            0.15,

                        "power_state_timeout_sec":
                            1.0,

                        "fall_state_timeout_sec":
                            0.15,

                        "joint_limit_status_timeout_sec":
                            0.25,

                        "effort_limit_status_timeout_sec":
                            0.25,

                        "thermal_status_timeout_sec":
                            0.50,

                        "estop_status_timeout_sec":
                            0.25,

                        "candidate_command_timeout_sec":
                            0.10,

                        "expected_candidate_size":
                            23,

                        "candidate_effort_abs_limits_nm":
                            [0.0] * 23,
                    }
                ],
            ),
        ]
    )
