import {
  useCallback,
  useEffect,
  useState,
} from "react";

import {
  calibrationReadApi,
} from "../../calibrationReadApi";

import {
  RobotJointSelector,
} from "./RobotJointSelector";

import {
  SelectedJointCalibrationPanel,
} from "./SelectedJointCalibrationPanel";

import type {
  CalibrationCommandJointName,
  CalibrationContractResponse,
  CalibrationJointRecord,
  CalibrationTableResponse,
} from "../../calibrationDataModel";

import "../../styles/pages/calibrationTable.css";

function formatRad(
  value: number | null,
): string {
  if (value === null) {
    return "—";
  }

  return value.toFixed(4);
}

function formatCanMapping(
  row: CalibrationJointRecord,
): string {
  if (
    row.can_number === null
    || row.motor_id === null
  ) {
    return "Unmapped";
  }

  return (
    `CAN ${row.can_number} · ID ${row.motor_id}`
  );
}

function formatLimitPair(
  minimum: number | null,
  maximum: number | null,
): string {
  if (
    minimum === null
    || maximum === null
  ) {
    return "—";
  }

  return (
    `${minimum.toFixed(3)} … ${maximum.toFixed(3)}`
  );
}

function SummaryMetric({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="calibration-table-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </div>
  );
}

export function CalibrationTablePage() {
  const [
    contract,
    setContract,
  ] = useState<CalibrationContractResponse | null>(
    null,
  );

  const [
    table,
    setTable,
  ] = useState<CalibrationTableResponse | null>(
    null,
  );

  const [
    selectedJoint,
    setSelectedJoint,
  ] = useState<CalibrationCommandJointName>(
    "left_knee_joint",
  );

  const [
    loading,
    setLoading,
  ] = useState(
    true,
  );

  const [
    error,
    setError,
  ] = useState<string | null>(
    null,
  );

  const [
    lastUpdated,
    setLastUpdated,
  ] = useState<Date | null>(
    null,
  );

  const refresh = useCallback(
    async () => {
      setLoading(
        true,
      );

      setError(
        null,
      );

      try {
        const [
          nextContract,
          nextTable,
        ] = await Promise.all([
          calibrationReadApi.contract(),
          calibrationReadApi.table(),
        ]);

        setContract(
          nextContract,
        );

        setTable(
          nextTable,
        );

        setLastUpdated(
          new Date(),
        );
      } catch (nextError) {
        setError(
          nextError instanceof Error
            ? nextError.message
            : String(nextError),
        );
      } finally {
        setLoading(
          false,
        );
      }
    },
    [],
  );

  useEffect(
    () => {
      void refresh();
    },
    [
      refresh,
    ],
  );

  useEffect(
    () => {
      const selector = (
        `[data-calibration-joint-row="${selectedJoint}"]`
      );

      const row = document.querySelector(
        selector,
      );

      row?.scrollIntoView(
        {
          block: "nearest",
          behavior: "smooth",
        },
      );
    },
    [
      selectedJoint,
    ],
  );

  const rows =
    table?.joints
    ?? [];

  const selectedRow =
    rows.find(
      (row) => row.joint_name === selectedJoint,
    )
    ?? null;

  return (
    <section className="calibration-table-page">
      <header className="calibration-table-header">
        <div>
          <p className="calibration-table-kicker">
            ENCOS calibration
          </p>

          <h2>
            Calibration Table
          </h2>

          <p className="calibration-table-description">
            Read-only view of the authoritative 23 command-joint
            calibration database. Select a joint from the robot visual
            or directly from the table. Mapping, CALIBRATE and
            calibrated-limit editing controls remain deferred.
          </p>
        </div>

        <div className="calibration-table-header-actions">
          <span
            className={
              error
                ? "calibration-table-connection error"
                : table
                  ? "calibration-table-connection good"
                  : "calibration-table-connection"
            }
          >
            {
              error
                ? "BACKEND ERROR"
                : table
                  ? "READ-ONLY LIVE"
                  : "LOADING"
            }
          </span>

          <button
            type="button"
            className="button"
            disabled={loading}
            onClick={
              () => {
                void refresh();
              }
            }
          >
            {
              loading
                ? "Refreshing…"
                : "Refresh"
            }
          </button>
        </div>
      </header>

      {
        error
        && (
          <div
            className="calibration-table-error"
            role="alert"
          >
            <strong>
              Calibration table unavailable
            </strong>

            <span>
              {error}
            </span>
          </div>
        )
      }

      <div className="calibration-table-summary">
        <SummaryMetric
          label="Command joints"
          value={
            String(
              table?.joint_count
              ?? 23,
            )
          }
          note="Wrist yaw joints excluded"
        />

        <SummaryMetric
          label="Mapped"
          value={
            table
              ? `${table.mapped_count}/23`
              : "—"
          }
          note="CAN number + motor ID"
        />

        <SummaryMetric
          label="Calibrated"
          value={
            table
              ? `${table.calibrated_count}/23`
              : "—"
          }
          note="Position adjustment accepted"
        />

        <SummaryMetric
          label="Limit overrides"
          value={
            table
              ? `${table.calibrated_limit_count}/23`
              : "—"
          }
          note="Narrowed specification limits"
        />

        <SummaryMetric
          label="Authorization"
          value={
            contract?.authorization_policy
            ?? "JOINT_LIMIT_ONLY"
          }
          note="Command policy unchanged"
        />
      </div>

      <RobotJointSelector
        rows={rows}
        selectedJoint={selectedJoint}
        onSelect={setSelectedJoint}
      />

      <SelectedJointCalibrationPanel
        selectedJoint={selectedJoint}
        row={selectedRow}
        onChanged={refresh}
      />

      <div className="calibration-table-contract-strip">
        <span>
          Selected:
          <b>
            {" "}
            {selectedJoint}
          </b>
        </span>

        <span>
          Motor command:
          <b>
            {
              contract?.motor_command_enabled === false
                ? " disabled"
                : " —"
            }
          </b>
        </span>

        <span>
          Direct CAN:
          <b>
            {
              contract?.direct_can_command_enabled === false
                ? " disabled"
                : " —"
            }
          </b>
        </span>

        <span>
          Joint-state publisher:
          <b>
            {
              contract?.joint_state_publication_enabled === false
                ? " disabled"
                : " —"
            }
          </b>
        </span>

        <span>
          Last refresh:
          <b>
            {
              lastUpdated
                ? ` ${lastUpdated.toLocaleTimeString()}`
                : " —"
            }
          </b>
        </span>
      </div>

      <div className="calibration-table-scroll">
        <table className="calibration-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Joint</th>
              <th>CAN / Motor</th>
              <th>Dir</th>
              <th>Adjust [rad]</th>
              <th>Status</th>
              <th>Original limits [rad]</th>
              <th>Calibrated limits [rad]</th>
              <th>Effective limits [rad]</th>
            </tr>
          </thead>

          <tbody>
            {
              loading
              && rows.length === 0
              && (
                <tr>
                  <td
                    className="calibration-table-empty"
                    colSpan={9}
                  >
                    Loading calibration table…
                  </td>
                </tr>
              )
            }

            {
              !loading
              && rows.length === 0
              && !error
              && (
                <tr>
                  <td
                    className="calibration-table-empty"
                    colSpan={9}
                  >
                    No calibration rows returned.
                  </td>
                </tr>
              )
            }

            {
              rows.map(
                (row) => {
                  const isSelected =
                    row.joint_name === selectedJoint;

                  return (
                    <tr
                      key={row.joint_name}
                      className={
                        isSelected
                          ? (
                              "calibration-table-row-selectable "
                              + "calibration-table-row-selected"
                            )
                          : "calibration-table-row-selectable"
                      }
                      data-calibration-joint-row={row.joint_name}
                      aria-selected={isSelected}
                      onClick={
                        () => {
                          setSelectedJoint(
                            row.joint_name,
                          );
                        }
                      }
                    >
                      <td className="calibration-table-index">
                        {row.index + 1}
                      </td>

                      <td>
                        <strong className="calibration-table-joint">
                          {row.joint_name}
                        </strong>
                      </td>

                      <td>
                        <span
                          className={
                            row.can_number !== null
                            && row.motor_id !== null
                              ? "calibration-table-pill mapped"
                              : "calibration-table-pill muted"
                          }
                        >
                          {formatCanMapping(row)}
                        </span>
                      </td>

                      <td className="calibration-table-number">
                        {
                          row.direction > 0
                            ? "+1"
                            : "-1"
                        }
                      </td>

                      <td className="calibration-table-number">
                        {formatRad(row.adjust_rad)}
                      </td>

                      <td>
                        <span
                          className={
                            row.calibrated
                              ? "calibration-table-pill calibrated"
                              : "calibration-table-pill muted"
                          }
                        >
                          {
                            row.calibrated
                              ? "Calibrated"
                              : "Pending"
                          }
                        </span>
                      </td>

                      <td className="calibration-table-number">
                        {
                          formatLimitPair(
                            row.original_min_rad,
                            row.original_max_rad,
                          )
                        }
                      </td>

                      <td className="calibration-table-number">
                        {
                          formatLimitPair(
                            row.calibrated_limit_min_rad,
                            row.calibrated_limit_max_rad,
                          )
                        }
                      </td>

                      <td className="calibration-table-number">
                        {
                          formatLimitPair(
                            row.effective_min_rad,
                            row.effective_max_rad,
                          )
                        }
                      </td>
                    </tr>
                  );
                },
              )
            }
          </tbody>
        </table>
      </div>

      <footer className="calibration-table-footer">
        <span>
          Source:
          <b>
            {" "}
            /api/calibration/table
          </b>
        </span>

        <span>
          Mode:
          <b>
            {" "}
            read only
          </b>
        </span>

        <span>
          State-only joints:
          <b>
            {" "}
            left_wrist_yaw_joint, right_wrist_yaw_joint
          </b>
        </span>
      </footer>
    </section>
  );
}
