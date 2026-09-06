"""Layer 05-05.12 MuJoCo validation-only WBC trajectory stream.

This executable extends the computation-only standing runtime.

Important:
- publication is explicitly disabled by default;
- no publisher exists in the ROS graph while disabled;
- publisher creation is lazy;
- publication requires the validated publication guard;
- publication is simulation-only;
- production streaming must remain disabled;
- controller activation is not performed here;
- physical / ENCOS authority does not exist here.
"""

from __future__ import annotations

import rclpy

from trajectory_msgs.msg import JointTrajectory

from humanoid_control.humanoid_wbc_validation_publication_guard import (
    HumanoidWbcValidationPublicationGuard,
)

from humanoid_control.wbc_mujoco_standing_validation_node import (
    WbcMujocoStandingValidationNode,
)


VALIDATION_TRAJECTORY_TOPIC = (
    "/position_trajectory_controller/joint_trajectory"
)


class HumanoidWbcMujocoStandingValidationStreamNode(
    WbcMujocoStandingValidationNode
):
    """Explicitly gated MuJoCo validation publisher."""

    def __init__(self) -> None:

        super().__init__()

        self.validation_joint_trajectory_publication_enabled = bool(
            self.declare_parameter(
                "validation_joint_trajectory_publication_enabled",
                False,
            ).value
        )

        self.validation_joint_trajectory_topic = str(
            self.declare_parameter(
                "validation_joint_trajectory_topic",
                VALIDATION_TRAJECTORY_TOPIC,
            ).value
        )

        if (
            self.validation_joint_trajectory_topic
            != VALIDATION_TRAJECTORY_TOPIC
        ):
            raise RuntimeError(
                "validation JointTrajectory topic must remain "
                f"{VALIDATION_TRAJECTORY_TOPIC}"
            )

        self._validation_publication_guard = (
            HumanoidWbcValidationPublicationGuard()
        )

        #
        # Intentionally NONE while publication is disabled.
        #
        # This guarantees ROS graph publisher count remains zero.
        #
        self._validation_joint_trajectory_publisher = None

        self.validation_joint_trajectory_publish_count = 0

        self.last_validation_publication_status = (
            "VALIDATION_PUBLICATION_DISABLED"
        )

        self.last_validation_publication_reason = (
            "explicit validation publication enable is false"
        )

        if self.validation_joint_trajectory_publication_enabled:

            if not bool(
                self.simulation_only
            ):
                raise RuntimeError(
                    "validation publication requires simulation_only=true"
                )

            if bool(
                self.production_streaming_enabled
            ):
                raise RuntimeError(
                    "validation publication requires "
                    "production_streaming=false"
                )


    def _evaluate(self) -> None:

        #
        # The base runtime performs:
        #
        # state -> QP -> 31->23 -> integrator -> trajectory
        # -> safety/controller checks -> transport supervisor.
        #
        super()._evaluate()

        trajectory = getattr(
            self,
            "_latest_validation_trajectory",
            None,
        )

        trajectory_valid = bool(
            getattr(
                self,
                "_latest_validation_trajectory_valid",
                False,
            )
        )

        controller_decision = getattr(
            self,
            "_last_controller_decision",
            None,
        )

        controller_ready = bool(
            controller_decision is not None
            and controller_decision.controller_ready
        )

        publication_decision = (
            self._validation_publication_guard.evaluate(
                simulation_only=bool(
                    self.simulation_only
                ),
                validation_publication_enabled=bool(
                    self.validation_joint_trajectory_publication_enabled
                ),
                production_streaming_enabled=bool(
                    self.production_streaming_enabled
                ),
                controller_ready=controller_ready,
                transport_allowed=bool(
                    self.last_transport_allowed
                ),
                trajectory_valid=trajectory_valid,
            )
        )

        self.last_validation_publication_status = str(
            publication_decision.status
        )

        self.last_validation_publication_reason = str(
            publication_decision.reason
        )

        if not publication_decision.allowed:

            return

        #
        # Fail closed even if the guard and current-cycle cache
        # somehow disagree.
        #
        if trajectory is None:

            self.last_validation_publication_status = (
                "CURRENT_TRAJECTORY_MISSING"
            )

            self.last_validation_publication_reason = (
                "publication guard allowed but current-cycle "
                "trajectory is absent"
            )

            return

        if not isinstance(
            trajectory,
            JointTrajectory,
        ):

            self.last_validation_publication_status = (
                "CURRENT_TRAJECTORY_TYPE_INVALID"
            )

            self.last_validation_publication_reason = (
                "current-cycle trajectory is not JointTrajectory"
            )

            return

        #
        # Lazy publisher creation:
        #
        # when explicit publication enable is false, this object
        # never exists and publisher count remains exactly zero.
        #
        if (
            self._validation_joint_trajectory_publisher
            is None
        ):

            self._validation_joint_trajectory_publisher = (
                self.create_publisher(
                    JointTrajectory,
                    self.validation_joint_trajectory_topic,
                    1,
                )
            )

        self._validation_joint_trajectory_publisher.publish(
            trajectory
        )

        self.validation_joint_trajectory_publish_count += 1


def main(args=None) -> None:

    rclpy.init(
        args=args
    )

    node = None

    try:

        node = (
            HumanoidWbcMujocoStandingValidationStreamNode()
        )

        rclpy.spin(
            node
        )

    finally:

        if node is not None:

            node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


if __name__ == "__main__":

    main()
