import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  getLidarScan,
  getLidarStatus,
  type LidarScan,
  type LidarStatus,
} from "../lidarApi";

const API_BASE =
  (
    import.meta.env.VITE_API_BASE
    ??
    import.meta.env.VITE_API_BASE_URL
    ??
    "http://127.0.0.1:8000"
  ).replace(
    /\/$/,
    "",
  );

const DISPLAY_RANGES_M = [40, 20, 10, 5] as const;
const VIEW_SIZE = 560;
const VIEW_RADIUS = 226;

interface PlotPoint {
  x: number;
  y: number;
  index: number;
}

interface RateItem {
  topic?: string;
  online?: boolean;
  rate_hz?: number;
  age_sec?: number | null;
  message_count?: number;
}

interface PublishRateResponse {
  items?: {
    lidar?: RateItem;
  };
}

type MetricKind =
  | "rate"
  | "nearest"
  | "farthest"
  | "coverage";

function MetricIcon(
  {
    kind,
  }:
  {
    kind: MetricKind;
  },
) {
  if (kind === "rate") {
    return (
      <svg viewBox="0 0 28 28" aria-hidden="true">
        <polyline
          points="2,16 7,16 10,6 14,23 18,10 21,16 26,16"
        />
      </svg>
    );
  }

  if (kind === "nearest") {
    return (
      <svg viewBox="0 0 28 28" aria-hidden="true">
        <path d="M5 21 L22 21" />
        <path d="M7 19 L19 8 L19 19 Z" />
        <circle cx="19" cy="8" r="2" />
      </svg>
    );
  }

  if (kind === "farthest") {
    return (
      <svg viewBox="0 0 28 28" aria-hidden="true">
        <circle cx="14" cy="14" r="9" />
        <circle cx="14" cy="14" r="2" />
        <path d="M14 3 V7" />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 28 28" aria-hidden="true">
      <circle cx="14" cy="14" r="10" />
      <path d="M14 4 A10 10 0 0 1 24 14" />
      <path d="M14 24 A10 10 0 0 1 4 14" />
    </svg>
  );
}

function DetailIcon(
  {
    kind,
  }:
  {
    kind:
      | "type"
      | "frame"
      | "mode"
      | "rate"
      | "samples"
      | "age"
      | "transport";
  },
) {
  if (kind === "type") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M6 3 H14 L18 7 V21 H6 Z" />
        <path d="M14 3 V8 H18" />
        <path d="M9 12 H15 M9 16 H15" />
      </svg>
    );
  }

  if (kind === "frame") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 3 L20 8 L12 13 L4 8 Z" />
        <path d="M4 8 V16 L12 21 V13" />
        <path d="M20 8 V16 L12 21" />
      </svg>
    );
  }

  if (kind === "mode") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="8" />
        <path d="M12 2 V5 M12 19 V22 M2 12 H5 M19 12 H22" />
        <circle cx="12" cy="12" r="2" />
      </svg>
    );
  }

  if (kind === "rate") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 16 L8 16 L10 7 L14 19 L16 12 L20 12" />
      </svg>
    );
  }

  if (kind === "samples") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="6" cy="12" r="2" />
        <circle cx="12" cy="7" r="2" />
        <circle cx="18" cy="12" r="2" />
        <circle cx="12" cy="17" r="2" />
        <path d="M8 11 L10 8 M14 8 L16 11 M16 13 L14 16 M10 16 L8 13" />
      </svg>
    );
  }

  if (kind === "age") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="8" />
        <path d="M12 7 V12 L16 14" />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="6" cy="6" r="3" />
      <circle cx="18" cy="12" r="3" />
      <circle cx="6" cy="18" r="3" />
      <path d="M9 7 L15 10 M15 14 L9 17" />
    </svg>
  );
}

function formatRange(
  value: number | null | undefined,
): string {
  return (
    typeof value === "number"
    &&
    Number.isFinite(value)
  )
    ? `${value.toFixed(2)} m`
    : "-- m";
}

function formatRate(
  value: number | null | undefined,
): string {
  return (
    typeof value === "number"
    &&
    Number.isFinite(value)
  )
    ? `${value.toFixed(1)} Hz`
    : "-- Hz";
}

