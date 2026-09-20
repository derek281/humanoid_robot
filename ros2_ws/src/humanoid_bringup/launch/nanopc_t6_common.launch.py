#!/usr/bin/env python3
"""Top-level ROS 2 bringup for the Humanoid Robot NanoPC T6.

Current deployment boundary (2026-09-10):

NanoPC T6 owns:
  - command / safety / control-side compute
  - Layer 02-05 primary pelvis IMU (MicroStrain 3DM-GX5-25)
  - Layer 02-11 BMS
  - Layer 03 synchronized state / TF / floating-base / contact / power / fall state
  - Layer 04 fail-closed safety supervision

Jetson Orin NX owns:
  - RealSense D435i
  - SLAMTEC LPX-T1M4 LiDAR
  - XVF3800 microphone array
  - speaker
  - perception / SLAM / high-load AI

Physical ENCOS actuation, PDU, and the physical E-stop input driver are kept as
explicit optional hooks because their final launch contracts are not frozen yet.
No guessed hardware protocol, device limit, or launch filename is introduced here.
"""

from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
    PythonExpression,
)
from launch_ros.actions import Node, SetParameter
from launch_ros.substitutions import FindPackageShare


_TRUE = {"1", "true", "yes", "on"}


def _include_launch(package: str, launch_file: str, arguments=None):
    """Include a launch file lazily so disabled groups do not require the package."""
    source = PythonLaunchDescriptionSource(
        PathJoinSubstitution(
            [FindPackageShare(package), "launch", launch_file]
        )
    )
    return IncludeLaunchDescription(
        source,
        launch_arguments=(arguments or {}).items(),
    )


def _validate_configuration(context):
    mode = LaunchConfiguration("hardware_mode").perform(context).strip().lower()
    if mode not in {"physical", "virtual"}:
        raise RuntimeError(
            "hardware_mode must be 'physical' or 'virtual'; "
            f"received {mode!r}."
        )

    # Physical actuation and physical E-stop input are intentionally not enabled
    # by default while their final hardware launch contracts remain pending.
    return [
        LogInfo(
            msg=[
                "[NanoPC T6] hardware_mode=",
                LaunchConfiguration("hardware_mode"),
                ", use_sim_time=",
                LaunchConfiguration("use_sim_time"),
            ]
        )
    ]


def _optional_hardware_launch(context, *, enable_arg, package_arg, file_arg, label):
    enabled = LaunchConfiguration(enable_arg).perform(context).strip().lower() in _TRUE
    if not enabled:
        return []

    mode = LaunchConfiguration("hardware_mode").perform(context).strip().lower()
    if mode != "physical":
        return [
            LogInfo(
                msg=(
                    f"[NanoPC T6] {label} requested, but hardware_mode is not "
                    "physical; hook remains disabled."
                )
            )
        ]

    package = LaunchConfiguration(package_arg).perform(context).strip()
    launch_file = LaunchConfiguration(file_arg).perform(context).strip()

    if not package or not launch_file:
        raise RuntimeError(
            f"{label} was enabled, but its authoritative launch contract is not "
            f"configured. Set {package_arg}:=<package> and "
            f"{file_arg}:=<file.launch.py>."
        )

    share = get_package_share_directory(package)
    launch_path = os.path.join(share, "launch", launch_file)
    if not os.path.isfile(launch_path):
        raise RuntimeError(
            f"{label} launch file not found: {launch_path}"
        )

    return [
        LogInfo(msg=f"[NanoPC T6] Starting {label}: {package}/{launch_file}"),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(launch_path)
        ),
    ]


def _actuator_hook(context):
    return _optional_hardware_launch(
        context,
        enable_arg="enable_actuator_backend",
        package_arg="actuator_launch_package",
        file_arg="actuator_launch_file",
        label="physical actuator / ENCOS backend",
    )


def _pdu_hook(context):
    return _optional_hardware_launch(
        context,
        enable_arg="enable_pdu_driver",
        package_arg="pdu_launch_package",
        file_arg="pdu_launch_file",
        label="physical PDU driver",
    )


