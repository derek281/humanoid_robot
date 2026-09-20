import React, { useEffect, useMemo, useState } from "react";

import {
  getThermalStatus,
  jointThermalSeverity,
  thermalVisualForSeverity,
  type ThermalSeverity,
  type ThermalStatus,
} from "../thermalApi";


export type JointTelemetryRow = {
  name: string;
  q: number;
  dq: number;
  dq_des?: number;
  kp: number;
  kd: number;
  tau_ff: number;
  tau_cmd: number;
  tau_measured?: number;
  error?: number;
  temperature?: number;
  temp?: number;
  current_a?: number | null;
  estimated_torque_nm?: number | null;
  estimated_torque_raw_nm?: number | null;
  torque_verified?: boolean;
  motor_temperature_c?: number | null;
  mos_temperature_c?: number | null;
  joint_aux_fresh?: boolean;
  commandable?: boolean;
};

type JointHistoryPoint = {
  t: number;
  q: number;
};

type JointMonitorPanelProps = {
  joints: JointTelemetryRow[];
};

function clampRange(min: number, max: number) {
  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return { min: -1, max: 1 };
  }

  if (min === max) {
    return {
      min: min - 1,
      max: max + 1,
    };
  }

  const pad = (max - min) * 0.1;

  return {
    min: min - pad,
    max: max + pad,
  };
}

