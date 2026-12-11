#!/usr/bin/env python3

from __future__ import annotations

import ast
import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Optional

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from std_srvs.srv import Trigger


class PerceptionRuntimeManager(Node):

    SEGMENTATION_NODE = "/yolo_segmentation_node"

    FUSION_NODE = "/perception_fusion_node"

    FUSION_PARAMETER = "active_functions"

    START_SERVICE = (
        "/perception/runtime/segmentation/start"
    )

    STOP_SERVICE = (
        "/perception/runtime/segmentation/stop"
    )

    STATUS_SERVICE = (
        "/perception/runtime/segmentation/status"
    )

    def __init__(self) -> None:

        super().__init__(
            "perception_runtime_manager"
        )

        self.root = Path(
            "/home/member1/robot_project/"
            "humanoid_robot"
        )

        self.ws = (
            self.root /
            "ros2_ws"
        )

        self.log_dir = (
            self.root /
            "dashboard" /
            "logs"
        )

        self.log_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.segment_model = (
            Path(get_package_share_directory("humanoid_perception")) /
            "models" /
            "yolov8n-seg.pt"
        )

        self.perception_nice = int(
            (
                os.environ.get(
                    "PERCEPTION_NICE"
                )
                or
                "10"
            )
        )

        self.segment_threads = int(
            (
                os.environ.get(
                    "SEGMENT_TORCH_THREADS"
                )
                or
                "4"
            )
        )

        self.segment_process: Optional[
            subprocess.Popen
        ] = None

        self.segment_log_handle = None

        self.start_service = (
            self.create_service(
                Trigger,
                self.START_SERVICE,
                self.start_segmentation,
            )
        )

        self.stop_service = (
            self.create_service(
                Trigger,
                self.STOP_SERVICE,
                self.stop_segmentation,
            )
        )

        self.status_service = (
            self.create_service(
                Trigger,
                self.STATUS_SERVICE,
                self.status_segmentation,
            )
        )

        self.get_logger().info(
            "Perception Runtime Manager started"
        )

        self.get_logger().info(
            "Segmentation initial policy: "
            "STOPPED / dashboard controlled"
        )


    # --------------------------------------------------------
    # ROS graph helpers
    # --------------------------------------------------------

    def node_running(
        self,
        full_name: str,
    ) -> bool:

        wanted = full_name.lstrip("/")

        try:

            names = self.get_node_names()

        except Exception:

            return False

        return wanted in names


    def wait_for_node(
        self,
        full_name: str,
        expected: bool,
        timeout_sec: float,
    ) -> bool:

        deadline = (
            time.monotonic()
            +
            timeout_sec
        )

        while (
            rclpy.ok()
            and
            time.monotonic()
            <
            deadline
        ):

            state = self.node_running(
                full_name
            )

            if state == expected:

                return True

            time.sleep(
                0.2
            )

        return (
            self.node_running(
                full_name
            )
            ==
            expected
        )


    # --------------------------------------------------------
    # Fusion control
    # --------------------------------------------------------

    def get_active_functions(
        self,
    ) -> list[str]:

        result = subprocess.run(
            [
                "ros2",
                "param",
                "get",
                self.FUSION_NODE,
                self.FUSION_PARAMETER,
            ],
            cwd=str(
                self.ws
            ),
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            timeout=10.0,
        )

        if result.returncode != 0:

            raise RuntimeError(
                "failed to read fusion "
                f"active_functions: "
                f"{result.stderr.strip()}"
            )

        output = (
            result.stdout.strip()
        )

        marker = "String values are:"

        if marker not in output:

            raise RuntimeError(
                "unexpected active_functions "
                f"response: {output}"
            )

        value = (
            output.split(
                marker,
                1,
            )[1]
            .strip()
        )

        parsed = ast.literal_eval(
            value
        )

        return [
            str(item)
            for item in parsed
        ]


    def set_active_functions(
        self,
        functions: list[str],
    ) -> None:

        clean = []

        for item in functions:

            if (
                item
                and
                item not in clean
            ):

                clean.append(
                    item
                )

        value = repr(
            clean
        )

        result = subprocess.run(
            [
                "ros2",
                "param",
                "set",
                self.FUSION_NODE,
                self.FUSION_PARAMETER,
                value,
            ],
            cwd=str(
                self.ws
            ),
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            timeout=10.0,
        )

        if result.returncode != 0:

            raise RuntimeError(
                "failed to set fusion "
                f"active_functions: "
                f"{result.stderr.strip()}"
            )


    def fusion_enable(
        self,
        function_name: str,
    ) -> None:

        active = (
            self.get_active_functions()
        )

        if (
            "object_detection"
            not in active
        ):

            active.insert(
                0,
                "object_detection",
            )

        if function_name not in active:

            active.append(
                function_name
            )

        self.set_active_functions(
            active
        )


    def fusion_disable(
        self,
        function_name: str,
    ) -> None:

        active = (
            self.get_active_functions()
        )

        active = [
            item
            for item in active
            if item != function_name
        ]

        if (
            "object_detection"
            not in active
        ):

            active.insert(
                0,
                "object_detection",
            )

        self.set_active_functions(
            active
        )


    # --------------------------------------------------------
    # Segmentation process
    # --------------------------------------------------------

    def segmentation_command(
        self,
    ) -> list[str]:

        return [
            "nice",
            "-n",
            str(
                self.perception_nice
            ),

            "env",

            (
                "OMP_NUM_THREADS="
                f"{self.segment_threads}"
            ),

            (
                "MKL_NUM_THREADS="
                f"{self.segment_threads}"
            ),

            "ros2",
            "run",
            "humanoid_perception",
            "yolo_segmentation_node",

            "--ros-args",

            "-p",
            (
                "model_path:="
                f"{self.segment_model}"
            ),

            "-p",
            "device:=cpu",

            "-p",
            "max_fps:=2.0",

            "-p",
            "process_every_n_frames:=5",
        ]


    def owned_process_running(
        self,
    ) -> bool:

        process = (
            self.segment_process
        )

        return (
            process is not None
            and
            process.poll() is None
        )


    def start_owned_segmentation(
        self,
    ) -> tuple[bool, str]:

        if not self.segment_model.is_file():

            return (
                False,
                "segmentation model not found: "
                f"{self.segment_model}",
            )

        if self.node_running(
            self.SEGMENTATION_NODE
        ):

            if self.owned_process_running():

                return (
                    True,
                    "segmentation already "
                    "RUNNING_OWNED",
                )

            return (
                False,
                "segmentation is already "
                "RUNNING_EXTERNAL; manager "
                "will not take ownership",
            )

        log_path = (
            self.log_dir /
            "dashboard_yolo_segmentation.log"
        )

        self.segment_log_handle = open(
            log_path,
            "a",
            encoding="utf-8",
            buffering=1,
        )

        try:

            self.segment_process = (
                subprocess.Popen(
                    self.segmentation_command(),
                    cwd=str(
                        self.ws
                    ),
                    env=os.environ.copy(),
                    stdout=(
                        self.segment_log_handle
                    ),
                    stderr=(
                        subprocess.STDOUT
                    ),
                    start_new_session=True,
                )
            )

        except Exception as exc:

            self.segment_process = None

            if (
                self.segment_log_handle
                is not None
            ):

                self.segment_log_handle.close()

                self.segment_log_handle = None

            return (
                False,
                f"start failed: {exc}",
            )

        process = (
            self.segment_process
        )

        if process is None:

            return (
                False,
                "internal process start failure",
            )

        if not self.wait_for_node(
            self.SEGMENTATION_NODE,
            True,
            20.0,
        ):

            return (
                False,
                "process started but "
                "/yolo_segmentation_node "
                "was not discovered",
            )

        return (
            True,
            (
                "segmentation RUNNING_OWNED "
                f"pid={process.pid} "
                f"pgid={process.pid}"
            ),
        )


    def stop_owned_segmentation(
        self,
    ) -> tuple[bool, str]:

        process = (
            self.segment_process
        )

        if process is None:

            if self.node_running(
                self.SEGMENTATION_NODE
            ):

                return (
                    False,
                    "segmentation is "
                    "RUNNING_EXTERNAL; "
                    "manager refuses to kill "
                    "an unowned process",
                )

            return (
                True,
                "segmentation already STOPPED",
            )

        if process.poll() is not None:

            self.segment_process = None

            return (
                True,
                "segmentation already STOPPED",
            )

        pgid = process.pid

        try:

            os.killpg(
                pgid,
                signal.SIGINT,
            )

        except ProcessLookupError:

            pass

        try:

            process.wait(
                timeout=5.0
            )

        except subprocess.TimeoutExpired:

            try:

                os.killpg(
                    pgid,
                    signal.SIGTERM,
                )

            except ProcessLookupError:

                pass

            try:

                process.wait(
                    timeout=3.0
                )

            except subprocess.TimeoutExpired:

                try:

                    os.killpg(
                        pgid,
                        signal.SIGKILL,
                    )

                except ProcessLookupError:

                    pass

                try:

                    process.wait(
                        timeout=2.0
                    )

                except subprocess.TimeoutExpired:

                    pass

        self.segment_process = None

        if (
            self.segment_log_handle
            is not None
        ):

            try:

                self.segment_log_handle.close()

            except Exception:

                pass

            self.segment_log_handle = None

        stopped = self.wait_for_node(
            self.SEGMENTATION_NODE,
            False,
            5.0,
        )

        if not stopped:

            return (
                False,
                "owned process stopped but ROS "
                "node still appears in graph",
            )

        return (
            True,
            "segmentation STOPPED",
        )


    # --------------------------------------------------------
    # Services
    # --------------------------------------------------------

    def start_segmentation(
        self,
        request,
        response,
    ):

        del request

        success, message = (
            self.start_owned_segmentation()
        )

        if not success:

            response.success = False
            response.message = message

            return response

        try:

            self.fusion_enable(
                "segmentation"
            )

        except Exception as exc:

            self.stop_owned_segmentation()

            response.success = False

            response.message = (
                "segmentation started but "
                "fusion enable failed; "
                "segmentation stopped again: "
                f"{exc}"
            )

            return response

        response.success = True
        response.message = (
            message
            +
            "; fusion=ENABLED"
        )

        self.get_logger().info(
            response.message
        )

        return response


    def stop_segmentation(
        self,
        request,
        response,
    ):

        del request

        #
        # Remove the overlay/result from fusion BEFORE
        # stopping its producer.
        #
        try:

            self.fusion_disable(
                "segmentation"
            )

        except Exception as exc:

            response.success = False

            response.message = (
                "refusing to stop segmentation "
                "because fusion could not first "
                f"be disabled: {exc}"
            )

            return response

        success, message = (
            self.stop_owned_segmentation()
        )

        response.success = success

        response.message = (
            message
            +
            "; fusion=DISABLED"
        )

        if success:

            self.get_logger().info(
                response.message
            )

        else:

            self.get_logger().warning(
                response.message
            )

        return response


    def status_segmentation(
        self,
        request,
        response,
    ):

        del request

        node_running = (
            self.node_running(
                self.SEGMENTATION_NODE
            )
        )

        owned = (
            self.owned_process_running()
        )

        try:

            active = (
                self.get_active_functions()
            )

            in_fusion = (
                "segmentation"
                in active
            )

        except Exception:

            in_fusion = False

        if node_running and owned:

            state = "RUNNING_OWNED"

        elif node_running:

            state = "RUNNING_EXTERNAL"

        else:

            state = "STOPPED"

        response.success = True

        response.message = (
            f"state={state};"
            f"fusion_enabled="
            f"{str(in_fusion).lower()}"
        )

        return response


    # --------------------------------------------------------
    # Shutdown
    # --------------------------------------------------------

    def shutdown_owned_children(
        self,
    ) -> None:

        try:

            self.fusion_disable(
                "segmentation"
            )

        except Exception:

            pass

        self.stop_owned_segmentation()


def main() -> None:

    rclpy.init()

    node = (
        PerceptionRuntimeManager()
    )

    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.shutdown_owned_children()

        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


if __name__ == "__main__":

    main()
