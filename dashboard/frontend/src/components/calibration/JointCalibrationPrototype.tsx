import {
  useMemo,
  useState,
  type ReactNode,
} from "react";

import type {
  Telemetry,
} from "../../types";

import {
  COMMAND_JOINTS,
  GROUP_LABELS,
  STEP_TITLES,
  canOpenStep,
  completedStepFlags,
  createAllCalibrationStates,
  createJointCalibrationState,
  phaseStepIndex,
  stateProgressPercent,
  validateStateInvariant,
  verifiedJointCount,
  type JointCalibrationState,
} from "./calibrationPrototypeMachine";

import {
  RobotJointImageSelectorV2,
} from "./RobotJointImageSelectorV2";

import "../../styles/pages/jointCalibrationPrototype.css";

import {
  CALIBRATION_CONTRACT_VERSION,
} from "./calibrationWorkflowContract";


function canonicalJointName(
  value: string,
): string {
  return value.endsWith("_joint")
    ? value.slice(0, -6)
    : value;
}


function finiteNumber(
  value: unknown,
): number | null {
  return (
    typeof value === "number"
    &&
    Number.isFinite(value)
  )
    ? value
    : null;
}


function fixed(
  value: unknown,
  digits = 4,
): string {
  const number =
    finiteNumber(value);

  return number === null
    ? "—"
    : number.toFixed(digits);
}


function phaseLabel(
  state: JointCalibrationState,
): string {
  switch (state.phase) {
    case "NOT_STARTED":
      return "NOT STARTED";

    case "MOTOR_MAPPING":
      return "MOTOR MAPPING";

    case "DIRECTION":
      return "DIRECTION";

    case "ZERO":
      return "MECHANICAL ZERO";

    case "MIN_LIMIT":
      return "MIN LIMIT";

    case "MAX_LIMIT":
      return "MAX LIMIT";

    case "VALIDATION":
      return "VALIDATION";

    case "READY_TO_VERIFY":
      return "READY TO VERIFY";

    case "VERIFIED":
      return "VERIFIED";

    case "ERROR":
      return "ERROR";
  }
}


