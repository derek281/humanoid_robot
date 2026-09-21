import type {
  CalibrationCommandJointName,
  CalibrationJointRecord,
} from "../../calibrationDataModel";

import "../../styles/pages/robotJointSelector.css";

interface JointMarker {
  x: number;
  y: number;
  shortLabel: string;
}

const ROBOT_JOINT_MARKERS = {
  left_hip_pitch_joint: {
    x: 43.0,
    y: 51.0,
    shortLabel: "LHP",
  },
  left_hip_roll_joint: {
    x: 39.8,
    y: 53.0,
    shortLabel: "LHR",
  },
  left_hip_yaw_joint: {
    x: 46.0,
    y: 54.2,
    shortLabel: "LHY",
  },
  left_knee_joint: {
    x: 42.0,
    y: 68.0,
    shortLabel: "LK",
  },
  left_ankle_pitch_joint: {
    x: 42.0,
    y: 84.0,
    shortLabel: "LAP",
  },
  left_ankle_roll_joint: {
    x: 38.6,
    y: 87.0,
    shortLabel: "LAR",
  },

  right_hip_pitch_joint: {
    x: 57.0,
    y: 51.0,
    shortLabel: "RHP",
  },
  right_hip_roll_joint: {
    x: 60.2,
    y: 53.0,
    shortLabel: "RHR",
  },
  right_hip_yaw_joint: {
    x: 54.0,
    y: 54.2,
    shortLabel: "RHY",
  },
  right_knee_joint: {
    x: 58.0,
    y: 68.0,
    shortLabel: "RK",
  },
  right_ankle_pitch_joint: {
    x: 58.0,
    y: 84.0,
    shortLabel: "RAP",
  },
  right_ankle_roll_joint: {
    x: 61.4,
    y: 87.0,
    shortLabel: "RAR",
  },

  waist_yaw_joint: {
    x: 50.0,
    y: 45.0,
    shortLabel: "WY",
  },

  neck_yaw_joint: {
    x: 47.3,
    y: 17.5,
    shortLabel: "NY",
  },
  neck_pitch_joint: {
    x: 52.7,
    y: 20.2,
    shortLabel: "NP",
  },

  right_shoulder_pitch_joint: {
    x: 63.5,
    y: 27.0,
    shortLabel: "RSP",
  },
  right_shoulder_roll_joint: {
    x: 67.3,
    y: 29.2,
    shortLabel: "RSR",
  },
  right_shoulder_yaw_joint: {
    x: 61.0,
    y: 31.5,
    shortLabel: "RSY",
  },
  right_elbow_joint: {
    x: 72.0,
    y: 40.5,
    shortLabel: "RE",
  },

  left_shoulder_pitch_joint: {
    x: 36.5,
    y: 27.0,
    shortLabel: "LSP",
  },
  left_shoulder_roll_joint: {
    x: 32.7,
    y: 29.2,
    shortLabel: "LSR",
  },
  left_shoulder_yaw_joint: {
    x: 39.0,
    y: 31.5,
    shortLabel: "LSY",
  },
  left_elbow_joint: {
    x: 28.0,
    y: 40.5,
    shortLabel: "LE",
  },
} satisfies Record<
  CalibrationCommandJointName,
  JointMarker
>;

interface RobotJointSelectorProps {
  rows: CalibrationJointRecord[];
  selectedJoint: CalibrationCommandJointName;
  onSelect: (
    jointName: CalibrationCommandJointName,
  ) => void;
}

function mapped(
  row: CalibrationJointRecord | undefined,
): boolean {
  return (
    row?.can_number !== null
    && row?.can_number !== undefined
    && row?.motor_id !== null
    && row?.motor_id !== undefined
  );
}

export function RobotJointSelector({
  rows,
  selectedJoint,
  onSelect,
}: RobotJointSelectorProps) {
  const rowByJoint = new Map(
    rows.map(
      (row) => [
        row.joint_name,
        row,
      ],
    ),
  );

  const selectedRow =
    rowByJoint.get(
      selectedJoint,
    );

  const markers = Object.entries(
    ROBOT_JOINT_MARKERS,
  ) as Array<
    [
      CalibrationCommandJointName,
      JointMarker,
    ]
  >;

  return (
    <section className="robot-joint-selector">
      <div className="robot-joint-selector-copy">
        <p className="robot-joint-selector-kicker">
          Robot visual selection
        </p>

        <h3>
          Select a calibration joint
        </h3>

        <p>
          Click one of the 23 command-joint markers on the robot.
          The matching calibration-table row will be selected and
          scrolled into view.
        </p>

        <div className="robot-joint-selector-selected">
          <span>
            Selected joint
          </span>

          <strong>
            {selectedJoint}
          </strong>

          <div className="robot-joint-selector-selected-meta">
            <span>
              Mapping:
              <b>
                {
                  selectedRow
                    ? (
                        mapped(selectedRow)
                          ? ` CAN ${selectedRow.can_number} · ID ${selectedRow.motor_id}`
                          : " Unmapped"
                      )
                    : " Loading"
                }
              </b>
            </span>

            <span>
              Calibration:
              <b>
                {
                  selectedRow
                    ? (
                        selectedRow.calibrated
                          ? " Calibrated"
                          : " Pending"
                      )
                    : " Loading"
                }
              </b>
            </span>
          </div>
        </div>

        <div className="robot-joint-selector-legend">
          <span>
            <i className="robot-joint-selector-dot pending" />
            Pending
          </span>

          <span>
            <i className="robot-joint-selector-dot mapped" />
            Mapped
          </span>

          <span>
            <i className="robot-joint-selector-dot calibrated" />
            Calibrated
          </span>

          <span>
            <i className="robot-joint-selector-dot selected" />
            Selected
          </span>
        </div>

        <p className="robot-joint-selector-note">
          State-only wrist yaw joints are intentionally excluded from
          calibration selection.
        </p>
      </div>

      <div className="robot-joint-selector-stage">
        <img
          className="robot-joint-selector-image"
          src="/robot1.png"
          alt="Humanoid robot joint selection"
          draggable={false}
        />

        {
          markers.map(
            ([
              jointName,
              marker,
            ]) => {
              const row =
                rowByJoint.get(
                  jointName,
                );

              const isSelected =
                jointName === selectedJoint;

              const statusClass =
                isSelected
                  ? "selected"
                  : row?.calibrated
                    ? "calibrated"
                    : mapped(row)
                      ? "mapped"
                      : "pending";

              return (
                <button
                  key={jointName}
                  type="button"
                  className={
                    `robot-joint-marker ${statusClass}`
                  }
                  style={{
                    left: `${marker.x}%`,
                    top: `${marker.y}%`,
                  }}
                  title={jointName}
                  aria-label={`Select ${jointName}`}
                  aria-pressed={isSelected}
                  data-calibration-joint-marker={jointName}
                  onClick={
                    () => {
                      onSelect(
                        jointName,
                      );
                    }
                  }
                >
                  <span>
                    {marker.shortLabel}
                  </span>
                </button>
              );
            },
          )
        }
      </div>
    </section>
  );
}
