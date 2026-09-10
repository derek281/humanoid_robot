import { useEffect, useMemo, useState } from "react";

type JetsonTelemetry = {
  ok?: boolean;
  online?: boolean;

  cpu_percent?: number;
  gpu_percent?: number;
  ram_percent?: number;
  disk_percent?: number;

  cpu_temperature_c?: number;
  gpu_temperature_c?: number;

  // Keep several aliases so this UI remains compatible with
  // the current/future Jetson telemetry naming.
  power_w?: number;
  power_watts?: number;
  power_draw_w?: number;

  gpu_architecture?: string;
  thermal_state?: string;
  throttled?: boolean;
  observed_rate_hz?: number;

  simulation_only?: boolean;
  physical_jetson?: boolean;
  host_metrics?: boolean;
  actuator_authority?: boolean;
  physical_output?: boolean;
  physical_transport?: boolean;
};

const API_BASE = "http://localhost:8000";

function clamp(value: number, min = 0, max = 100) {
  return Math.min(max, Math.max(min, value));
}

function numberOr(
  ...values: Array<number | undefined>
): number | undefined {
  return values.find((value) => typeof value === "number");
}

function valueText(value: number | undefined, suffix = "%") {
  return typeof value === "number"
    ? `${value.toFixed(1)}${suffix}`
    : "--";
}

type ProgressRowProps = {
  label: string;
  value?: number;
  max?: number;
  suffix?: string;
};

function ProgressRow({
  label,
  value,
  max = 100,
  suffix = "%",
}: ProgressRowProps) {
  const percent =
    typeof value === "number"
      ? clamp((value / max) * 100)
      : 0;

  return (
    <div
      className="jetson-progress-row"
      style={{
        display: "grid",
        gap: "5px",
      }}
    >
      <div
        className="jetson-progress-heading"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "12px",
        }}
      >
        <span
          style={{
            fontSize: "10px",
            letterSpacing: "0.04em",
            color: "var(--dashboard-muted, #8fb8dc)",
          }}
        >
          {label}
        </span>

        <strong
          style={{
            fontSize: "14px",
            color: "var(--dashboard-text, #ffffff)",
          }}
        >
          {valueText(
            value,
            suffix === "%"
              ? "%"
              : ` ${suffix}`,
          )}
        </strong>
      </div>

      <div
        className="jetson-progress-track"
        style={{
          position: "relative",
          width: "100%",
          height: "8px",
          overflow: "hidden",
          borderRadius: "999px",
          background: "rgba(255,255,255,0.07)",
          border: "1px solid rgba(120,170,210,0.16)",
        }}
      >
        <div
          className="jetson-progress-fill"
          style={{
            width: `${percent}%`,
            height: "100%",
            borderRadius: "inherit",
            background:
              "var(--dashboard-accent, #35c7ff)",
            transition: "width 300ms ease",
          }}
        />

        <span className="jetson-progress-track-value">
          {
            valueText(
              value,
              suffix === "%"
                ? "%"
                : ` ${suffix}`,
            )
          }
        </span>

      </div>
    </div>
  );
}

