import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  getImuOrientation,
  getImuStatus,
  type ImuOrientation,
  type ImuStatus,
} from "../imuApi";

type Vec3 = {
  x: number;
  y: number;
  z: number;
};

type InstallPosition = {
  x: number;
  y: number;
  z: number;
};

const GRAVITY_M_S2 = 9.80665;

const INSTALL_STORAGE_KEY =
  "humanoid.imu.installation.xyz";

const DEFAULT_INSTALLATION:
  InstallPosition = {
    x: 0.0,
    y: 0.0,
    z: 0.0,
  };

const HISTORY_LENGTH = 64;

function finite(
  value:
    number
    |
    null
    |
    undefined,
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
  digits = 2,
): string {
  return finite(value)
    ? value.toFixed(digits)
    : "--";
}

function signed(
  value:
    number
    |
    null
    |
    undefined,
  digits = 2,
): string {
  if (!finite(value)) {
    return "--";
  }

  const prefix =
    value >= 0
      ? "+"
      : "";

  return (
    prefix
    +
    value.toFixed(digits)
  );
}

function clamp(
  value: number,
  min: number,
  max: number,
): number {
  return Math.min(
    max,
    Math.max(
      min,
      value,
    ),
  );
}

function deadband(
  value: number,
  threshold = 0.04,
): number {
  return (
    Math.abs(value)
    <
    threshold
  )
    ? 0
    : value;
}

function normalizeQuaternion(
  imu:
    ImuOrientation
    |
    null,
) {
  const q =
    imu?.quaternion
    ??
    {
      x: 0,
      y: 0,
      z: 0,
      w: 1,
    };

  const magnitude =
    Math.hypot(
      q.x,
      q.y,
      q.z,
      q.w,
    );

  if (
    !Number.isFinite(magnitude)
    ||
    magnitude
    <
    1e-9
  ) {
    return {
      x: 0,
      y: 0,
      z: 0,
      w: 1,
    };
  }

  return {
    x:
      q.x
      /
      magnitude,
    y:
      q.y
      /
      magnitude,
    z:
      q.z
      /
      magnitude,
    w:
      q.w
      /
      magnitude,
  };
}

function gravityCompensatedAcceleration(
  imu:
    ImuOrientation
    |
    null,
): Vec3 {
  if (!imu) {
    return {
      x: 0,
      y: 0,
      z: 0,
    };
  }

  const q =
    normalizeQuaternion(
      imu,
    );

  /*
   * ROS IMU convention:
   * orientation describes the sensor/body frame orientation.
   *
   * Express world gravity [0,0,g] in the IMU/body frame:
   *   g_body = R(q)^T * [0,0,g]
   *
   * At level rest:
   *   measured accel ~= [0,0,+g]
   *   compensated accel ~= [0,0,0]
   */
  const gx =
    2
    *
    (
      q.x
      *
      q.z
      -
      q.w
      *
      q.y
    )
    *
    GRAVITY_M_S2;

  const gy =
    2
    *
    (
      q.y
      *
      q.z
      +
      q.w
      *
      q.x
    )
    *
    GRAVITY_M_S2;

  const gz =
    (
      1
      -
      2
      *
      (
        q.x
        *
        q.x
        +
        q.y
        *
        q.y
      )
    )
    *
    GRAVITY_M_S2;

  return {
    x:
      deadband(
        imu
          .linear_acceleration_m_s2
          .x
        -
        gx,
      ),
    y:
      deadband(
        imu
          .linear_acceleration_m_s2
          .y
        -
        gy,
      ),
    z:
      deadband(
        imu
          .linear_acceleration_m_s2
          .z
        -
        gz,
      ),
  };
}

function appendHistory(
  history: Vec3[],
  value: Vec3,
): Vec3[] {
  return [
    ...history,
    value,
  ].slice(
    -HISTORY_LENGTH,
  );
}

function readInstallation():
  InstallPosition {
  try {
    const raw =
      window.localStorage.getItem(
        INSTALL_STORAGE_KEY,
      );

    if (!raw) {
      return DEFAULT_INSTALLATION;
    }

    const parsed =
      JSON.parse(
        raw,
      ) as Partial<InstallPosition>;

    return {
      x:
        finite(parsed.x)
          ? parsed.x
          : 0,
      y:
        finite(parsed.y)
          ? parsed.y
          : 0,
      z:
        finite(parsed.z)
          ? parsed.z
          : 0,
    };
  } catch {
    return DEFAULT_INSTALLATION;
  }
}

