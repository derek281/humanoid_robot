import {
  useEffect,
  useState,
} from "react";

import {
  getMicrophoneTelemetry,
  type MicrophoneTelemetry,
} from "../microphoneApi";


export function MicrophoneArrayCard() {

  const [
    data,
    setData,
  ] =
    useState<MicrophoneTelemetry | null>(
      null
    );


  const [
    error,
    setError,
  ] =
    useState<string | null>(
      null
    );


  useEffect(
    () => {

      let active = true;


      const refresh =
        async () => {

          try {

            const next =
              await getMicrophoneTelemetry();


            if (
              active
            ) {

              setData(
                next
              );

              setError(
                null
              );
            }

          } catch (exception) {

            if (
              active
            ) {

              /*
               * Important:
               * do not retain stale microphone telemetry.
               * API failure means the Overview must not show
               * the previous DOA / VAD / level values as live.
               */
              setData(
                null
              );

              setError(
                exception instanceof Error
                  ?
                  exception.message
                  :
                  String(
                    exception
                  )
              );
            }
          }
        };


      void refresh();


      const timer =
        window.setInterval(
          () => {

            void refresh();

          },
          100
        );


      return () => {

        active = false;

        window.clearInterval(
          timer
        );
      };
    },
    []
  );


  const hasTelemetry =
    data !== null;


  const doa =
    data?.doa_deg
    ??
    0;


  /*
   * Existing arrow geometry is a line extending DOWN from
   * the center. Add 180 degrees so the UI convention becomes:
   *
   *   0°   = top
   *   90°  = right
   *   180° = bottom
   *   270° = left
   */
  const doaArrowRotation =
    (
      doa
      +
      180
    )
    %
    360;


  const levels =
    data?.levels
    ??
    [
      0,
      0,
      0,
      0,
    ];


  return (
    <section
      className={`${hasTelemetry
          ?
          "dashboard-card microphone-card"
          :
          "dashboard-card microphone-card microphone-no-data"} premium-sensor-suite-card`}
     >

      <header
        className="microphone-card-header"
      >

        <div>

          <div
            className="dashboard-card-title"
          >
            XVF3800 USB 4-MIC ARRAY
          </div>


          <div
            className="dashboard-muted microphone-subtitle"
          >
            VAD · Direction of Arrival · Channel Levels
          </div>

        </div>


        <span
          className={
            hasTelemetry
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >
          {
            hasTelemetry
              ?
              "VIRTUAL ONLINE"
              :
              "OFFLINE"
          }
        </span>

      </header>


      <div
        className="microphone-main-grid"
      >

        <div
          className="microphone-doa-panel"
        >

          <div
            className="microphone-section-title"
          >
            DIRECTION OF ARRIVAL
          </div>


          <div
            className="microphone-doa-compass"
          >

            <div
              className="microphone-compass-ring"
            >

              <span className="mic-north">
                0°
              </span>

              <span className="mic-east">
                90°
              </span>

              <span className="mic-south">
                180°
              </span>

              <span className="mic-west">
                270°
              </span>


              <div
                className={
                  hasTelemetry
                    ?
                    "microphone-doa-arrow"
                    :
                    "microphone-doa-arrow microphone-doa-arrow-inactive"
                }
                style={{
                  transform:
                    `rotate(${doaArrowRotation}deg)`,
                }}
              />


              <div
                className="microphone-center"
              />

            </div>

          </div>


          <div
            className="microphone-doa-value"
          >
            {
              hasTelemetry
                ?
                `${doa.toFixed(1)}°`
                :
                "--°"
            }
          </div>

        </div>


        <div
          className="microphone-level-panel"
        >

          <div
            className="microphone-vad-row"
          >

            <span>
              Voice Activity
            </span>


            <strong
              className={
                hasTelemetry
                &&
                data.vad
                  ?
                  "microphone-vad-active"
                  :
                  "microphone-vad-idle"
              }
            >
              {
                hasTelemetry
                  ?
                  (
                    data.vad
                      ?
                      "ACTIVE"
                      :
                      "QUIET"
                  )
                  :
                  "--"
              }
            </strong>

          </div>


          <div
            className="microphone-section-title"
          >
            MICROPHONE LEVELS
          </div>


          <div
            className="microphone-levels"
          >

            {
              levels.map(
                (
                  value,
                  index,
                ) => {

                  const percent =
                    Math.max(
                      0,
                      Math.min(
                        100,
                        value
                        *
                        100
                      )
                    );


                  return (
                    <div
                      className="microphone-level-row"
                      key={index}
                    >

                      <span>
                        MIC {index + 1}
                      </span>


                      <div
                        className="microphone-level-track"
                      >

                        <div
                          className="microphone-level-fill"
                          style={{
                            width:
                              hasTelemetry
                                ?
                                `${percent}%`
                                :
                                "0%",
                          }}
                        />

                      </div>


                      <b>
                        {
                          hasTelemetry
                            ?
                            `${percent.toFixed(0)}%`
                            :
                            "--"
                        }
                      </b>

                    </div>
                  );
                }
              )
            }

          </div>


          <div
            className="dashboard-telemetry-line"
          >

            <span>
              Average level
            </span>

            <span>
              {
                hasTelemetry
                  ?
                  `${(
                    data.average_level
                    *
                    100
                  ).toFixed(0)}%`
                  :
                  "--"
              }
            </span>

          </div>


          <div
            className="dashboard-telemetry-line"
          >

            <span>
              Channels
            </span>

            <span>
              {
                hasTelemetry
                  ?
                  data.channel_count
                  :
                  "--"
              }
            </span>

          </div>


          <div
            className="dashboard-telemetry-line"
          >

            <span>
              Physical microphone
            </span>

            <span>
              {
                hasTelemetry
                  ?
                  (
                    data.physical_microphone
                      ?
                      "true"
                      :
                      "false"
                  )
                  :
                  "--"
              }
            </span>

          </div>

        </div>

      </div>


      {
        error
        &&
        (
          <div
            className="dashboard-status-warning"
          >
            {error}
          </div>
        )
      }

    </section>
  );
}