async function fetchJetsonTelemetry(): Promise<JetsonTelemetry> {
  const response = await fetch(
    `${API_BASE}/api/compute/jetson/telemetry`,
    {
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error(
      `Jetson compute HTTP ${response.status}`,
    );
  }

  const data =
    (await response.json()) as JetsonTelemetry;

  const commonSafe =
    data.actuator_authority === false &&
    data.physical_output === false &&
    data.host_metrics === true;

  const virtualSafe =
    data.simulation_only === true &&
    data.physical_jetson === false &&
    data.physical_transport === false;

  const physicalSafe =
    data.simulation_only === false &&
    data.physical_jetson === true &&
    data.physical_transport === true;

  if (
    !commonSafe ||
    (!virtualSafe && !physicalSafe)
  ) {
    throw new Error(
      "Unsafe Jetson compute contract",
    );
  }

  return data;
}
function clampPercent(
  value?: number,
) {
  if (
    typeof value !== "number"
    ||
    !Number.isFinite(value)
  ) {
    return 0;
  }

  return Math.max(
    0,
    Math.min(100, value),
  );
}


function ProgressMetric({
  label,
  value,
}: {
  label: string;
  value?: number;
}) {

  const percent =
    clampPercent(value);

  return (
    <div className="jetson-progress-metric">

      <div className="jetson-progress-header">
        <span>{label}</span>

        <strong>
          {
            typeof value === "number"
              ?
              `${value.toFixed(1)}%`
              :
              "--"
          }
        </strong>
      </div>

      <div className="jetson-progress-track">

        <div
          className="jetson-progress-fill"
          style={{
            width: `${percent}%`,
          }}
        />

        <span className="jetson-progress-value">
          {
            typeof value === "number"
              ?
              `${value.toFixed(1)}%`
              :
              "--"
          }
        </span>

      </div>

    </div>
  );
}

export function JetsonComputeCard() {
  const [telemetry, setTelemetry] =
    useState<JetsonTelemetry | null>(null);

  useEffect(() => {
    let active = true;

    const refresh = async () => {
      try {
        const next =
          await fetchJetsonTelemetry();

        if (active) {
          setTelemetry(next);
        }
      } catch {
        if (active) {
          setTelemetry(null);
        }
      }
    };

    void refresh();

    const timer = window.setInterval(
      () => {
        void refresh();
      },
      500,
    );

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const powerW = useMemo(
    () =>
      numberOr(
        telemetry?.power_w,
        telemetry?.power_watts,
        telemetry?.power_draw_w,
      ),
    [telemetry],
  );

  const online =
    telemetry !== null &&
    telemetry.online !== false;

  return (
    <section
      className="dashboard-card jetson-compute-card"
    >
      <header
        className="jetson-compute-header"
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: "12px",
          marginBottom: "14px",
        }}
      >
        <div>
          <div className="dashboard-card-title">
            Jetson Orin NX
          </div>

          <div className="dashboard-muted">
            Virtual perception / AI compute monitoring
          </div>
        </div>

        <span
          className={
            online
              ? "dashboard-status-ok"
              : "dashboard-status-warning"
          }
        >
          {online
            ? "VIRTUAL ONLINE"
            : "OFFLINE"}
        </span>
      </header>

      {/* Two-column resource/temperature progress-bar grid. */}
      <div
        className="jetson-progress-list"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          columnGap: "12px",
          rowGap: "14px",
          marginBottom: "14px",
        }}
      >
        <ProgressRow
          label="CPU"
          value={telemetry?.cpu_percent}
        />

        <ProgressRow
          label="GPU"
          value={telemetry?.gpu_percent}
        />

        <ProgressRow
          label="RAM"
          value={telemetry?.ram_percent}
        />

        <ProgressRow
          label="DISK"
          value={telemetry?.disk_percent}
        />

        <ProgressRow
          label="CPU TEMP"
          value={telemetry?.cpu_temperature_c}
          max={100}
          suffix="°C"
        />

        <ProgressRow
          label="GPU TEMP"
          value={telemetry?.gpu_temperature_c}
          max={100}
          suffix="°C"
        />
      </div>

      {/* POWER remains numeric-only: no progress bar. */}
      <div
        className="jetson-power-row"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "12px",
          padding: "8px 0 10px",
          marginBottom: "4px",
          borderBottom:
            "1px solid rgba(120,170,210,0.14)",
        }}
      >
        <span
          style={{
            fontSize: "10px",
            letterSpacing: "0.04em",
            color: "var(--dashboard-muted, #8fb8dc)",
          }}
        >
          POWER
        </span>

        <strong
          style={{
            fontSize: "15px",
            color: "var(--dashboard-text, #ffffff)",
          }}
        >
          {typeof powerW === "number"
            ? `${powerW.toFixed(1)} W`
            : "--"}
        </strong>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Role</span>
        <span>PERCEPTION / AI COMPUTE</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>GPU architecture</span>
        <span>
          {telemetry?.gpu_architecture ??
            "Virtual NVIDIA Jetson Orin"}
        </span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Thermal state</span>
        <span>
          {telemetry?.thermal_state ?? "--"}
        </span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Throttled</span>
        <span>
          {telemetry
            ? String(telemetry.throttled ?? false)
            : "--"}
        </span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Telemetry</span>
        <span>
          {typeof telemetry?.observed_rate_hz ===
          "number"
            ? `${telemetry.observed_rate_hz.toFixed(
                2,
              )} Hz`
            : "--"}
        </span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Actuator authority</span>
        <span>false</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Physical Jetson</span>
        <span>false</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Physical transport</span>
        <span>false</span>
      </div>
    </section>
  );
}
