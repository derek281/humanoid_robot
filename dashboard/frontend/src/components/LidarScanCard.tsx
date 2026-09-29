import "../styles/pages/lidarOverview.css";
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


const MIN_RANGE_M = 0.15;
const DISPLAY_RANGES_M = [40, 20, 10, 5] as const;

const VIEW_SIZE = 600;

const VIEW_RADIUS = 168;


interface PlotPoint {
  x: number;
  y: number;
  index: number;
}


export function LidarScanCard({
  showZoomControls = false,
}: {
  showZoomControls?: boolean;
}) {
  const [zoomLevel, setZoomLevel] = useState(0);
  const [autoZoom, setAutoZoom] = useState(true);
  const displayRangeM = DISPLAY_RANGES_M[zoomLevel];
  const viewSize = showZoomControls ? 400 : VIEW_SIZE;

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


            setStatus(
              next,
            );


          } catch (exception) {

            if (!active) {
              return;
            }


            setError(
              exception instanceof Error
                ?
                exception.message
                :
                String(exception),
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


            setScan(
              next,
            );

            setError(
              null,
            );


          } catch (exception) {

            if (!active) {
              return;
            }


            setError(
              exception instanceof Error
                ?
                exception.message
                :
                String(exception),
            );
          }
        };


      void refreshStatus();

      void refreshScan();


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


      return () => {

        active = false;


        window.clearInterval(
          statusTimer,
        );


        window.clearInterval(
          scanTimer,
        );
      };
    },
    [],
  );


  // Fit actual returns, retaining the previous scale when data is unavailable.
  useEffect(() => {
    if (!showZoomControls || !autoZoom || !scan || error || !status?.online) return;
    const minimum = Math.max(MIN_RANGE_M, scan.range_min_m);
    const maximum = Math.min(DISPLAY_RANGES_M[0], scan.range_max_m);
    let furthest = 0;
    for (const range of scan.ranges) {
      if (typeof range === "number" && Number.isFinite(range)
          && range >= minimum && range <= maximum) {
        furthest = Math.max(furthest, range);
      }
    }
    if (furthest === 0) return;
    setZoomLevel(current => {
      // Padding and hysteresis prevent jitter near a range boundary.
      const requiredRange = furthest * 1.1;
      let next = current;
      if (requiredRange > DISPLAY_RANGES_M[current]) {
        while (next > 0 && requiredRange > DISPLAY_RANGES_M[next]) next -= 1;
      } else {
        while (next < DISPLAY_RANGES_M.length - 1
            && requiredRange < DISPLAY_RANGES_M[next + 1] * 0.9) next += 1;
      }
      return next;
    });
  }, [scan, status?.online, error, autoZoom, showZoomControls]);

  function changeZoom(direction: number) {
    setAutoZoom(false);
    setZoomLevel(level => Math.max(0, Math.min(DISPLAY_RANGES_M.length - 1, level + direction)));
  }

  const points =
    useMemo(
      () => {

        const result: PlotPoint[] = [];


        if (!scan) {

          return result;
        }


        /*
         * Plot every second sample.
         *
         * Source:
         *     720 samples
         *
         * Display:
         *     <= 360 SVG points
         *
         * This reduces browser rendering load while preserving
         * the shape of the virtual 360-degree scan.
         */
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
            range < MIN_RANGE_M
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


          /*
           * ROS LaserScan:
           *     zero angle = robot forward.
           *
           * Browser visualization:
           *     forward = top of display.
           */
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


  return (
    <section
      className={`dashboard-card lidar-card premium-sensor-suite-card${showZoomControls ? " lidar-instrument" : ""}`}
      data-online={online && !error}
    >

      <header
        className="lidar-card-header"
      >

        <div>

          <div
            className="dashboard-card-title"
            style={{
              marginBottom: "2px",
            }}
          >
            SLAMTEC LPX-T1M4
          </div>


          <div
            className="dashboard-muted lidar-subtitle"
            style={{
              fontSize: "11px",
            }}
          >
            360° SCAN · 0.15–40 m
          </div>

        </div>


        <span
          className={
            online
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
          style={{
            fontSize: "11px",
            fontWeight: 700,
          }}
        >

          {
            online
              ?
              "VIRTUAL ONLINE"
              :
              "OFFLINE"
          }

        </span>

      </header>


      <div
        className="lidar-visualization"
      >

        {showZoomControls && (
          <>
          <div className="lidar-view-caption">SCAN FIELD <span>360°</span></div>
          <div className="lidar-zoom-controls" role="group" aria-label="LiDAR zoom">
            <button
              type="button"
              aria-label="Zoom out LiDAR scan"
              title="Zoom out"
              disabled={zoomLevel === 0}
              onClick={() => changeZoom(-1)}
            >
              −
            </button>
            <output aria-live="polite" aria-label="LiDAR display radius">
              {displayRangeM} m
            </output>
            <button
              type="button"
              aria-label="Zoom in LiDAR scan"
              title="Zoom in"
              disabled={zoomLevel === DISPLAY_RANGES_M.length - 1}
              onClick={() => changeZoom(1)}
            >
              +
            </button>
            <button
              type="button"
              aria-label="Automatically fit LiDAR scan"
              aria-pressed={autoZoom}
              title="Fit the view to live scan returns"
              onClick={() => setAutoZoom(true)}
              style={{ width: "auto", padding: "0 8px", fontSize: "12px" }}
            >
              Auto
            </button>
          </div>
          <div className="lidar-view-footer">
            <span><i />{online && !error ? "LIVE RETURNS" : "AWAITING SIGNAL"}</span>
            <span>{autoZoom ? "AUTO FIT" : "MANUAL"} · {displayRangeM} m radius</span>
          </div>
          </>
        )}

        <svg
          preserveAspectRatio="xMidYMid meet"
          viewBox={
            `${-viewSize / 2} `
            +
            `${-viewSize / 2} `
            +
            `${viewSize} `
            +
            `${viewSize}`
          }
          role="img"
          aria-label="SLAMTEC LPX-T1M4 LiDAR scan"
        >

          {
            [
              displayRangeM / 4,
              displayRangeM / 2,
              displayRangeM * 3 / 4,
              displayRangeM,
            ].map(
              rangeM => (

                <g
                  key={rangeM}
                >

                  <circle
                    cx="0"
                    cy="0"
                    r={
                      (
                        rangeM
                        /
                        displayRangeM
                      )
                      *
                      VIEW_RADIUS
                    }
                    className="lidar-grid-ring"
                  />

                  <text
                    x="8"
                    y={
                      -(
                        (
                          rangeM
                          /
                          displayRangeM
                        )
                        *
                        VIEW_RADIUS
                      )
                      +
                      15
                    }
                    className="lidar-range-label"
                  >
                    {rangeM} m
                  </text>

                </g>

              ),
            )
          }


          <line
            x1={-VIEW_RADIUS}
            y1="0"
            x2={VIEW_RADIUS}
            y2="0"
            className="lidar-grid-axis"
          />


          <line
            x1="0"
            y1={-VIEW_RADIUS}
            x2="0"
            y2={VIEW_RADIUS}
            className="lidar-grid-axis"
          />


          <line
            x1="0"
            y1="0"
            x2="0"
            y2={-VIEW_RADIUS}
            className="lidar-front-axis"
          />


          {
            points.map(
              point => (

                <circle
                  key={point.index}
                  cx={point.x}
                  cy={point.y}
                  r="1.7"
                  className="lidar-point"
                />

              ),
            )
          }


          <circle
            cx="0"
            cy="0"
            r="6"
            className="lidar-robot"
          />

        </svg>

      </div>

      {error && (

        <div
          className="dashboard-status-warning lidar-scan-runtime-status"
          style={{
            marginTop: "8px",
            fontSize: "11px",
          }}
        >
          {error}
        </div>

      )}

    </section>
  );
}