export default function SensorLidarCard() {
  const [zoomLevel, setZoomLevel] = useState(0);
  const displayRangeM = DISPLAY_RANGES_M[zoomLevel];
  const [
    status,
    setStatus,
  ] = useState<LidarStatus | null>(
    null,
  );

  const [
    scan,
    setScan,
  ] = useState<LidarScan | null>(
    null,
  );

  const [
    error,
    setError,
  ] = useState<string | null>(
    null,
  );

  const [
    topicRateHz,
    setTopicRateHz,
  ] = useState<number | null>(
    null,
  );

  const [
    topicOnline,
    setTopicOnline,
  ] = useState<boolean>(
    false,
  );

  useEffect(
    () => {
      let active = true;

      const refreshStatus =
        async () => {
          try {
            const next =
              await getLidarStatus();

            if (!active) {
              return;
            }

            setStatus(next);
          } catch (exception) {
            if (!active) {
              return;
            }

            setError(
              exception instanceof Error
                ? exception.message
                : String(exception),
            );
          }
        };

      const refreshScan =
        async () => {
          try {
            const next =
              await getLidarScan();

            if (!active) {
              return;
            }

            setScan(next);
            setError(null);
          } catch (exception) {
            if (!active) {
              return;
            }

            /*
             * Preserve the last valid scan.
             * Only the runtime status changes.
             */
            setError(
              exception instanceof Error
                ? exception.message
                : String(exception),
            );
          }
        };

      const refreshRate =
        async () => {
          try {
            const response =
              await fetch(
                `${API_BASE}/api/publish-rates`,
                {
                  cache: "no-store",
                },
              );

            if (!response.ok) {
              throw new Error(
                `publish-rates HTTP ${response.status}`,
              );
            }

            const payload =
              (
                await response.json()
              ) as PublishRateResponse;

            if (!active) {
              return;
            }

            const lidar =
              payload.items?.lidar;

            setTopicRateHz(
              typeof lidar?.rate_hz === "number"
                ? lidar.rate_hz
                : null,
            );

            setTopicOnline(
              lidar?.online === true,
            );
          } catch {
            if (!active) {
              return;
            }

            setTopicRateHz(null);
            setTopicOnline(false);
          }
        };

      void refreshStatus();
      void refreshScan();
      void refreshRate();

      const statusTimer =
        window.setInterval(
          () => {
            void refreshStatus();
          },
          1000,
        );

      const scanTimer =
        window.setInterval(
          () => {
            void refreshScan();
          },
          200,
        );

      const rateTimer =
        window.setInterval(
          () => {
            void refreshRate();
          },
          1000,
        );

      return () => {
        active = false;

        window.clearInterval(
          statusTimer,
        );

        window.clearInterval(
          scanTimer,
        );

        window.clearInterval(
          rateTimer,
        );
      };
    },
    [],
  );

  const points =
    useMemo(
      () => {
        const result: PlotPoint[] = [];

        if (!scan) {
          return result;
        }

        for (
          let index = 0;
          index < scan.ranges.length;
          index += 2
        ) {
          const range =
            scan.ranges[index];

          if (
            typeof range !== "number"
            ||
            !Number.isFinite(range)
            ||
            range <= 0
            ||
            range > displayRangeM
          ) {
            continue;
          }

          const angle =
            scan.angle_min
            +
            index
            *
            scan.angle_increment;

          const radius =
            (
              range
              /
              displayRangeM
            )
            *
            VIEW_RADIUS;

          const x =
            radius
            *
            Math.sin(angle);

          const y =
            -
            radius
            *
            Math.cos(angle);

          result.push(
            {
              x,
              y,
              index,
            },
          );
        }

        return result;
      },
      [
        scan,
        displayRangeM,
      ],
    );

  const online =
    status?.ok === true
    &&
    status.online === true;

  const nearest =
    scan?.minimum_range_m;

  const farthest =
    scan?.maximum_range_m;

  const coverageDeg =
    scan
      ? Math.abs(
          scan.angle_max
          -
          scan.angle_min,
        )
        *
        180
        /
        Math.PI
      : 360;

  const runtimeMessage =
    error
    ??
    (
      online
        ? "Receiving /lidar/scan"
        : "LiDAR topic offline"
    );

  const runtimeClass =
    error
      ? "sensor22-runtime sensor22-runtime-error"
      : (
          online
            ? "sensor22-runtime sensor22-runtime-ok"
            : "sensor22-runtime sensor22-runtime-warn"
        );

  const frame =
    scan?.frame_id
    ??
    status?.frame_id
    ??
    "—";

  const scanMode =
    scan?.scan_mode
    ??
    status?.scan_mode
    ??
    "—";

  const configuredRate =
    scan?.configured_rate_hz
    ??
    status?.configured_rate_hz;

  const ageSec =
    status?.age_sec;

  const tickAngles =
    Array.from(
      {
        length: 72,
      },
      (_, index) =>
        (
          index
          *
          360
        )
        /
        72,
    );

  return (
    <section
      className="dashboard-card sensor22-lidar-card"
      aria-label="SLAMTEC LPX-T1M4 LiDAR sensor card"
    >
      <div
        className="sensor22-frame-corner sensor22-frame-corner-tl"
        aria-hidden="true"
      />
      <div
        className="sensor22-frame-corner sensor22-frame-corner-tr"
        aria-hidden="true"
      />
      <div
        className="sensor22-frame-corner sensor22-frame-corner-bl"
        aria-hidden="true"
      />
      <div
        className="sensor22-frame-corner sensor22-frame-corner-br"
        aria-hidden="true"
      />

      <header
        className="sensor22-header"
      >
        <div
          className="sensor22-identity"
        >
          <div
            className="sensor22-lidar-mark"
            aria-hidden="true"
          >
            <span />
            <span />
            <span />
            <i />
          </div>

          <div
            className="sensor22-identity-copy"
          >
            <div
              className="sensor22-kicker"
            >
              LiDAR module
            </div>

            <h3>
              SLAMTEC LPX-T1M4
            </h3>

            <p>
              360° LiDAR · 0.15–40.0 m · /lidar/scan
            </p>
          </div>
        </div>

        <div
          className="sensor22-mission-copy"
        >
          <strong>
            ROBOTICS FOR
          </strong>
          <strong>
            A BRIGHTER TOMORROW
          </strong>

          <div
            className="sensor22-mission-slashes"
            aria-hidden="true"
          >
            <span />
            <span />
            <span />
            <span />
            <span />
          </div>

          <small>
            PERCEPTION
            <b>·</b>
            NAVIGATION
            <b>·</b>
            REAL-WORLD AI
          </small>
        </div>

        <div
          className={
            online
              ? "sensor22-state is-online"
              : "sensor22-state is-offline"
          }
        >
          <span />
          {
            online
              ? "ONLINE"
              : "OFFLINE"
          }
        </div>
      </header>

      <div
        className="sensor22-main"
      >
        <section
          className="sensor22-scan-panel"
        >
          <div
            className="sensor22-panel-title"
          >
            <div
              className="sensor22-panel-title-left"
            >
              <span
                className="sensor22-wave-icon"
                aria-hidden="true"
              >
                <i />
                <i />
                <i />
                <i />
                <i />
              </span>

              <strong>
                LiDAR scan
              </strong>
            </div>

            <div className="sensor22-zoom-controls" role="group" aria-label="LiDAR scan zoom">
              <button
                type="button"
                aria-label="Zoom out LiDAR scan"
                title="Zoom out"
                disabled={zoomLevel === 0}
                onClick={() => setZoomLevel(level => Math.max(0, level - 1))}
              >−</button>
              <output aria-live="polite" aria-label="LiDAR display radius">{displayRangeM} m</output>
              <button
                type="button"
                aria-label="Zoom in LiDAR scan"
                title="Zoom in"
                disabled={zoomLevel === DISPLAY_RANGES_M.length - 1}
                onClick={() => setZoomLevel(level => Math.min(DISPLAY_RANGES_M.length - 1, level + 1))}
              >+</button>
            </div>
          </div>

          <div
            className="sensor22-radar-shell"
          >
            <div
              className="sensor22-radar-side sensor22-radar-side-left"
              aria-hidden="true"
            >
              <span />
              <span />
              <span />
              <span />
              <span />
            </div>

            <div
              className="sensor22-radar-side sensor22-radar-side-right"
              aria-hidden="true"
            >
              <span />
              <span />
              <span />
              <span />
              <span />
            </div>

            <div
              className="sensor22-range-badge"
            >
              <span>
                RANGE
              </span>

              <strong>
                0.15 – {displayRangeM} m
              </strong>
            </div>

            <div
              className="sensor22-points-badge"
            >
              <span>
                POINTS (LIVE)
              </span>

              <strong>
                {
                  scan
                    ? scan.valid_count
                    : "--"
                }
              </strong>
            </div>

            <svg
              className="sensor22-radar-svg"
              viewBox={
                `${-VIEW_SIZE / 2} `
                +
                `${-VIEW_SIZE / 2} `
                +
                `${VIEW_SIZE} `
                +
                `${VIEW_SIZE}`
              }
              preserveAspectRatio="xMidYMid meet"
              role="img"
              aria-label="SLAMTEC LPX-T1M4 360 degree LiDAR scan"
            >
              <circle
                cx="0"
                cy="0"
                r={VIEW_RADIUS + 10}
                className="sensor22-outer-ring"
              />

              {
                [
                  0.25,
                  0.50,
                  0.75,
                  1.00,
                ].map(
                  ratio => (
                    <circle
                      key={ratio}
                      cx="0"
                      cy="0"
                      r={
                        VIEW_RADIUS
                        *
                        ratio
                      }
                      className="sensor22-range-ring"
                    />
                  ),
                )
              }

              {
                tickAngles.map(
                  angleDeg => {
                    const radians =
                      (
                        angleDeg
                        -
                        90
                      )
                      *
                      Math.PI
                      /
                      180;

                    const major =
                      angleDeg % 30 === 0;

                    const outer =
                      VIEW_RADIUS + 22;

                    const inner =
                      outer
                      -
                      (
                        major
                          ? 12
                          : 6
                      );

                    return (
                      <line
                        key={angleDeg}
                        x1={
                          Math.cos(radians)
                          *
                          inner
                        }
                        y1={
                          Math.sin(radians)
                          *
                          inner
                        }
                        x2={
                          Math.cos(radians)
                          *
                          outer
                        }
                        y2={
                          Math.sin(radians)
                          *
                          outer
                        }
                        className={
                          major
                            ? "sensor22-tick sensor22-tick-major"
                            : "sensor22-tick"
                        }
                      />
                    );
                  },
                )
              }

              <line
                x1={-VIEW_RADIUS}
                y1="0"
                x2={VIEW_RADIUS}
                y2="0"
                className="sensor22-axis"
              />

              <line
                x1="0"
                y1={-VIEW_RADIUS}
                x2="0"
                y2={VIEW_RADIUS}
                className="sensor22-axis"
              />

              <line
                x1="0"
                y1="0"
                x2="0"
                y2={-VIEW_RADIUS}
                className="sensor22-front-axis"
              />

              {
                [
                  {
                    ratio: 0.25,
                    label: `${displayRangeM * 0.25} m`,
                  },
                  {
                    ratio: 0.50,
                    label: `${displayRangeM * 0.5} m`,
                  },
                  {
                    ratio: 0.75,
                    label: `${displayRangeM * 0.75} m`,
                  },
                  {
                    ratio: 1.00,
                    label: `${displayRangeM * 1} m`,
                  },
                ].map(
                  item => (
                    <text
                      key={item.label}
                      x="10"
                      y={
                        -
                        VIEW_RADIUS
                        *
                        item.ratio
                        +
                        5
                      }
                      className="sensor22-range-text"
                    >
                      {item.label}
                    </text>
                  ),
                )
              }

              <text
                x="0"
                y={-VIEW_RADIUS - 28}
                textAnchor="middle"
                className="sensor22-bearing"
              >
                0°
              </text>

              <text
                x={VIEW_RADIUS + 34}
                y="5"
                textAnchor="start"
                className="sensor22-bearing"
              >
                90°
              </text>

              <text
                x="0"
                y={VIEW_RADIUS + 40}
                textAnchor="middle"
                className="sensor22-bearing"
              >
                180°
              </text>

              <text
                x={-VIEW_RADIUS - 34}
                y="5"
                textAnchor="end"
                className="sensor22-bearing"
              >
                270°
              </text>

              {
                points.map(
                  point => (
                    <circle
                      key={point.index}
                      cx={point.x}
                      cy={point.y}
                      r="1.9"
                      className="sensor22-point"
                    />
                  ),
                )
              }

              <circle
                cx="0"
                cy="0"
                r="7"
                className="sensor22-origin"
              />
            </svg>

            <div
              className="sensor22-sweep"
              aria-hidden="true"
            />

            <div
              className="sensor22-radar-corner sensor22-radar-corner-tl"
              aria-hidden="true"
            />
            <div
              className="sensor22-radar-corner sensor22-radar-corner-tr"
              aria-hidden="true"
            />
            <div
              className="sensor22-radar-corner sensor22-radar-corner-bl"
              aria-hidden="true"
            />
            <div
              className="sensor22-radar-corner sensor22-radar-corner-br"
              aria-hidden="true"
            />
          </div>

          <div
            className="sensor22-scan-footer"
          >
            <span>
              360° HORIZONTAL FOV
            </span>

            <span>
              LASER SCAN VISUALIZATION
            </span>

            <strong>
              VIEW RADIUS: {displayRangeM} m
            </strong>
          </div>
        </section>

        <aside
          className="sensor22-topic-panel"
        >
          <div
            className="sensor22-panel-title"
          >
            <div
              className="sensor22-panel-title-left"
            >
              <span
                className="sensor22-wave-icon"
                aria-hidden="true"
              >
                <i />
                <i />
                <i />
                <i />
                <i />
              </span>

              <strong>
                Live topic status
              </strong>
            </div>

            <span>
              /lidar/scan
            </span>
          </div>

          <div
            className="sensor22-metrics"
          >
            <div
              className="sensor22-metric"
            >
              <div
                className="sensor22-metric-icon"
              >
                <MetricIcon kind="rate" />
              </div>

              <div>
                <span>
                  Topic Hz
                </span>

                <strong>
                  {
                    topicRateHz !== null
                      ? formatRate(topicRateHz)
                      : (
                          topicOnline
                            ? "0.0 Hz"
                            : "-- Hz"
                        )
                  }
                </strong>
              </div>
            </div>

            <div
              className="sensor22-metric"
            >
              <div
                className="sensor22-metric-icon"
              >
                <MetricIcon kind="nearest" />
              </div>

              <div>
                <span>
                  Nearest Range
                </span>

                <strong>
                  {formatRange(nearest)}
                </strong>
              </div>
            </div>

            <div
              className="sensor22-metric"
            >
              <div
                className="sensor22-metric-icon"
              >
                <MetricIcon kind="farthest" />
              </div>

              <div>
                <span>
                  Farthest Range
                </span>

                <strong>
                  {formatRange(farthest)}
                </strong>
              </div>
            </div>

            <div
              className="sensor22-metric"
            >
              <div
                className="sensor22-metric-icon"
              >
                <MetricIcon kind="coverage" />
              </div>

              <div>
                <span>
                  Coverage
                </span>

                <strong>
                  {
                    Number.isFinite(coverageDeg)
                      ? `${coverageDeg.toFixed(0)}°`
                      : "360°"
                  }
                </strong>
              </div>
            </div>
          </div>

          <div
            className="sensor22-detail-list"
          >
            <div>
              <span
                className="sensor22-detail-icon"
              >
                <DetailIcon kind="type" />
              </span>

              <span>
                Expected Type
              </span>

              <strong>
                sensor_msgs/LaserScan
              </strong>
            </div>

            <div>
              <span
                className="sensor22-detail-icon"
              >
                <DetailIcon kind="frame" />
              </span>

              <span>
                Frame
              </span>

              <strong>
                {frame}
              </strong>
            </div>


            <div>
              <span
                className="sensor22-detail-icon"
              >
                <DetailIcon kind="rate" />
              </span>

              <span>
                Configured Rate
              </span>

              <strong>
                {formatRate(configuredRate)}
              </strong>
            </div>


            <div>
              <span
                className="sensor22-detail-icon"
              >
                <DetailIcon kind="age" />
              </span>

              <span>
                Last Age
              </span>

              <strong>
                {
                  typeof ageSec === "number"
                    ? `${ageSec.toFixed(2)} s`
                    : "—"
                }
              </strong>
            </div>

            <div>
              <span
                className="sensor22-detail-icon"
              >
                <DetailIcon kind="transport" />
              </span>

              <span>
                Transport
              </span>

              <strong>
                UDP 192.168.11.2:8089
              </strong>
            </div>
          </div>

        </aside>
      </div>
    </section>
  );
}
