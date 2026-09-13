import {
  useEffect,
  useState,
} from "react";


const API_BASE =
  import.meta.env.VITE_API_BASE
  ||
  `${window.location.protocol}//${window.location.hostname}:8000`;


type NanoPcStatus = {
  online: boolean;
  runtime_mode?: string;

  cpu_percent?: number;
  ram_percent?: number;
  disk_percent?: number;
  temperature_c?: number;

  uptime_sec?: number;
  observed_rate_hz?: number;

  simulation_only?: boolean;
  virtual_fixture?: boolean;
  host_metrics?: boolean;

  physical_nanopc?: boolean;
  physical_transport?: boolean;
  physical_output?: boolean;
};


function finite(
  value: unknown,
): value is number {

  return (
    typeof value === "number"
    &&
    Number.isFinite(value)
  );
}


function fixed(
  value: number | null | undefined,
  digits = 1,
): string {

  return finite(value)
    ? value.toFixed(digits)
    : "--";
}


function clampPercent(
  value: number | null | undefined,
): number {

  if (!finite(value)) {
    return 0;
  }

  return Math.max(
    0,
    Math.min(
      100,
      value,
    ),
  );
}


function uptimeText(
  value: number | null | undefined,
): string {

  if (!finite(value)) {
    return "--";
  }

  const seconds =
    Math.max(
      0,
      Math.floor(value),
    );

  const days =
    Math.floor(
      seconds / 86400,
    );

  const hours =
    Math.floor(
      (seconds % 86400) / 3600,
    );

  const minutes =
    Math.floor(
      (seconds % 3600) / 60,
    );


  if (days > 0) {
    return `${days}d ${hours}h`;
  }

  return `${hours}h ${minutes}m`;
}


function MetricBar({
  label,
  value,
  percent,
  unit,
}: {
  label: string;
  value?: number;
  percent?: number;
  unit: string;
}) {

  const width =
    clampPercent(
      percent,
    );


  return (
    <div
      className="nanopc-metric"
    >

      <div
        className="nanopc-metric-head"
      >
        <span>
          {label}
        </span>

        <strong>
          {
            finite(value)
              ? `${value.toFixed(1)}${unit}`
              : "--"
          }
        </strong>
      </div>


      <div
        className="nanopc-progress-track"
      >
        <div
          className="nanopc-progress-fill"
          style={{
            width: `${width}%`,
          }}
        />
      </div>

    </div>
  );
}


export function NanoPcStatusCard() {

  const [
    data,
    setData,
  ] =
    useState<NanoPcStatus | null>(
      null,
    );


  const [
    error,
    setError,
  ] =
    useState<string | null>(
      null,
    );


  useEffect(
    () => {

      let active = true;


      const refresh =
        async () => {

          try {

            const response =
              await fetch(
                `${API_BASE}/api/compute/nanopc/status`,
                {
                  cache: "no-store",
                },
              );


            if (!response.ok) {
              throw new Error(
                `HTTP ${response.status}`,
              );
            }


            const payload =
              await response.json();


            if (!active) {
              return;
            }


            const validVirtualSource =
              payload?.simulation_only === true
              &&
              payload?.physical_nanopc === false
              &&
              payload?.physical_transport === false
              &&
              payload?.physical_output === false;


            if (!validVirtualSource) {

              setData(
                null,
              );

              setError(
                "UNVALIDATED SOURCE",
              );

              return;
            }


            setData(payload);

            setError(
              null,
            );


          } catch (exception) {

            if (!active) {
              return;
            }


            setData(
              null,
            );

            setError(
              exception instanceof Error
                ? exception.message
                : String(exception),
            );
          }
        };


      void refresh();


      const timer =
        window.setInterval(
          () => {
            void refresh();
          },
          1000,
        );


      return () => {

        active = false;

        window.clearInterval(
          timer,
        );
      };
    },
    [],
  );


  const online =
    data?.online === true;


  const mode =
    data?.runtime_mode
    ??
    (
      data?.physical_nanopc === true
        ? "real"
        : data?.virtual_fixture === true
          ? "virtual"
          : data?.simulation_only === true
            ? "virtual"
            : "unknown"
    );


  const sourceLabel =
    mode === "virtual"
      ? (
          online
            ? "VIRTUAL ONLINE"
            : "VIRTUAL OFFLINE"
        )
      : mode === "real"
        ? (
            online
              ? "REAL ONLINE"
              : "REAL OFFLINE"
          )
        : (
            online
              ? "ONLINE"
              : "OFFLINE"
          );

  return (
    <section
      className="dashboard-card nanopc-status-card"
    >

      <header
        className="nanopc-status-header"
      >

        <div>

          <div
            className="dashboard-card-title"
          >
            NanoPC T6
          </div>

          <div
            className="dashboard-muted"
          >
            Robot control / safety computer
          </div>

        </div>


        <span
          className={
            online
              ? "dashboard-status-ok"
              : "dashboard-status-warning"
          }
        >
          {sourceLabel}
        </span>

      </header>


      <div
        className="nanopc-resource-grid"
      >

        <MetricBar
          label="CPU"
          value={data?.cpu_percent}
          percent={data?.cpu_percent}
          unit="%"
        />


        <MetricBar
          label="RAM"
          value={data?.ram_percent}
          percent={data?.ram_percent}
          unit="%"
        />


        <MetricBar
          label="DISK"
          value={data?.disk_percent}
          percent={data?.disk_percent}
          unit="%"
        />


        <MetricBar
          label="CPU TEMP"
          value={data?.temperature_c}
          percent={data?.temperature_c}
          unit="°C"
        />

      </div>


      <div
        className="nanopc-engineering-lines"
      >

        <div>
          <span>Role</span>
          <strong>
            CONTROL / SAFETY
          </strong>
        </div>


        <div>
          <span>Uptime</span>
          <strong>
            {
              uptimeText(
                data?.uptime_sec,
              )
            }
          </strong>
        </div>


        <div>
          <span>ROS 2 DDS</span>
          <strong>
            {
              online
                ? "VISIBLE"
                : "NOT CONNECTED"
            }
          </strong>
        </div>


        <div>
          <span>Telemetry</span>
          <strong>
            {
              finite(
                data?.observed_rate_hz,
              )
                ? `${fixed(
                    data?.observed_rate_hz,
                    1,
                  )} Hz`
                : "--"
            }
          </strong>
        </div>


        <div>
          <span>
            Actuator authority
          </span>

          <strong>
            TARGET OWNER
          </strong>
        </div>


        <div>
          <span>
            Physical NanoPC
          </span>

          <strong>
            false
          </strong>
        </div>


        <div>
          <span>
            Physical transport
          </span>

          <strong>
            false
          </strong>
        </div>

      </div>


      {
        error
        &&
        (
          <div
            className="dashboard-muted nanopc-status-error"
          >
            {error}
          </div>
        )
      }

    </section>
  );
}
