import {
  useEffect,
  useState,
} from "react";

import {
  calibrationMutationApi,
} from "../../calibrationMutationApi";

import type {
  CalibrationCommandJointName,
  CalibrationJointRecord,
} from "../../calibrationDataModel";

import "../../styles/pages/selectedJointCalibrationPanel.css";

interface Props {
  selectedJoint: CalibrationCommandJointName;
  row: CalibrationJointRecord | null;
  onChanged: () => Promise<void>;
}

type Action =
  | "mapping"
  | "clearMapping"
  | "calibrate"
  | "limits"
  | "clearLimits"
  | null;

function parseFinite(
  value: string,
): number | null {
  if (value.trim() === "") {
    return null;
  }

  const parsed = Number(value);

  return Number.isFinite(parsed)
    ? parsed
    : null;
}

export function SelectedJointCalibrationPanel({
  selectedJoint,
  row,
  onChanged,
}: Props) {
  const [canNumber, setCanNumber] =
    useState<"" | "0" | "1">("");

  const [motorId, setMotorId] =
    useState("");

  const [rawPosition, setRawPosition] =
    useState("");

  const [limitMin, setLimitMin] =
    useState("");

  const [limitMax, setLimitMax] =
    useState("");

  const [busy, setBusy] =
    useState<Action>(null);

  const [message, setMessage] =
    useState<string | null>(null);

  const [error, setError] =
    useState<string | null>(null);

  useEffect(
    () => {
      setCanNumber(
        row?.can_number === 0
          ? "0"
          : row?.can_number === 1
            ? "1"
            : "",
      );

      setMotorId(
        row?.motor_id == null
          ? ""
          : String(row.motor_id),
      );

      setLimitMin(
        row?.calibrated_limit_min_rad == null
          ? ""
          : String(row.calibrated_limit_min_rad),
      );

      setLimitMax(
        row?.calibrated_limit_max_rad == null
          ? ""
          : String(row.calibrated_limit_max_rad),
      );

      setRawPosition("");
      setMessage(null);
      setError(null);
    },
    [
      selectedJoint,
      row?.can_number,
      row?.motor_id,
      row?.calibrated_limit_min_rad,
      row?.calibrated_limit_max_rad,
    ],
  );

  async function run(
    action: Exclude<Action, null>,
    success: string,
    operation: () => Promise<unknown>,
  ): Promise<void> {
    setBusy(action);
    setError(null);
    setMessage(null);

    try {
      await operation();
      await onChanged();
      setMessage(success);
    } catch (nextError) {
      setError(
        nextError instanceof Error
          ? nextError.message
          : String(nextError),
      );
    } finally {
      setBusy(null);
    }
  }

  const motor = parseFinite(motorId);
  const raw = parseFinite(rawPosition);
  const min = parseFinite(limitMin);
  const max = parseFinite(limitMax);

  const mappingValid =
    (canNumber === "0" || canNumber === "1")
    && motor !== null
    && Number.isInteger(motor)
    && motor >= 0
    && motor <= 65535;

  const limitsValid =
    row !== null
    && min !== null
    && max !== null
    && min < max
    && min >= row.original_min_rad
    && max <= row.original_max_rad;

  const disabled = busy !== null;

  return (
    <section className="selected-cal-panel">
      <header className="selected-cal-header">
        <div>
          <p className="selected-cal-kicker">
            Selected-joint calibration
          </p>

          <h3>{selectedJoint}</h3>

          <p>
            Persistent calibration-data editing only. No motor motion,
            direct CAN command, trajectory action, controller switch,
            or joint-state publication is performed here.
          </p>
        </div>

        <div className="selected-cal-summary">
          <span>
            Direction
            <b>
              {
                row
                  ? (row.direction > 0 ? " +1" : " -1")
                  : " —"
              }
            </b>
          </span>

          <span>
            Adjust
            <b>
              {
                row
                  ? ` ${row.adjust_rad.toFixed(6)}`
                  : " —"
              }
            </b>
          </span>

          <span>
            State
            <b>
              {
                row?.calibrated
                  ? " CALIBRATED"
                  : " PENDING"
              }
            </b>
          </span>
        </div>
      </header>

      {
        error
        && (
          <div className="selected-cal-message error">
            {error}
          </div>
        )
      }

      {
        message
        && (
          <div className="selected-cal-message success">
            {message}
          </div>
        )
      }

      <div className="selected-cal-grid">
        <article className="selected-cal-card">
          <h4>01 · CAN / Motor Mapping</h4>

          <label>
            <span>CAN number</span>

            <select
              value={canNumber}
              disabled={disabled}
              onChange={
                (event) => {
                  const value = event.target.value;

                  if (
                    value === ""
                    || value === "0"
                    || value === "1"
                  ) {
                    setCanNumber(value);
                  }
                }
              }
            >
              <option value="">Select CAN</option>
              <option value="0">CAN 0</option>
              <option value="1">CAN 1</option>
            </select>
          </label>

          <label>
            <span>Motor ID</span>

            <input
              type="number"
              min="0"
              max="65535"
              step="1"
              value={motorId}
              disabled={disabled}
              placeholder="0 … 65535"
              onChange={
                (event) => {
                  setMotorId(event.target.value);
                }
              }
            />
          </label>

          <p>
            This changes calibration-database mapping only. It does
            not transmit an ENCOS CAN-ID command.
          </p>

          <div className="selected-cal-actions">
            <button
              type="button"
              disabled={disabled || !mappingValid}
              onClick={
                () => {
                  if (motor === null || !mappingValid) {
                    return;
                  }

                  const can: 0 | 1 =
                    canNumber === "0"
                      ? 0
                      : 1;

                  void run(
                    "mapping",
                    "Mapping saved.",
                    () => calibrationMutationApi.updateMapping(
                      selectedJoint,
                      can,
                      motor,
                    ),
                  );
                }
              }
            >
              Save mapping
            </button>

            <button
              type="button"
              className="secondary"
              disabled={disabled || row === null}
              onClick={
                () => {
                  void run(
                    "clearMapping",
                    "Mapping cleared.",
                    () => calibrationMutationApi.clearMapping(
                      selectedJoint,
                    ),
                  );
                }
              }
            >
              Clear
            </button>
          </div>
        </article>

        <article className="selected-cal-card accent">
          <h4>02 · CALIBRATE Adjustment</h4>

          <label>
            <span>Raw ENCOS position [rad]</span>

            <input
              type="number"
              step="any"
              value={rawPosition}
              disabled={disabled}
              placeholder="Enter raw motor position"
              onChange={
                (event) => {
                  setRawPosition(event.target.value);
                }
              }
            />
          </label>

          <div className="selected-cal-formula">
            adjust_rad = q_initial - direction × q_raw
          </div>

          <p>
            The raw value is entered manually because no qualified
            live raw-ENCOS HTTP endpoint exists yet.
          </p>

          <div className="selected-cal-actions">
            <button
              type="button"
              disabled={disabled || raw === null}
              onClick={
                () => {
                  if (raw === null) {
                    return;
                  }

                  void run(
                    "calibrate",
                    "Calibration adjustment saved.",
                    () => calibrationMutationApi.calibrateAdjustment(
                      selectedJoint,
                      raw,
                    ),
                  );
                }
              }
            >
              CALIBRATE
            </button>
          </div>
        </article>

        <article className="selected-cal-card">
          <h4>03 · Calibrated Limits</h4>

          <div className="selected-cal-spec">
            Original:
            <b>
              {
                row
                  ? (
                      ` ${row.original_min_rad.toFixed(4)}`
                      + ` … ${row.original_max_rad.toFixed(4)} rad`
                    )
                  : " —"
              }
            </b>
          </div>

          <div className="selected-cal-row">
            <label>
              <span>Minimum [rad]</span>

              <input
                type="number"
                step="any"
                value={limitMin}
                disabled={disabled}
                onChange={
                  (event) => {
                    setLimitMin(event.target.value);
                  }
                }
              />
            </label>

            <label>
              <span>Maximum [rad]</span>

              <input
                type="number"
                step="any"
                value={limitMax}
                disabled={disabled}
                onChange={
                  (event) => {
                    setLimitMax(event.target.value);
                  }
                }
              />
            </label>
          </div>

          <p>
            Limits may only narrow the original specification.
            Clearing restores the original effective limits.
          </p>

          <div className="selected-cal-actions">
            <button
              type="button"
              disabled={disabled || !limitsValid}
              onClick={
                () => {
                  if (
                    min === null
                    || max === null
                    || !limitsValid
                  ) {
                    return;
                  }

                  void run(
                    "limits",
                    "Calibrated limits saved.",
                    () => calibrationMutationApi.updateLimits(
                      selectedJoint,
                      min,
                      max,
                    ),
                  );
                }
              }
            >
              Save limits
            </button>

            <button
              type="button"
              className="secondary"
              disabled={disabled || row === null}
              onClick={
                () => {
                  void run(
                    "clearLimits",
                    "Calibrated limits cleared.",
                    () => calibrationMutationApi.clearLimits(
                      selectedJoint,
                    ),
                  );
                }
              }
            >
              Clear override
            </button>
          </div>
        </article>
      </div>

      <footer className="selected-cal-footer">
        <span>Authorization: <b>JOINT_LIMIT_ONLY</b></span>
        <span>Motor motion: <b>none</b></span>
        <span>Direct CAN: <b>none</b></span>
        <span>Controller action: <b>none</b></span>
      </footer>
    </section>
  );
}