function ProgressBar({
  value,
  label,
}: {
  value: number;
  label: string;
}) {
  const safe =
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
        <span>
          {label}
        </span>

        <strong>
          {Math.round(safe)}%
        </strong>
      </div>

      <div className="joint-cal-progress-track">
        <div
          className="joint-cal-progress-value"
          style={{
            width: `${safe}%`,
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
  const [
    states,
    setStates,
  ] =
    useState<
      Record<
        string,
        JointCalibrationState
      >
    >(
      createAllCalibrationStates,
    );

  const [
    selectedJoint,
    setSelectedJoint,
  ] =
    useState(
      COMMAND_JOINTS[0].name,
    );

  const [
    activeStep,
    setActiveStep,
  ] =
    useState(0);

  const [
    mockRawZero,
    setMockRawZero,
  ] =
    useState(0);

  const [
    mockMin,
    setMockMin,
  ] =
    useState(-1.0);

  const [
    mockMax,
    setMockMax,
  ] =
    useState(1.0);

  const [
    mockValidationError,
    setMockValidationError,
  ] =
    useState(0.004);

  const definition =
    COMMAND_JOINTS.find(
      joint =>
        joint.name
        ===
        selectedJoint,
    )
    ??
    COMMAND_JOINTS[0];

  const state =
    states[
      definition.name
    ];

  const telemetryJoint =
    telemetry.joints.find(
      joint =>
        canonicalJointName(
          joint.name,
        )
        ===
        canonicalJointName(
          definition.name,
        ),
    );

  const qActual =
    finiteNumber(
      telemetryJoint?.q,
    );

  const qDesired =
    finiteNumber(
      telemetryJoint?.q_des,
    );

  const qError =
    (
      qActual !== null
      &&
      qDesired !== null
    )
      ?
      qDesired - qActual
      :
      null;

  const velocity =
    finiteNumber(
      telemetryJoint?.dq,
    );

  const temperature =
    finiteNumber(
      telemetryJoint?.temperature,
    );

  const completeFlags =
    completedStepFlags(
      state,
    );

  const completedCount =
    completeFlags
      .filter(Boolean)
      .length;

  const jointProgress =
    stateProgressPercent(
      state,
    );

  const verifiedCount =
    verifiedJointCount(
      states,
    );

  const robotProgress =
    (
      verifiedCount
      /
      COMMAND_JOINTS.length
    )
    *
    100;

  const groupProgress =
    useMemo(
      () => {
        return Object.fromEntries(
          GROUP_LABELS.map(
            group => {
              const groupNames =
                COMMAND_JOINTS
                  .filter(
                    joint =>
                      joint.group
                      ===
                      group.key,
                  )
                  .map(
                    joint =>
                      joint.name,
                  );

              const verified =
                groupNames.filter(
                  name =>
                    states[name].verified,
                )
                  .length;

              return [
                group.key,
                {
                  verified,
                  total:
                    groupNames.length,
                },
              ];
            },
          ),
        );
      },
      [
        states,
      ],
    );

  const updateState = (
    updater:
      (
        current:
          JointCalibrationState,
      ) =>
        JointCalibrationState,
  ) => {
    setStates(
      previous => {
        const current =
          previous[
            definition.name
          ];

        const next =
          updater(current);

        const invariantError =
          validateStateInvariant(
            next,
          );

        return {
          ...previous,

          [definition.name]:
            invariantError
              ?
              {
                ...next,
                phase: "ERROR",
                error:
                  invariantError,
              }
              :
              {
                ...next,
                error: null,
              },
        };
      },
    );
  };

  const goToNextStep = (
    nextPhase:
      JointCalibrationState["phase"],
    nextIndex: number,
  ) => {
    updateState(
      current => ({
        ...current,
        phase:
          nextPhase,
      }),
    );

    setActiveStep(
      nextIndex,
    );
  };

  const selectJoint = (
    jointName: string,
  ) => {
    const nextState =
      states[
        jointName
      ];

    setSelectedJoint(
      jointName,
    );

    setActiveStep(
      phaseStepIndex(
        nextState.phase,
      ),
    );
  };

  const resetSelectedJoint =
    () => {
      setStates(
        previous => ({
          ...previous,

          [definition.name]:
            createJointCalibrationState(
              definition.name,
            ),
        }),
      );

      setActiveStep(0);
      setMockRawZero(0);
      setMockMin(-1.0);
      setMockMax(1.0);
      setMockValidationError(0.004);
  };

  const resetAll =
    () => {
      setStates(
        createAllCalibrationStates(),
      );

      setSelectedJoint(
        COMMAND_JOINTS[0].name,
      );

      setActiveStep(0);
      setMockRawZero(0);
      setMockMin(-1.0);
      setMockMax(1.0);
      setMockValidationError(0.004);
    };

  const renderCurrentStep =
    () => {
      switch (activeStep) {
        case 0:
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 01 / 07
                </span>

                <h3>
                  Verify motor mapping
                </h3>

                <p>
                  Select the CAN interface and motor ID.
                  This is prototype state only and does
                  not access physical CAN hardware.
                </p>
              </div>

              <div className="joint-cal-form-grid">
                <label>
                  <span>
                    CAN interface
                  </span>

                  <select
                    value={
                      state.motorMapping.canInterface
                      ??
                      ""
                    }
                    onChange={
                      event => {
                        const value =
                          event.target.value;

                        updateState(
                          current => ({
                            ...current,
                            phase:
                              "MOTOR_MAPPING",

                            motorMapping: {
                              ...current.motorMapping,

                              canInterface:
                                value === "can1"
                                  ? "can1"
                                  : value === "can0"
                                    ? "can0"
                                    : null,
                            },
                          }),
                        );
                      }
                    }
                  >
                    <option value="">
                      Select…
                    </option>

                    <option value="can0">
                      can0
                    </option>

                    <option value="can1">
                      can1
                    </option>
                  </select>
                </label>

                <label>
                  <span>
                    Motor ID
                  </span>

                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={
                      state.motorMapping.motorId
                      ??
                      ""
                    }
                    onChange={
                      event => {
                        const raw =
                          event.target.value;

                        const value =
                          raw === ""
                            ? null
                            : Number(raw);

                        updateState(
                          current => ({
                            ...current,
                            phase:
                              "MOTOR_MAPPING",

                            motorMapping: {
                              ...current.motorMapping,

                              motorId:
                                value !== null
                                &&
                                Number.isInteger(value)
                                &&
                                value >= 0
                                  ? value
                                  : null,
                            },
                          }),
                        );
                      }
                    }
                  />
                </label>
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  state.motorMapping.canInterface
                  ===
                  null
                  ||
                  state.motorMapping.motorId
                  ===
                  null
                }
                onClick={
                  () => {
                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "DIRECTION",

                        motorMapping: {
                          ...current.motorMapping,
                          verified: true,
                        },
                      }),
                    );

                    setActiveStep(1);
                  }
                }
              >
                VERIFY MOTOR MAPPING
              </button>
            </div>
          );

        case 1:
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 02 / 07
                </span>

                <h3>
                  Verify positive direction
                </h3>

                <p>
                  Simulate the encoder delta produced
                  by a future small positive ROS-space
                  test motion. No motor command is sent.
                </p>
              </div>

              <div className="joint-cal-choice-row">
                <button
                  type="button"
                  className={
                    state.direction.observedDeltaRad
                    !==
                    null
                    &&
                    state.direction.observedDeltaRad
                    >
                    0
                      ?
                      "selected"
                      :
                      ""
                  }
                  onClick={
                    () => {
                      updateState(
                        current => ({
                          ...current,
                          phase:
                            "DIRECTION",

                          direction: {
                            ...current.direction,
                            observedDeltaRad:
                              0.00175,
                            sign:
                              1,
                            verified:
                              false,
                          },
                        }),
                      );
                    }
                  }
                >
                  Simulate + encoder delta
                </button>

                <button
                  type="button"
                  className={
                    state.direction.observedDeltaRad
                    !==
                    null
                    &&
                    state.direction.observedDeltaRad
                    <
                    0
                      ?
                      "selected"
                      :
                      ""
                  }
                  onClick={
                    () => {
                      updateState(
                        current => ({
                          ...current,
                          phase:
                            "DIRECTION",

                          direction: {
                            ...current.direction,
                            observedDeltaRad:
                              -0.00175,
                            sign:
                              -1,
                            verified:
                              false,
                          },
                        }),
                      );
                    }
                  }
                >
                  Simulate − encoder delta
                </button>
              </div>

              <div className="joint-cal-readout-row">
                <div>
                  <span>
                    Observed delta
                  </span>

                  <strong>
                    {
                      state.direction.observedDeltaRad
                      ===
                      null
                        ?
                        "—"
                        :
                        `${
                          state.direction.observedDeltaRad
                          >=
                          0
                            ?
                            "+"
                            :
                            ""
                        }${
                          fixed(
                            state.direction.observedDeltaRad,
                            5,
                          )
                        } rad`
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Derived direction
                  </span>

                  <strong>
                    {
                      state.direction.sign
                      ===
                      null
                        ?
                        "UNKNOWN"
                        :
                        state.direction.sign
                    }
                  </strong>
                </div>
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  state.direction.sign
                  ===
                  null
                }
                onClick={
                  () => {
                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "ZERO",

                        direction: {
                          ...current.direction,
                          verified:
                            true,
                        },
                      }),
                    );

                    setActiveStep(2);
                  }
                }
              >
                CONFIRM DIRECTION
              </button>
            </div>
          );

        case 2:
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
                  Prototype the zero transform:
                  q_ros = s·q_motor + b.
                </p>
              </div>

              <label className="joint-cal-single-field">
                <span>
                  Simulated raw motor position
                </span>

                <div>
                  <input
                    type="number"
                    step="0.001"
                    value={
                      mockRawZero
                    }
                    onChange={
                      event =>
                        setMockRawZero(
                          Number(
                            event.target.value,
                          ),
                        )
                    }
                  />

                  <em>
                    rad
                  </em>
                </div>
              </label>

              <div className="joint-cal-readout-row">
                <div>
                  <span>
                    Direction s
                  </span>

                  <strong>
                    {
                      state.direction.sign
                      ??
                      "—"
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Proposed offset b
                  </span>

                  <strong>
                    {
                      state.direction.sign
                      ===
                      null
                        ?
                        "—"
                        :
                        fixed(
                          -(
                            state.direction.sign
                            *
                            mockRawZero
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
                  state.direction.sign
                  ===
                  null
                  ||
                  !Number.isFinite(
                    mockRawZero,
                  )
                }
                onClick={
                  () => {
                    const sign =
                      state.direction.sign;

                    if (
                      sign
                      ===
                      null
                    ) {
                      return;
                    }

                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "MIN_LIMIT",

                        zero: {
                          rawPositionRad:
                            mockRawZero,

                          offsetRad:
                            -(
                              sign
                              *
                              mockRawZero
                            ),

                          verified:
                            true,
                        },
                      }),
                    );

                    setActiveStep(3);
                  }
                }
              >
                CAPTURE ZERO
              </button>
            </div>
          );

        case 3:
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 04 / 07
                </span>

                <h3>
                  Capture minimum limit
                </h3>

                <p>
                  Enter a simulated measured minimum.
                  Physical limit discovery is not
                  performed in this Dashboard phase.
                </p>
              </div>

              <label className="joint-cal-single-field">
                <span>
                  Simulated mechanical minimum
                </span>

                <div>
                  <input
                    type="number"
                    step="0.01"
                    value={
                      mockMin
                    }
                    onChange={
                      event =>
                        setMockMin(
                          Number(
                            event.target.value,
                          ),
                        )
                    }
                  />

                  <em>
                    rad
                  </em>
                </div>
              </label>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  !Number.isFinite(
                    mockMin,
                  )
                }
                onClick={
                  () => {
                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "MAX_LIMIT",

                        limits: {
                          ...current.limits,

                          mechanicalMinRad:
                            mockMin,

                          operatingMinRad:
                            mockMin
                            +
                            0.05,

                          minVerified:
                            true,
                        },
                      }),
                    );

                    setActiveStep(4);
                  }
                }
              >
                CAPTURE MINIMUM
              </button>
            </div>
          );

        case 4:
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 05 / 07
                </span>

                <h3>
                  Capture maximum limit
                </h3>

                <p>
                  The prototype enforces
                  mechanical minimum &lt; maximum.
                </p>
              </div>

              <label className="joint-cal-single-field">
                <span>
                  Simulated mechanical maximum
                </span>

                <div>
                  <input
                    type="number"
                    step="0.01"
                    value={
                      mockMax
                    }
                    onChange={
                      event =>
                        setMockMax(
                          Number(
                            event.target.value,
                          ),
                        )
                    }
                  />

                  <em>
                    rad
                  </em>
                </div>
              </label>

              {
                state.limits.mechanicalMinRad
                !==
                null
                &&
                mockMax
                <=
                state.limits.mechanicalMinRad
                &&
                (
                  <div className="joint-cal-inline-error">
                    Maximum must be greater than minimum.
                  </div>
                )
              }

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  !Number.isFinite(
                    mockMax,
                  )
                  ||
                  state.limits.mechanicalMinRad
                  ===
                  null
                  ||
                  mockMax
                  <=
                  state.limits.mechanicalMinRad
                }
                onClick={
                  () => {
                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "VALIDATION",

                        limits: {
                          ...current.limits,

                          mechanicalMaxRad:
                            mockMax,

                          operatingMaxRad:
                            mockMax
                            -
                            0.05,

                          maxVerified:
                            true,
                        },
                      }),
                    );

                    setActiveStep(5);
                  }
                }
              >
                CAPTURE MAXIMUM
              </button>
            </div>
          );

        case 5:
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 06 / 07
                </span>

                <h3>
                  Run simulated validation
                </h3>

                <p>
                  Validate the complete captured
                  relationship before verification.
                </p>
              </div>

              <div className="joint-cal-validation-grid">
                <div>
                  <span>
                    Mapping
                  </span>

                  <strong>
                    {
                      state.motorMapping.verified
                        ?
                        "PASS"
                        :
                        "WAIT"
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Direction
                  </span>

                  <strong>
                    {
                      state.direction.verified
                        ?
                        "PASS"
                        :
                        "WAIT"
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Zero
                  </span>

                  <strong>
                    {
                      state.zero.verified
                        ?
                        "PASS"
                        :
                        "WAIT"
                    }
                  </strong>
                </div>

                <div>
                  <span>
                    Limits
                  </span>

                  <strong>
                    {
                      state.limits.minVerified
                      &&
                      state.limits.maxVerified
                        ?
                        "PASS"
                        :
                        "WAIT"
                    }
                  </strong>
                </div>
              </div>

              <label className="joint-cal-single-field">
                <span>
                  Simulated maximum tracking error
                </span>

                <div>
                  <input
                    type="number"
                    step="0.001"
                    min="0"
                    value={
                      mockValidationError
                    }
                    onChange={
                      event =>
                        setMockValidationError(
                          Number(
                            event.target.value,
                          ),
                        )
                    }
                  />

                  <em>
                    rad
                  </em>
                </div>
              </label>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  !state.motorMapping.verified
                  ||
                  !state.direction.verified
                  ||
                  !state.zero.verified
                  ||
                  !state.limits.minVerified
                  ||
                  !state.limits.maxVerified
                  ||
                  !Number.isFinite(
                    mockValidationError,
                  )
                  ||
                  mockValidationError
                  <
                  0
                }
                onClick={
                  () => {
                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "READY_TO_VERIFY",

                        validation: {
                          passed:
                            true,

                          maxErrorRad:
                            mockValidationError,
                        },
                      }),
                    );

                    setActiveStep(6);
                  }
                }
              >
                RUN SIMULATED VALIDATION
              </button>
            </div>
          );

        case 6:
          return (
            <div className="joint-cal-step-content">
              <div className="joint-cal-step-copy">
                <span className="joint-cal-kicker">
                  STEP 07 / 07
                </span>

                <h3>
                  Verify joint
                </h3>

                <p>
                  Verification is a separate operator
                  action. Capturing data alone does
                  not qualify a joint.
                </p>
              </div>

              <div className="joint-cal-verification-summary">
                {
                  [
                    ["Mapping", state.motorMapping.verified],
                    ["Direction", state.direction.verified],
                    ["Zero", state.zero.verified],
                    ["Minimum", state.limits.minVerified],
                    ["Maximum", state.limits.maxVerified],
                    ["Validation", state.validation.passed],
                  ]
                    .map(
                      (
                        [
                          label,
                          ok,
                        ],
                      ) => (
                        <div
                          key={
                            String(label)
                          }
                        >
                          <span>
                            {label}
                          </span>

                          <strong>
                            {
                              ok
                                ?
                                "✓"
                                :
                                "○"
                            }
                          </strong>
                        </div>
                      ),
                    )
                }
              </div>

              <button
                type="button"
                className="joint-cal-primary-action"
                disabled={
                  !state.validation.passed
                }
                onClick={
                  () => {
                    updateState(
                      current => ({
                        ...current,
                        phase:
                          "VERIFIED",
                        verified:
                          true,
                      }),
                    );
                  }
                }
              >
                {
                  state.verified
                    ?
                    "JOINT VERIFIED"
                    :
                    "VERIFY JOINT"
                }
              </button>
            </div>
          );

        default:
          return null;
      }
    };

  return (
    <div className="joint-calibration-prototype">

      <section className="joint-cal-prototype-banner">
        <div>
          <span className="joint-cal-kicker">
            MOCK CALIBRATION STATE MACHINE
          </span>

          <strong>
            Workflow logic prototype
          </strong>
        </div>

        <p>
          {CALIBRATION_CONTRACT_VERSION}{" · Browser-local state · no physical motor output"}
        </p>
      </section>


      <section className="joint-cal-global-progress">
        <div>
          <span>
            ROBOT CALIBRATION
          </span>

          <strong>
            {verifiedCount}
            {" / "}
            {COMMAND_JOINTS.length}
            {" joints"}
          </strong>
        </div>

        <div className="joint-cal-global-track">
          <div
            style={{
              width:
                `${robotProgress}%`,
            }}
          />
        </div>
      </section>


      <section className="joint-cal-group-summary">
        {
          GROUP_LABELS.map(
            group => {
              const progress =
                groupProgress[
                  group.key
                ] as
                  {
                    verified: number;
                    total: number;
                  };

              return (
                <div
                  key={
                    group.key
                  }
                >
                  <span>
                    {group.label}
                  </span>

                  <div>
                    <i
                      style={{
                        width:
                          `${
                            progress.total
                            >
                            0
                              ?
                              (
                                progress.verified
                                /
                                progress.total
                              )
                              *
                              100
                              :
                              0
                          }%`,
                      }}
                    />
                  </div>

                  <small>
                    {progress.verified}
                    /
                    {progress.total}
                  </small>
                </div>
              );
            },
          )
        }
      </section>


      <div className="joint-cal-main-grid">

        <RobotJointImageSelectorV2
          selectedJoint={
            definition.name
          }
          drafts={
            states
          }
          onSelectJoint={
            selectJoint
          }
        />


        <main className="joint-cal-workspace">

          <header className="joint-cal-selected-header">
            <div>
              <span className="joint-cal-kicker">
                SELECTED JOINT
              </span>

              <h2>
                {
                  definition.label
                }
              </h2>

              <small>
                {
                  definition.name
                }
              </small>
            </div>

            <div className="joint-cal-selected-progress">
              <strong>
                {completedCount}
                {" / 7"}
              </strong>

              <span>
                {
                  phaseLabel(
                    state,
                  )
                }
              </span>
            </div>
          </header>


          <ProgressBar
            value={
              jointProgress
            }
            label="Selected joint progress"
          />


          <div className="joint-cal-stepper">
            {
              STEP_TITLES.map(
                (
                  title,
                  index,
                ) => {
                  const done =
                    completeFlags[
                      index
                    ];

                  const unlocked =
                    canOpenStep(
                      state,
                      index,
                    );

                  const active =
                    activeStep
                    ===
                    index;

                  return (
                    <button
                      key={
                        title
                      }
                      type="button"
                      disabled={
                        !unlocked
                      }
                      className={
                        [
                          "joint-cal-step-button",
                          done
                            ?
                            "done"
                            :
                            "",
                          active
                            ?
                            "active"
                            :
                            "",
                          !unlocked
                            ?
                            "locked"
                            :
                            "",
                        ]
                          .filter(Boolean)
                          .join(" ")
                      }
                      onClick={
                        () => {
                          if (
                            unlocked
                          ) {
                            setActiveStep(
                              index,
                            );
                          }
                        }
                      }
                    >
                      <span className="joint-cal-step-index">
                        {
                          done
                            ?
                            "✓"
                            :
                            String(
                              index + 1,
                            )
                              .padStart(
                                2,
                                "0",
                              )
                        }
                      </span>

                      <span>
                        <small>
                          STEP
                        </small>

                        <strong>
                          {title}
                        </strong>
                      </span>
                    </button>
                  );
                },
              )
            }
          </div>


          {
            state.error
            &&
            (
              <div className="joint-cal-machine-error">
                <strong>
                  STATE ERROR
                </strong>

                <span>
                  {
                    state.error
                  }
                </span>
              </div>
            )
          }


          <section className="joint-cal-current-step">
            {
              renderCurrentStep()
            }
          </section>


          <footer className="joint-cal-workspace-footer">
            <button
              type="button"
              className="joint-cal-secondary-action"
              onClick={
                resetSelectedJoint
              }
            >
              RESET SELECTED JOINT
            </button>

            <button
              type="button"
              className="joint-cal-secondary-action"
              onClick={
                resetAll
              }
            >
              RESET PROTOTYPE SESSION
            </button>
          </footer>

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
                  ?
                  "online"
                  :
                  ""
              }
            />

            <strong>
              {
                telemetryJoint
                  ?
                  "TELEMETRY LIVE"
                  :
                  "NO JOINT DATA"
              }
            </strong>
          </div>


          <div className="joint-cal-live-values">

            <div>
              <span>
                ROS q
              </span>

              <strong>
                {
                  fixed(
                    qActual,
                    4,
                  )
                }
              </strong>

              <small>
                rad
              </small>
            </div>

            <div>
              <span>
                q_des
              </span>

              <strong>
                {
                  fixed(
                    qDesired,
                    4,
                  )
                }
              </strong>

              <small>
                rad
              </small>
            </div>

            <div>
              <span>
                Error
              </span>

              <strong>
                {
                  fixed(
                    qError,
                    4,
                  )
                }
              </strong>

              <small>
                rad
              </small>
            </div>

            <div>
              <span>
                Velocity
              </span>

              <strong>
                {
                  fixed(
                    velocity,
                    4,
                  )
                }
              </strong>

              <small>
                rad/s
              </small>
            </div>

            <div>
              <span>
                Temperature
              </span>

              <strong>
                {
                  fixed(
                    temperature,
                    1,
                  )
                }
              </strong>

              <small>
                °C
              </small>
            </div>

            <div>
              <span>
                Phase
              </span>

              <strong>
                {
                  phaseLabel(
                    state,
                  )
                }
              </strong>

              <small>
                prototype
              </small>
            </div>

          </div>


          <div className="joint-cal-motor-card">
            <div>
              <span>
                CAN
              </span>

              <strong>
                {
                  state.motorMapping.canInterface
                  ??
                  "—"
                }
              </strong>
            </div>

            <div>
              <span>
                Motor ID
              </span>

              <strong>
                {
                  state.motorMapping.motorId
                  ??
                  "—"
                }
              </strong>
            </div>

            <div>
              <span>
                Direction
              </span>

              <strong>
                {
                  state.direction.sign
                  ??
                  "—"
                }
              </strong>
            </div>

            <div>
              <span>
                Zero offset
              </span>

              <strong>
                {
                  fixed(
                    state.zero.offsetRad,
                    4,
                  )
                }
              </strong>
            </div>
          </div>


          <div className="joint-cal-limit-card">
            <span>
              MECHANICAL RANGE
            </span>

            <div>
              <strong>
                {
                  fixed(
                    state.limits.mechanicalMinRad,
                    3,
                  )
                }
              </strong>

              <i />

              <strong>
                {
                  fixed(
                    state.limits.mechanicalMaxRad,
                    3,
                  )
                }
              </strong>
            </div>
          </div>


          <div className="joint-cal-limit-card">
            <span>
              OPERATING RANGE
            </span>

            <div>
              <strong>
                {
                  fixed(
                    state.limits.operatingMinRad,
                    3,
                  )
                }
              </strong>

              <i />

              <strong>
                {
                  fixed(
                    state.limits.operatingMaxRad,
                    3,
                  )
                }
              </strong>
            </div>
          </div>


          {
            state.validation.passed
            &&
            (
              <div className="joint-cal-validation-pass">
                <span>
                  VALIDATION PASS
                </span>

                <strong>
                  max error{" "}
                  {
                    fixed(
                      state.validation.maxErrorRad,
                      4,
                    )
                  }
                  {" rad"}
                </strong>
              </div>
            )
          }


          {
            state.verified
            &&
            (
              <div className="joint-cal-verified-badge">
                <span>
                  ✓
                </span>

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
