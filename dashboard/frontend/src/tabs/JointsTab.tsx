import {
  useMemo,
  useState,
} from "react";

import type {
  CSSProperties,
} from "react";

import type {
  Telemetry,
} from "../types";

import "../styles/pages/jointsPremium.css";


type JointTelemetry =
  Telemetry["joints"][number];


type MotorGroup =
  | "All Motors"
  | "Left Leg"
  | "Right Leg"
  | "Left Arm"
  | "Right Arm"
  | "Torso / Neck";


type SpecificMotorGroup =
  Exclude<
    MotorGroup,
    "All Motors"
  >;


type MotorDefinition = {
  id: number;
  joint: string;
  group: SpecificMotorGroup;
};


type MotorRow = {
  motor: MotorDefinition;
  joint?: JointTelemetry;
  online: boolean;
  q?: number;
  qDes?: number;
  error?: number;
  dq?: number;
  torque?: number;
  temperature?: number;
};


const MOTORS: MotorDefinition[] = [
  {
    id: 1,
    joint: "left_hip_yaw_joint",
    group: "Left Leg",
  },
  {
    id: 2,
    joint: "left_hip_roll_joint",
    group: "Left Leg",
  },
  {
    id: 3,
    joint: "left_hip_pitch_joint",
    group: "Left Leg",
  },
  {
    id: 4,
    joint: "left_knee_joint",
    group: "Left Leg",
  },
  {
    id: 5,
    joint: "left_ankle_pitch_joint",
    group: "Left Leg",
  },
  {
    id: 6,
    joint: "left_ankle_roll_joint",
    group: "Left Leg",
  },

  {
    id: 7,
    joint: "right_hip_yaw_joint",
    group: "Right Leg",
  },
  {
    id: 8,
    joint: "right_hip_roll_joint",
    group: "Right Leg",
  },
  {
    id: 9,
    joint: "right_hip_pitch_joint",
    group: "Right Leg",
  },
  {
    id: 10,
    joint: "right_knee_joint",
    group: "Right Leg",
  },
  {
    id: 11,
    joint: "right_ankle_pitch_joint",
    group: "Right Leg",
  },
  {
    id: 12,
    joint: "right_ankle_roll_joint",
    group: "Right Leg",
  },

  {
    id: 13,
    joint: "left_shoulder_pitch_joint",
    group: "Left Arm",
  },
  {
    id: 14,
    joint: "left_shoulder_roll_joint",
    group: "Left Arm",
  },
  {
    id: 15,
    joint: "left_shoulder_yaw_joint",
    group: "Left Arm",
  },
  {
    id: 16,
    joint: "left_elbow_joint",
    group: "Left Arm",
  },

  {
    id: 17,
    joint: "right_shoulder_pitch_joint",
    group: "Right Arm",
  },
  {
    id: 18,
    joint: "right_shoulder_roll_joint",
    group: "Right Arm",
  },
  {
    id: 19,
    joint: "right_shoulder_yaw_joint",
    group: "Right Arm",
  },
  {
    id: 20,
    joint: "right_elbow_joint",
    group: "Right Arm",
  },

  {
    id: 21,
    joint: "neck_yaw_joint",
    group: "Torso / Neck",
  },
  {
    id: 22,
    joint: "neck_pitch_joint",
    group: "Torso / Neck",
  },
  {
    id: 23,
    joint: "waist_yaw_joint",
    group: "Torso / Neck",
  },
];


const GROUPS: MotorGroup[] = [
  "All Motors",
  "Left Leg",
  "Right Leg",
  "Left Arm",
  "Right Arm",
  "Torso / Neck",
];


function normalizeJointName(
  name: string,
): string {

  return name.endsWith(
    "_joint",
  )
    ? name.slice(
        0,
        -6,
      )
    : name;
}


function finite(
  value: unknown,
): value is number {

  return (
    typeof value ===
      "number"
    &&
    Number.isFinite(
      value,
    )
  );
}


function numberText(
  value: unknown,
  digits = 3,
): string {

  return finite(
    value,
  )
    ? value.toFixed(
        digits,
      )
    : "--";
}


function motorOnline(
  joint?: JointTelemetry,
): boolean {

  if (!joint) {
    return false;
  }

  return (
    finite(
      joint.q,
    )
    &&
    finite(
      joint.dq,
    )
  );
}


function measuredTorque(
  joint?: JointTelemetry,
): number | undefined {

  if (!joint) {
    return undefined;
  }

  if (
    "tau_measured" in joint
    &&
    finite(
      joint.tau_measured,
    )
  ) {

    return joint.tau_measured;
  }

  if (
    finite(
      joint.tau_cmd,
    )
  ) {

    return joint.tau_cmd;
  }

  return undefined;
}