function VectorSparkline(
  {
    history,
    maxAbs,
  }:
  {
    history: Vec3[];
    maxAbs: number;
  },
) {
  const width = 320;
  const height = 76;
  const safeMax =
    Math.max(
      1e-6,
      maxAbs,
    );

  const makePoints =
    (
      axis:
        keyof Vec3,
    ) => {
      if (
        history.length
        <
        2
      ) {
        return "";
      }

      return history
        .map(
          (
            item,
            index,
          ) => {
            const x =
              (
                index
                /
                Math.max(
                  1,
                  history.length
                  -
                  1,
                )
              )
              *
              width;

            const normalized =
              clamp(
                item[
                  axis
                ]
                /
                safeMax,
                -1,
                1,
              );

            const y =
              height
              /
              2
              -
              normalized
              *
              (
                height
                *
                0.36
              );

            return `${x},${y}`;
          },
        )
        .join(
          " ",
        );
    };

  return (
    <svg
      className="sensor26-sparkline"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <line
        x1="0"
        y1={height / 2}
        x2={width}
        y2={height / 2}
        className="sensor26-sparkline-zero"
      />

      <polyline
        points={makePoints("x")}
        className="sensor26-sparkline-x"
      />

      <polyline
        points={makePoints("y")}
        className="sensor26-sparkline-y"
      />

      <polyline
        points={makePoints("z")}
        className="sensor26-sparkline-z"
      />
    </svg>
  );
}

