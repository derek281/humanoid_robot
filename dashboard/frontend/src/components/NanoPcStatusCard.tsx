import {
  useEffect,
  useState,
} from "react";

const API_BASE =
  import.meta.env.VITE_API_BASE
  ??
  `${window.location.protocol}//${window.location.hostname}:8000`;

type NanoPcStatus = {
  online: boolean;
  cpu_percent?: number;
  ram_percent?: number;
  disk_percent?: number;
  temperature_c?: number;
  uptime_sec?: number;
  observed_rate_hz?: number;
  simulation_only?: boolean;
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
  value:
    number
    |
    null
    |
    undefined,
  digits = 1,
): string {
  return finite(value)
    ? value.toFixed(digits)
    : "--";
}

function clampPercent(
  value:
    number
    |
    null
    |
    undefined,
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
  value:
    number
    |
    undefined,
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

function MetricTile({
  label,
  value,
  percent,
  unit,
  tone,
}: {
  label: string;
  value?: number;
  percent?: number;
  unit: string;
  tone: "cyan" | "blue" | "violet" | "amber";
}) {
  const hasValue =
    finite(value);

  const width =
    clampPercent(percent);

  return (
    <div
      className={
        `nanopc-premium-metric tone-${tone}`
      }
    >
      <div className="nanopc-premium-metric-top">
        <span>
          {label}
        </span>

        <strong>
          {
            hasValue
              ? `${fixed(value, 1)}${unit}`
              : "--"
          }
        </strong>
      </div>

      <div
        className="nanopc-premium-progress"
        aria-hidden="true"
      >
        <span
          style={{
            width:
              `${hasValue ? width : 0}%`,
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
                `${API_BASE}/api/compute/nanopc/telemetry`,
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

            setData({
              ...payload,
              online: true,
            });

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

  return (
    <section
      className="dashboard-card nanopc-status-card nanopc-premium-card"
    >
      <header className="nanopc-premium-header">
        <div className="nanopc-premium-title">
          <div className="nanopc-premium-title-row">
            <span className="nanopc-premium-device-mark">
              N
            </span>

            <div>
              <div className="dashboard-card-title">
                NanoPC T6
              </div>

              <div className="nanopc-premium-subtitle">
                CONTROL / SAFETY COMPUTER
              </div>
            </div>
          </div>
        </div>

        <span
          className={
            online
              ? "nanopc-premium-status is-online"
              : "nanopc-premium-status is-offline"
          }
        >
          <span
            className="nanopc-premium-status-dot"
            aria-hidden="true"
          />

          {
            online
              ? "VIRTUAL ONLINE"
              : "VIRTUAL OFFLINE"
          }
        </span>
      </header>

      <div className="nanopc-premium-resource-grid">
        <MetricTile
          label="CPU"
          value={data?.cpu_percent}
          percent={data?.cpu_percent}
          unit="%"
          tone="cyan"
        />

        <MetricTile
          label="RAM"
          value={data?.ram_percent}
          percent={data?.ram_percent}
          unit="%"
          tone="blue"
        />

        <MetricTile
          label="DISK"
          value={data?.disk_percent}
          percent={data?.disk_percent}
          unit="%"
          tone="violet"
        />

        <MetricTile
          label="CPU TEMP"
          value={data?.temperature_c}
          percent={data?.temperature_c}
          unit="°C"
          tone="amber"
        />
      </div>

      <div className="nanopc-premium-footer">
        <div className="nanopc-premium-footer-item">
          <span>
            DDS
          </span>

          <strong
            className={
              online
                ? "is-good"
                : "is-muted"
            }
          >
            {
              online
                ? "VISIBLE"
                : "--"
            }
          </strong>
        </div>

        <div className="nanopc-premium-footer-item">
          <span>
            RATE
          </span>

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

        <div className="nanopc-premium-footer-item">
          <span>
            UPTIME
          </span>

          <strong>
            {
              uptimeText(
                data?.uptime_sec,
              )
            }
          </strong>
        </div>
      </div>

      {
        error
        &&
        (
          <div className="nanopc-premium-error">
            <span aria-hidden="true">
              !
            </span>

            <strong>
              Telemetry unavailable
            </strong>
          </div>
        )
      }
    </section>
  );
}
