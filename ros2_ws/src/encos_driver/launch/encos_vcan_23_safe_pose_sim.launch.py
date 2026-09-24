from launch import LaunchDescription
from launch.actions import ExecuteProcess, LogInfo


def generate_launch_description():

    simulator = ExecuteProcess(
        cmd=[
            "ros2",
            "run",
            "encos_driver",
            "encos_vcan_23_safe_pose_sim.py",
            "--rate",
            "100",
            "--print-every",
            "500",
        ],
        output="screen",
        emulate_tty=True,
    )

    return LaunchDescription(
        [
            LogInfo(
                msg=(
                    "[ENCOS] Starting 23 deterministic "
                    "SAFE-POSE virtual motors on vcan0/vcan1"
                )
            ),
            LogInfo(
                msg=(
                    "[ENCOS] joint-specific in-limit synthetic feedback; "
                    "current_A=CAN_ID/2, "
                    "temperature_C=2*CAN_ID"
                )
            ),
            LogInfo(
                msg=(
                    "[ENCOS] TEST FIXTURE ONLY; "
                    "no motor command and no joint-limit bypass"
                )
            ),
            simulator,
        ]
    )