export default function SensorImuCard() {
  const [
    imu,
    setImu,
  ] =
    useState<ImuOrientation | null>(
      null,
    );

  const [
    status,
    setStatus,
  ] =
    useState<ImuStatus | null>(
      null,
    );

  const [
    error,
    setError,
  ] =
    useState<string | null>(
      null,
    );

  const [
    installation,
    setInstallation,
  ] =
    useState<InstallPosition>(
      readInstallation,
    );

  const [
    installationDraft,
    setInstallationDraft,
  ] =
    useState<InstallPosition>(
      installation,
    );

  const [
    installationSaved,
    setInstallationSaved,
  ] =
    useState(
      false,
    );

  const [
    derivedAcceleration,
    setDerivedAcceleration,
  ] =
    useState<Vec3>(
      {
        x: 0,
        y: 0,
        z: 0,
      },
    );

  const [
    velocity,
    setVelocity,
  ] =
    useState<Vec3>(
      {
        x: 0,
        y: 0,
        z: 0,
      },
    );

  const [
    angularHistory,
    setAngularHistory,
  ] =
    useState<Vec3[]>(
      [],
    );

  const [
    accelerationHistory,
    setAccelerationHistory,
  ] =
    useState<Vec3[]>(
      [],
    );

  const [
    velocityHistory,
    setVelocityHistory,
  ] =
    useState<Vec3[]>(
      [],
    );

  const velocityRef =
    useRef<Vec3>(
      {
        x: 0,
        y: 0,
        z: 0,
      },
    );

  const lastTimestampRef =
    useRef<number | null>(
      null,
    );

  useEffect(
    () => {
      let active = true;

      const refreshStatus =
        async () => {
          try {
            const next =
              await getImuStatus();

            if (!active) {
              return;
            }

            setStatus(
              next,
            );
          } catch {
            /*
             * The detailed card is driven primarily by
             * /api/imu/orientation. Status fetch failure does not
             * blank valid motion data.
             */
          }
        };

      const refreshOrientation =
        async () => {
          try {
            const next =
              await getImuOrientation();

            if (!active) {
              return;
            }

            const compensated =
              gravityCompensatedAcceleration(
                next,
              );

            const nextTime =
              finite(
                next.timestamp_unix,
              )
                ? next.timestamp_unix
                : Date.now()
                  /
                  1000;

            const previousTime =
              lastTimestampRef.current;

            lastTimestampRef.current =
              nextTime;

            let nextVelocity =
              velocityRef.current;

            if (
              previousTime !== null
            ) {
              const dt =
                clamp(
                  nextTime
                  -
                  previousTime,
                  0,
                  0.25,
                );

              /*
               * Short-term dashboard estimate only.
               * A weak decay limits visual drift while preserving
               * immediate motion indication.
               */
              const damping =
                Math.pow(
                  0.92,
                  dt,
                );

              nextVelocity = {
                x:
                  clamp(
                    (
                      nextVelocity.x
                      +
                      compensated.x
                      *
                      dt
                    )
                    *
                    damping,
                    -3,
                    3,
                  ),
                y:
                  clamp(
                    (
                      nextVelocity.y
                      +
                      compensated.y
                      *
                      dt
                    )
                    *
                    damping,
                    -3,
                    3,
                  ),
                z:
                  clamp(
                    (
                      nextVelocity.z
                      +
                      compensated.z
                      *
                      dt
                    )
                    *
                    damping,
                    -3,
                    3,
                  ),
              };
            }

            velocityRef.current =
              nextVelocity;

            setImu(
              next,
            );

            setDerivedAcceleration(
              compensated,
            );

            setVelocity(
              nextVelocity,
            );

            setAngularHistory(
              history =>
                appendHistory(
                  history,
                  next.angular_velocity_rad_s,
                ),
            );

            setAccelerationHistory(
              history =>
                appendHistory(
                  history,
                  compensated,
                ),
            );

            setVelocityHistory(
              history =>
                appendHistory(
                  history,
                  nextVelocity,
                ),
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
                ? exception.message
                : String(
                    exception,
                  ),
            );
          }
        };

      void refreshStatus();
      void refreshOrientation();

      const statusTimer =
        window.setInterval(
          () => {
            void refreshStatus();
          },
          1000,
        );

      const orientationTimer =
        window.setInterval(
          () => {
            void refreshOrientation();
          },
          100,
        );

      return () => {
        active = false;

        window.clearInterval(
          statusTimer,
        );

        window.clearInterval(
          orientationTimer,
        );
      };
    },
    [],
  );

  const roll =
    imu?.euler_deg.roll
    ??
    0;

  const pitch =
    imu?.euler_deg.pitch
    ??
    0;

  const yaw =
    imu?.euler_deg.yaw
    ??
    0;

  const frame =
    imu?.frame_id
    ??
    status?.frame_id
    ??
    "pelvis_link";

  const configuredRate =
    imu?.configured_rate_hz
    ??
    status?.configured_rate_hz;

  const observedRate =
    imu?.observed_rate_hz
    ??
    status?.observed_rate_hz;

  const quaternion =
    imu?.quaternion
    ??
    {
      x: 0,
      y: 0,
      z: 0,
      w: 1,
    };

  const rawAcceleration =
    imu?.linear_acceleration_m_s2
    ??
    {
      x: 0,
      y: 0,
      z: 0,
    };

  const angularVelocity =
    imu?.angular_velocity_rad_s
    ??
    {
      x: 0,
      y: 0,
      z: 0,
    };

  const horizonPitch =
    clamp(
      pitch,
      -35,
      35,
    );

  const horizonStyle =
    useMemo(
      () => ({
        transform:
          `translate(-50%, -50%) `
          +
          `rotate(${-roll}deg) `
          +
          `translateY(${horizonPitch * 1.7}px)`,
      }),
      [
        roll,
        horizonPitch,
      ],
    );

  const saveInstallation =
    () => {
      const clean = {
        x:
          finite(
            installationDraft.x,
          )
            ? installationDraft.x
            : 0,
        y:
          finite(
            installationDraft.y,
          )
            ? installationDraft.y
            : 0,
        z:
          finite(
            installationDraft.z,
          )
            ? installationDraft.z
            : 0,
      };

      setInstallation(
        clean,
      );

      setInstallationDraft(
        clean,
      );

      try {
        window.localStorage.setItem(
          INSTALL_STORAGE_KEY,
          JSON.stringify(
            clean,
          ),
        );
      } catch {
        // localStorage is optional.
      }

      setInstallationSaved(
        true,
      );

      window.setTimeout(
        () => {
          setInstallationSaved(
            false,
          );
        },
        1400,
      );
    };

  const resetVelocity =
    () => {
      const zero = {
        x: 0,
        y: 0,
        z: 0,
      };

      velocityRef.current =
        zero;

      lastTimestampRef.current =
        null;

      setVelocity(
        zero,
      );

      setVelocityHistory(
        [],
      );
    };

  return (
    <section
      className="dashboard-card imu-card sensor26-imu-card"
      aria-label="MicroStrain 3DM-GX5-25 IMU motion estimation"
    >
      <header
        className="sensor26-header"
      >
        <div>
          <span
            className="sensor26-eyebrow"
          >
            INERTIAL MEASUREMENT UNIT
          </span>

          <h3>
            MicroStrain 3DM-GX5-25
          </h3>

          <p>
            {frame}
            {" · "}
            +X forward
            {" · "}
            +Y left
            {" · "}
            +Z up
          </p>
        </div>

        <div
          className="sensor26-motion-engine"
          aria-hidden="true"
        >
          <svg
            viewBox="0 0 180 42"
          >
            <path
              d="M0 26 C15 26 17 8 30 8 S43 28 56 18 S70 6 84 23 S103 36 120 17 S137 12 147 23 S162 17 180 5"
            />
          </svg>

          <div>
            <span>
              MOTION
            </span>
            <span>
              ESTIMATION
            </span>
          </div>
        </div>
      </header>

      {
        error
        &&
        <div
          className="sensor26-error"
        >
          {error}
        </div>
      }

      <div
        className="sensor26-top-grid"
      >
        <section
          className="sensor26-panel sensor26-attitude"
        >
          <div
            className="sensor26-panel-head"
          >
            <strong>
              ATTITUDE
            </strong>

            <span>
              RPY (deg)
            </span>
          </div>

          <div
            className="sensor26-attitude-body"
          >
            <div
              className="sensor26-horizon"
            >
              <div
                className="sensor26-horizon-scene"
                style={horizonStyle}
              >
                <div
                  className="sensor26-horizon-sky"
                />

                <div
                  className="sensor26-horizon-ground"
                />

                <div
                  className="sensor26-horizon-line"
                />
              </div>

              <div
                className="sensor26-horizon-aircraft"
                aria-hidden="true"
              >
                <span />
                <i />
                <span />
              </div>

              <div
                className="sensor26-horizon-ring"
                aria-hidden="true"
              />
            </div>

            <div
              className="sensor26-rpy-list"
            >
              <div>
                <span>
                  Roll
                </span>

                <strong>
                  {signed(roll, 2)}°
                </strong>
              </div>

              <div>
                <span>
                  Pitch
                </span>

                <strong>
                  {signed(pitch, 2)}°
                </strong>
              </div>

              <div>
                <span>
                  Yaw
                </span>

                <strong>
                  {signed(yaw, 2)}°
                </strong>
              </div>

              <div
                className="sensor26-yaw-scale"
                aria-hidden="true"
              >
                <span>
                  -180°
                </span>

                <i>
                  <b
                    style={{
                      left:
                        `${clamp(
                          (
                            yaw
                            +
                            180
                          )
                          /
                          360
                          *
                          100,
                          0,
                          100,
                        )}%`,
                    }}
                  />
                </i>

                <span>
                  +180°
                </span>
              </div>
            </div>
          </div>
        </section>

        <section
          className="sensor26-panel sensor26-installation"
        >
          <div
            className="sensor26-panel-head"
          >
            <strong>
              INSTALLATION
            </strong>

            <span>
              Set IMU position in robot frame
            </span>
          </div>

          <div
            className="sensor26-install-body"
          >
            <div
              className="sensor26-axis-view"
              aria-label="Robot coordinate axes"
            >
              <svg
                viewBox="0 0 220 170"
                role="img"
                aria-label="X forward, Y left, Z up"
              >
                <defs>
                  <marker
                    id="sensor26-arrow-x"
                    markerWidth="8"
                    markerHeight="8"
                    refX="6"
                    refY="3"
                    orient="auto"
                  >
                    <path
                      d="M0,0 L0,6 L7,3 z"
                      className="sensor26-axis-x-fill"
                    />
                  </marker>

                  <marker
                    id="sensor26-arrow-y"
                    markerWidth="8"
                    markerHeight="8"
                    refX="6"
                    refY="3"
                    orient="auto"
                  >
                    <path
                      d="M0,0 L0,6 L7,3 z"
                      className="sensor26-axis-y-fill"
                    />
                  </marker>

                  <marker
                    id="sensor26-arrow-z"
                    markerWidth="8"
                    markerHeight="8"
                    refX="6"
                    refY="3"
                    orient="auto"
                  >
                    <path
                      d="M0,0 L0,6 L7,3 z"
                      className="sensor26-axis-z-fill"
                    />
                  </marker>
                </defs>

                {
                  [
                    0,
                    1,
                    2,
                    3,
                    4,
                    5,
                  ].map(
                    index => (
                      <line
                        key={`gx-${index}`}
                        x1={32 + index * 27}
                        y1="145"
                        x2={112 + index * 14}
                        y2="103"
                        className="sensor26-axis-grid"
                      />
                    ),
                  )
                }

                {
                  [
                    0,
                    1,
                    2,
                    3,
                    4,
                    5,
                  ].map(
                    index => (
                      <line
                        key={`gy-${index}`}
                        x1={32}
                        y1={145 - index * 13}
                        x2="178"
                        y2={145 - index * 7}
                        className="sensor26-axis-grid"
                      />
                    ),
                  )
                }

                <rect
                  x="101"
                  y="98"
                  width="14"
                  height="14"
                  rx="2"
                  className="sensor26-origin-cube"
                />

                <line
                  x1="108"
                  y1="105"
                  x2="174"
                  y2="129"
                  className="sensor26-axis-x"
                  markerEnd="url(#sensor26-arrow-x)"
                />

                <line
                  x1="108"
                  y1="105"
                  x2="164"
                  y2="72"
                  className="sensor26-axis-y"
                  markerEnd="url(#sensor26-arrow-y)"
                />

                <line
                  x1="108"
                  y1="105"
                  x2="108"
                  y2="35"
                  className="sensor26-axis-z"
                  markerEnd="url(#sensor26-arrow-z)"
                />

                <text
                  x="176"
                  y="142"
                  className="sensor26-axis-x-text"
                >
                  X (forward)
                </text>

                <text
                  x="159"
                  y="64"
                  className="sensor26-axis-y-text"
                >
                  Y (left)
                </text>

                <text
                  x="116"
                  y="31"
                  className="sensor26-axis-z-text"
                >
                  Z (up)
                </text>
              </svg>
            </div>

            <div
              className="sensor26-install-form"
            >
              {
                (
                  [
                    "x",
                    "y",
                    "z",
                  ] as const
                ).map(
                  axis => (
                    <label
                      key={axis}
                    >
                      <span>
                        Install {axis.toUpperCase()}
                      </span>

                      <div>
                        <input
                          type="number"
                          step="0.001"
                          value={
                            installationDraft[
                              axis
                            ]
                          }
                          onChange={
                            event => {
                              const value =
                                Number(
                                  event.target.value,
                                );

                              setInstallationDraft(
                                current => ({
                                  ...current,
                                  [axis]:
                                    Number.isFinite(
                                      value,
                                    )
                                      ? value
                                      : 0,
                                }),
                              );
                            }
                          }
                        />

                        <b>
                          m
                        </b>
                      </div>
                    </label>
                  ),
                )
              }

              <div
                className="sensor26-install-frame"
              >
                <span>
                  Frame
                </span>

                <strong>
                  {frame}
                </strong>
              </div>

              <button
                type="button"
                className="sensor26-apply-button"
                onClick={saveInstallation}
              >
                {
                  installationSaved
                    ? "SAVED"
                    : "APPLY"
                }
              </button>

              <small>
                Active:
                {" "}
                X {signed(installation.x, 3)} m
                {" · "}
                Y {signed(installation.y, 3)} m
                {" · "}
                Z {signed(installation.z, 3)} m
              </small>
            </div>
          </div>
        </section>
      </div>

      <div
        className="sensor26-middle-grid"
      >
        <section
          className="sensor26-panel sensor26-vector-panel"
        >
          <div
            className="sensor26-panel-head"
          >
            <strong>
              ANGULAR VELOCITY
            </strong>

            <span>
              rad/s
            </span>
          </div>

          <div
            className="sensor26-vector-content"
          >
            <div
              className="sensor26-vector-values"
            >
              <div>
                <span>
                  ωx
                </span>

                <strong>
                  {signed(angularVelocity.x, 3)}
                </strong>
              </div>

              <div>
                <span>
                  ωy
                </span>

                <strong>
                  {signed(angularVelocity.y, 3)}
                </strong>
              </div>

              <div>
                <span>
                  ωz
                </span>

                <strong>
                  {signed(angularVelocity.z, 3)}
                </strong>
              </div>
            </div>

            <VectorSparkline
              history={angularHistory}
              maxAbs={0.5}
            />
          </div>
        </section>

        <section
          className="sensor26-panel sensor26-vector-panel"
        >
          <div
            className="sensor26-panel-head"
          >
            <strong>
              LINEAR ACCELERATION
            </strong>

            <span>
              gravity-compensated · m/s²
            </span>
          </div>

          <div
            className="sensor26-vector-content"
          >
            <div
              className="sensor26-vector-values"
            >
              <div>
                <span>
                  ax
                </span>

                <strong>
                  {signed(derivedAcceleration.x, 2)}
                </strong>
              </div>

              <div>
                <span>
                  ay
                </span>

                <strong>
                  {signed(derivedAcceleration.y, 2)}
                </strong>
              </div>

              <div>
                <span>
                  az
                </span>

                <strong>
                  {signed(derivedAcceleration.z, 2)}
                </strong>
              </div>
            </div>

            <VectorSparkline
              history={accelerationHistory}
              maxAbs={1.0}
            />
          </div>

          <div
            className="sensor26-raw-accel"
          >
            RAW
            {" "}
            X {signed(rawAcceleration.x, 2)}
            {" · "}
            Y {signed(rawAcceleration.y, 2)}
            {" · "}
            Z {signed(rawAcceleration.z, 2)}
            {" m/s²"}
          </div>
        </section>
      </div>

      <section
        className="sensor26-panel sensor26-velocity-panel"
      >
        <div
          className="sensor26-panel-head"
        >
          <strong>
            DERIVED VELOCITY
          </strong>

          <div
            className="sensor26-velocity-head-right"
          >
            <span>
              accelerometer integration · m/s
            </span>

            <button
              type="button"
              onClick={resetVelocity}
            >
              RESET
            </button>
          </div>
        </div>

        <div
          className="sensor26-velocity-content"
        >
          <div
            className="sensor26-vector-values sensor26-velocity-values"
          >
            <div>
              <span>
                vx
              </span>

              <strong>
                {signed(velocity.x, 3)}
              </strong>
            </div>

            <div>
              <span>
                vy
              </span>

              <strong>
                {signed(velocity.y, 3)}
              </strong>
            </div>

            <div>
              <span>
                vz
              </span>

              <strong>
                {signed(velocity.z, 3)}
              </strong>
            </div>
          </div>

          <VectorSparkline
            history={velocityHistory}
            maxAbs={0.3}
          />
        </div>

        <small
          className="sensor26-estimate-note"
        >
          Short-term drift-limited dashboard estimate; not odometry.
        </small>
      </section>

      <section
        className="sensor26-panel sensor26-filter-panel"
      >
        <div
          className="sensor26-panel-head"
        >
          <strong>
            ORIENTATION / FILTER
          </strong>

          <span>
            motion estimation
          </span>
        </div>

        <div
          className="sensor26-filter-grid"
        >
          <div
            className="sensor26-quaternion"
          >
            <span>
              Quaternion
            </span>

            <div>
              <b>
                x {signed(quaternion.x, 3)}
              </b>

              <b>
                y {signed(quaternion.y, 3)}
              </b>

              <b>
                z {signed(quaternion.z, 3)}
              </b>

              <b>
                w {signed(quaternion.w, 3)}
              </b>
            </div>
          </div>

          <div>
            <span>
              Configured IMU rate
            </span>

            <strong>
              {
                finite(configuredRate)
                  ? `${fixed(configuredRate, 1)} Hz`
                  : "-- Hz"
              }
            </strong>
          </div>

          <div>
            <span>
              Observed IMU rate
            </span>

            <strong>
              {
                finite(observedRate)
                  ? `${fixed(observedRate, 1)} Hz`
                  : "-- Hz"
              }
            </strong>
          </div>

          <div
            className="sensor26-filter-note"
          >
            <span>
              Estimator
            </span>

            <strong>
              Gravity compensated
              {" · "}
              drift limited
            </strong>
          </div>
        </div>
      </section>
    </section>
  );
}
