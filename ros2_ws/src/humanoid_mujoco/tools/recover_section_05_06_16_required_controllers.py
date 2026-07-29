#!/usr/bin/env python3

"""
Recover the mandatory Section 05-06.16 ros2_control broadcasters.

The unified launch currently starts controller spawners before the slow
MuJoCo hardware initialization has completed. This tool waits for available
hardware state interfaces and then idempotently loads, configures and
activates:

- joint_state_broadcaster
- pelvis_imu_broadcaster

safe_effort_controller is kept inactive because the complete static fixture
does not require actuator commands.
"""

from __future__ import annotations

import time
from typing import Dict

import rclpy
from builtin_interfaces.msg import Duration
from controller_manager_msgs.srv import (
    ConfigureController,
    ListControllers,
    ListHardwareInterfaces,
    LoadController,
    SwitchController,
)
from rclpy.node import Node


CONTROLLER_MANAGER = "/controller_manager"

REQUIRED_ACTIVE = (
    "joint_state_broadcaster",
    "pelvis_imu_broadcaster",
)

MUST_NOT_BE_ACTIVE = (
    "safe_effort_controller",
)


class ControllerRecovery(Node):
    """Wait for hardware readiness and recover required controllers."""

    def __init__(self) -> None:
        super().__init__(
            "section_05_06_16_controller_recovery"
        )

        self.list_controllers_client = self.create_client(
            ListControllers,
            CONTROLLER_MANAGER + "/list_controllers",
        )

        self.list_hardware_client = self.create_client(
            ListHardwareInterfaces,
            CONTROLLER_MANAGER + "/list_hardware_interfaces",
        )

        self.load_client = self.create_client(
            LoadController,
            CONTROLLER_MANAGER + "/load_controller",
        )

        self.configure_client = self.create_client(
            ConfigureController,
            CONTROLLER_MANAGER + "/configure_controller",
        )

        self.switch_client = self.create_client(
            SwitchController,
            CONTROLLER_MANAGER + "/switch_controller",
        )

    def call(
        self,
        client,
        request,
        service_name: str,
        timeout_sec: float = 15.0,
    ):
        """Call one controller-manager service with bounded waiting."""

        if not client.wait_for_service(
            timeout_sec=timeout_sec,
        ):
            raise RuntimeError(
                f"Service unavailable: {service_name}"
            )

        future = client.call_async(request)

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=timeout_sec,
        )

        if not future.done():
            raise RuntimeError(
                f"Service timed out: {service_name}"
            )

        if future.exception() is not None:
            raise RuntimeError(
                f"Service failed: {service_name}: "
                f"{future.exception()}"
            )

        return future.result()

    def controller_states(self) -> Dict[str, str]:
        """Return current controller lifecycle states."""

        response = self.call(
            self.list_controllers_client,
            ListControllers.Request(),
            CONTROLLER_MANAGER + "/list_controllers",
        )

        return {
            str(controller.name): str(controller.state)
            for controller in response.controller
        }

    def wait_for_hardware(self) -> None:
        """Wait until MuJoCo exports a substantial state-interface set."""

        deadline = time.monotonic() + 90.0

        while time.monotonic() < deadline:
            try:
                response = self.call(
                    self.list_hardware_client,
                    ListHardwareInterfaces.Request(),
                    CONTROLLER_MANAGER + "/list_hardware_interfaces",
                    timeout_sec=5.0,
                )
            except RuntimeError:
                time.sleep(1.0)
                continue

            available_state_interfaces = [
                interface.name
                for interface in response.state_interfaces
                if interface.is_available
            ]

            if len(available_state_interfaces) >= 25:
                print(
                    "PASS: MuJoCo hardware interfaces are ready: "
                    f"{len(available_state_interfaces)} available "
                    "state interfaces"
                )
                return

            print(
                "WAIT: Hardware initialization incomplete: "
                f"{len(available_state_interfaces)} available "
                "state interfaces"
            )

            time.sleep(1.0)

        raise RuntimeError(
            "MuJoCo hardware interfaces did not become ready "
            "within 90 seconds"
        )

    def ensure_loaded_and_configured(
        self,
        controller_name: str,
    ) -> None:
        """Load and configure one controller idempotently."""

        states = self.controller_states()

        if controller_name not in states:
            request = LoadController.Request()
            request.name = controller_name

            response = self.call(
                self.load_client,
                request,
                CONTROLLER_MANAGER + "/load_controller",
            )

            if not response.ok:
                raise RuntimeError(
                    f"Failed to load controller: {controller_name}"
                )

            print(
                f"PASS: Loaded controller: {controller_name}"
            )

            states = self.controller_states()

        state = states.get(
            controller_name,
            "",
        )

        if state == "unconfigured":
            request = ConfigureController.Request()
            request.name = controller_name

            response = self.call(
                self.configure_client,
                request,
                CONTROLLER_MANAGER + "/configure_controller",
            )

            if not response.ok:
                raise RuntimeError(
                    f"Failed to configure controller: "
                    f"{controller_name}"
                )

            print(
                f"PASS: Configured controller: {controller_name}"
            )

        elif state in {
            "inactive",
            "active",
        }:
            print(
                f"PASS: Controller {controller_name} "
                f"is already {state}"
            )

        else:
            raise RuntimeError(
                f"Unsupported state for {controller_name}: {state}"
            )


rclpy.init()
node = ControllerRecovery()

try:
    node.wait_for_hardware()

    for controller_name in REQUIRED_ACTIVE:
        node.ensure_loaded_and_configured(
            controller_name
        )

    states = node.controller_states()

    activate_controllers = [
        name
        for name in REQUIRED_ACTIVE
        if states.get(name) == "inactive"
    ]

    deactivate_controllers = [
        name
        for name in MUST_NOT_BE_ACTIVE
        if states.get(name) == "active"
    ]

    if activate_controllers or deactivate_controllers:
        request = SwitchController.Request()
        request.activate_controllers = (
            activate_controllers
        )
        request.deactivate_controllers = (
            deactivate_controllers
        )
        request.strictness = 2
        request.activate_asap = True
        request.timeout = Duration(
            sec=10,
            nanosec=0,
        )

        response = node.call(
            node.switch_client,
            request,
            CONTROLLER_MANAGER + "/switch_controller",
        )

        if not response.ok:
            raise RuntimeError(
                "Controller switch request returned ok=False"
            )

        print(
            "PASS: Controller switch completed"
        )

    final_states = node.controller_states()

    print()
    print("Final controller states")
    print("=" * 72)

    for controller_name, state in sorted(
        final_states.items()
    ):
        print(
            f"{controller_name:<34} {state}"
        )

    errors = []

    for controller_name in REQUIRED_ACTIVE:
        if final_states.get(controller_name) != "active":
            errors.append(
                f"{controller_name} is not active"
            )

    for controller_name in MUST_NOT_BE_ACTIVE:
        if final_states.get(controller_name) == "active":
            errors.append(
                f"{controller_name} is unexpectedly active"
            )

    if errors:
        for error in errors:
            print(f"STOP: {error}")

        raise RuntimeError(
            "Required controller-state acceptance failed"
        )

    print()
    print(
        "PASS: Mandatory joint and pelvis-IMU broadcasters "
        "are active."
    )

    print(
        "PASS: safe_effort_controller is not active."
    )

finally:
    node.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()
