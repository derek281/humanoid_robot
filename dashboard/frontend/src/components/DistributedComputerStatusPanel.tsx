import {
  useEffect,
  useState,
} from "react";

import {
  fetchDistributedHealth,
  fetchDistributedReadiness,
  fetchVirtualPerception,
  type DistributedDataReadiness,
  type DistributedHealth,
  type VirtualPerception,
} from "../distributedSystemApi";


function ageText(
  value:
    number
    | null,
) {

  if (value === null) {
    return "N/A";
  }

  return `${value.toFixed(2)} s`;
}


export default function DistributedComputerStatusPanel() {

  const [
    health,
    setHealth,
  ]=useState<
    DistributedHealth
    | null
  >(null);


  const [
    perception,
    setPerception,
  ]=useState<
    VirtualPerception
    | null
  >(null);


  const [
    readiness,
    setReadiness,
  ]=useState<
    DistributedDataReadiness
    | null
  >(null);


  const [
    error,
    setError,
  ]=useState<
    string
    | null
  >(null);


  useEffect(
    () => {

      let active=true;


      const refresh=async () => {

        try {

          const [
            h,
            p,
            r,
          ]=await Promise.all(
            [
              fetchDistributedHealth(),
              fetchVirtualPerception(),
              fetchDistributedReadiness(),
            ],
          );


          if (!active) {
            return;
          }


          setHealth(h);
          setPerception(p);
          setReadiness(r);
          setError(null);


        } catch (exc) {

          if (!active) {
            return;
          }


          setError(
            exc instanceof Error
              ? exc.message
              : String(exc),
          );
        }
      };


      void refresh();


      const timer=window.setInterval(
        () => {
          void refresh();
        },
        1000,
      );


      return () => {

        active=false;

        window.clearInterval(
          timer,
        );
      };
    },
    [],
  );


  return (
    <section
      className="distributed-computer-panel"
    >
      <div
        className="distributed-computer-heading"
      >
        <div>
          <h3>
            Distributed Computers
          </h3>

          <div>
            WSL2 development simulation
          </div>
        </div>

        <strong>
          {
            readiness?.state
            ?? "LOADING"
          }
        </strong>
      </div>


      {error && (
        <div
          className="safety-supervisor-error"
        >
          {error}
        </div>
      )}


      <div
        className="distributed-computer-grid"
      >
        <article>
          <h4>
            Development Host
          </h4>

          <dl>
            <dt>
              Current environment
            </dt>

            <dd>
              {
                health
                  ?.runtime_host
                  .current_environment
                ?? "UNKNOWN"
              }
            </dd>

            <dt>
              Target deployment
            </dt>

            <dd>
              NanoPC T6
            </dd>

            <dt>
              Backend alive
            </dt>

            <dd>
              {
                health
                  ?.runtime_host
                  .dashboard_backend_alive
                ? "YES"
                : "UNKNOWN"
              }
            </dd>
          </dl>
        </article>


        <article>
          <h4>
            NanoPC T6
          </h4>

          <dl>
            <dt>
              Current role
            </dt>

            <dd>
              Virtual target
            </dd>

            <dt>
              Future role
            </dt>

            <dd>
              CONTROL + SAFETY
            </dd>

            <dt>
              Physical board
            </dt>

            <dd>
              NOT PRESENT / PENDING
            </dd>
          </dl>
        </article>


        <article>
          <h4>
            Jetson Orin NX
          </h4>

          <dl>
            <dt>
              State
            </dt>

            <dd>
              {
                health
                  ?.jetson_orin_nx
                  .state
                ?? "UNKNOWN"
              }
            </dd>

            <dt>
              Heartbeat age
            </dt>

            <dd>
              {
                ageText(
                  health
                    ?.jetson_orin_nx
                    .heartbeat_age_sec
                  ?? null,
                )
              }
            </dd>

            <dt>
              Future role
            </dt>

            <dd>
              PERCEPTION + AI
            </dd>

            <dt>
              Physical board
            </dt>

            <dd>
              NOT PRESENT / PENDING
            </dd>
          </dl>
        </article>


        <article>
          <h4>
            Distributed Policy
          </h4>

          <dl>
            <dt>
              State
            </dt>

            <dd>
              {
                readiness?.state
                ?? "UNKNOWN"
              }
            </dd>

            <dt>
              Autonomy
            </dt>

            <dd>
              {
                readiness
                  ?.autonomy_allowed
                ? "AVAILABLE"
                : "BLOCKED"
              }
            </dd>

            <dt>
              NanoPC authority
            </dt>

            <dd>
              PRESERVED
            </dd>

            <dt>
              Physical output
            </dt>

            <dd>
              DISABLED
            </dd>
          </dl>
        </article>
      </div>


      <div
        className="distributed-perception-list"
      >
        <h4>
          Virtual Jetson Perception
        </h4>

        {
          perception
          &&
          Object.entries(
            perception.subsystems,
          ).map(
            (
              [
                name,
                subsystem,
              ],
            ) => (

              <div
                key={name}
                className="distributed-perception-row"
              >
                <strong>
                  {name}
                </strong>

                <span>
                  {subsystem.state}
                </span>

                <span>
                  age:
                  {" "}
                  {
                    ageText(
                      subsystem.age_sec,
                    )
                  }
                </span>

                <span>
                  seq:
                  {" "}
                  {
                    subsystem.sequence
                  }
                </span>
              </div>
            ),
          )
        }
      </div>


      <div
        className="safety-supervisor-warning"
      >
        NanoPC T6 and Jetson Orin NX are
        virtual deployment targets in Dashboard 02.
        Real boards, Ethernet and ROS 2 DDS are
        validated later in Dashboard 03.
      </div>
    </section>
  );
}
