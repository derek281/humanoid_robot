from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import math
import yaml


class CalibrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class JointCalibration:

    joint_name: str

    robot_reference_rad: float
    encos_reference_rad: float

    direction: int
    scale: float

    mechanical_trim_rad: float = 0.0

    calibrated: bool = False

    def validate(self) -> None:

        if not self.calibrated:
            raise CalibrationError(
                f"{self.joint_name}: calibration incomplete"
            )

        if self.direction not in (-1, 1):
            raise CalibrationError(
                f"{self.joint_name}: direction must be -1 or +1"
            )

        if (
            not math.isfinite(self.scale)
            or self.scale <= 0.0
        ):
            raise CalibrationError(
                f"{self.joint_name}: invalid scale"
            )

        for label, value in (
            (
                "robot_reference_rad",
                self.robot_reference_rad,
            ),
            (
                "encos_reference_rad",
                self.encos_reference_rad,
            ),
        ):

            if not math.isfinite(value):
                raise CalibrationError(
                    f"{self.joint_name}: "
                    f"{label} must be finite"
                )

    def feedback_to_robot(
        self,
        encos_position_rad: float,
    ) -> float:

        self.validate()

        if not math.isfinite(
            encos_position_rad
        ):
            raise CalibrationError(
                f"{self.joint_name}: "
                "non-finite ENCOS feedback"
            )

        return (
            self.robot_reference_rad
            + self.direction
            * self.scale
            * (
                encos_position_rad
                - self.encos_reference_rad
            )
            + self.mechanical_trim_rad
        )

    def robot_to_encos(
        self,
        robot_position_rad: float,
    ) -> float:

        self.validate()

        if not math.isfinite(
            robot_position_rad
        ):
            raise CalibrationError(
                f"{self.joint_name}: "
                "non-finite robot command"
            )

        return (
            self.encos_reference_rad
            + (
                robot_position_rad
                - self.robot_reference_rad
                - self.mechanical_trim_rad
            )
            / (
                self.direction
                * self.scale
            )
        )


class MotorCalibration:

    def __init__(
        self,
        joints: Dict[
            str,
            JointCalibration,
        ],
    ) -> None:

        self._joints = dict(joints)

    @property
    def joints(self):
        return self._joints

    def require_joint(
        self,
        joint_name: str,
    ) -> JointCalibration:

        calibration = self._joints.get(
            joint_name
        )

        if calibration is None:
            raise CalibrationError(
                f"{joint_name}: "
                "calibration entry missing"
            )

        calibration.validate()

        return calibration

    def feedback_to_robot(
        self,
        joint_name: str,
        encos_position_rad: float,
    ) -> float:

        return self.require_joint(
            joint_name
        ).feedback_to_robot(
            encos_position_rad
        )

    def robot_to_encos(
        self,
        joint_name: str,
        robot_position_rad: float,
    ) -> float:

        return self.require_joint(
            joint_name
        ).robot_to_encos(
            robot_position_rad
        )


def load_motor_calibration(
    path: str | Path,
) -> MotorCalibration:

    path = Path(path)

    data = yaml.safe_load(
        path.read_text()
    )

    if not isinstance(data, dict):
        raise CalibrationError(
            "calibration document must be a mapping"
        )

    if (
        data.get("schema")
        != "humanoid.encos-motor-calibration.v1"
    ):
        raise CalibrationError(
            "unsupported calibration schema"
        )

    if not data.get(
        "calibration_complete",
        False,
    ):
        raise CalibrationError(
            "motor calibration is not complete"
        )

    joints_data = data.get(
        "joints",
        {},
    )

    joints = {}

    for joint_name, item in joints_data.items():

        joints[joint_name] = JointCalibration(
            joint_name=joint_name,

            robot_reference_rad=float(
                item["robot_reference_rad"]
            ),

            encos_reference_rad=float(
                item["encos_reference_rad"]
            ),

            direction=int(
                item["direction"]
            ),

            scale=float(
                item["scale"]
            ),

            mechanical_trim_rad=float(
                item.get(
                    "mechanical_trim_rad",
                    0.0,
                )
            ),

            calibrated=bool(
                item["calibrated"]
            ),
        )

    return MotorCalibration(
        joints
    )
