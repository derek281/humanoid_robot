import {
  useEffect,
  useState,
} from "react";

import {
  getDistributedHealth,
  type DistributedHealthTelemetry,
} from "../distributedHealthApi";


function fixed(
  value:
    number
    |
    null
    |
    undefined,
  digits = 2,
) {

  return (
    typeof value === "number"
      ?
      value.toFixed(
        digits
      )
      :
      "--"
  );
}


export function DistributedHealthCard() {

  const [
    data,
    setData,
  ] =
    useState<DistributedHealthTelemetry | null>(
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


      const refresh = async () => {

        try {

          const next =
            await getDistributedHealth();


          if (active) {

            setData(
              next
            );

            setError(
              null
            );
          }

        } catch (exception) {

          if (active) {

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
      className="dashboard-card distributed-health-card"
    >

      <header
        className="distributed-health-header"
      >

        <div>

          <div
            className="dashboard-card-title"
          >
            Distributed System Health
          </div>

          <div
            className="dashboard-muted"
          >
            Virtual NanoPC T6 ↔ Jetson Orin NX ROS 2 link
          </div>

        </div>


        <span
          className={
            data?.overall_ready
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >
          {
            data
              ?
              data.overall_state
              :
              "OFFLINE"
          }
        </span>

      </header>


      <div
        className="distributed-health-flow"
      >

        <div
          className="distributed-health-node"
        >

          <strong>
            NanoPC T6
          </strong>

          <span>
            {
              data?.nanopc.online
                ?
                "ONLINE"
                :
                "OFFLINE"
            }
          </span>

          <small>
            CONTROL / SAFETY AUTHORITY
          </small>

        </div>


        <div
          className="distributed-health-link"
        >

          <strong>
            ROS 2 DDS
          </strong>

          <span>
            {
              data?.network.link_state
              ??
              "--"
            }
          </span>

          <small>
            RTT {fixed(
              data?.network.rtt_ms
            )} ms
          </small>

        </div>


        <div
          className="distributed-health-node"
        >

          <strong>
            Jetson Orin NX
          </strong>

          <span>
            {
              data?.jetson.online
                ?
                "ONLINE"
                :
                "OFFLINE"
            }
          </span>

          <small>
            PERCEPTION / AI COMPUTE
          </small>

        </div>

      </div>


      <div
        className="distributed-health-metrics"
      >

        <div>
          <span>
            RTT
          </span>

          <strong>
            {fixed(
              data?.network.rtt_ms
            )} ms
          </strong>
        </div>


        <div>
          <span>
            JITTER
          </span>

          <strong>
            {fixed(
              data?.network.jitter_ms
            )} ms
          </strong>
        </div>


        <div>
          <span>
            PACKET LOSS
          </span>

          <strong>
            {fixed(
              data?.network.packet_loss_pct,
              3
            )} %
          </strong>
        </div>


        <div>
          <span>
            DDS PEER
          </span>

          <strong>
            {
              data
                ?
                String(
                  data.network.dds_peer_visible
                )
                :
                "--"
            }
          </strong>
        </div>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Overall readiness
        </span>

        <span>
          {
            data
              ?
              String(
                data.overall_ready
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
          Reason
        </span>

        <span>
          {
            data?.reason
            ??
            "--"
          }
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Jetson actuator authority
        </span>

        <span>
          false
        </span>

      </div>


      <div
        className="dashboard-telemetry-line"
      >

        <span>
          Physical network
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
            className="dashboard-status-warning"
          >
            {error}
          </div>
        )
      }

    </section>
  );
}