function buildPath(
  values: number[],
  width: number,
  height: number,
  min: number,
  max: number,
) {
  const padX = 16;
  const padY = 14;
  const usableW = width - padX * 2;
  const usableH = height - padY * 2;

  if (values.length === 0) {
    return "";
  }

  return values
    .map((value, index) => {
      const x =
        padX +
        (values.length === 1
          ? usableW / 2
          : (index / (values.length - 1)) * usableW);

      const ratio = (value - min) / (max - min);
      const y = padY + (1 - ratio) * usableH;

      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
}

function JointChart(props: {
  jointName: string;
  samples: JointHistoryPoint[];
  thermalSeverity: ThermalSeverity;
}) {
  const {
    jointName,
    samples,
    thermalSeverity,
  } = props;

  const width = 700;
  const height = 300;

  const values = samples.map(
    (sample) => sample.q
  );
  const range = clampRange(
    Math.min(...values),
    Math.max(...values),
  );

  const qPath = buildPath(
    samples.map((sample) => sample.q),
    width,
    height,
    range.min,
    range.max,
  );
const thermalVisual =
    thermalVisualForSeverity(
      thermalSeverity,
    );

  return (
    <div
      style={{
        border: `1px solid ${thermalVisual.border}`,
        borderRadius: 10,
        padding: 12,
        background:
          thermalSeverity === "normal"
            ? "rgba(255,255,255,0.02)"
            : thermalVisual.rowBackground,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 8,
        }}
      >
        <div
          style={{
            fontWeight: 600,
            color: thermalVisual.foreground,
          }}
        >
          {jointName}
        </div>
        <div style={{ display: "flex", gap: 16, fontSize: 12 }}>
          <span>q = solid</span>
          <span>
            range [{range.min.toFixed(3)}, {range.max.toFixed(3)}]
          </span>
        </div>
      </div>

      {samples.length < 2 ? (
        <div style={{ opacity: 0.7, fontSize: 13 }}>
          Waiting for enough samples...
        </div>
      ) : (
        <svg
          width="100%"
          viewBox={`0 0 ${width} ${height}`}
          style={{
            display: "block",
            borderRadius: 8,
            background: "rgba(0,0,0,0.18)",
          }}
        >
          {/* Horizontal grid */}
          {Array.from({ length: 9 }).map((_, index) => {
            const padY = 14;
            const usableH = height - padY * 2;

            const y =
              padY
              + (index / 8) * usableH;

            return (
              <line
                key={`h-grid-${index}`}
                x1="16"
                x2={width - 16}
                y1={y}
                y2={y}
                stroke={
                  index === 4
                    ? "rgba(100,190,255,0.22)"
                    : "rgba(100,190,255,0.09)"
                }
                strokeWidth={
                  index === 4 ? "1.2" : "1"
                }
              />
            );
          })}

          {/* Vertical grid */}
          {Array.from({ length: 11 }).map((_, index) => {
            const padX = 16;
            const usableW = width - padX * 2;

            const x =
              padX
              + (index / 10) * usableW;

            return (
              <line
                key={`v-grid-${index}`}
                x1={x}
                x2={x}
                y1="14"
                y2={height - 14}
                stroke={
                  index === 5
                    ? "rgba(100,190,255,0.18)"
                    : "rgba(100,190,255,0.065)"
                }
                strokeWidth="1"
              />
            );
          })}

          <path
            d={qPath}
            fill="none"
            stroke="#4fc3f7"
            strokeWidth="2"
          />
        </svg>
      )}
    </div>
  );
}

export default function JointMonitorPanel(
  props: JointMonitorPanelProps,
) {
  const { joints } = props;

  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [history, setHistory] = useState<Record<string, JointHistoryPoint[]>>(
    {},
  );

  const [thermalStatus, setThermalStatus] =
    useState<ThermalStatus | null>(
      null,
    );

  useEffect(() => {
    let active = true;

    async function pollThermal() {
      try {
        const next =
          await getThermalStatus();

        if (active) {
          setThermalStatus(next);
        }
      } catch {
        if (active) {
          setThermalStatus(null);
        }
      }
    }

    void pollThermal();

    const timer =
      window.setInterval(
        pollThermal,
        500,
      );

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    if (joints.length === 0) {
      return;
    }

    setSelected((prev) => {
      if (Object.keys(prev).length > 0) {
        return prev;
      }

      return {
        [joints[0].name]: true,
      };
    });
  }, [joints]);

  useEffect(() => {
    if (joints.length === 0) {
      return;
    }

    const now = Date.now();

    setHistory((prev) => {
      const next: Record<string, JointHistoryPoint[]> = { ...prev };

      for (const joint of joints) {
        const arr = [...(next[joint.name] ?? [])];

        arr.push({
          t: now,
          q: joint.q,
});

        next[joint.name] = arr.slice(-240);
      }

      return next;
    });
  }, [joints]);

  const selectedJointNames = useMemo(() => {
    return joints
      .filter((joint) => selected[joint.name])
      .map((joint) => joint.name);
  }, [joints, selected]);

  function toggleJoint(name: string) {
    setSelected((prev) => ({
      ...prev,
      [name]: !prev[name],
    }));
  }

  function checkAll() {
    const next: Record<string, boolean> = {};
    for (const joint of joints) {
      next[joint.name] = true;
    }
    setSelected(next);
  }

  function clearAll() {
    setSelected({});
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div
        style={{
          display: "flex",
          gap: 8,
          alignItems: "center",
          flexWrap: "wrap",
        }}
      >
        <button type="button" onClick={checkAll}>
          Check All
        </button>

        <button type="button" onClick={clearAll}>
          Clear All
        </button>

        <div style={{ opacity: 0.8 }}>
          Selected joints: {selectedJointNames.length}
        </div>
      </div>

      <div style={{ display: "grid", gap: 12 }}>
        {selectedJointNames.length === 0 ? (
          <div
            style={{
              border: "1px solid rgba(255,255,255,0.12)",
              borderRadius: 10,
              padding: 16,
              opacity: 0.8,
            }}
          >
            Check one or more joints to show graph.
          </div>
        ) : (
          selectedJointNames.map((name) => (
            <JointChart
              key={name}
              jointName={name}
              samples={history[name] ?? []}
              thermalSeverity={
                jointThermalSeverity(
                  name,
                  thermalStatus,
                )
              }
            />
          ))
        )}
      </div>

      <div
        style={{
          overflowX: "auto",
          border: "1px solid rgba(255,255,255,0.10)",
          borderRadius: 10,
        }}
      >
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr>
              <th
                style={{
                  width: 54,
                  minWidth: 54,
                  maxWidth: 54,
                  textAlign: "center",
                  padding: 8,
                }}
              >
                No.
              </th>

              <th
                style={{
                  width: 68,
                  minWidth: 68,
                  maxWidth: 68,
                  textAlign: "center",
                  padding: 8,
                }}
              >
                Graph
              </th>

              <th
                style={{
                  minWidth: 170,
                  textAlign: "left",
                  padding: 10,
                }}
              >
                Joint
              </th>
              <th style={{ textAlign: "right", padding: 10 }}>q</th>
              <th style={{ textAlign: "right", padding: 10 }}>dq</th>
              <th style={{ textAlign: "right", padding: 10 }}>Kp</th>
              <th style={{ textAlign: "right", padding: 10 }}>Kd</th>
              <th style={{ textAlign: "right", padding: 10 }}>tau_ff</th>
              <th style={{ textAlign: "right", padding: 10 }}>tau_cmd</th>
              <th style={{ textAlign: "right", padding: 10 }}>Current (A)</th>
              <th style={{ textAlign: "right", padding: 10 }}>Moment (N·m)</th>
              <th style={{ textAlign: "right", padding: 10 }}>Motor Temp</th>
              <th style={{ textAlign: "right", padding: 10 }}>MOS Temp</th>
            </tr>
          </thead>

          <tbody>
            {joints.map((joint, index) => {

              const temp =
                joint.temperature ?? joint.temp ?? 0;

              const currentA =
                joint.current_a ?? null;

              const momentNm =
                joint.torque_verified
                  ? (joint.estimated_torque_nm ?? null)
                  : null;

              const motorTempC =
                joint.motor_temperature_c
                ?? temp;

              const mosTempC =
                joint.mos_temperature_c ?? null;

              const thermalSeverity =
                jointThermalSeverity(
                  joint.name,
                  thermalStatus,
                );

              const thermalVisual =
                thermalVisualForSeverity(
                  thermalSeverity,
                );

              return (
                <tr
                  key={joint.name}
                  style={{
                    borderTop:
                      "1px solid rgba(255,255,255,0.06)",
                    background:
                      thermalVisual.rowBackground,
                  }}
                >
                  <td
                    style={{
                      width: 54,
                      minWidth: 54,
                      maxWidth: 54,
                      textAlign: "center",
                      padding: 8,
                    }}
                  >
                    {index + 1}
                  </td>

                  <td
                    style={{
                      width: 68,
                      minWidth: 68,
                      maxWidth: 68,
                      textAlign: "center",
                      padding: 8,
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={!!selected[joint.name]}
                      onChange={() => toggleJoint(joint.name)}
                    />
                  </td>

                  <td
                    style={{
                      padding: 10,
                      color:
                        thermalVisual.foreground,
                      fontWeight:
                        thermalSeverity === "normal"
                          ? 400
                          : 700,
                    }}
                  >
                    {joint.name}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {joint.q.toFixed(3)}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {joint.dq.toFixed(3)}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {joint.kp.toFixed(1)}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {joint.kd.toFixed(1)}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {joint.tau_ff.toFixed(2)}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {joint.tau_cmd.toFixed(2)}
                  </td>

                  <td style={{ textAlign: "right", padding: 10 }}>
                    {currentA == null
                      ? "—"
                      : `${currentA.toFixed(3)} A`}
                  </td>

<td
                    style={{ textAlign: "right", padding: 10 }}
                    title={
                      joint.torque_verified
                        ? "Verified estimated joint moment"
                        : "Torque constant not verified"
                    }
                  >
                    {momentNm == null
                      ? "N/A"
                      : `${momentNm.toFixed(3)} N·m`}
                  </td>

<td
                    style={{
                      textAlign: "right",
                      padding: 10,
                      color:
                        thermalVisual.foreground,
                      fontWeight:
                        thermalSeverity === "normal"
                          ? 400
                          : 800,
                    }}
                  >
                    {motorTempC == null
                      ? "—"
                      : `${motorTempC.toFixed(1)}°C`}
                  </td>

<td style={{ textAlign: "right", padding: 10 }}>
                    {mosTempC == null
                      ? "—"
                      : `${mosTempC.toFixed(1)}°C`}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}