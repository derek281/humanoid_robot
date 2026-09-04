import {
  useEffect,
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


export function ImuOrientationCard() {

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
       * ROS fixture remains ~100 Hz.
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
      className="dashboard-card imu-card"
    >

      <header
        className="imu-card-header"
      >

        <div>

          <div
            className="dashboard-card-title"
          >
            MicroStrain 3DM-GX5-25
          </div>


          <div
            className="dashboard-muted imu-subtitle"
          >
            Pelvis IMU · Orientation · Gyro · Acceleration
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


          <svg
            className="imu-attitude-svg"
            viewBox="-160 -160 320 320"
            role="img"
            aria-label="Virtual GX5-25 attitude indicator"
          >

            <defs>

              <clipPath
                id="imu-attitude-circle"
              >

                <circle
                  cx="0"
                  cy="0"
                  r="126"
                />

              </clipPath>

            </defs>


            <circle
              cx="0"
              cy="0"
              r="128"
              className="imu-attitude-bezel"
            />


            <g
              clipPath="url(#imu-attitude-circle)"
              transform={
                `rotate(${roll}) `
                +
                `translate(0 ${displayPitch * 2.1})`
              }
            >

              <rect
                x="-230"
                y="-230"
                width="460"
                height="230"
                className="imu-sky"
              />


              <rect
                x="-230"
                y="0"
                width="460"
                height="230"
                className="imu-ground"
              />


              <line
                x1="-230"
                y1="0"
                x2="230"
                y2="0"
                className="imu-horizon"
              />


              <line
                x1="-48"
                y1="-42"
                x2="48"
                y2="-42"
                className="imu-pitch-line"
              />


              <line
                x1="-70"
                y1="42"
                x2="70"
                y2="42"
                className="imu-pitch-line"
              />

            </g>


            <line
              x1="-54"
              y1="0"
              x2="-15"
              y2="0"
              className="imu-aircraft"
            />


            <line
              x1="15"
              y1="0"
              x2="54"
              y2="0"
              className="imu-aircraft"
            />


            <circle
              cx="0"
              cy="0"
              r="5"
              className="imu-aircraft-center"
            />


            <text
              x="0"
              y="-139"
              textAnchor="middle"
              className="imu-front-label"
            >
              FRONT
            </text>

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
