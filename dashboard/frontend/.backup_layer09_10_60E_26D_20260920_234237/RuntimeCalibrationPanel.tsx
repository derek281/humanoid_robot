import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  calibrationApi,
  type ApplyCalibrationStepRequest,
  type CalibrationApiResponse,
} from "../../calibrationApi";

import "../../styles/pages/runtimeCalibrationPanel.css";

type CalibrationJoint = {
  jointName: string;
  busName: string;
  motorId: number;
};

const TEST_JOINTS: CalibrationJoint[] = [
  {
    jointName: "left_ankle_pitch_joint",
    busName: "bus0",
    motorId: 1,
  },
  {
    jointName: "left_hip_pitch_joint",
    busName: "bus0",
    motorId: 4,
  },
  {
    jointName: "right_hip_pitch_joint",
    busName: "bus1",
    motorId: 4,
  },
];

function objectValue(
  value: unknown,
): Record<string, unknown> | null {
  if (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  ) {
    return value as Record<string, unknown>;
  }

  return null;
}

function deepString(
  value: unknown,
  key: string,
): string | null {
  const object = objectValue(value);

  if (!object) {
    return null;
  }

  if (
    key in object &&
    typeof object[key] === "string"
  ) {
    return object[key] as string;
  }

  for (const item of Object.values(object)) {
    const result = deepString(
      item,
      key,
    );

    if (result) {
      return result;
    }
  }

  return null;
}

function pretty(
  value: unknown,
): string {
  try {
    return JSON.stringify(
      value,
      null,
      2,
    );
  } catch {
    return String(value);
  }
}

