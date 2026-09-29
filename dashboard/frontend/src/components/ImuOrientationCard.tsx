import "../styles/pages/imuWorkspace.css";
import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  getImuOrientation,
  getImuStatus,
  type ImuOrientation,
  type ImuStatus,
} from "../imuApi";


function fixed(
  value:
    number
    |
    null
    |
    undefined,
  digits = 2,
): string {

  if (
    typeof value !== "number"
    ||
    !Number.isFinite(
      value
    )
  ) {

    return "--";
  }


  return value.toFixed(
    digits
  );
}


/* OVERVIEW_PASS07C_MOTION_PROPS */
type ImuOrientationCardProps = {
  compact?: boolean;
  basePosition?: [number, number, number];
  telemetryTimestamp?: number;
};

type ImuBaseSample = {
  position: [number, number, number];
  timestamp: number;
};


export function ImuOrientationCard({
  compact = false,
  basePosition,
  telemetryTimestamp,
}: ImuOrientationCardProps = {}) {

  const [
    status,
    setStatus,
  ] =
    useState<ImuStatus | null>(
      null,
    );


  const [
    imu,
    setImu,
  ] =
    useState<ImuOrientation | null>(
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


      const updateStatus =
        async () => {

          try {

            const next =
              await getImuStatus();


            if (!active) {
              return;
            }


            setStatus(
              next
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
                String(
                  exception
                ),
            );
          }
        };


      const updateOrientation =
        async () => {

          try {

            const next =
              await getImuOrientation();


            if (!active) {
              return;
            }


            setImu(
              next
            );

            setError(
              null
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
                String(
                  exception
                ),
            );
          }
        };


      void updateStatus();

      void updateOrientation();


      const statusTimer =
        window.setInterval(
          () => {

            void updateStatus();

          },
          1000,
        );


      /*
       * Browser refresh = 10 Hz.
       *
       * ROS fixture remains ~250 Hz.
       * We do not need to redraw React at 100 Hz.
       */
      const orientationTimer =
        window.setInterval(
          () => {

            void updateOrientation();

          },
          100,
        );


      return () => {

        active = false;


        window.clearInterval(
          statusTimer
        );


        window.clearInterval(
          orientationTimer
        );
      };
    },
    [],
  );


    /* OVERVIEW_PASS07C_LINEAR_VELOCITY
   * sensor_msgs/Imu contains angular velocity and linear acceleration,
   * not linear velocity. The Overview derives display-only base linear
   * velocity from consecutive base-position telemetry samples.
   */
  const previousBaseSample =
    useRef<ImuBaseSample | null>(null);

  const [
    linearVelocity,
    setLinearVelocity,
  ] = useState<[number, number, number] | null>(null);

  useEffect(
    () => {
      if (
        !basePosition
        || typeof telemetryTimestamp !== "number"
        || !Number.isFinite(telemetryTimestamp)
      ) {
        return;
      }

      const current: ImuBaseSample = {
        position: [
          basePosition[0],
          basePosition[1],
          basePosition[2],
        ],
        timestamp: telemetryTimestamp,
      };

      const previous = previousBaseSample.current;

      if (previous) {
        const dt = current.timestamp - previous.timestamp;

        if (dt > 0.02 && dt < 2.0) {
          const raw: [number, number, number] = [
            (current.position[0] - previous.position[0]) / dt,
            (current.position[1] - previous.position[1]) / dt,
            (current.position[2] - previous.position[2]) / dt,
          ];

          setLinearVelocity(old => {
            if (!old) {
              return raw;
            }

            const alpha = 0.35;
            return [
              old[0] + alpha * (raw[0] - old[0]),
              old[1] + alpha * (raw[1] - old[1]),
              old[2] + alpha * (raw[2] - old[2]),
            ];
          });
        }
      }

      previousBaseSample.current = current;
    },
    [
      basePosition?.[0],
      basePosition?.[1],
      basePosition?.[2],
      telemetryTimestamp,
    ]
  );


    /* OVERVIEW_PASS11B_ROBOT_FRAME_ANGULAR_ACCELERATION
   *
   * Canonical frame:
   *   pelvis_link
   *
   * Robot axes:
   *   +X = forward
   *   +Y = left
   *   +Z = up
   *
   * Angular acceleration is display-only:
   *
   *   alpha = delta(omega) / delta(t)
   *
   * omega is the canonical IMU angular_velocity_rad_s.
   * dt uses imu.timestamp_unix.
   */
  const previousGyroSample =
    useRef<{
      omega: [
        number,
        number,
        number,
      ];
      timestampUnix: number;
      frameCount: number;
    } | null>(
      null
    );

  const [
    angularAcceleration,
    setAngularAcceleration,
  ] =
    useState<
      [
        number,
        number,
        number,
      ]
      |
      null
    >(
      null
    );

  useEffect(
    () => {

      const gyro =
        imu?.angular_velocity_rad_s;

      const timestampUnix =
        imu?.timestamp_unix;

      const frameCount =
        imu?.frame_count;

      if (
        !gyro
        ||
        typeof timestampUnix !== "number"
        ||
        !Number.isFinite(timestampUnix)
        ||
        typeof frameCount !== "number"
        ||
        !Number.isFinite(gyro.x)
        ||
        !Number.isFinite(gyro.y)
        ||
        !Number.isFinite(gyro.z)
      ) {
        return;
      }

      const current = {
        omega: [
          gyro.x,
          gyro.y,
          gyro.z,
        ] as [
          number,
          number,
          number,
        ],
        timestampUnix,
        frameCount,
      };

      const previous =
        previousGyroSample.current;

      if (
        previous
        &&
        current.frameCount
          !==
        previous.frameCount
      ) {

        const dt =
          current.timestampUnix
          -
          previous.timestampUnix;

        if (
          dt > 0.005
          &&
          dt < 1.0
        ) {

          const raw: [
            number,
            number,
            number,
          ] = [
            (
              current.omega[0]
              -
              previous.omega[0]
            ) / dt,

            (
              current.omega[1]
              -
              previous.omega[1]
            ) / dt,

            (
              current.omega[2]
              -
              previous.omega[2]
            ) / dt,
          ];

          setAngularAcceleration(
            old => {

              if (!old) {
                return raw;
              }

              const alpha =
                0.25;

              return [
                old[0]
                +
                alpha
                *
                (
                  raw[0]
                  -
                  old[0]
                ),

                old[1]
                +
                alpha
                *
                (
                  raw[1]
                  -
                  old[1]
                ),

                old[2]
                +
                alpha
                *
                (
                  raw[2]
                  -
                  old[2]
                ),
              ];
            }
          );
        }
      }

      previousGyroSample.current =
        current;

    },
    [
      imu?.timestamp_unix,
      imu?.frame_count,
      imu?.angular_velocity_rad_s.x,
      imu?.angular_velocity_rad_s.y,
      imu?.angular_velocity_rad_s.z,
    ]
  );


