import {
  useEffect,
  useState,
} from "react";

import SafetyEventHistoryPanel from "./SafetyEventHistoryPanel";
import SafetyCommandAdmissionPanel from "./SafetyCommandAdmissionPanel";
import SafetyRecoveryControls from "./SafetyRecoveryControls";
import DistributedComputerStatusPanel from "./DistributedComputerStatusPanel";

import {
  fetchSafetySupervisor,
  type SafetySupervisorSnapshot,
} from "../safetySupervisorApi";


function booleanText(
  value:
    | boolean
    | null
    | undefined,
): string {

  if (value === true) {
    return "TRUE";
  }

  if (value === false) {
    return "FALSE";
  }

  return "UNKNOWN";
}


function joinValues(
  values:
    | string[]
    | undefined,
): string {

  if (
    !values
    || values.length === 0
  ) {
    return "None";
  }

  return values.join(
    ", ",
  );
}


export default function SafetySupervisorPanel() {

  const [
    snapshot,
    setSnapshot,
  ] = useState<
    SafetySupervisorSnapshot
    | null
  >(
    null,
  );

  const [
    error,
    setError,
  ] = useState<
    string
    | null
  >(
    null,
  );


  useEffect(
    () => {

      let active = true;
      let controller:
        AbortController
        | null = null;


      const update = async () => {

        controller?.abort();

        controller = (
          new AbortController()
        );


        try {

          const value = (
            await fetchSafetySupervisor(
              controller.signal,
            )
          );


          if (!active) {
            return;
          }


          setSnapshot(
            value,
          );

          setError(
            null,
          );


        } catch (
          exc
        ) {

          if (!active) {
            return;
          }


          if (
            exc instanceof DOMException
            &&
            exc.name === "AbortError"
          ) {
            return;
          }


          setError(
            exc instanceof Error
              ? exc.message
              : String(exc),
          );
        }
      };


      void update();


      const timer = window.setInterval(
        () => {
          void update();
        },
        1000,
      );


      return () => {
        active = false;
        window.clearInterval(
          timer,
        );
        controller?.abort();
      };
    },
    [],
  );


  if (!snapshot) {

    return (
      <section
        className="safety-supervisor-panel"
      >
        <div
          className="safety-supervisor-heading"
        >
          <h2>
            Safety Supervisor
          </h2>

          <span>
            LOADING
          </span>
        </div>

        {error && (
          <div
            className="safety-supervisor-error"
          >
            {error}
          </div>
        )}
      </section>
    );
  }


  const {
    readiness,
    safety,
    motion_ownership,
    physical_estop,
  } = snapshot;


  const physical = (
    physical_estop.physical
  );


  return (
    <section
      className="safety-supervisor-panel"
      data-readiness={
        readiness.state
      }
    >
      <div
        className="safety-supervisor-heading"
      >
        <div>
          <h2>
            Safety Supervisor
          </h2>

          <div
            className="safety-supervisor-subtitle"
          >
            Backend-authoritative
            software supervisory state
          </div>
        </div>

        <strong
          className="safety-readiness-state"
        >
          {readiness.state}
        </strong>
      </div>


      {error && (
        <div
          className="safety-supervisor-error"
        >
          Last refresh error:
          {" "}
          {error}
        </div>
      )}


      <div
        className="safety-supervisor-grid"
      >
        <article
          className="safety-supervisor-card"
        >
          <h3>
            Operating State
          </h3>

          <dl>
            <dt>
              Robot mode
            </dt>
            <dd>
              {
                snapshot
                  .robot_mode
                  .mode
              }
            </dd>

            <dt>
              Readiness
            </dt>
            <dd>
              {
                readiness.state
              }
            </dd>

            <dt>
              New motion recommended
            </dt>
            <dd>
              {
                booleanText(
                  readiness
                    .new_motion_recommended,
                )
              }
            </dd>
          </dl>
        </article>


        <article
          className="safety-supervisor-card"
        >
          <h3>
            Software Safety
          </h3>

          <dl>
            <dt>
              Software STOP
            </dt>
            <dd>
              {
                booleanText(
                  safety
                    .software
                    .software_stop_active,
                )
              }
            </dd>

            <dt>
              Watchdog OK
            </dt>
            <dd>
              {
                booleanText(
                  safety
                    .software
                    .watchdog_ok,
                )
              }
            </dd>

            <dt>
              Fall detected
            </dt>
            <dd>
              {
                booleanText(
                  safety
                    .software
                    .fall_detected,
                )
              }
            </dd>

            <dt>
              Fault
            </dt>
            <dd>
              {
                safety
                  .software
                  .fault
                  .severity
              }
            </dd>
          </dl>
        </article>


        <article
          className="safety-supervisor-card"
        >
          <h3>
            Motion Ownership
          </h3>

          <dl>
            <dt>
              Active owner count
            </dt>
            <dd>
              {
                motion_ownership
                  .active_count
              }
            </dd>

            <dt>
              Active owners
            </dt>
            <dd>
              {
                joinValues(
                  motion_ownership
                    .active_owners,
                )
              }
            </dd>

            <dt>
              Exclusive
            </dt>
            <dd>
              {
                booleanText(
                  motion_ownership
                    .exclusive,
                )
              }
            </dd>

            <dt>
              Invariant OK
            </dt>
            <dd>
              {
                booleanText(
                  motion_ownership
                    .invariant_ok,
                )
              }
            </dd>
          </dl>
        </article>


        <article
          className="safety-supervisor-card"
        >
          <h3>
            Physical E-Stop
          </h3>

          <dl>
            <dt>
              Feedback validated
            </dt>
            <dd>
              {
                booleanText(
                  physical.validated,
                )
              }
            </dd>

            <dt>
              E-stop asserted
            </dt>
            <dd>
              {
                booleanText(
                  physical
                    .estop_asserted,
                )
              }
            </dd>

            <dt>
              E-stop latched
            </dt>
            <dd>
              {
                booleanText(
                  physical
                    .estop_latched,
                )
              }
            </dd>

            <dt>
              Physical ready
            </dt>
            <dd>
              {
                booleanText(
                  readiness
                    .physical_ready,
                )
              }
            </dd>
          </dl>
        </article>


        <article
          className="safety-supervisor-card"
        >
          <h3>
            Recovery
          </h3>

          <dl>
            <dt>
              Hard blockers
            </dt>
            <dd>
              {
                joinValues(
                  readiness
                    .hard_blockers,
                )
              }
            </dd>

            <dt>
              Recovery conditions
            </dt>
            <dd>
              {
                joinValues(
                  readiness
                    .recovery_conditions,
                )
              }
            </dd>

            <dt>
              Velocity recovery
            </dt>
            <dd>
              {
                booleanText(
                  readiness
                    .velocity_recovery_path_available,
                )
              }
            </dd>
          </dl>
        </article>


        <article
          className="safety-supervisor-card"
        >
          <h3>
            Authority & Consistency
          </h3>

          <dl>
            <dt>
              Snapshot consistent
            </dt>
            <dd>
              {
                booleanText(
                  snapshot
                    .snapshot_consistent,
                )
              }
            </dd>

            <dt>
              Physical output
            </dt>
            <dd>
              DISABLED
            </dd>

            <dt>
              Clear physical E-stop
            </dt>
            <dd>
              FORBIDDEN
            </dd>

            <dt>
              Reset physical E-stop
            </dt>
            <dd>
              FORBIDDEN
            </dd>
          </dl>
        </article>
      </div>


      <DistributedComputerStatusPanel />


      <SafetyRecoveryControls />


      <SafetyCommandAdmissionPanel />


      <SafetyEventHistoryPanel />


      <div
        className="safety-supervisor-warning"
      >
        Physical E-stop feedback is
        currently unvalidated.
        Unknown physical safety state
        is intentionally not displayed
        as SAFE.
      </div>
    </section>
  );
}
