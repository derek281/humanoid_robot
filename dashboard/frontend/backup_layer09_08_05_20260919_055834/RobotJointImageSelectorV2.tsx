import "../../styles/pages/robotJointImageSelectorV2.css";

type CalibrationState = {
  mappingVerified?: boolean;
  directionVerified?: boolean;
  zeroVerified?: boolean;
  mechanicalMinRad?: number | null;
  mechanicalMaxRad?: number | null;
  validationPassed?: boolean;
  jointVerified?: boolean;
};

type Hotspot = {
  jointName: string | null;
  displayName: string;
  x: number;
  y: number;
  stateOnly?: boolean;
};

const HOTSPOTS: Hotspot[] = [
  { jointName: "neck_pitch_joint", displayName: "Neck Pitch", x: 50.0, y: 13.1 },
  { jointName: "neck_yaw_joint", displayName: "Neck Yaw", x: 50.0, y: 17.0 },

  { jointName: "right_shoulder_pitch_joint", displayName: "Right Shoulder Pitch", x: 31.0, y: 20.3 },
  { jointName: "right_shoulder_roll_joint", displayName: "Right Shoulder Roll", x: 35.0, y: 22.1 },
  { jointName: "right_shoulder_yaw_joint", displayName: "Right Shoulder Yaw", x: 33.7, y: 28.8 },
  { jointName: "right_elbow_joint", displayName: "Right Elbow", x: 32.8, y: 38.4 },
  { jointName: null, displayName: "Right Wrist — state only", x: 32.0, y: 45.0, stateOnly: true },

  { jointName: "right_hip_roll_joint", displayName: "Right Hip Roll", x: 39.0, y: 50.9 },
  { jointName: "right_hip_yaw_joint", displayName: "Right Hip Yaw", x: 41.5, y: 54.5 },
  { jointName: "right_hip_pitch_joint", displayName: "Right Hip Pitch", x: 39.5, y: 58.0 },
  { jointName: "right_knee_joint", displayName: "Right Knee", x: 39.5, y: 69.0 },
  { jointName: "right_ankle_pitch_joint", displayName: "Right Ankle Pitch", x: 39.8, y: 84.0 },
  { jointName: "right_ankle_roll_joint", displayName: "Right Ankle Roll", x: 39.8, y: 89.0 },

  { jointName: "waist_yaw_joint", displayName: "Waist Yaw", x: 50.0, y: 42.8 },

  { jointName: "left_shoulder_pitch_joint", displayName: "Left Shoulder Pitch", x: 69.0, y: 20.3 },
  { jointName: "left_shoulder_roll_joint", displayName: "Left Shoulder Roll", x: 65.0, y: 22.1 },
  { jointName: "left_shoulder_yaw_joint", displayName: "Left Shoulder Yaw", x: 66.3, y: 28.8 },
  { jointName: "left_elbow_joint", displayName: "Left Elbow", x: 67.2, y: 38.4 },
  { jointName: null, displayName: "Left Wrist — state only", x: 68.0, y: 45.0, stateOnly: true },

  { jointName: "left_hip_roll_joint", displayName: "Left Hip Roll", x: 61.0, y: 50.9 },
  { jointName: "left_hip_yaw_joint", displayName: "Left Hip Yaw", x: 58.5, y: 54.5 },
  { jointName: "left_hip_pitch_joint", displayName: "Left Hip Pitch", x: 60.5, y: 58.0 },
  { jointName: "left_knee_joint", displayName: "Left Knee", x: 60.5, y: 69.0 },
  { jointName: "left_ankle_pitch_joint", displayName: "Left Ankle Pitch", x: 60.2, y: 84.0 },
  { jointName: "left_ankle_roll_joint", displayName: "Left Ankle Roll", x: 60.2, y: 89.0 },
];

function hasProgress(
  state: CalibrationState | undefined,
): boolean {
  if (!state) {
    return false;
  }

  return Boolean(
    state.mappingVerified
    ||
    state.directionVerified
    ||
    state.zeroVerified
    ||
    state.mechanicalMinRad !== null
    ||
    state.mechanicalMaxRad !== null
    ||
    state.validationPassed,
  );
}

export function RobotJointImageSelectorV2({
  selectedJoint,
  drafts,
  onSelectJoint,
}: {
  selectedJoint: string;
  drafts: Record<string, CalibrationState>;
  onSelectJoint: (jointName: string) => void;
}) {
  const selected =
    HOTSPOTS.find(
      hotspot =>
        hotspot.jointName === selectedJoint,
    );

  return (
    <aside className="robot-joint-selector-v2">
      <header className="robot-joint-selector-v2__header">
        <div>
          <span>JOINT SELECTOR</span>
          <strong>Select directly from robot</strong>
        </div>

        <small>Click a joint point</small>
      </header>

      <div className="robot-joint-selector-v2__stage">
        <img
          src="/Robot%20Joint%20Clean.png"
          alt="Humanoid robot joint selector"
          className="robot-joint-selector-v2__image"
          draggable={false}
        />

        {
          HOTSPOTS.map(
            hotspot => {
              const state =
                hotspot.jointName
                  ? drafts[hotspot.jointName]
                  : undefined;

              const isSelected =
                hotspot.jointName === selectedJoint;

              const verified =
                state?.jointVerified === true;

              const progress =
                !verified
                &&
                hasProgress(state);

              const className = [
                "robot-joint-selector-v2__hotspot",
                isSelected ? "is-selected" : "",
                verified ? "is-verified" : "",
                progress ? "is-progress" : "",
                hotspot.stateOnly ? "is-state-only" : "",
              ]
                .filter(Boolean)
                .join(" ");

              return (
                <button
                  key={hotspot.displayName}
                  type="button"
                  className={className}
                  style={{
                    left: `${hotspot.x}%`,
                    top: `${hotspot.y}%`,
                  }}
                  disabled={
                    hotspot.stateOnly === true
                  }
                  aria-label={
                    hotspot.stateOnly
                      ? `${hotspot.displayName}, not calibratable`
                      : `Select ${hotspot.displayName}`
                  }
                  onClick={
                    () => {
                      if (!hotspot.jointName) {
                        return;
                      }

                      onSelectJoint(
                        hotspot.jointName,
                      );
                    }
                  }
                >
                  <span className="robot-joint-selector-v2__dot" />

                  <span className="robot-joint-selector-v2__tooltip">
                    <strong>{hotspot.displayName}</strong>

                    <small>
                      {
                        hotspot.stateOnly
                          ? "STATE ONLY"
                          : hotspot.jointName
                      }
                    </small>

                    {
                      !hotspot.stateOnly
                      &&
                      (
                        <em>
                          {
                            verified
                              ? "VERIFIED"
                              : isSelected
                                ? "SELECTED"
                                : progress
                                  ? "IN PROGRESS"
                                  : "CLICK TO SELECT"
                          }
                        </em>
                      )
                    }
                  </span>
                </button>
              );
            },
          )
        }

        <div className="robot-joint-selector-v2__selected">
          <span>SELECTED JOINT</span>

          <strong>
            {
              selected?.displayName
              ??
              selectedJoint
            }
          </strong>
        </div>
      </div>

      <footer className="robot-joint-selector-v2__legend">
        <span><i className="selected" />Selected</span>
        <span><i className="progress" />In progress</span>
        <span><i className="verified" />Verified</span>
        <span><i className="state-only" />State only</span>
      </footer>
    </aside>
  );
}