def _estop_input_hook(context):
    return _optional_hardware_launch(
        context,
        enable_arg="enable_estop_input_driver",
        package_arg="estop_input_launch_package",
        file_arg="estop_input_launch_file",
        label="physical E-stop input driver",
    )


def generate_launch_description():
    hardware_mode = LaunchConfiguration("hardware_mode")
    use_sim_time = LaunchConfiguration("use_sim_time")

    # ----------------------------------------------------------
    # Authoritative runtime clock policy
    #
    # hardware_mode == virtual  -> MuJoCo -> simulation clock
    # hardware_mode == physical -> actual -> wall clock
    #
    # Do not let nested launch defaults decide this.
    # ----------------------------------------------------------
    runtime_use_sim_time = PythonExpression(
        [
            "'true' if '",
            hardware_mode,
            "' == 'virtual' else 'false'",
        ]
    )

    enable_imu = LaunchConfiguration("enable_imu")
    enable_bms = LaunchConfiguration("enable_bms")
    enable_state_pipeline = LaunchConfiguration("enable_state_pipeline")
    enable_contact = LaunchConfiguration("enable_contact")
    enable_power_monitor = LaunchConfiguration("enable_power_monitor")
    enable_fall_detection = LaunchConfiguration("enable_fall_detection")
    enable_safety = LaunchConfiguration("enable_safety")
    enable_shutdown_motion_inhibit = LaunchConfiguration("enable_shutdown_motion_inhibit")
    enable_shutdown_coordinator = LaunchConfiguration("enable_shutdown_coordinator")
    enable_virtual_shutdown_agents = LaunchConfiguration("enable_virtual_shutdown_agents")
    enable_nanopc_shutdown_agent = LaunchConfiguration("enable_nanopc_shutdown_agent")
    enable_effort_limit_safety = LaunchConfiguration("enable_effort_limit_safety")

    physical_mode = IfCondition(
        PythonExpression(["'", hardware_mode, "' == 'physical'"])
    )
    virtual_mode = IfCondition(
        PythonExpression(["'", hardware_mode, "' == 'virtual'"])
    )

    state_input_profile = PythonExpression(
        ["'mujoco' if '", hardware_mode, "' == 'virtual' else 'real'"]
    )
    safety_profile = PythonExpression(
        ["'simulation' if '", hardware_mode, "' == 'virtual' else 'production'"]
    )

    # ------------------------------------------------------------------
    # Layer 02-05: primary pelvis IMU
    # ------------------------------------------------------------------
    physical_imu = GroupAction(
        condition=physical_mode,
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 02-05 IMU: physical GX5-25"),
            SetParameter(name="use_sim_time", value=use_sim_time),
            _include_launch("humanoid_imu", "real_gx5_25.launch.py"),
        ],
    )

    virtual_imu = GroupAction(
        condition=virtual_mode,
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 02-05 IMU: virtual fixture"),
            SetParameter(name="use_sim_time", value=use_sim_time),
            _include_launch("humanoid_imu", "virtual_validation.launch.py"),
        ],
    )

    imu_group = GroupAction(
        condition=IfCondition(enable_imu),
        actions=[physical_imu, virtual_imu],
    )

    # ------------------------------------------------------------------
    # Layer 02-11: BMS
    # ------------------------------------------------------------------
    physical_bms = GroupAction(
        condition=physical_mode,
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 02-11 BMS: physical I2C path"),
            SetParameter(name="use_sim_time", value=use_sim_time),
            _include_launch("humanoid_bms", "layer02_11_bms_i2c.launch.py"),
        ],
    )

    virtual_bms = GroupAction(
        condition=virtual_mode,
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 02-11 BMS: virtual fixture"),
            SetParameter(name="use_sim_time", value=use_sim_time),
            _include_launch("humanoid_bms", "layer02_11_bms_virtual.launch.py"),
        ],
    )

    bms_group = GroupAction(
        condition=IfCondition(enable_bms),
        actions=[physical_bms, virtual_bms],
    )

    # ------------------------------------------------------------------
    # Layer 03: canonical state path
    # ------------------------------------------------------------------
    state_pipeline_group = GroupAction(
        condition=IfCondition(enable_state_pipeline),
        actions=[
            LogInfo(
                msg=[
                    "[NanoPC T6] Layer 03 state pipeline: input_profile=",
                    state_input_profile,
                ]
            ),
            _include_launch(
                "humanoid_state_estimation",
                "asimov_complete_layer03_pipeline.launch.py",
                {
                    "input_profile": state_input_profile,
                    "use_sim_time": runtime_use_sim_time,
                },
            ),
        ],
    )

    contact_group = GroupAction(
        condition=IfCondition(enable_contact),
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 03-04 contact state builder"),
            _include_launch(
                "humanoid_contact_estimation",
                "contact_state_builder.launch.py",
                {"use_sim_time": use_sim_time},
            ),
        ],
    )

    power_group = GroupAction(
        condition=IfCondition(enable_power_monitor),
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 03-05 power monitor"),
            _include_launch(
                "humanoid_power_monitor",
                "power_monitor.launch.py",
                {"use_sim_time": use_sim_time},
            ),
        ],
    )

    fall_group = GroupAction(
        condition=IfCondition(enable_fall_detection),
        actions=[
            LogInfo(msg="[NanoPC T6] Layer 03-06 fall-state detector"),
            _include_launch(
                "humanoid_fall_detection",
                "fall_state_detector.launch.py",
                {"use_sim_time": use_sim_time},
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 04: passive, fail-closed safety path
    # ------------------------------------------------------------------
    # The current position-control architecture does not require the legacy
    # effort checker merely because position control is active. It remains an
    # opt-in passive observer for compatibility / qualification work.
    safety_group = GroupAction(
        condition=IfCondition(enable_safety),
        actions=[
            LogInfo(
                msg=[
                    "[NanoPC T6] Layer 04 passive safety: profile=",
                    safety_profile,
                ]
            ),
            SetParameter(name="use_sim_time", value=use_sim_time),
            _include_launch(
                "humanoid_safety",
                "joint_limit_checker_passive.launch.py",
                {
                    "use_sim_time": runtime_use_sim_time,
                },
            ),
            _include_launch(
                "humanoid_safety",
                "thermal_safety_passive.launch.py",
                {"safety_profile": safety_profile},
            ),
            GroupAction(
                condition=IfCondition(enable_effort_limit_safety),
                actions=[
                    LogInfo(
                        msg=(
                            "[NanoPC T6] Legacy passive effort-limit checker "
                            "enabled for qualification/compatibility."
                        )
                    ),
                    _include_launch(
                        "humanoid_safety",
                        "effort_limit_checker_passive.launch.py",
                    ),
                ],
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 04 / Node 12: position trajectory command safety gate
    # ------------------------------------------------------------------
    # This gate is part of the authoritative NanoPC command path.
    #
    # virtual -> safety_profile=simulation
    # physical -> safety_profile=production
    #
    # IMPORTANT:
    #   - command authorization starts DISABLED
    #   - the gate does not activate controllers
    #   - the gate does not control physical E-stop/power
    #   - the gate does not directly produce physical output
    # ------------------------------------------------------------------
    # Layer 02-13 / Node 15: shutdown motion inhibit status
    # ------------------------------------------------------------------
    # Passive shutdown-coordination status node.
    #
    # It does NOT:
    #   - activate/deactivate controllers
    #   - command actuators
    #   - control physical E-stop/power
    #   - connect to the Node 12 trajectory safety gate
    #
    # Until the shutdown coordinator publishes a request, its state is
    # intentionally UNKNOWN with motion_allowed=false.
    shutdown_motion_inhibit_group = GroupAction(
        condition=IfCondition(enable_shutdown_motion_inhibit),
        actions=[
            LogInfo(
                msg=(
                    "[NanoPC T6] Node 15 shutdown motion inhibit "
                    "status publisher enabled."
                )
            ),
            Node(
                package="humanoid_shutdown",
                executable="shutdown_motion_inhibit",
                name="shutdown_motion_inhibit_node",
                output="screen",
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 02-13 / Node 16: distributed shutdown coordinator
    # ------------------------------------------------------------------
    #
    # NanoPC owns distributed shutdown sequencing.
    #
    # IMPORTANT:
    #   execution_enabled=False
    #
    # Therefore this node may:
    #   - observe RC/panel shutdown requests
    #   - request motion inhibit
    #   - publish Jetson/NanoPC shutdown sequence requests
    #   - publish shutdown status
    #
    # It does NOT perform an actual OS shutdown here.
    # It is also NOT connected to the Node 12 trajectory gate.
    shutdown_coordinator_group = GroupAction(
        condition=IfCondition(enable_shutdown_coordinator),
        actions=[
            LogInfo(
                msg=(
                    "[NanoPC T6] Node 16 shutdown coordinator enabled "
                    "with actual OS shutdown DISABLED."
                )
            ),
            Node(
                package="humanoid_shutdown",
                executable="shutdown_coordinator",
                name="shutdown_coordinator_node",
                output="screen",
                parameters=[
                    {
                        "publish_rate_hz": 10.0,
                        "input_timeout_sec": 1.0,
                        "motion_inhibit_timeout_sec": 3.0,
                        "jetson_ack_timeout_sec": 5.0,
                        "nanopc_ack_timeout_sec": 5.0,
                        "execution_enabled": False,
                    }
                ],
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 02-13 / Node 17: virtual distributed shutdown agents
    # ------------------------------------------------------------------
    #
    # Development/MuJoCo only.
    #
    # These nodes acknowledge the distributed shutdown sequence without
    # issuing an operating-system shutdown command.
    #
    # They are intentionally disabled for physical hardware mode.
    virtual_shutdown_agents_group = GroupAction(
        condition=IfCondition(enable_virtual_shutdown_agents),
        actions=[
            GroupAction(
                condition=IfCondition(
                    PythonExpression([
                        "'",
                        hardware_mode,
                        "' == 'virtual'"
                    ])
                ),
                actions=[
                    LogInfo(
                        msg=(
                            "[NanoPC T6] Node 17 virtual shutdown agents "
                            "enabled for MuJoCo/development mode."
                        )
                    ),
                    Node(
                        package="humanoid_shutdown",
                        executable="virtual_shutdown_agent",
                        name="jetson_shutdown_agent_node",
                        output="screen",
                        parameters=[
                            {
                                "target_name": "jetson_orin_nx",
                                "request_topic":
                                    "/humanoid/system/shutdown/jetson_request",
                                "ack_topic":
                                    "/humanoid/system/shutdown/jetson_ack",
                                "status_topic":
                                    "/humanoid/system/shutdown/jetson_status",
                                "ack_delay_sec": 0.5,
                            }
                        ],
                    ),
                    Node(
                        package="humanoid_shutdown",
                        executable="virtual_shutdown_agent",
                        name="nanopc_shutdown_agent_node",
                        output="screen",
                        parameters=[
                            {
                                "target_name": "nanopc_t6",
                                "request_topic":
                                    "/humanoid/system/shutdown/nanopc_request",
                                "ack_topic":
                                    "/humanoid/system/shutdown/nanopc_ack",
                                "status_topic":
                                    "/humanoid/system/shutdown/nanopc_status",
                                "ack_delay_sec": 0.5,
                            }
                        ],
                    ),
                ],
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 02-13 / Node 18: NanoPC physical shutdown agent
    # ------------------------------------------------------------------
    #
    # Physical/actual mode only.
    #
    # IMPORTANT:
    #   dry_run=True
    #   execution_enabled=False
    #
    # Therefore this node validates:
    #   - target role
    #   - shutdown request
    #   - NanoPC ACK/status path
    #
    # but DOES NOT execute systemctl poweroff.
    nanopc_shutdown_agent_group = GroupAction(
        condition=IfCondition(enable_nanopc_shutdown_agent),
        actions=[
            GroupAction(
                condition=IfCondition(
                    PythonExpression([
                        "'",
                        hardware_mode,
                        "' == 'physical'"
                    ])
                ),
                actions=[
                    LogInfo(
                        msg=(
                            "[NanoPC T6] Node 18 physical shutdown "
                            "agent enabled in DRY-RUN mode."
                        )
                    ),
                    Node(
                        package="humanoid_shutdown",
                        executable="shutdown_agent",
                        name="nanopc_shutdown_agent_node",
                        output="screen",
                        parameters=[
                            {
                                "target_role": "nanopc_t6",
                                "role_file":
                                    "/etc/humanoid/target_role",
                                "request_topic":
                                    "/humanoid/system/shutdown/"
                                    "nanopc_request",
                                "ack_topic":
                                    "/humanoid/system/shutdown/"
                                    "nanopc_ack",
                                "status_topic":
                                    "/humanoid/system/shutdown/"
                                    "nanopc_status",
                                "request_timeout_sec": 1.0,
                                "publish_rate_hz": 10.0,
                                "dry_run": True,
                                "execution_enabled": False,
                            }
                        ],
                    ),
                ],
            ),
        ],
    )

    position_trajectory_gate_group = GroupAction(
        actions=[
            LogInfo(
                msg=[
                    "[NanoPC T6] Node 12 position trajectory safety gate: profile=",
                    safety_profile,
                    ", authorization=DISABLED",
                ]
            ),
            _include_launch(
                "humanoid_safety",
                "position_trajectory_safety_gate.launch.py",
                {
                    "safety_profile": safety_profile,
                },
            ),
        ],
    )

    # ------------------------------------------------------------------
    # LAYER 09-10 / NANOPC_T6_CALIBRATION_INFRASTRUCTURE
    # ------------------------------------------------------------------
    # NanoPC T6 permanently owns the calibration control-plane nodes.
    #
    # These nodes run in BOTH NanoPC modes:
    #   mode:=mujoco
    #   mode:=actual
    #
    # They do not bypass the public gated trajectory path.
    # Motor-command software authorization remains JOINT_LIMIT_ONLY.
    #
    # respawn=True keeps the infrastructure alive while NanoPC bringup
    # remains active.
    calibration_infrastructure_group = GroupAction(
        actions=[
            LogInfo(
                msg=(
                    "[NanoPC T6] Starting permanent calibration "
                    "runtime + supervisor + diagnostics infrastructure."
                )
            ),
            Node(
                package="encos_calibration_runtime",
                executable="encos_calibration_runtime_node",
                name="encos_calibration_runtime_node",
                output="screen",
                respawn=True,
                respawn_delay=2.0,
            ),
            Node(
                package="encos_calibration_supervisor",
                executable="encos_calibration_supervisor_node",
                name="encos_calibration_supervisor",
                output="screen",
                respawn=True,
                respawn_delay=2.0,
            ),
            Node(
                package="encos_calibration_diagnostics",
                executable="encos_calibration_diagnostics_node",
                name="encos_calibration_diagnostics",
                output="screen",
                respawn=True,
                respawn_delay=2.0,
            ),
        ],
    )

    return LaunchDescription(
        [
            # ----------------------------------------------------------
            # Core selectors
            # ----------------------------------------------------------
            DeclareLaunchArgument(
                "hardware_mode",
                default_value="virtual",
                description="NanoPC backend: physical or virtual.",
            ),
            DeclareLaunchArgument(
                "use_sim_time",
                default_value=PythonExpression(
                    [
                        "'true' if '",
                        hardware_mode,
                        "' == 'virtual' else 'false'",
                    ]
                ),
                description=(
                    "ROS clock selection. Defaults to true in virtual mode "
                    "and false in physical mode."
                ),
            ),
            # ----------------------------------------------------------
            # Current authoritative NanoPC components
            # ----------------------------------------------------------
            DeclareLaunchArgument("enable_imu", default_value="true"),
            DeclareLaunchArgument("enable_bms", default_value="true"),
            DeclareLaunchArgument("enable_state_pipeline", default_value="true"),
            DeclareLaunchArgument("enable_contact", default_value="true"),
            DeclareLaunchArgument("enable_power_monitor", default_value="true"),
            DeclareLaunchArgument("enable_fall_detection", default_value="true"),
            DeclareLaunchArgument("enable_safety", default_value="true"),
            DeclareLaunchArgument(
                "enable_shutdown_motion_inhibit",
                default_value="true",
                description=(
                    "Start the passive Layer 02-13 shutdown "
                    "motion-inhibit status node."
                ),
            ),
            DeclareLaunchArgument(
                "enable_shutdown_coordinator",
                default_value="true",
                description=(
                    "Start the Layer 02-13 distributed shutdown "
                    "coordinator with actual OS shutdown disabled."
                ),
            ),
            DeclareLaunchArgument(
                "enable_virtual_shutdown_agents",
                default_value="true",
                description=(
                    "Start virtual Jetson/NanoPC shutdown agents "
                    "when hardware_mode=virtual."
                ),
            ),
            DeclareLaunchArgument(
                "enable_nanopc_shutdown_agent",
                default_value="true",
                description=(
                    "Start the NanoPC shutdown agent in physical "
                    "hardware mode. Current implementation remains "
                    "dry-run with OS poweroff disabled."
                ),
            ),
            DeclareLaunchArgument(
                "enable_effort_limit_safety",
                default_value="false",
                description=(
                    "Enable the legacy passive effort-limit observer. "
                    "Not required merely for current 23-joint position control."
                ),
            ),
            # ----------------------------------------------------------
            # Pending physical-hardware hooks. Disabled by default and
            # intentionally do not guess package/launch filenames.
            # ----------------------------------------------------------
            DeclareLaunchArgument(
                "enable_actuator_backend",
                default_value="false",
                description="Start the physical ENCOS/ros2_control backend hook.",
            ),
            DeclareLaunchArgument("actuator_launch_package", default_value=""),
            DeclareLaunchArgument("actuator_launch_file", default_value=""),
            DeclareLaunchArgument(
                "enable_pdu_driver",
                default_value="false",
                description="Start the physical PDU driver hook.",
            ),
            DeclareLaunchArgument("pdu_launch_package", default_value=""),
            DeclareLaunchArgument("pdu_launch_file", default_value=""),
            DeclareLaunchArgument(
                "enable_estop_input_driver",
                default_value="false",
                description=(
                    "Start the READ-ONLY physical E-stop input driver hook. "
                    "This must never reset/bypass physical E-stop hardware."
                ),
            ),
            DeclareLaunchArgument("estop_input_launch_package", default_value=""),
            DeclareLaunchArgument("estop_input_launch_file", default_value=""),
            # ----------------------------------------------------------
            # Startup
            # ----------------------------------------------------------
            OpaqueFunction(function=_validate_configuration),
            LogInfo(
                msg=(
                    "[NanoPC T6] Jetson-owned RealSense/LiDAR/XVF3800/speaker/"
                    "perception/SLAM are intentionally NOT started here."
                )
            ),
            imu_group,
            bms_group,
            state_pipeline_group,
            contact_group,
            power_group,
            fall_group,
            safety_group,
            shutdown_motion_inhibit_group,
            shutdown_coordinator_group,
            virtual_shutdown_agents_group,
            nanopc_shutdown_agent_group,
            position_trajectory_gate_group,
            calibration_infrastructure_group,
            OpaqueFunction(function=_actuator_hook),
            OpaqueFunction(function=_pdu_hook),
            OpaqueFunction(function=_estop_input_hook),
        ]
    )
