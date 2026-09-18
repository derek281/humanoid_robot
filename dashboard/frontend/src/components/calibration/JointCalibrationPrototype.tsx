import {
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import type {
  Telemetry,
} from "../../types";

import "../../styles/pages/jointCalibrationPrototype.css";


type CalibrationGroup =
  | "left_leg"
  | "right_leg"
  | "left_arm"
  | "right_arm"
  | "neck"
  | "waist";


type DirectionValue =
  | -1
  | 1
  | null;


type JointDefinition = {
  name: string;
  label: string;
  group: CalibrationGroup;
};


type JointCalibrationDraft = {
  canInterface: "can0" | "can1";
  motorId: string;

  mappingVerified: boolean;

  observedDeltaRad: number | null;
  direction: DirectionValue;
  directionVerified: boolean;

  zeroOffsetRad: number | null;
  zeroVerified: boolean;

  mechanicalMinRad: number | null;
  mechanicalMaxRad: number | null;

  validationPassed: boolean;
  jointVerified: boolean;
};


type CalibrationStepDefinition = {
  key:
    | "mapping"
    | "direction"
    | "zero"
    | "minimum"
    | "maximum"
    | "validation"
    | "verification";

  number: number;
  title: string;
  short: string;
};


const COMMAND_JOINTS: JointDefinition[] = [
  { name: "left_hip_pitch_joint", label: "Hip Pitch", group: "left_leg" },
  { name: "left_hip_roll_joint", label: "Hip Roll", group: "left_leg" },
  { name: "left_hip_yaw_joint", label: "Hip Yaw", group: "left_leg" },
  { name: "left_knee_joint", label: "Knee", group: "left_leg" },
  { name: "left_ankle_pitch_joint", label: "Ankle Pitch", group: "left_leg" },
  { name: "left_ankle_roll_joint", label: "Ankle Roll", group: "left_leg" },

  { name: "right_hip_pitch_joint", label: "Hip Pitch", group: "right_leg" },
  { name: "right_hip_roll_joint", label: "Hip Roll", group: "right_leg" },
  { name: "right_hip_yaw_joint", label: "Hip Yaw", group: "right_leg" },
  { name: "right_knee_joint", label: "Knee", group: "right_leg" },
  { name: "right_ankle_pitch_joint", label: "Ankle Pitch", group: "right_leg" },
  { name: "right_ankle_roll_joint", label: "Ankle Roll", group: "right_leg" },

  { name: "left_shoulder_pitch_joint", label: "Shoulder Pitch", group: "left_arm" },
  { name: "left_shoulder_roll_joint", label: "Shoulder Roll", group: "left_arm" },
  { name: "left_shoulder_yaw_joint", label: "Shoulder Yaw", group: "left_arm" },
  { name: "left_elbow_joint", label: "Elbow", group: "left_arm" },

  { name: "right_shoulder_pitch_joint", label: "Shoulder Pitch", group: "right_arm" },
  { name: "right_shoulder_roll_joint", label: "Shoulder Roll", group: "right_arm" },
  { name: "right_shoulder_yaw_joint", label: "Shoulder Yaw", group: "right_arm" },
  { name: "right_elbow_joint", label: "Elbow", group: "right_arm" },

  { name: "neck_yaw_joint", label: "Neck Yaw", group: "neck" },
  { name: "neck_pitch_joint", label: "Neck Pitch", group: "neck" },

  { name: "waist_yaw_joint", label: "Waist Yaw", group: "waist" },
];


const GROUPS: Array<{
  key: CalibrationGroup;
  label: string;
}> = [
  { key: "left_leg", label: "LEFT LEG" },
  { key: "right_leg", label: "RIGHT LEG" },
  { key: "left_arm", label: "LEFT ARM" },
  { key: "right_arm", label: "RIGHT ARM" },
  { key: "neck", label: "NECK" },
  { key: "waist", label: "WAIST" },
];



type JointImageHotspot = {
  jointName: string | null;
  label: string;
  xPercent: number;
  yPercent: number;
  stateOnly?: boolean;
};


/*
 * Coordinates are percentages of:
 *   public/Robot Joint.png
 *
 * Dashboard selector only. This creates no motor command path.
 *
 * The source artwork calls the two ankle axes "A" and "B".
 * In this UI prototype only, A is associated with ankle_pitch and B
 * with ankle_roll. Confirm the physical A/B axis convention before
 * freezing real hardware calibration.
 */
const JOINT_IMAGE_HOTSPOTS: JointImageHotspot[] = [
  { jointName: "neck_pitch_joint", label: "Neck Pitch", xPercent: 50.5, yPercent: 12.3 },
  { jointName: "neck_yaw_joint", label: "Neck Yaw", xPercent: 50.5, yPercent: 15.0 },

  { jointName: "right_shoulder_pitch_joint", label: "Right Shoulder Pitch", xPercent: 38.6, yPercent: 18.7 },
  { jointName: "right_shoulder_roll_joint", label: "Right Shoulder Roll", xPercent: 32.6, yPercent: 20.6 },
  { jointName: "right_shoulder_yaw_joint", label: "Right Shoulder Yaw", xPercent: 32.6, yPercent: 25.4 },
  { jointName: "right_elbow_joint", label: "Right Elbow", xPercent: 31.7, yPercent: 36.6 },

  { jointName: null, label: "Right Wrist — state only", xPercent: 31.7, yPercent: 42.5, stateOnly: true },

  { jointName: "right_hip_roll_joint", label: "Right Hip Roll", xPercent: 38.4, yPercent: 48.3 },
  { jointName: "right_hip_yaw_joint", label: "Right Hip Yaw", xPercent: 38.6, yPercent: 53.6 },
  { jointName: "right_hip_pitch_joint", label: "Right Hip Pitch", xPercent: 38.8, yPercent: 58.1 },
  { jointName: "right_knee_joint", label: "Right Knee", xPercent: 38.5, yPercent: 68.4 },
  { jointName: "right_ankle_pitch_joint", label: "Right Ankle A", xPercent: 39.0, yPercent: 82.4 },
  { jointName: "right_ankle_roll_joint", label: "Right Ankle B", xPercent: 38.7, yPercent: 86.7 },

  { jointName: "waist_yaw_joint", label: "Waist Yaw", xPercent: 49.2, yPercent: 41.2 },

  { jointName: "left_shoulder_pitch_joint", label: "Left Shoulder Pitch", xPercent: 59.4, yPercent: 18.7 },
  { jointName: "left_shoulder_roll_joint", label: "Left Shoulder Roll", xPercent: 65.7, yPercent: 20.6 },
  { jointName: "left_shoulder_yaw_joint", label: "Left Shoulder Yaw", xPercent: 65.5, yPercent: 25.4 },
  { jointName: "left_elbow_joint", label: "Left Elbow", xPercent: 66.3, yPercent: 36.6 },

  { jointName: null, label: "Left Wrist — state only", xPercent: 66.3, yPercent: 42.5, stateOnly: true },

  { jointName: "left_hip_roll_joint", label: "Left Hip Roll", xPercent: 59.8, yPercent: 48.3 },
  { jointName: "left_hip_yaw_joint", label: "Left Hip Yaw", xPercent: 59.6, yPercent: 53.6 },
  { jointName: "left_hip_pitch_joint", label: "Left Hip Pitch", xPercent: 59.6, yPercent: 58.1 },
  { jointName: "left_knee_joint", label: "Left Knee", xPercent: 59.6, yPercent: 68.4 },
  { jointName: "left_ankle_pitch_joint", label: "Left Ankle A", xPercent: 59.4, yPercent: 82.4 },
  { jointName: "left_ankle_roll_joint", label: "Left Ankle B", xPercent: 59.4, yPercent: 86.7 },
];


function RobotJointImageSelector({
  selectedJoint,
  onSelectJoint,
  drafts,
  groupProgress,
}: {
  selectedJoint: string;
  onSelectJoint: (jointName: string) => void;
  drafts: Record<string, JointCalibrationDraft>;
  groupProgress: Record<
    CalibrationGroup,
    {
      verified: number;
      total: number;
    }
  >;
}) {
  return (
    <aside className="joint-cal-image-panel">

      <div className="joint-cal-panel-title">
        <span className="joint-cal-kicker">
          JOINT MAP
        </span>

        <strong>
          Click a joint point
        </strong>
      </div>


      <div className="joint-cal-image-stage">

        <img
          className="joint-cal-joint-map-image"
          src="/Robot%20Joint.png"
          alt="Humanoid robot selectable joint map"
          draggable={false}
        />


        {
          JOINT_IMAGE_HOTSPOTS.map(
            hotspot => {

              const selected =
                hotspot.jointName
                ===
                selectedJoint;

              const verified =
                hotspot.jointName
                !==
                null
                &&
                drafts[
                  hotspot.jointName
                ]?.jointVerified
                ===
                true;

              const progressed =
                hotspot.jointName
                !==
                null
                &&
                completedSteps(
                  drafts[
                    hotspot.jointName
                  ]
                )
                  .some(
                    Boolean
                  );

              const className = [
                "joint-cal-image-hotspot",
                selected
                  ? "selected"
                  : "",
                verified
                  ? "verified"
                  : "",
                progressed
                  ? "progressed"
                  : "",
                hotspot.stateOnly
                  ? "state-only"
                  : "",
              ]
                .filter(
                  Boolean
                )
                .join(
                  " "
                );

              return (
                <button
                  key={
                    hotspot.label
                  }
                  type="button"
                  className={
                    className
                  }
                  style={{
                    left:
                      `${hotspot.xPercent}%`,
                    top:
                      `${hotspot.yPercent}%`,
                  }}
                  disabled={
                    hotspot.stateOnly
                  }
                  title={
                    hotspot.stateOnly
                      ? `${hotspot.label}; not a 23-command-joint calibration target`
                      : `Select ${hotspot.label}`
                  }
                  aria-label={
                    hotspot.stateOnly
                      ? `${hotspot.label}, state only`
                      : `Select ${hotspot.label}`
                  }
                  onClick={
                    () => {

                      if (
                        hotspot.jointName
                        ===
                        null
                      ) {
                        return;
                      }

                      onSelectJoint(
                        hotspot.jointName
                      );
                    }
                  }
                >
                  <span />
                </button>
              );
            },
          )
        }


        <div className="joint-cal-image-selected-chip">
          <span>
            SELECTED
          </span>

          <strong>
            {
              COMMAND_JOINTS.find(
                joint =>
                  joint.name
                  ===
                  selectedJoint
              )?.label
              ??
              selectedJoint
            }
          </strong>
        </div>

      </div>


      <div className="joint-cal-image-legend">

        <span>
          <i className="selected" />
          Selected
        </span>

        <span>
          <i className="progressed" />
          In progress
        </span>

        <span>
          <i className="verified" />
          Verified
        </span>

        <span>
          <i className="state-only" />
          State only
        </span>

      </div>


      <div className="joint-cal-image-group-progress">

        {
          GROUPS.map(
            group => {

              const state =
                groupProgress[
                  group.key
                ];

              const percent =
                state.total
                >
                0
                  ?
                  (
                    state.verified
                    /
                    state.total
                  )
                  *
                  100
                  :
                  0;

              return (
                <div
                  key={
                    group.key
                  }
                  className="joint-cal-image-group-row"
                >
                  <span>
                    {
                      group.label
                    }
                  </span>

                  <div>
                    <i
                      style={{
                        width:
                          `${percent}%`,
                      }}
                    />
                  </div>

                  <small>
                    {
                      state.verified
                    }
                    /
                    {
                      state.total
                    }
                  </small>
                </div>
              );
            },
          )
        }

      </div>

    </aside>
  );
}


const STEPS: CalibrationStepDefinition[] = [
  { key: "mapping", number: 1, title: "Motor Mapping", short: "MOTOR" },
  { key: "direction", number: 2, title: "Direction", short: "DIR" },
  { key: "zero", number: 3, title: "Mechanical Zero", short: "ZERO" },
  { key: "minimum", number: 4, title: "Minimum Limit", short: "MIN" },
  { key: "maximum", number: 5, title: "Maximum Limit", short: "MAX" },
  { key: "validation", number: 6, title: "Validation", short: "TEST" },
  { key: "verification", number: 7, title: "Verification", short: "VERIFY" },
];


function makeDraft(): JointCalibrationDraft {
  return {
    canInterface: "can0",
    motorId: "",
    mappingVerified: false,
    observedDeltaRad: null,
    direction: null,
    directionVerified: false,
    zeroOffsetRad: null,
    zeroVerified: false,
    mechanicalMinRad: null,
    mechanicalMaxRad: null,
    validationPassed: false,
    jointVerified: false,
  };
}


function initialDrafts(): Record<string, JointCalibrationDraft> {
  return Object.fromEntries(
    COMMAND_JOINTS.map(
      joint => [
        joint.name,
        makeDraft(),
      ],
    ),
  );
}


function canonicalJointName(value: string): string {
  return value.endsWith("_joint")
    ? value.slice(0, -6)
    : value;
}


function finiteNumber(value: unknown): number | null {
  return (
    typeof value === "number"
    &&
    Number.isFinite(value)
  )
    ? value
    : null;
}


function fixed(value: unknown, digits = 4): string {
  const number = finiteNumber(value);

  return number === null
    ? "—"
    : number.toFixed(digits);
}


function completedSteps(draft: JointCalibrationDraft): boolean[] {
  return [
    draft.mappingVerified,
    draft.directionVerified,
    draft.zeroVerified,
    draft.mechanicalMinRad !== null,
    draft.mechanicalMaxRad !== null,
    draft.validationPassed,
    draft.jointVerified,
  ];
}


function stepUnlocked(
  index: number,
  draft: JointCalibrationDraft,
): boolean {
  if (index === 0) {
    return true;
  }

  return completedSteps(draft)
    .slice(0, index)
    .every(Boolean);
}


function nextIncompleteStep(draft: JointCalibrationDraft): number {
  const index =
    completedSteps(draft)
      .findIndex(item => !item);

  return index < 0
    ? STEPS.length - 1
    : index;
}


function ProgressBar({
  value,
  label,
}: {
  value: number;
  label: string;
}) {
  const safeValue =
    Math.max(
      0,
      Math.min(
        100,
        value,
      ),
    );

  return (
    <div className="joint-cal-progress">
      <div className="joint-cal-progress-head">
        <span>{label}</span>

        <strong>
          {Math.round(safeValue)}%
        </strong>
      </div>

      <div className="joint-cal-progress-track">
        <div
          className="joint-cal-progress-value"
          style={{
            width: `${safeValue}%`,
          }}
        />
      </div>
    </div>
  );
}


export function JointCalibrationPrototype({
  telemetry,
  children,
}: {
  telemetry: Telemetry;
  children?: ReactNode;
}) {
  const [drafts, setDrafts] =
    useState<Record<string, JointCalibrationDraft>>(
      initialDrafts,
    );

  const [selectedJoint, setSelectedJoint] =
    useState(
      COMMAND_JOINTS[0].name,
    );

  const [activeStep, setActiveStep] =
    useState(0);

  const [mockMinCapture, setMockMinCapture] =
    useState(-1.0);

  const [mockMaxCapture, setMockMaxCapture] =
    useState(1.0);

  const selectedDefinition =
    COMMAND_JOINTS.find(
      joint =>
        joint.name === selectedJoint,
    )
    ??
    COMMAND_JOINTS[0];

  const draft =
    drafts[selectedDefinition.name];

  const telemetryJoint =
    telemetry.joints.find(
      joint =>
        canonicalJointName(joint.name)
        ===
        canonicalJointName(selectedDefinition.name),
    );

  const rawPositionRad =
    finiteNumber(telemetryJoint?.q)
    ??
    0;

  const qActual =
    finiteNumber(telemetryJoint?.q);

  const qDesired =
    finiteNumber(telemetryJoint?.q_des);

  const qError =
    (
      qActual !== null
      &&
      qDesired !== null
    )
      ? qDesired - qActual
      : null;

  const velocity =
    finiteNumber(telemetryJoint?.dq);

  const temperature =
    finiteNumber(telemetryJoint?.temperature);

  const stepFlags =
    completedSteps(draft);

  const completedCount =
    stepFlags.filter(Boolean).length;

  const selectedProgress =
    (
      completedCount
      /
      STEPS.length
    )
    *
    100;

  const verifiedJointCount =
    Object.values(drafts)
      .filter(
        value =>
          value.jointVerified,
      )
      .length;

  const wholeRobotProgress =
    (
      verifiedJointCount
      /
      COMMAND_JOINTS.length
    )
    *
    100;

  useEffect(
    () => {
      setActiveStep(
        nextIncompleteStep(draft),
      );
    },
    [
      selectedJoint,
    ],
  );

  const updateDraft = (
    patch: Partial<JointCalibrationDraft>,
  ) => {
    setDrafts(
      previous => ({
        ...previous,

        [selectedDefinition.name]: {
          ...previous[selectedDefinition.name],
          ...patch,
        },
      }),
    );
  };

  const advance = (
    fromIndex: number,
  ) => {
    setActiveStep(
      Math.min(
        STEPS.length - 1,
        fromIndex + 1,
      ),
    );
  };

  const resetSelectedJoint =
    () => {
      setDrafts(
        previous => ({
          ...previous,
          [selectedDefinition.name]:
            makeDraft(),
        }),
      );

      setActiveStep(0);
      setMockMinCapture(-1.0);
      setMockMaxCapture(1.0);
    };

  const groupProgress =
    useMemo(
      () => {
        return Object.fromEntries(
          GROUPS.map(
            group => {
              const names =
                COMMAND_JOINTS
                  .filter(
                    joint =>
                      joint.group === group.key,
                  )
                  .map(
                    joint =>
                      joint.name,
                  );

              const verified =
                names.filter(
                  name =>
                    drafts[name].jointVerified,
                ).length;

              return [
                group.key,
                {
                  verified,
                  total: names.length,
                },
              ];
            },
          ),
        ) as Record<
          CalibrationGroup,
          {
            verified: number;
            total: number;
          }
        >;
      },
      [
        drafts,
      ],
    );

  const renderStepContent =
    () => {
      switch (STEPS[activeStep].key) {
        case "mapping":
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 01 / 07
                </span>

                <h3>
                  Identify and map the actuator
                </h3>

                <p>
                  Bind the selected ROS joint to
                  one ENCOS actuator. This prototype
                  validates the Dashboard workflow
                  only and does not access CAN.
                </p>
              </div>

              <div className="joint-cal-form-grid">
                <label>
                  <span>CAN interface</span>

                  <select
                    value={draft.canInterface}
                    onChange={
                      event =>
                        updateDraft({
                          canInterface:
                            event.target.value === "can1"
                              ? "can1"
                              : "can0",
                        })
                    }
                  >
                    <option value="can0">
                      can0
                    </option>

                    <option value="can1">
                      can1
                    </option>
                  </select>
                </label>

                <label>
                  <span>Motor ID</span>

                  <input
                    value={draft.motorId}
                    placeholder="01"
                    inputMode="numeric"
                    onChange={
                      event =>
                        updateDraft({
                          motorId:
                            event.target.value,
                        })
                    }
                  />
                </label>
              </div>

              <div className="joint-cal-readout-row">
                <div>
                  <span>Raw position</span>
                  <strong>
                    {fixed(rawPositionRad, 6)} rad
                  </strong>
                </div>

                <div>
                  <span>Feedback</span>
                  <strong
                    className={
                      telemetryJoint
                        ? "is-good"
                        : "is-muted"
                    }
                  >
                    {
                      telemetryJoint
                        ? "LIVE"
                        : "NOT AVAILABLE"
                    }
                  </strong>
                </div>
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  draft.motorId.trim().length === 0
                }
                onClick={
                  () => {
                    updateDraft({
                      mappingVerified: true,
                    });

                    advance(0);
                  }
                }
              >
                VERIFY MOTOR MAPPING
              </button>
            </div>
          );

        case "direction":
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 02 / 07
                </span>

                <h3>
                  Verify positive joint direction
                </h3>

                <p>
                  The final hardware implementation
                  will use a small controlled positive
                  displacement. For now, choose the
                  simulated encoder response to verify
                  the decision logic.
                </p>
              </div>

              <div className="joint-cal-choice-row">
                <button
                  type="button"
                  className={
                    draft.observedDeltaRad !== null
                    &&
                    draft.observedDeltaRad > 0
                      ? "selected"
                      : ""
                  }
                  onClick={
                    () =>
                      updateDraft({
                        observedDeltaRad: +0.00175,
                      })
                  }
                >
                  Simulate + encoder delta
                </button>

                <button
                  type="button"
                  className={
                    draft.observedDeltaRad !== null
                    &&
                    draft.observedDeltaRad < 0
                      ? "selected"
                      : ""
                  }
                  onClick={
                    () =>
                      updateDraft({
                        observedDeltaRad: -0.00175,
                      })
                  }
                >
                  Simulate − encoder delta
                </button>
              </div>

              <div className="joint-cal-readout-row">
                <div>
                  <span>Observed Δ</span>
                  <strong>
                    {
                      draft.observedDeltaRad === null
                        ? "—"
                        :
                        `${
                          draft.observedDeltaRad >= 0
                            ? "+"
                            : ""
                        }${
                          fixed(
                            draft.observedDeltaRad,
                            5,
                          )
                        } rad`
                    }
                  </strong>
                </div>

                <div>
                  <span>Derived direction</span>
                  <strong>
                    {
                      draft.observedDeltaRad === null
                        ? "UNKNOWN"
                        :
                        draft.observedDeltaRad >= 0
                          ? "+1"
                          : "-1"
                    }
                  </strong>
                </div>
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  draft.observedDeltaRad === null
                }
                onClick={
                  () => {
                    const direction: 1 | -1 =
                      (
                        draft.observedDeltaRad
                        ??
                        0
                      )
                      >=
                      0
                        ? 1
                        : -1;

                    updateDraft({
                      direction,
                      directionVerified: true,
                    });

                    advance(1);
                  }
                }
              >
                CONFIRM DIRECTION
              </button>
            </div>
          );

        case "zero":
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 03 / 07
                </span>

                <h3>
                  Capture mechanical zero
                </h3>

                <p>
                  At the mechanical reference pose,
                  the Dashboard computes the ROS
                  zero offset using
                  q_ros = s·q_motor + b.
                </p>
              </div>

              <div className="joint-cal-zero-equation">
                <span>
                  q<sub>ROS</sub>
                </span>

                <b>=</b>

                <span>
                  s · q<sub>motor</sub> + b
                </span>
              </div>

              <div className="joint-cal-readout-row three">
                <div>
                  <span>Direction s</span>
                  <strong>
                    {draft.direction ?? "—"}
                  </strong>
                </div>

                <div>
                  <span>Raw q</span>
                  <strong>
                    {fixed(rawPositionRad, 6)}
                  </strong>
                </div>

                <div>
                  <span>Proposed b</span>
                  <strong>
                    {
                      draft.direction === null
                        ? "—"
                        :
                        fixed(
                          0
                          -
                          (
                            draft.direction
                            *
                            rawPositionRad
                          ),
                          6,
                        )
                    }
                  </strong>
                </div>
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  draft.direction === null
                }
                onClick={
                  () => {
                    if (
                      draft.direction === null
                    ) {
                      return;
                    }

                    updateDraft({
                      zeroOffsetRad:
                        0
                        -
                        (
                          draft.direction
                          *
                          rawPositionRad
                        ),
                      zeroVerified: true,
                    });

                    advance(2);
                  }
                }
              >
                CAPTURE ZERO
              </button>
            </div>
          );

        case "minimum":
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 04 / 07
                </span>

                <h3>
                  Capture minimum joint position
                </h3>

                <p>
                  This prototype uses a simulated
                  position field so we can confirm
                  the calibration workflow without
                  moving physical hardware.
                </p>
              </div>

              <label className="joint-cal-single-field">
                <span>Prototype capture position</span>

                <div>
                  <input
                    type="number"
                    step="0.01"
                    value={mockMinCapture}
                    onChange={
                      event =>
                        setMockMinCapture(
                          Number(
                            event.target.value,
                          ),
                        )
                    }
                  />

                  <em>rad</em>
                </div>
              </label>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  !Number.isFinite(mockMinCapture)
                }
                onClick={
                  () => {
                    updateDraft({
                      mechanicalMinRad:
                        mockMinCapture,
                    });

                    advance(3);
                  }
                }
              >
                CAPTURE MINIMUM
              </button>
            </div>
          );

        case "maximum":
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 05 / 07
                </span>

                <h3>
                  Capture maximum joint position
                </h3>

                <p>
                  The hardware stage will capture
                  the live calibrated joint position.
                  Here we validate range logic only.
                </p>
              </div>

              <label className="joint-cal-single-field">
                <span>Prototype capture position</span>

                <div>
                  <input
                    type="number"
                    step="0.01"
                    value={mockMaxCapture}
                    onChange={
                      event =>
                        setMockMaxCapture(
                          Number(
                            event.target.value,
                          ),
                        )
                    }
                  />

                  <em>rad</em>
                </div>
              </label>

              {
                draft.mechanicalMinRad !== null
                &&
                Number.isFinite(mockMaxCapture)
                &&
                mockMaxCapture <= draft.mechanicalMinRad
                &&
                (
                  <div className="joint-cal-inline-error">
                    Maximum must be greater than
                    the captured minimum.
                  </div>
                )
              }

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  !Number.isFinite(mockMaxCapture)
                  ||
                  draft.mechanicalMinRad === null
                  ||
                  mockMaxCapture <= draft.mechanicalMinRad
                }
                onClick={
                  () => {
                    updateDraft({
                      mechanicalMaxRad:
                        mockMaxCapture,
                    });

                    advance(4);
                  }
                }
              >
                CAPTURE MAXIMUM
              </button>
            </div>
          );

        case "validation": {
          const rangeValid =
            draft.mechanicalMinRad !== null
            &&
            draft.mechanicalMaxRad !== null
            &&
            draft.mechanicalMinRad
            <
            draft.mechanicalMaxRad;

          const checks = [
            {
              label: "Motor mapping",
              ok: draft.mappingVerified,
            },
            {
              label: "Direction",
              ok: draft.directionVerified,
            },
            {
              label: "Mechanical zero",
              ok: draft.zeroVerified,
            },
            {
              label: "Mechanical range",
              ok: rangeValid,
            },
          ];

          const ready =
            checks.every(
              item =>
                item.ok,
            );

          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 06 / 07
                </span>

                <h3>
                  Validate calibration logic
                </h3>

                <p>
                  This prototype validates the
                  captured relationship and range.
                  Real motion validation will be
                  connected later.
                </p>
              </div>

              <div className="joint-cal-check-list">
                {
                  checks.map(
                    item => (
                      <div
                        key={item.label}
                        className={
                          item.ok
                            ? "pass"
                            : ""
                        }
                      >
                        <span>
                          {item.ok ? "✓" : "○"}
                        </span>

                        <strong>
                          {item.label}
                        </strong>
                      </div>
                    ),
                  )
                }
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={!ready}
                onClick={
                  () => {
                    updateDraft({
                      validationPassed: true,
                    });

                    advance(5);
                  }
                }
              >
                RUN UI VALIDATION
              </button>
            </div>
          );
        }

        case "verification":
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 07 / 07
                </span>

                <h3>
                  Verify joint calibration
                </h3>

                <p>
                  Verification is intentionally
                  separate from measurement.
                  Saving values alone must not make
                  a joint qualified.
                </p>
              </div>

              <div className="joint-cal-verification-summary">
                <div>
                  <span>Motor mapping</span>
                  <strong>✓</strong>
                </div>

                <div>
                  <span>Direction</span>
                  <strong>✓</strong>
                </div>

                <div>
                  <span>Zero</span>
                  <strong>✓</strong>
                </div>

                <div>
                  <span>Limits</span>
                  <strong>✓</strong>
                </div>

                <div>
                  <span>Validation</span>
                  <strong>
                    {
                      draft.validationPassed
                        ? "✓"
                        : "○"
                    }
                  </strong>
                </div>
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={!draft.validationPassed}
                onClick={
                  () =>
                    updateDraft({
                      jointVerified: true,
                    })
                }
              >
                {
                  draft.jointVerified
                    ? "JOINT VERIFIED"
                    : "VERIFY JOINT"
                }
              </button>
            </div>
          );
      }
    };

  return (
    <div className="joint-calibration-prototype">

      <section className="joint-cal-prototype-banner">
        <div>
          <span className="joint-cal-kicker">
            DASHBOARD-FIRST PROTOTYPE
          </span>

          <strong>
            Motor calibration workflow
          </strong>
        </div>

        <p>
          UI logic only · simulated calibration
          decisions · no physical motor command
        </p>
      </section>


      <section className="joint-cal-global-progress">
        <div>
          <span>ROBOT CALIBRATION</span>

          <strong>
            {verifiedJointCount}
            {" / "}
            {COMMAND_JOINTS.length}
            {" joints"}
          </strong>
        </div>

        <div className="joint-cal-global-track">
          <div
            style={{
              width: `${wholeRobotProgress}%`,
            }}
          />
        </div>
      </section>


      <div className="joint-cal-main-grid">
        <RobotJointImageSelector
          selectedJoint={
            selectedDefinition.name
          }
          drafts={
            drafts
          }
          groupProgress={
            groupProgress
          }
          onSelectJoint={
            jointName => {

              const nextDraft =
                drafts[
                  jointName
                ];

              setSelectedJoint(
                jointName
              );

              setActiveStep(
                nextIncompleteStep(
                  nextDraft
                )
              );
            }
          }
        />


<main className="joint-cal-workspace">
          <header className="joint-cal-selected-header">
            <div>
              <span className="joint-cal-kicker">
                SELECTED JOINT
              </span>

              <h2>
                {selectedDefinition.label}
              </h2>

              <small>
                {selectedDefinition.name}
              </small>
            </div>

            <div className="joint-cal-selected-progress">
              <strong>
                {completedCount}
                {" / 7"}
              </strong>

              <span>
                calibration steps
              </span>
            </div>
          </header>

          <ProgressBar
            value={selectedProgress}
            label="Selected joint progress"
          />

          <div className="joint-cal-stepper">
            {
              STEPS.map(
                (
                  step,
                  index,
                ) => {
                  const done =
                    stepFlags[index];

                  const unlocked =
                    stepUnlocked(
                      index,
                      draft,
                    );

                  const active =
                    index === activeStep;

                  return (
                    <button
                      key={step.key}
                      type="button"
                      disabled={!unlocked}
                      className={
                        [
                          "joint-cal-step-button",
                          done ? "done" : "",
                          active ? "active" : "",
                          !unlocked ? "locked" : "",
                        ]
                          .filter(Boolean)
                          .join(" ")
                      }
                      onClick={
                        () =>
                          setActiveStep(index)
                      }
                    >
                      <span className="joint-cal-step-index">
                        {
                          done
                            ? "✓"
                            :
                            String(step.number)
                              .padStart(2, "0")
                        }
                      </span>

                      <span>
                        <small>{step.short}</small>
                        <strong>{step.title}</strong>
                      </span>
                    </button>
                  );
                },
              )
            }
          </div>

          <section className="joint-cal-current-step">
            {renderStepContent()}
          </section>

          <div className="joint-cal-workspace-footer">
            <button
              type="button"
              className="joint-cal-secondary-action"
              onClick={resetSelectedJoint}
            >
              RESET SELECTED JOINT
            </button>

            <span>
              Prototype data is held in browser
              memory only.
            </span>
          </div>
        </main>


        <aside className="joint-cal-live-panel">
          <div className="joint-cal-panel-title">
            <span className="joint-cal-kicker">
              LIVE DATA
            </span>

            <strong>
              Joint / motor
            </strong>
          </div>

          <div className="joint-cal-live-status">
            <span
              className={
                telemetryJoint
                  ? "online"
                  : ""
              }
            />

            <strong>
              {
                telemetryJoint
                  ? "TELEMETRY LIVE"
                  : "NO JOINT DATA"
              }
            </strong>
          </div>

          <div className="joint-cal-live-values">
            <div>
              <span>ROS q</span>
              <strong>{fixed(qActual, 4)}</strong>
              <small>rad</small>
            </div>

            <div>
              <span>q_des</span>
              <strong>{fixed(qDesired, 4)}</strong>
              <small>rad</small>
            </div>

            <div>
              <span>Error</span>
              <strong>{fixed(qError, 4)}</strong>
              <small>rad</small>
            </div>

            <div>
              <span>Velocity</span>
              <strong>{fixed(velocity, 4)}</strong>
              <small>rad/s</small>
            </div>

            <div>
              <span>Temperature</span>
              <strong>{fixed(temperature, 1)}</strong>
              <small>°C</small>
            </div>

            <div>
              <span>Raw position</span>
              <strong>{fixed(rawPositionRad, 4)}</strong>
              <small>prototype</small>
            </div>
          </div>

          <div className="joint-cal-motor-card">
            <div>
              <span>CAN</span>
              <strong>{draft.canInterface}</strong>
            </div>

            <div>
              <span>Motor ID</span>
              <strong>
                {draft.motorId || "—"}
              </strong>
            </div>

            <div>
              <span>Direction</span>
              <strong>
                {draft.direction ?? "—"}
              </strong>
            </div>

            <div>
              <span>Zero offset</span>
              <strong>
                {fixed(draft.zeroOffsetRad, 4)}
              </strong>
            </div>
          </div>

          <div className="joint-cal-limit-card">
            <span>MEASURED RANGE</span>

            <div>
              <strong>
                {
                  draft.mechanicalMinRad === null
                    ? "—"
                    :
                    fixed(
                      draft.mechanicalMinRad,
                      3,
                    )
                }
              </strong>

              <i />

              <strong>
                {
                  draft.mechanicalMaxRad === null
                    ? "—"
                    :
                    fixed(
                      draft.mechanicalMaxRad,
                      3,
                    )
                }
              </strong>
            </div>
          </div>

          {
            draft.jointVerified
            &&
            (
              <div className="joint-cal-verified-badge">
                <span>✓</span>

                <div>
                  <strong>
                    JOINT VERIFIED
                  </strong>

                  <small>
                    Dashboard prototype
                  </small>
                </div>
              </div>
            )
          }
        </aside>
      </div>


      {
        children
        &&
        (
          <details className="joint-cal-existing-tools">
            <summary>
              Existing calibration test bench / graph
            </summary>

            <div>
              {children}
            </div>
          </details>
        )
      }

    </div>
  );
}
