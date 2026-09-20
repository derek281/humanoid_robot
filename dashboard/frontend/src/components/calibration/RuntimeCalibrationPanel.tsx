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


/* LAYER_09_10_60E_26D_5_V5_RUNTIME_GUARD_HELPER
 *
 * runtime_active means the calibration runtime node is alive.
 * Session ownership is represented by mode / selected_joint / session_id.
 *
 * Dashboard guard only; ROS-side JOINT_LIMIT_ONLY remains authoritative.
 */
async function __layer0910ReadRuntimeGuardV5(): Promise<{
  runtimeActive: boolean
  mode: string
  selectedJoint: string
  status: string
}> {
  const path = "/api/calibration/runtime/status"
  const candidates = [
    path,
    `${window.location.protocol}//${window.location.hostname}:8000${path}`,
  ]

  let lastError: unknown = null

  for (const url of Array.from(new Set(candidates))) {
    try {
      const response = await fetch(url, {
        method: "GET",
        cache: "no-store",
        headers: {
          Accept: "application/json",
        },
      })

      if (!response.ok) {
        throw new Error(
          `runtime status HTTP ${response.status}`,
        )
      }

      const contentType =
        response.headers.get("content-type") ?? ""

      if (
        !contentType
          .toLowerCase()
          .includes("application/json")
      ) {
        throw new Error(
          `runtime status returned non-JSON content from ${url}`,
        )
      }

      const body = await response.json()

      const runtime =
        body?.response?.status ??
        body?.status ??
        {}

      if (
        typeof runtime?.runtime_active !== "boolean" ||
        typeof runtime?.mode !== "string" ||
        typeof runtime?.status !== "string"
      ) {
        throw new Error(
          "runtime status response is missing runtime_active/mode/status",
        )
      }

      return {
        runtimeActive:
          runtime.runtime_active,
        mode:
          runtime.mode,
        selectedJoint:
          String(runtime?.selected_joint ?? ""),
        status:
          runtime.status,
      }
    } catch (error) {
      lastError = error
    }
  }

  if (lastError instanceof Error) {
    throw lastError
  }

  throw new Error(
    "unable to verify calibration runtime state",
  )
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
  ] = useState(() => {
    if (typeof window === "undefined") {
      return "";
    }

    try {
      return (
        window.sessionStorage.getItem(
          "humanoid.calibration.runtime.session.v1",
        ) ?? ""
      );
    } catch {
      return "";
    }
  });

  // LAYER_09_10_60E_26D3_SESSION_STORAGE
  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }

    try {
      if (sessionId) {
        window.sessionStorage.setItem(
          "humanoid.calibration.runtime.session.v1",
          sessionId,
        );
      } else {
        window.sessionStorage.removeItem(
          "humanoid.calibration.runtime.session.v1",
        );
      }
    } catch {
      // Browser storage failure must not affect ROS runtime state.
    }
  }, [sessionId]);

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
  ] = useState("");

  const [
    directionMotor,
    setDirectionMotor,
  ] = useState("");

  const [
    motorPosition,
    setMotorPosition,
  ] = useState("");

  const [
    desiredRosZero,
    setDesiredRosZero,
  ] = useState("");

  const [
    lowerMargin,
    setLowerMargin,
  ] = useState("");

  const [
    upperMargin,
    setUpperMargin,
  ] = useState("");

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

    /* LAYER_09_10_60E_26D_5_V5_START_HANDLER_GUARD */
    try {
      const runtimeGuard =
        await __layer0910ReadRuntimeGuardV5()

      if (
        runtimeGuard.runtimeActive !== true ||
        runtimeGuard.mode !== "IDLE" ||
        runtimeGuard.selectedJoint !== ""
      ) {
        const message =
          `Start Session blocked: ` +
          `runtime_active=${String(runtimeGuard.runtimeActive)}, ` +
          `mode=${runtimeGuard.mode}, ` +
          `selected_joint=${runtimeGuard.selectedJoint || "<none>"}; ` +
          "healthy IDLE runtime is required."

        console.warn(message)
        window.alert(message)
        return
      }
    } catch (error) {
      console.error(
        "Start Session guard failed closed",
        error,
      )

      window.alert(
        "Start Session blocked: calibration runtime state could not be verified.",
      )

      return
    }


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


    /* LAYER_09_10_60E_26D_5_V5_APPLY_HANDLER_GUARD */
    try {
      const runtimeGuard =
        await __layer0910ReadRuntimeGuardV5()

      if (
        runtimeGuard.runtimeActive !== true ||
        runtimeGuard.mode !== "VIRTUAL" ||
        runtimeGuard.selectedJoint !== selectedJoint.jointName ||
        runtimeGuard.status !== "READY"
      ) {
        const message =
          `Calibration step blocked: ` +
          `runtime_active=${String(runtimeGuard.runtimeActive)}, ` +
          `mode=${runtimeGuard.mode}, ` +
          `selected_joint=${runtimeGuard.selectedJoint || "<none>"}, ` +
          `status=${runtimeGuard.status}; ` +
          `required: active VIRTUAL session on ${selectedJoint.jointName} with READY status.`

        console.warn(message)
        window.alert(message)
        return
      }
    } catch (error) {
      console.error(
        "Calibration apply-step guard failed closed",
        error,
      )

      window.alert(
        "Calibration step blocked: runtime readiness could not be verified.",
      )

      return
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

  /* LAYER_09_10_60E_26D_6B_STRICT_INPUT_HELPERS */
  const strictNumberPattern =
    /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;

  const requireFiniteNumber = (
    rawValue: string,
    label: string,
  ): number => {
    const trimmed =
      rawValue.trim();

    if (!trimmed) {
      throw new Error(
        `${label} is required.`,
      );
    }

    if (
      !strictNumberPattern.test(
        trimmed,
      )
    ) {
      throw new Error(
        `${label} must be a valid finite number.`,
      );
    }

    const value =
      Number(
        trimmed,
      );

    if (
      !Number.isFinite(
        value,
      )
    ) {
      throw new Error(
        `${label} must be finite.`,
      );
    }

    return value;
  };

  const requirePositiveFiniteNumber = (
    rawValue: string,
    label: string,
  ): number => {
    const value =
      requireFiniteNumber(
        rawValue,
        label,
      );

    if (value <= 0) {
      throw new Error(
        `${label} must be greater than zero.`,
      );
    }

    return value;
  };

  const requireDirectionArray = (
    rawValue: string,
    label: string,
  ): number[] => {
    const trimmed =
      rawValue.trim();

    if (!trimmed) {
      throw new Error(
        `${label} is required.`,
      );
    }

    const tokens =
      rawValue
        .split(",")
        .map(
          (token) =>
            token.trim(),
        );

    if (
      tokens.some(
        (token) =>
          token.length === 0,
      )
    ) {
      throw new Error(
        `${label} contains an empty sample.`,
      );
    }

    if (
      tokens.some(
        (token) =>
          !strictNumberPattern.test(
            token,
          ),
      )
    ) {
      throw new Error(
        `${label} contains a malformed number.`,
      );
    }

    const values =
      parseArray(
        rawValue,
      );

    if (
      values.length !==
      tokens.length
    ) {
      throw new Error(
        `${label} contains a non-finite sample.`,
      );
    }

    if (
      values.some(
        (value) =>
          !Number.isFinite(
            value,
          ),
      )
    ) {
      throw new Error(
        `${label} contains a non-finite sample.`,
      );
    }

    if (values.length < 3) {
      throw new Error(
        `${label} requires at least 3 samples.`,
      );
    }

    return values;
  };

  const reportInputError = (
    inputError: unknown,
  ) => {
    setError(
      inputError instanceof Error
        ? inputError.message
        : String(inputError),
    );
  };

  /* LAYER_09_10_60E_26D_6B_HARDENED_HANDLERS */
  const direction = async () => {
    try {
      const rosReferenceDeltas =
        requireDirectionArray(
          directionRos,
          "ROS reference deltas",
        );

      const motorPositionDeltas =
        requireDirectionArray(
          directionMotor,
          "Motor position deltas",
        );

      if (
        rosReferenceDeltas.length !==
        motorPositionDeltas.length
      ) {
        throw new Error(
          "Direction arrays must contain the same number of samples.",
        );
      }

      await apply({
        operation:
          "CALIBRATE_DIRECTION",

        ros_reference_deltas:
          rosReferenceDeltas,

        motor_position_deltas:
          motorPositionDeltas,
      });
    } catch (inputError) {
      reportInputError(
        inputError,
      );
    }
  };

  const zero = async () => {
    try {
      const measuredMotorPosition =
        requireFiniteNumber(
          motorPosition,
          "Measured motor position",
        );

      const desiredRosReference =
        requireFiniteNumber(
          desiredRosZero,
          "Desired ROS reference",
        );

      await apply({
        operation:
          "CALIBRATE_ZERO",

        measured_motor_position_known:
          true,

        measured_motor_position_rad:
          measuredMotorPosition,

        desired_ros_reference_known:
          true,

        desired_ros_reference_rad:
          desiredRosReference,
      });
    } catch (inputError) {
      reportInputError(
        inputError,
      );
    }
  };

  const minimum = async () => {
    try {
      const measuredMotorPosition =
        requireFiniteNumber(
          motorPosition,
          "Measured motor position",
        );

      await apply({
        operation:
          "CAPTURE_MINIMUM_LIMIT",

        measured_motor_position_known:
          true,

        measured_motor_position_rad:
          measuredMotorPosition,
      });
    } catch (inputError) {
      reportInputError(
        inputError,
      );
    }
  };

  const maximum = async () => {
    try {
      const measuredMotorPosition =
        requireFiniteNumber(
          motorPosition,
          "Measured motor position",
        );

      await apply({
        operation:
          "CAPTURE_MAXIMUM_LIMIT",

        measured_motor_position_known:
          true,

        measured_motor_position_rad:
          measuredMotorPosition,
      });
    } catch (inputError) {
      reportInputError(
        inputError,
      );
    }
  };

  const generateLimits = async () => {
    try {
      const lowerMarginValue =
        requirePositiveFiniteNumber(
          lowerMargin,
          "Lower margin",
        );

      const upperMarginValue =
        requirePositiveFiniteNumber(
          upperMargin,
          "Upper margin",
        );

      await apply({
        operation:
          "GENERATE_OPERATING_LIMITS",

        lower_margin_known:
          true,

        lower_margin_rad:
          lowerMarginValue,

        upper_margin_known:
          true,

        upper_margin_rad:
          upperMarginValue,
      });
    } catch (inputError) {
      reportInputError(
        inputError,
      );
    }
  };

  const validate = async () => {
    await apply({
      operation:
        "VALIDATE",
    });
  };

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