const online =
    status?.ok === true
    &&
    status.online === true;


  const roll =
    imu?.euler_deg.roll
    ??
    0.0;


  const pitch =
    imu?.euler_deg.pitch
    ??
    0.0;


  const yaw =
    imu?.euler_deg.yaw
    ??
    0.0;


  const displayPitch =
    Math.max(
      -45.0,
      Math.min(
        45.0,
        pitch,
      ),
    );


  return (
    <section
      className={`dashboard-card imu-card${
          compact
            ? " imu-card-compact"
            : ""
        } premium-sensor-suite-card`}
     >

      <header
        className="imu-card-header"
      >

        <div>
          {!compact && <div className="imu-workspace-eyebrow">INERTIAL SENSING / 02</div>}
          <div
            className="dashboard-card-title"
          >
            MicroStrain 3DM-GX5-25
          </div>


          <div
            className="dashboard-muted imu-subtitle"
          >
            pelvis_link · +X FORWARD · +Y LEFT · +Z UP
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
        className="imu-main-grid"
      >

        <div
          className="imu-attitude-panel"
        >

          <div
            className="imu-section-label"
          >
            ATTITUDE
          </div>
          {!compact && <div className="imu-instrument-caption">Spatial orientation <span>{online ? "LIVE" : "OFFLINE · LAST SAMPLE"}</span></div>}


          <svg
            className="imu-attitude-svg"
            width={compact ? 320 : 560}
            height={compact ? 320 : 560}
            viewBox={compact ? "-160 -160 320 320" : "-140 -140 280 280"}
            preserveAspectRatio="xMidYMid meet"
            role="img"
            aria-label="IMU attitude indicator"
          >
            <defs>
              <clipPath id="imuAttitudeClip">
                <circle cx="0" cy="0" r="108" />
              </clipPath>

              <linearGradient
                id="imuHudRing"
                x1="0"
                y1="-140"
                x2="0"
                y2="140"
                gradientUnits="userSpaceOnUse"
              >
                <stop offset="0%" stopColor="#406a92" />
                <stop offset="100%" stopColor="#16283d" />
              </linearGradient>

              <linearGradient
                id="imuSky"
                x1="0"
                y1="-120"
                x2="0"
                y2="0"
                gradientUnits="userSpaceOnUse"
              >
                <stop offset="0%" stopColor="#3d6f99" />
                <stop offset="100%" stopColor="#31587a" />
              </linearGradient>

              <linearGradient
                id="imuGround"
                x1="0"
                y1="0"
                x2="0"
                y2="120"
                gradientUnits="userSpaceOnUse"
              >
                <stop offset="0%" stopColor="#7a5734" />
                <stop offset="100%" stopColor="#5f4024" />
              </linearGradient>
            </defs>

            {/* OUTER FIXED BEZEL */}
            <circle
              cx="0"
              cy="0"
              r="122"
              fill="#050b14"
              stroke="#394b61"
              strokeWidth="2"
            />

            <circle
              cx="0"
              cy="0"
              r="116"
              fill="url(#imuHudRing)"
              stroke="#4c6d8c"
              strokeWidth="2"
            />

            {/* INNER MOVING ATTITUDE WORLD */}
            <g clipPath="url(#imuAttitudeClip)">
              <g
                transform={`rotate(${roll}) translate(0 ${displayPitch * 2.2})`}
              >
                {/* sky */}
                <rect
                  x="-160"
                  y="-220"
                  width="320"
                  height="220"
                  fill="url(#imuSky)"
                />

                {/* ground */}
                <rect
                  x="-160"
                  y="0"
                  width="320"
                  height="220"
                  fill="url(#imuGround)"
                />

                {/* horizon */}
                <line
                  x1="-170"
                  y1="0"
                  x2="170"
                  y2="0"
                  stroke="#f2f7fb"
                  strokeWidth="3"
                />

                {/* pitch ladder major */}
                <line
                  x1="-42"
                  y1="-36"
                  x2="42"
                  y2="-36"
                  stroke="#d7e4ef"
                  strokeWidth="1.8"
                />
                <line
                  x1="-56"
                  y1="36"
                  x2="56"
                  y2="36"
                  stroke="#d7e4ef"
                  strokeWidth="1.8"
                />

                {/* pitch ladder minor */}
                <line
                  x1="-26"
                  y1="-18"
                  x2="26"
                  y2="-18"
                  stroke="#aebfd0"
                  strokeWidth="1.2"
                />
                <line
                  x1="-26"
                  y1="18"
                  x2="26"
                  y2="18"
                  stroke="#aebfd0"
                  strokeWidth="1.2"
                />

                {/* engineering reference side bars */}
                <line
                  x1="-98"
                  y1="-70"
                  x2="-98"
                  y2="70"
                  stroke="#6e8aa6"
                  strokeOpacity="0.35"
                  strokeWidth="1"
                />
                <line
                  x1="98"
                  y1="-70"
                  x2="98"
                  y2="70"
                  stroke="#6e8aa6"
                  strokeOpacity="0.35"
                  strokeWidth="1"
                />
              </g>
            </g>

            {/* INNER FIXED RING */}
            <circle
              cx="0"
              cy="0"
              r="108"
              fill="none"
              stroke="#5c7a98"
              strokeWidth="2"
            />

            {/* ROLL TICKS ON FIXED RING */}
            {[-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60].map((a) => {
              const outer = 108;
              const inner = a % 30 === 0 ? 92 : 98;
              const rad = (a - 90) * Math.PI / 180.0;
              const x1 = Math.cos(rad) * inner;
              const y1 = Math.sin(rad) * inner;
              const x2 = Math.cos(rad) * outer;
              const y2 = Math.sin(rad) * outer;

              return (
                <line
                  key={a}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke={a === 0 ? "#7fd6ff" : "#8ca7c0"}
                  strokeWidth={a % 30 === 0 ? 2 : 1.2}
                />
              );
            })}

            {/* TOP INDEX */}
            <polygon
              points="0,-102 -7,-88 7,-88"
              fill="#7fd6ff"
            />

            {/* CENTER RETICLE - FIXED EXACTLY AT 0,0 */}
            <g>
              <circle
                cx="0"
                cy="0"
                r="5"
                fill="#e0b74f"
                stroke="#ffd873"
                strokeWidth="1.2"
              />

              <line
                x1="-48"
                y1="0"
                x2="-12"
                y2="0"
                stroke="#e0b74f"
                strokeWidth="5"
                strokeLinecap="round"
              />
              <line
                x1="12"
                y1="0"
                x2="48"
                y2="0"
                stroke="#e0b74f"
                strokeWidth="5"
                strokeLinecap="round"
              />

              <line
                x1="0"
                y1="-14"
                x2="0"
                y2="-7"
                stroke="#ffd873"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </g>

            {/* ROBOTICS / ENGINEERING OVERLAYS */}
            <g opacity="0.85">
              <text
                x="0"
                y="-128"
                textAnchor="middle"
                className="imu-svg-label imu-svg-label-accent"
              >
                FRONT
              </text>

              <text
                x="-98"
                y="-122"
                textAnchor="middle"
                className="imu-svg-label"
              >
                -ROLL
              </text>

              <text
                x="98"
                y="-122"
                textAnchor="middle"
                className="imu-svg-label"
              >
                +ROLL
              </text>

              <text
                x="0"
                y="132"
                textAnchor="middle"
                className="imu-svg-label"
              >
                IMU ATTITUDE
              </text>
            </g>

            {/* SUBTLE CROSSHAIR */}
            <line
              x1="-12"
              y1="-108"
              x2="12"
              y2="-108"
              stroke="#6b86a1"
              strokeOpacity="0.45"
              strokeWidth="1"
            />
            <line
              x1="-12"
              y1="108"
              x2="12"
              y2="108"
              stroke="#6b86a1"
              strokeOpacity="0.45"
              strokeWidth="1"
            />
            <line
              x1="-108"
              y1="0"
              x2="-96"
              y2="0"
              stroke="#6b86a1"
              strokeOpacity="0.45"
              strokeWidth="1"
            />
            <line
              x1="96"
              y1="0"
              x2="108"
              y2="0"
              stroke="#6b86a1"
              strokeOpacity="0.45"
              strokeWidth="1"
            />
          </svg>


          <div
            className="imu-yaw-strip"
          >

            <span>
              YAW
            </span>

            <strong>
              {fixed(
                yaw,
                1,
              )}°
            </strong>

          </div>

        </div>


        <div
          className="imu-data-panel"
        >

          <div
            className="imu-value-grid"
          >

            <div>

              <span>
                ROLL
              </span>

              <strong>
                {fixed(
                  roll,
                  2,
                )}°
              </strong>

            </div>


            <div>

              <span>
                PITCH
              </span>

              <strong>
                {fixed(
                  pitch,
                  2,
                )}°
              </strong>

            </div>


            <div>

              <span>
                YAW
              </span>

              <strong>
                {fixed(
                  yaw,
                  2,
                )}°
              </strong>

            </div>

          </div>


          <div
            className="imu-vector-section"
          >

            <div
              className="imu-section-label"
            >
              ANGULAR VELOCITY
            </div>


            <div
              className="imu-vector-grid"
            >

              <span>
                X
                <b>
                  {fixed(
                    imu?.angular_velocity_rad_s.x,
                    3,
                  )}
                </b>
              </span>


              <span>
                Y
                <b>
                  {fixed(
                    imu?.angular_velocity_rad_s.y,
                    3,
                  )}
                </b>
              </span>


              <span>
                Z
                <b>
                  {fixed(
                    imu?.angular_velocity_rad_s.z,
                    3,
                  )}
                </b>
              </span>

            </div>


            <div
              className="dashboard-muted imu-unit"
            >
              rad/s
            </div>

          </div>


          <div
            className="imu-vector-section"
          >

            <div
              className="imu-section-label"
            >
              LINEAR ACCELERATION
            </div>


            <div
              className="imu-vector-grid"
            >

              <span>
                X
                <b>
                  {fixed(
                    imu?.linear_acceleration_m_s2.x,
                    3,
                  )}
                </b>
              </span>


              <span>
                Y
                <b>
                  {fixed(
                    imu?.linear_acceleration_m_s2.y,
                    3,
                  )}
                </b>
              </span>


              <span>
                Z
                <b>
                  {fixed(
                    imu?.linear_acceleration_m_s2.z,
                    3,
                  )}
                </b>
              </span>

            </div>


            <div
              className="dashboard-muted imu-unit"
            >
              m/s²
            </div>

          </div>


          <div
            className="imu-quaternion-section"
          >

            <div
              className="imu-section-label"
            >
              QUATERNION
            </div>


            <div
              className="imu-quaternion-grid"
            >

              <span>
                X
                <b>
                  {fixed(
                    imu?.quaternion.x,
                    4,
                  )}
                </b>
              </span>


              <span>
                Y
                <b>
                  {fixed(
                    imu?.quaternion.y,
                    4,
                  )}
                </b>
              </span>


              <span>
                Z
                <b>
                  {fixed(
                    imu?.quaternion.z,
                    4,
                  )}
                </b>
              </span>


              <span>
                W
                <b>
                  {fixed(
                    imu?.quaternion.w,
                    4,
                  )}
                </b>
              </span>

            </div>

          </div>

        </div>

      </div>


            {/* OVERVIEW_PASS07C_MOTION_PANEL */}
      {compact && (
        <div className="imu-overview-motion-grid">

        <div className="imu-overview-motion-block">

          <div className="imu-data-title">
            LINEAR ACCELERATION
          </div>

          <div className="imu-vector-grid">

            <div>
              <span>X · FWD</span>
              <strong>
                {fixed(
                  imu?.linear_acceleration_m_s2.x,
                  3
                )}
              </strong>
            </div>

            <div>
              <span>Y · LEFT</span>
              <strong>
                {fixed(
                  imu?.linear_acceleration_m_s2.y,
                  3
                )}
              </strong>
            </div>

            <div>
              <span>Z · UP</span>
              <strong>
                {fixed(
                  imu?.linear_acceleration_m_s2.z,
                  3
                )}
              </strong>
            </div>

          </div>

          <div className="imu-unit">
            m/s² · pelvis_link
          </div>

        </div>


        <div className="imu-overview-motion-block">

          <div className="imu-data-title">
            ANGULAR ACCELERATION
          </div>

          <div className="imu-vector-grid">

            <div>
              <span>αX · ROLL</span>
              <strong>
                {fixed(
                  angularAcceleration?.[0],
                  3
                )}
              </strong>
            </div>

            <div>
              <span>αY · PITCH</span>
              <strong>
                {fixed(
                  angularAcceleration?.[1],
                  3
                )}
              </strong>
            </div>

            <div>
              <span>αZ · YAW</span>
              <strong>
                {fixed(
                  angularAcceleration?.[2],
                  3
                )}
              </strong>
            </div>

          </div>

          <div className="imu-unit">
            rad/s² · pelvis_link
          </div>

        </div>

      </div>
      )}

<div
        className="dashboard-telemetry-line"
      >

        <span>
          ROS frame
        </span>

        <span>
          {
            imu?.frame_id
            ??
            status?.frame_id
            ??
            "waiting"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Configured IMU rate
        </span>

        <span>
          {
            typeof status?.configured_rate_hz
              ===
              "number"
              ?
              `${status.configured_rate_hz.toFixed(1)} Hz`
              :
              "waiting"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Observed IMU rate
        </span>

        <span>
          {
            typeof status?.observed_rate_hz
              ===
              "number"
              ?
              `${status.observed_rate_hz.toFixed(1)} Hz`
              :
              "waiting"
          }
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


      {
        error
        &&
        (
          <div
            className="dashboard-status-warning imu-error"
          >
            {error}
          </div>
        )
      }

    </section>
  );
}
