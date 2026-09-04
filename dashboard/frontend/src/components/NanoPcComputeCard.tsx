import {
  useEffect,
  useState,
} from "react";

import {
  getNanoPcComputeTelemetry,
  type NanoPcComputeTelemetry,
} from "../nanopcComputeApi";


function fixed(
  value:
    number
    |
    null
    |
    undefined,
  digits = 1,
) {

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


function uptimeText(
  seconds:
    number
    |
    undefined,
) {

  if (
    typeof seconds !== "number"
  ) {

    return "--";
  }


  const total =
    Math.floor(
      seconds
    );


  const hours =
    Math.floor(
      total
      /
      3600
    );


  const minutes =
    Math.floor(
      (
        total
        %
        3600
      )
      /
      60
    );


  const secs =
    total
    %
    60;


  return (
    `${hours}h ${minutes}m ${secs}s`
  );
}


export function NanoPcComputeCard() {

  const [
    data,
    setData,
  ] =
    useState<NanoPcComputeTelemetry | null>(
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
              await getNanoPcComputeTelemetry();


            if (!active) {

              return;
            }


            setData(
              next
            );


            setError(
              null
            );


          } catch (exception) {

            if (!active) {

              return;
            }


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
        };


      void refresh();


      const timer =
        window.setInterval(
          () => {

            void refresh();

          },
          500,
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


  const cpu =
    Math.max(
      0,
      Math.min(
        100,
        data?.cpu_percent
        ??
        0
      )
    );


  const ram =
    Math.max(
      0,
      Math.min(
        100,
        data?.ram_percent
        ??
        0
      )
    );


  const disk =
    Math.max(
      0,
      Math.min(
        100,
        data?.disk_percent
        ??
        0
      )
    );


  return (
    <section
      className="dashboard-card nanopc-compute-card"
    >

      <header
        className="nanopc-compute-header"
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
            Virtual control / safety computer
          </div>

        </div>


        <span
          className={
            data
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >

          {
            data
              ?
              "VIRTUAL ONLINE"
              :
              "OFFLINE"
          }

        </span>

      </header>


      <div
        className="nanopc-compute-body"
      >

        <div
          className="nanopc-primary-metric"
        >

          <span>
            CPU
          </span>

          <strong>
            {fixed(
              cpu,
              1
            )} %
          </strong>

        </div>


        <div
          className="nanopc-resource"
        >

          <div
            className="nanopc-resource-heading"
          >

            <span>
              RAM
            </span>

            <strong>
              {fixed(
                ram,
                1
              )} %
            </strong>

          </div>


          <div
            className="nanopc-resource-track"
          >

            <div
              style={{
                width:
                  `${ram}%`,
              }}
            />

          </div>

        </div>


        <div
          className="nanopc-resource"
        >

          <div
            className="nanopc-resource-heading"
          >

            <span>
              DISK
            </span>

            <strong>
              {fixed(
                disk,
                1
              )} %
            </strong>

          </div>


          <div
            className="nanopc-resource-track"
          >

            <div
              style={{
                width:
                  `${disk}%`,
              }}
            />

          </div>

        </div>


        <div
          className="nanopc-metric-grid"
        >

          <div>

            <span>
              TEMPERATURE
            </span>

            <strong>
              {fixed(
                data?.temperature_c,
                1
              )} °C
            </strong>

          </div>


          <div>

            <span>
              LOAD 1M
            </span>

            <strong>
              {fixed(
                data?.load_1m,
                2
              )}
            </strong>

          </div>


          <div>

            <span>
              CPU CORES
            </span>

            <strong>
              {
                data?.cpu_cores
                ??
                "--"
              }
            </strong>

          </div>


          <div>

            <span>
              UPTIME
            </span>

            <strong>
              {
                uptimeText(
                  data?.uptime_sec
                )
              }
            </strong>

          </div>

        </div>

      </div>


      <div
        className="nanopc-authority-banner"
      >
        CONTROL / SAFETY AUTHORITY
      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          SoC
        </span>

        <span>
          {
            data?.soc
            ??
            "Rockchip RK3588"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Thermal state
        </span>

        <span>
          {
            data?.thermal_state
            ??
            "--"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Throttled
        </span>

        <span>
          {
            data
              ?
              String(
                data.throttled
              )
              :
              "--"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Compute telemetry
        </span>

        <span>
          {
            typeof data?.observed_rate_hz
            ===
            "number"
              ?
              `${data.observed_rate_hz.toFixed(2)} Hz`
              :
              "--"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Physical NanoPC
        </span>

        <span>
          false
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Host metrics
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
            className="dashboard-status-warning nanopc-error"
          >
            {error}
          </div>
        )
      }

    </section>
  );
}