export function RuntimeCalibrationPanel() {
  const [
    selectedJointName,
    setSelectedJointName,
  ] = useState(
    TEST_JOINTS[0].jointName,
  );

  const [
    sessionId,
    setSessionId,
  ] = useState("");

  const [
    runtimeStatus,
    setRuntimeStatus,
  ] = useState<CalibrationApiResponse | null>(
    null,
  );

  const [
    database,
    setDatabase,
  ] = useState<CalibrationApiResponse | null>(
    null,
  );

  const [
    jointRecord,
    setJointRecord,
  ] = useState<CalibrationApiResponse | null>(
    null,
  );

  const [
    lastEvent,
    setLastEvent,
  ] = useState<CalibrationApiResponse | null>(
    null,
  );

  const [
    lastResult,
    setLastResult,
  ] = useState<unknown>(null);

  const [
    error,
    setError,
  ] = useState("");

  const [
    busy,
    setBusy,
  ] = useState(false);

  const [
    directionRos,
    setDirectionRos,
  ] = useState("0.05,0.04,-0.05");

  const [
    directionMotor,
    setDirectionMotor,
  ] = useState("0.04,0.03,-0.04");

  const [
    motorPosition,
    setMotorPosition,
  ] = useState("0.0");

  const [
    desiredRosZero,
    setDesiredRosZero,
  ] = useState("0.0");

  const [
    lowerMargin,
    setLowerMargin,
  ] = useState("0.05");

  const [
    upperMargin,
    setUpperMargin,
  ] = useState("0.05");

  const selectedJoint = useMemo(
    () =>
      TEST_JOINTS.find(
        (joint) =>
          joint.jointName ===
          selectedJointName,
      ) ?? TEST_JOINTS[0],
    [selectedJointName],
  );

  const parseArray = (
    text: string,
  ): number[] =>
    text
      .split(",")
      .map((value) =>
        Number(value.trim()),
      )
      .filter((value) =>
        Number.isFinite(value),
      );

  const refresh = useCallback(
    async () => {
      try {
        const [
          statusValue,
          databaseValue,
          jointValue,
          eventValue,
        ] = await Promise.all([
          calibrationApi.status(),
          calibrationApi.database(),
          calibrationApi.jointRecord(
            selectedJointName,
          ),
          calibrationApi.event(),
        ]);

        setRuntimeStatus(
          statusValue,
        );

        setDatabase(
          databaseValue,
        );

        setJointRecord(
          jointValue,
        );

        setLastEvent(
          eventValue,
        );

        setError("");
      } catch (refreshError) {
        setError(
          refreshError instanceof Error
            ? refreshError.message
            : String(refreshError),
        );
      }
    },
    [selectedJointName],
  );

  useEffect(
    () => {
      void refresh();

      const timer =
        window.setInterval(
          () => {
            void refresh();
          },
          1500,
        );

      return () =>
        window.clearInterval(
          timer,
        );
    },
    [refresh],
  );

  const execute = async (
    action: () => Promise<unknown>,
  ) => {
    if (busy) {
      return;
    }

    setBusy(true);
    setError("");

    try {
      const result =
        await action();

      setLastResult(
        result,
      );

      await refresh();
    } catch (actionError) {
      setError(
        actionError instanceof Error
          ? actionError.message
          : String(actionError),
      );
    } finally {
      setBusy(false);
    }
  };

  const startSession = async () => {
    await execute(
      async () => {
        const result =
          await calibrationApi.startSession({
            requested_mode: "VIRTUAL",
            requested_joint:
              selectedJoint.jointName,
          });

        const id =
          deepString(
            result,
            "session_id",
          );

        if (!id) {
          throw new Error(
            "Calibration session was returned without session_id",
          );
        }

        setSessionId(
          id,
        );

        return result;
      },
    );
  };

  const endSession = async () => {
    if (!sessionId) {
      setError(
        "No active calibration session.",
      );
      return;
    }

    await execute(
      async () => {
        const result =
          await calibrationApi.endSession({
            session_id: sessionId,
            save_before_close: false,
          });

        setSessionId("");

        return result;
      },
    );
  };

  const apply = async (
    request:
      Omit<
        ApplyCalibrationStepRequest,
        "session_id" |
        "joint_name"
      >,
  ) => {
    if (!sessionId) {
      setError(
        "Start a calibration session first.",
      );
      return;
    }

    await execute(
      () =>
        calibrationApi.applyStep({
          ...request,
          session_id: sessionId,
          joint_name:
            selectedJoint.jointName,
        }),
    );
  };

  const direction = () =>
    apply({
      operation:
        "CALIBRATE_DIRECTION",

      ros_reference_deltas:
        parseArray(
          directionRos,
        ),

      motor_position_deltas:
        parseArray(
          directionMotor,
        ),
    });

  const zero = () =>
    apply({
      operation:
        "CALIBRATE_ZERO",

      measured_motor_position_known:
        true,

      measured_motor_position_rad:
        Number(
          motorPosition,
        ),

      desired_ros_reference_known:
        true,

      desired_ros_reference_rad:
        Number(
          desiredRosZero,
        ),
    });

  const minimum = () =>
    apply({
      operation:
        "CAPTURE_MINIMUM_LIMIT",

      measured_motor_position_known:
        true,

      measured_motor_position_rad:
        Number(
          motorPosition,
        ),
    });

  const maximum = () =>
    apply({
      operation:
        "CAPTURE_MAXIMUM_LIMIT",

      measured_motor_position_known:
        true,

      measured_motor_position_rad:
        Number(
          motorPosition,
        ),
    });

  const generateLimits = () =>
    apply({
      operation:
        "GENERATE_OPERATING_LIMITS",

      lower_margin_known:
        true,

      lower_margin_rad:
        Number(
          lowerMargin,
        ),

      upper_margin_known:
        true,

      upper_margin_rad:
        Number(
          upperMargin,
        ),
    });

  const validate = () =>
    apply({
      operation:
        "VALIDATE",
    });

  const save = async () => {
    if (!sessionId) {
      setError(
        "Start a calibration session first.",
      );
      return;
    }

    await execute(
      () =>
        calibrationApi.save(
          sessionId,
        ),
    );
  };

  const backup = async () => {
    if (!sessionId) {
      setError(
        "Start a calibration session first.",
      );
      return;
    }

    await execute(
      () =>
        calibrationApi.backup(
          sessionId,
          "dashboard_three_joint_test",
        ),
    );
  };

  return (
    <section
      className="runtime-calibration-panel"
      data-calibration-runtime="live"
      data-layer="09-10.60E.26B"
    >
      <header className="runtime-calibration-header">
        <div>
          <span className="runtime-calibration-kicker">
            ENCOS RUNTIME
          </span>

          <h3>
            Live ENCOS Runtime Actions
          </h3>

          <p>
            Live frontend connection to the existing
            calibration runtime API. Use this live block for
            ROS-runtime actions while the 7-step prototype below
            remains the visual operator guide. Use this live block for
            ROS-runtime actions while the 7-step prototype below
            remains the visual operator guide.
          </p>
        </div>

        <div
          className={
            sessionId
              ? "runtime-session active"
              : "runtime-session"
          }
        >
          {sessionId
            ? "SESSION ACTIVE"
            : "NO SESSION"}
        </div>
      </header>

      <div className="runtime-calibration-grid">
        <section className="runtime-calibration-card">
          <h4>
            Calibration target
          </h4>

          <label>
            Joint

            <select
              value={
                selectedJointName
              }
              disabled={
                Boolean(sessionId) ||
                busy
              }
              onChange={(event) =>
                setSelectedJointName(
                  event.target.value,
                )
              }
            >
              {TEST_JOINTS.map(
                (joint) => (
                  <option
                    key={
                      joint.jointName
                    }
                    value={
                      joint.jointName
                    }
                  >
                    {
                      joint.jointName
                    }
                  </option>
                ),
              )}
            </select>
          </label>

          <div className="runtime-calibration-pairs">
            <span>Bus</span>
            <strong>
              {
                selectedJoint.busName
              }
            </strong>

            <span>Motor ID</span>
            <strong>
              {
                selectedJoint.motorId
              }
            </strong>

            <span>Mode</span>
            <strong>
              VIRTUAL
            </strong>
          </div>

          <button
            type="button"
            disabled={
              busy ||
              Boolean(sessionId)
            }
            onClick={() =>
              void startSession()
            }
          >
            Start Session
          </button>

          <button
            type="button"
            className="secondary"
            disabled={
              busy ||
              !sessionId
            }
            onClick={() =>
              void endSession()
            }
          >
            End Session
          </button>

          <div className="runtime-session-id">
            <span>
              Session ID
            </span>

            <code>
              {sessionId ||
                "—"}
            </code>
          </div>
        </section>

        <section className="runtime-calibration-card">
          <h4>
            Direction
          </h4>

          <label>
            ROS reference deltas
            <input
              value={
                directionRos
              }
              onChange={(event) =>
                setDirectionRos(
                  event.target.value,
                )
              }
            />
          </label>

          <label>
            Motor position deltas
            <input
              value={
                directionMotor
              }
              onChange={(event) =>
                setDirectionMotor(
                  event.target.value,
                )
              }
            />
          </label>

          <button
            type="button"
            disabled={
              busy ||
              !sessionId
            }
            onClick={() =>
              void direction()
            }
          >
            Calibrate Direction
          </button>
        </section>

        <section className="runtime-calibration-card">
          <h4>
            Zero / mechanical limits
          </h4>

          <label>
            Measured motor position [rad]
            <input
              type="number"
              step="0.001"
              value={
                motorPosition
              }
              onChange={(event) =>
                setMotorPosition(
                  event.target.value,
                )
              }
            />
          </label>

          <label>
            Desired ROS reference [rad]
            <input
              type="number"
              step="0.001"
              value={
                desiredRosZero
              }
              onChange={(event) =>
                setDesiredRosZero(
                  event.target.value,
                )
              }
            />
          </label>

          <div className="runtime-calibration-actions">
            <button
              type="button"
              disabled={
                busy ||
                !sessionId
              }
              onClick={() =>
                void zero()
              }
            >
              Capture Zero
            </button>

            <button
              type="button"
              disabled={
                busy ||
                !sessionId
              }
              onClick={() =>
                void minimum()
              }
            >
              Capture Minimum
            </button>

            <button
              type="button"
              disabled={
                busy ||
                !sessionId
              }
              onClick={() =>
                void maximum()
              }
            >
              Capture Maximum
            </button>
          </div>
        </section>

        <section className="runtime-calibration-card">
          <h4>
            Operating limits
          </h4>

          <label>
            Lower margin [rad]
            <input
              type="number"
              step="0.001"
              value={
                lowerMargin
              }
              onChange={(event) =>
                setLowerMargin(
                  event.target.value,
                )
              }
            />
          </label>

          <label>
            Upper margin [rad]
            <input
              type="number"
              step="0.001"
              value={
                upperMargin
              }
              onChange={(event) =>
                setUpperMargin(
                  event.target.value,
                )
              }
            />
          </label>

          <button
            type="button"
            disabled={
              busy ||
              !sessionId
            }
            onClick={() =>
              void generateLimits()
            }
          >
            Generate Operating Limits
          </button>

          <button
            type="button"
            disabled={
              busy ||
              !sessionId
            }
            onClick={() =>
              void validate()
            }
          >
            Validate
          </button>
        </section>
      </div>

      <section className="runtime-calibration-toolbar">
        <button
          type="button"
          disabled={
            busy ||
            !sessionId
          }
          onClick={() =>
            void save()
          }
        >
          Save
        </button>

        <button
          type="button"
          disabled={
            busy ||
            !sessionId
          }
          onClick={() =>
            void backup()
          }
        >
          Backup
        </button>

        <button
          type="button"
          className="secondary"
          disabled={
            busy
          }
          onClick={() =>
            void refresh()
          }
        >
          Refresh
        </button>
      </section>

      {error && (
        <div className="runtime-calibration-error">
          {error}
        </div>
      )}

      <div className="runtime-calibration-monitor-grid">
        <details open>
          <summary>
            Selected joint record
          </summary>

          <pre>
            {pretty(
              jointRecord,
            )}
          </pre>
        </details>

        <details>
          <summary>
            Runtime status
          </summary>

          <pre>
            {pretty(
              runtimeStatus,
            )}
          </pre>
        </details>

        <details>
          <summary>
            Database
          </summary>

          <pre>
            {pretty(
              database,
            )}
          </pre>
        </details>

        <details>
          <summary>
            Last calibration event
          </summary>

          <pre>
            {pretty(
              lastEvent,
            )}
          </pre>
        </details>

        <details>
          <summary>
            Last Dashboard action result
          </summary>

          <pre>
            {pretty(
              lastResult,
            )}
          </pre>
        </details>
      </div>

      <footer className="runtime-calibration-footer">
        This panel uses only the existing calibration
        REST → dashboard bridge → ROS calibration runtime path.
        It creates no direct CAN, ENCOS, or controller bypass.
      </footer>
    </section>
  );
}
