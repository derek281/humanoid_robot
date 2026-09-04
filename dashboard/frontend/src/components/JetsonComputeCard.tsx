import {
  useEffect,
  useState,
} from "react";

import {
  getJetsonComputeTelemetry,
  type JetsonComputeTelemetry,
} from "../jetsonComputeApi";


function pct(
  value?: number,
) {

  return (
    typeof value === "number"
      ?
      `${value.toFixed(1)}%`
      :
      "--"
  );
}


export function JetsonComputeCard() {

  const [
    data,
    setData,
  ] =
    useState<JetsonComputeTelemetry | null>(
      null
    );


  useEffect(
    () => {

      let active = true;


      const refresh = async () => {

        try {

          const next =
            await getJetsonComputeTelemetry();


          if (active) {

            setData(
              next
            );
          }

        } catch {

          if (active) {

            setData(
              null
            );
          }
        }
      };


      void refresh();


      const timer =
        window.setInterval(
          () => void refresh(),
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


  return (
    <section
      className="dashboard-card jetson-compute-card"
    >

      <header
        className="jetson-compute-header"
      >

        <div>

          <div className="dashboard-card-title">
            Jetson Orin NX
          </div>

          <div className="dashboard-muted">
            Virtual perception / AI compute monitoring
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


      <div className="jetson-metric-grid">

        <div>
          <span>CPU</span>
          <strong>{pct(data?.cpu_percent)}</strong>
        </div>

        <div>
          <span>GPU</span>
          <strong>{pct(data?.gpu_percent)}</strong>
        </div>

        <div>
          <span>RAM</span>
          <strong>{pct(data?.ram_percent)}</strong>
        </div>

        <div>
          <span>DISK</span>
          <strong>{pct(data?.disk_percent)}</strong>
        </div>

        <div>
          <span>CPU TEMP</span>
          <strong>
            {
              data
                ?
                `${data.cpu_temperature_c.toFixed(1)} °C`
                :
                "--"
            }
          </strong>
        </div>

        <div>
          <span>GPU TEMP</span>
          <strong>
            {
              data
                ?
                `${data.gpu_temperature_c.toFixed(1)} °C`
                :
                "--"
            }
          </strong>
        </div>

      </div>


      <div className="dashboard-telemetry-line">
        <span>Role</span>
        <span>PERCEPTION / AI COMPUTE</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>GPU architecture</span>
        <span>{data?.gpu_architecture ?? "--"}</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Thermal state</span>
        <span>{data?.thermal_state ?? "--"}</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Throttled</span>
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

      <div className="dashboard-telemetry-line">
        <span>Telemetry</span>
        <span>
          {
            typeof data?.observed_rate_hz === "number"
              ?
              `${data.observed_rate_hz.toFixed(2)} Hz`
              :
              "--"
          }
        </span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Actuator authority</span>
        <span>false</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Physical Jetson</span>
        <span>false</span>
      </div>

      <div className="dashboard-telemetry-line">
        <span>Physical transport</span>
        <span>false</span>
      </div>

    </section>
  );
}