function groupToken(
  group: SpecificMotorGroup,
): string {

  return group
    .toLowerCase()
    .replaceAll(
      " / ",
      "-",
    )
    .replaceAll(
      " ",
      "-",
    );
}


function clampPercent(
  value: number,
): number {

  return Math.max(
    0,
    Math.min(
      100,
      value,
    ),
  );
}


function meterStyle(
  percent: number,
): CSSProperties {

  return {
    "--joint-meter":
      `${clampPercent(percent)}%`,
  } as CSSProperties;
}


export function JointsTab({
  t,
}: {
  t: Telemetry;
}) {

  const [
    group,
    setGroup,
  ] =
    useState<MotorGroup>(
      "All Motors",
    );


  const [
    selectedMotorId,
    setSelectedMotorId,
  ] =
    useState<number | null>(
      null,
    );


  const telemetryByName =
    useMemo(
      () => {

        const map =
          new Map<
            string,
            JointTelemetry
          >();


        for (
          const joint
          of t.joints
        ) {

          map.set(
            normalizeJointName(
              joint.name,
            ),
            joint,
          );
        }


        return map;
      },
      [
        t.joints,
      ],
    );


  const allRows =
    useMemo<
      MotorRow[]
    >(
      () => {

        return MOTORS.map(
          motor => {

            const joint =
              telemetryByName.get(
                normalizeJointName(
                  motor.joint,
                ),
              );


            const q =
              finite(
                joint?.q,
              )
                ? joint?.q
                : undefined;


            const qDes =
              finite(
                joint?.q_des,
              )
                ? joint?.q_des
                : undefined;


            const error =
              finite(
                q,
              )
              &&
              finite(
                qDes,
              )
                ? qDes - q
                : undefined;


            const dq =
              finite(
                joint?.dq,
              )
                ? joint?.dq
                : undefined;


            const temperature =
              finite(
                joint?.temperature,
              )
                ? joint?.temperature
                : undefined;


            return {
              motor,
              joint,
              online:
                motorOnline(
                  joint,
                ),
              q,
              qDes,
              error,
              dq,
              torque:
                measuredTorque(
                  joint,
                ),
              temperature,
            };
          },
        );
      },
      [
        telemetryByName,
      ],
    );


  const visibleRows =
    useMemo(
      () => {

        if (
          group ===
          "All Motors"
        ) {

          return allRows;
        }


        return allRows.filter(
          row =>
            row.motor.group
            ===
            group,
        );
      },
      [
        allRows,
        group,
      ],
    );


  const onlineCount =
    allRows.filter(
      row =>
        row.online,
    ).length;


  const offlineCount =
    MOTORS.length
    -
    onlineCount;


  const visibleOnlineCount =
    visibleRows.filter(
      row =>
        row.online,
    ).length;


  const peakTemperature =
    useMemo(
      () => {

        const values =
          allRows
            .map(
              row =>
                row.temperature,
            )
            .filter(
              finite,
            );


        if (
          values.length ===
          0
        ) {

          return undefined;
        }


        return Math.max(
          ...values,
        );
      },
      [
        allRows,
      ],
    );


  const maxAbsError =
    useMemo(
      () => {

        const values =
          allRows
            .map(
              row =>
                row.error,
            )
            .filter(
              finite,
            )
            .map(
              value =>
                Math.abs(
                  value,
                ),
            );


        if (
          values.length ===
          0
        ) {

          return undefined;
        }


        return Math.max(
          ...values,
        );
      },
      [
        allRows,
      ],
    );


  const visibleMaxAbsError =
    useMemo(
      () => {

        const values =
          visibleRows
            .map(
              row =>
                row.error,
            )
            .filter(
              finite,
            )
            .map(
              value =>
                Math.abs(
                  value,
                ),
            );


        return Math.max(
          0,
          ...values,
        );
      },
      [
        visibleRows,
      ],
    );


  const visibleMaxAbsTorque =
    useMemo(
      () => {

        const values =
          visibleRows
            .map(
              row =>
                row.torque,
            )
            .filter(
              finite,
            )
            .map(
              value =>
                Math.abs(
                  value,
                ),
            );


        return Math.max(
          0,
          ...values,
        );
      },
      [
        visibleRows,
      ],
    );


  const selectedRow =
    selectedMotorId ===
      null
      ? undefined
      : allRows.find(
          row =>
            row.motor.id
            ===
            selectedMotorId,
        );


  const overallState =
    onlineCount ===
      MOTORS.length
      ? "ONLINE"
      :
      onlineCount === 0
        ? "OFFLINE"
        : "PARTIAL";


  const overallClass =
    overallState ===
      "ONLINE"
      ? "is-good"
      :
      overallState ===
        "PARTIAL"
        ? "is-warn"
        : "is-offline";


  return (
    <div className="joints-premium-page">

      <section className="joints-premium-hero">

        <div className="joints-premium-hero-copy">

          <div className="joints-premium-eyebrow">
            ENCOS POSITION FEEDBACK
          </div>

          <div className="joints-premium-title-row">

            <div>
              <h2>
                Joint System
              </h2>

              <p>
                23 command joints · live position,
                velocity, torque and temperature telemetry
              </p>
            </div>

            <div
              className={
                `joints-premium-overall ${overallClass}`
              }
            >
              <span
                className="joints-premium-status-dot"
                aria-hidden="true"
              />

              <strong>
                {onlineCount}
                /
                {MOTORS.length}
              </strong>

              <span>
                {overallState}
              </span>
            </div>
          </div>

        </div>


        <div className="joints-premium-summary-grid">

          <div className="joints-premium-summary-card is-cyan">
            <span>
              ENCOS Motors
            </span>

            <strong>
              {MOTORS.length}
            </strong>

            <small>
              command joints
            </small>
          </div>


          <div className="joints-premium-summary-card is-green">
            <span>
              Feedback Online
            </span>

            <strong>
              {onlineCount}
            </strong>

            <small>
              finite q + dq
            </small>
          </div>


          <div
            className={
              `joints-premium-summary-card ${
                offlineCount > 0
                  ? "is-amber"
                  : "is-green"
              }`
            }
          >
            <span>
              Feedback Offline
            </span>

            <strong>
              {offlineCount}
            </strong>

            <small>
              no valid feedback
            </small>
          </div>


          <div className="joints-premium-summary-card is-blue">
            <span>
              Peak Temperature
            </span>

            <strong>
              {numberText(
                peakTemperature,
                1,
              )}
              {finite(
                peakTemperature,
              )
                ? "°C"
                : ""}
            </strong>

            <small>
              observed telemetry
            </small>
          </div>


          <div className="joints-premium-summary-card is-violet">
            <span>
              Max |q Error|
            </span>

            <strong>
              {numberText(
                maxAbsError,
                3,
              )}
            </strong>

            <small>
              rad
            </small>
          </div>

        </div>

      </section>


      <section className="joints-premium-toolbar">

        <div className="joints-premium-toolbar-title">

          <span className="joints-premium-toolbar-kicker">
            MOTOR GROUP
          </span>

          <strong>
            {group}
          </strong>

          <span>
            {visibleOnlineCount}
            /
            {visibleRows.length}
            {" "}online
          </span>

        </div>


        <div
          className="joints-premium-tabs"
          role="tablist"
          aria-label="Motor group"
        >

          {GROUPS.map(
            item => {

              const rows =
                item ===
                  "All Motors"
                  ? allRows
                  : allRows.filter(
                      row =>
                        row.motor.group
                        ===
                        item,
                    );


              const count =
                rows.length;


              const online =
                rows.filter(
                  row =>
                    row.online,
                ).length;


              return (
                <button
                  key={item}
                  type="button"
                  role="tab"
                  aria-selected={
                    group ===
                    item
                  }
                  className={
                    group ===
                      item
                      ? "active"
                      : ""
                  }
                  onClick={
                    () =>
                      setGroup(
                        item,
                      )
                  }
                >
                  <span>
                    {item}
                  </span>

                  <small>
                    {online}/{count}
                  </small>
                </button>
              );
            },
          )}

        </div>

      </section>


      <section className="joints-premium-table-card">

        <div className="joints-premium-table-head">

          <div>

            <span>
              LIVE MOTOR TELEMETRY
            </span>

            <h3>
              {group} Status
            </h3>

          </div>


          <div className="joints-premium-selection">

            <span>
              Selected
            </span>

            <strong>
              {
                selectedRow
                  ? selectedRow.motor.joint
                  : "None"
              }
            </strong>

          </div>

        </div>


        <div className="joints-premium-table-wrap">

          <table className="joints-premium-table">

            <colgroup>
              <col className="joints-col-motor" />
              <col className="joints-col-status" />
              <col className="joints-col-joint" />
              <col className="joints-col-group" />
              <col className="joints-col-q" />
              <col className="joints-col-qdes" />
              <col className="joints-col-error" />
              <col className="joints-col-dq" />
              <col className="joints-col-torque" />
              <col className="joints-col-temp" />
            </colgroup>

            <thead>
              <tr>
                <th>
                  Motor
                </th>
                <th>
                  Status
                </th>
                <th>
                  Joint
                </th>
                <th>
                  Group
                </th>
                <th className="num">
                  q [rad]
                </th>
                <th className="num">
                  q_des [rad]
                </th>
                <th className="meter-col">
                  Error [rad]
                </th>
                <th className="num">
                  dq [rad/s]
                </th>
                <th className="meter-col">
                  Torque [Nm]
                </th>
                <th className="num">
                  Temp [°C]
                </th>
              </tr>
            </thead>


            <tbody>

              {visibleRows.map(
                row => {

                  const errorPercent =
                    finite(
                      row.error,
                    )
                    &&
                    visibleMaxAbsError >
                      0
                      ? (
                          Math.abs(
                            row.error,
                          )
                          /
                          visibleMaxAbsError
                        )
                        *
                        100
                      : 0;


                  const torquePercent =
                    finite(
                      row.torque,
                    )
                    &&
                    visibleMaxAbsTorque >
                      0
                      ? (
                          Math.abs(
                            row.torque,
                          )
                          /
                          visibleMaxAbsTorque
                        )
                        *
                        100
                      : 0;


                  const selected =
                    selectedMotorId
                    ===
                    row.motor.id;


                  return (
                    <tr
                      key={
                        row.motor.id
                      }
                      className={
                        selected
                          ? "selected"
                          : ""
                      }
                      data-group={
                        groupToken(
                          row.motor.group,
                        )
                      }
                      onClick={
                        () =>
                          setSelectedMotorId(
                            row.motor.id,
                          )
                      }
                    >

                      <td>
                        <div className="joints-premium-id">
                          <span>
                            {
                              String(
                                row.motor.id,
                              )
                              .padStart(
                                2,
                                "0",
                              )
                            }
                          </span>
                        </div>
                      </td>


                      <td>
                        <span
                          className={
                            row.online
                              ? "joints-premium-live is-online"
                              : "joints-premium-live is-offline"
                          }
                        >
                          <span
                            aria-hidden="true"
                          />
                          {
                            row.online
                              ? "ONLINE"
                              : "OFFLINE"
                          }
                        </span>
                      </td>


                      <td>
                        <div className="joints-premium-joint-name">
                          <strong>
                            {
                              row.motor.joint
                            }
                          </strong>
                          <small>
                            ENCOS {row.motor.id}
                          </small>
                        </div>
                      </td>


                      <td>
                        <span
                          className={
                            `joints-premium-group-chip group-${
                              groupToken(
                                row.motor.group,
                              )
                            }`
                          }
                        >
                          {
                            row.motor.group
                          }
                        </span>
                      </td>


                      <td className="num">
                        {
                          numberText(
                            row.q,
                          )
                        }
                      </td>


                      <td className="num">
                        {
                          numberText(
                            row.qDes,
                          )
                        }
                      </td>


                      <td>
                        <div className="joints-premium-meter-cell">
                          <div className="joints-premium-meter-value">
                            {
                              numberText(
                                row.error,
                              )
                            }
                          </div>

                          <div className="joints-premium-meter-track">
                            <span
                              className="joints-premium-meter-fill error"
                              style={
                                meterStyle(
                                  errorPercent,
                                )
                              }
                            />
                          </div>
                        </div>
                      </td>


                      <td className="num">
                        {
                          numberText(
                            row.dq,
                          )
                        }
                      </td>


                      <td>
                        <div className="joints-premium-meter-cell">
                          <div className="joints-premium-meter-value">
                            {
                              numberText(
                                row.torque,
                                2,
                              )
                            }
                          </div>

                          <div className="joints-premium-meter-track">
                            <span
                              className="joints-premium-meter-fill torque"
                              style={
                                meterStyle(
                                  torquePercent,
                                )
                              }
                            />
                          </div>
                        </div>
                      </td>


                      <td className="num">
                        <span className="joints-premium-temp">
                          {
                            numberText(
                              row.temperature,
                              1,
                            )
                          }
                        </span>
                      </td>

                    </tr>
                  );
                },
              )}

            </tbody>

          </table>

        </div>


        <div className="joints-premium-footer">

          <div>
            <span className="joints-premium-footer-dot good" />
            ONLINE = finite position and velocity feedback
          </div>

          <div>
            <span className="joints-premium-footer-dot info" />
            Error and torque bars are relative to the current visible group
          </div>

          <div>
            <span className="joints-premium-footer-dot neutral" />
            Temperature is dashboard observation only
          </div>

        </div>

      </section>

    </div>
  );
}
