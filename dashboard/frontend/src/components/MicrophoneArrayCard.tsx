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


  const doa =
    data?.doa_deg
    ??
    0;


  const levels =
    data?.levels
    ??
    [
      0,
      0,
      0,
      0,
    ];


  const online =
    data !== null
    &&
    Number.isFinite(
      data.timestamp_unix
    )
    &&
    (
      Date.now() / 1000
      -
      data.timestamp_unix
    ) < 1.0;


  const sourceLabel =
    data?.physical_microphone
      ?
      "PHYSICAL"
      :
      data?.virtual_fixture
        ?
        "VIRTUAL"
        :
        "--";


  const pcmChannelCount =
    data?.channel_count
    ??
    0;


  const sampleRateHz =
    data?.configured_rate_hz
    ??
    0;


  return (
    <section
      className="dashboard-card microphone-card"
    >

      <header
        className="microphone-card-header"
      >

        <div>

          <div
            className="dashboard-card-title"
          >
            ReSpeaker XVF3800
          </div>


          <div
            className="dashboard-muted microphone-subtitle"
          >
            4-Mic Array · PCM Audio · VAD · Direction of Arrival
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
              "ONLINE"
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
                className="microphone-doa-arrow"
                style={{
                  transform:
                    `rotate(${doa}deg)`,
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
            {doa.toFixed(1)}°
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
                data?.vad
                  ?
                  "microphone-vad-active"
                  :
                  "microphone-vad-idle"
              }
            >
              {
                data?.vad
                  ?
                  "ACTIVE"
                  :
                  "QUIET"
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
                ) => (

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
                            `${Math.max(
                              0,
                              Math.min(
                                100,
                                value * 100
                              )
                            )}%`,
                        }}
                      />

                    </div>


                    <b>
                      {(value * 100).toFixed(0)}%
                    </b>

                  </div>

                )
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
                data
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
              Physical microphones
            </span>

            <span>
              4
            </span>

          </div>


          <div
            className="dashboard-telemetry-line"
          >

            <span>
              Level channels
            </span>

            <span>
              {
                data
                  ?
                  pcmChannelCount
                  :
                  "--"
              }
            </span>

          </div>


          <div
            className="dashboard-telemetry-line"
          >

            <span>
              Telemetry rate
            </span>

            <span>
              {
                data
                  ?
                  `${sampleRateHz} Hz`
                  :
                  "--"
              }
            </span>

          </div>


          <div
            className="dashboard-telemetry-line"
          >

            <span>
              Source
            </span>

            <span>
              {sourceLabel}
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
