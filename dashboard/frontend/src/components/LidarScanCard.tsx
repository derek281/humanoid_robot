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
const DISPLAY_RANGE_M = 40.0;

const VIEW_SIZE = 600;

const VIEW_RADIUS = 296;


interface PlotPoint {
  x: number;
  y: number;
  index: number;
}


export function LidarScanCard() {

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
            range > DISPLAY_RANGE_M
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
              DISPLAY_RANGE_M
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
      className="dashboard-card lidar-card"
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
            className="dashboard-muted"
            style={{
              fontSize: "11px",
            }}
          >
            360° LiDAR · 0.15–40.0 m · /lidar/scan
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

        <svg
          viewBox={
            `${-VIEW_SIZE / 2} `
            +
            `${-VIEW_SIZE / 2} `
            +
            `${VIEW_SIZE} `
            +
            `${VIEW_SIZE}`
          }
          role="img"
          aria-label="SLAMTEC LPX-T1M4 LiDAR scan"
        >

          {
            [
              10,
              20,
              30,
              40,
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
                        DISPLAY_RANGE_M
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
                          DISPLAY_RANGE_M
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


      <div className="lidar-legend">

        <span>40 m</span>
        <span>30 m</span>
        <span>20 m</span>
        <span>10 m</span>
        <span>0 m</span>
        <span>10 m</span>
        <span>20 m</span>
        <span>30 m</span>
        <span>40 m</span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          ROS frame
        </span>

        <span>
          {
            scan?.frame_id
            ??
            "waiting"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Scan
        </span>

        <span>
          {
            scan
              ?
              `${scan.sample_count} samples @ ${scan.configured_rate_hz.toFixed(1)} Hz`
              :
              "waiting"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Nearest obstacle
        </span>

        <span>
          {
            typeof nearest === "number"
              ?
              `${nearest.toFixed(2)} m`
              :
              "unknown"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Physical sensor range
        </span>

        <span>
          0.15–40.0 m
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Browser display radius
        </span>

        <span>
          10.0 m
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Physical sensor
        </span>

        <span>
          false
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Physical transport
        </span>

        <span>
          false
        </span>

      </div>


      {error && (

        <div
          className="dashboard-status-warning"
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
