import { useCallback, useEffect, useState } from "react";
import { calibrationReadApi } from "../../calibrationReadApi";
import { RobotJointSelector } from "./RobotJointSelector";
import { SelectedJointCalibrationPanel } from "./SelectedJointCalibrationPanel";
import type {
  CalibrationCommandJointName,
  CalibrationContractResponse,
  CalibrationJointRecord,
  CalibrationTableResponse,
} from "../../calibrationDataModel";
import "../../styles/pages/calibrationTable.css";

type LivePosition = { rawPositionRad: number | null; fresh: boolean };
const API_BASE = `${window.location.protocol}//${window.location.hostname}:8000`;

function mapped(row: CalibrationJointRecord): boolean {
  return row.can_number !== null && row.motor_id !== null;
}
function num(value: number | null, digits = 6): string {
  return value === null ? "—" : value.toFixed(digits);
}
function finalPosition(row: CalibrationJointRecord, raw: number | null): string {
  return raw === null ? "—" : (row.direction * raw + row.adjust_rad).toFixed(6);
}
function limit(row: CalibrationJointRecord): string {
  return `${row.effective_min_rad.toFixed(3)} … ${row.effective_max_rad.toFixed(3)}`;
}

export function CalibrationTablePage() {
  const [contract, setContract] = useState<CalibrationContractResponse | null>(null);
  const [table, setTable] = useState<CalibrationTableResponse | null>(null);
  const [selectedJoint, setSelectedJoint] = useState<CalibrationCommandJointName>("left_knee_joint");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [live, setLive] = useState<Partial<Record<CalibrationCommandJointName, LivePosition>>>({});

  const refresh = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [nextContract, nextTable] = await Promise.all([
        calibrationReadApi.contract(), calibrationReadApi.table(),
      ]);
      setContract(nextContract); setTable(nextTable);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  useEffect(() => {
    const onCalibrationUpdated = () => {
      void refresh();
    };

    window.addEventListener(
      'humanoid-calibration-updated',
      onCalibrationUpdated,
    );

    return () => {
      window.removeEventListener(
        'humanoid-calibration-updated',
        onCalibrationUpdated,
      );
    };
  }, [refresh]);
  const rows = table?.joints ?? [];
  const selectedRow = rows.find((r) => r.joint_name === selectedJoint) ?? null;

  useEffect(() => {
    if (!rows.length) return;
    let cancelled = false;
    const poll = async () => {
      const next: Partial<Record<CalibrationCommandJointName, LivePosition>> = {};
      await Promise.all(rows.filter(mapped).map(async (row) => {
        try {
          const res = await fetch(`${API_BASE}/api/calibration/actual/motor-state?can_number=${row.can_number}&motor_id=${row.motor_id}`, { cache: "no-store" });
          if (!res.ok) return;
          const body = await res.json() as { raw_position_rad?: number | null; fresh?: boolean };
          next[row.joint_name] = {
            rawPositionRad: typeof body.raw_position_rad === "number" ? body.raw_position_rad : null,
            fresh: body.fresh === true,
          };
        } catch { /* keep dashboard usable when live observer is unavailable */ }
      }));
      if (!cancelled) setLive(next);
    };
    void poll();
    const timer = window.setInterval(() => { void poll(); }, 2000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [table]);

  useEffect(() => {
    document.querySelector(`[data-calibration-joint-row="${selectedJoint}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selectedJoint]);

  return (
    <section className="calibration-table-page calibration-final-design">
      <header className="calibration-table-header calibration-final-header">
        <div>
          <h2>CALIBRATION</h2>
          <p>23 command joints · ENCOS calibration · {contract?.authorization_policy ?? "JOINT_LIMIT_ONLY"}</p>
        </div>
        <div className="calibration-final-badges">
          <span>Controller: position_trajectory_controller</span>
          <b>◆ {contract?.authorization_policy ?? "JOINT_LIMIT_ONLY"}</b>
          <button type="button" className="button" disabled={loading} onClick={() => void refresh()}>Refresh</button>
        </div>
      </header>

      {error && <div className="calibration-table-error"><strong>Calibration unavailable</strong><span>{error}</span></div>}

      <div className="calibration-final-workspace">
        <RobotJointSelector rows={rows} selectedJoint={selectedJoint} onSelect={setSelectedJoint} />
        <SelectedJointCalibrationPanel selectedJoint={selectedJoint} row={selectedRow} onChanged={refresh} />
      </div>

      <section className="calibration-overview-card">
        <div className="calibration-overview-heading">
          <h3>JOINT CALIBRATION OVERVIEW — {table?.joint_count ?? 23} JOINTS</h3>
          <div className="calibration-overview-legend">
            <span><i className="robot-joint-selector-dot pending"/>Pending</span>
            <span><i className="robot-joint-selector-dot mapped"/>Mapped</span>
            <span><i className="robot-joint-selector-dot calibrated"/>Calibrated</span>
          </div>
        </div>
        <div className="calibration-table-scroll">
          <table className="calibration-table">
            <thead><tr>
              <th>#</th><th>Joint</th><th>CAN</th><th>ID</th><th>Mapping</th>
              <th>Raw Position [rad]</th><th>Direction</th><th>Limit [rad]</th>
              <th>Adjust Value [rad]</th><th>Final Position [rad]</th><th>Status</th>
            </tr></thead>
            <tbody>
              {loading && !rows.length && <tr><td className="calibration-table-empty" colSpan={11}>Loading calibration table…</td></tr>}
              {rows.map((row) => {
                const selected = row.joint_name === selectedJoint;
                const raw = live[row.joint_name]?.rawPositionRad ?? null;
                return <tr key={row.joint_name} className={`calibration-table-row-selectable${selected ? " calibration-table-row-selected" : ""}`} data-calibration-joint-row={row.joint_name} onClick={() => setSelectedJoint(row.joint_name)}>
                  <td>{row.index + 1}</td>
                  <td><strong className="calibration-table-joint">{row.joint_name}</strong></td>
                  <td>{row.can_number ?? "—"}</td><td>{row.motor_id ?? "—"}</td>
                  <td><span className={`calibration-table-pill ${mapped(row) ? "mapped" : "muted"}`}>{mapped(row) ? "● Mapped" : "● Pending"}</span></td>
                  <td className="calibration-table-live">{num(raw)}{live[row.joint_name]?.fresh && <i className="calibration-live-dot"/>}</td>
                  <td>{row.direction > 0 ? "+1" : "-1"}</td>
                  <td>{limit(row)}</td>
                  <td>{row.adjust_rad.toFixed(6)}</td>
                  <td className="calibration-table-final">{finalPosition(row, raw)}</td>
                  <td><span className={`calibration-table-pill ${row.calibrated ? "calibrated" : "muted"}`}>{row.calibrated ? "● Calibrated" : "● Pending"}</span></td>
                </tr>;
              })}
            </tbody>
          </table>
        </div>
      </section>
    </section>
  );
}
