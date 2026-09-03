import {
  useEffect,
  useState,
} from "react";

import {
  clearSimulationSoftwareFault,
  fetchSafetyRecoveryAuthorization,
  fetchSafetySupervisor,
  sendSoftwareStop,
  type SafetyRecoveryResponse,
  type SafetySupervisorSnapshot,
} from "../safetySupervisorApi";


export default function SafetyRecoveryControls() {

  const [
    supervisor,
    setSupervisor,
  ] = useState<
    SafetySupervisorSnapshot
    | null
  >(
    null,
  );

  const [
    recovery,
    setRecovery,
  ] = useState<
    SafetyRecoveryResponse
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

  const [
    busy,
    setBusy,
  ] = useState(
    false,
  );


  const refresh = async () => {

    try {

      const [
        supervisorResult,
        recoveryResult,
      ] = await Promise.all(
        [
          fetchSafetySupervisor(),
          fetchSafetyRecoveryAuthorization(),
        ],
      );


      setSupervisor(
        supervisorResult,
      );

      setRecovery(
        recoveryResult,
      );

      setError(
        null,
      );


    } catch (exc) {

      setError(
        exc instanceof Error
          ? exc.message
          : String(exc),
      );
    }
  };


  useEffect(
    () => {

      let active=true;


      const tick=async () => {

        if (!active) {
          return;
        }

        await refresh();
      };


      void tick();


      const timer=window.setInterval(
        () => {
          void tick();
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


  const stop=async () => {

    setBusy(
      true,
    );


    try {

      await sendSoftwareStop();

      await refresh();


    } catch (exc) {

      setError(
        exc instanceof Error
          ? exc.message
          : String(exc),
      );


    } finally {

      setBusy(
        false,
      );
    }
  };


  const clearFault=async () => {

    if (
      recovery
        ?.authorization
        .allowed
      !== true
    ) {
      return;
    }


    setBusy(
      true,
    );


    try {

      await clearSimulationSoftwareFault();

      await refresh();


    } catch (exc) {

      setError(
        exc instanceof Error
          ? exc.message
          : String(exc),
      );


    } finally {

      setBusy(
        false,
      );
    }
  };


  const clearAllowed = (
    supervisor?.mode === "simulation"
    &&
    recovery
      ?.authorization
      .allowed
    === true
  );


  return (
    <section
      className="safety-recovery-controls"
    >
      <div
        className="safety-command-admission-heading"
      >
        <h3>
          Software Safety Controls
        </h3>

        <span>
          No physical E-stop authority
        </span>
      </div>


      {error && (
        <div
          className="safety-supervisor-error"
        >
          {error}
        </div>
      )}


      <div
        className="safety-recovery-buttons"
      >
        <button
          type="button"
          disabled={
            busy
          }
          onClick={
            () => {
              void stop();
            }
          }
        >
          Software STOP
        </button>


        <button
          type="button"
          disabled={
            busy
            ||
            !clearAllowed
          }
          onClick={
            () => {
              void clearFault();
            }
          }
        >
          Clear Simulation Software Fault
        </button>
      </div>


      <dl
        className="safety-recovery-status"
      >
        <dt>
          Fault-clear authorization
        </dt>

        <dd>
          {
            clearAllowed
              ? "AUTHORIZED"
              : "NOT AUTHORIZED"
          }
        </dd>


        <dt>
          Current software fault
        </dt>

        <dd>
          {
            supervisor
              ?.safety
              .software
              .fault
              .severity
            ?? "UNKNOWN"
          }
        </dd>


        <dt>
          Recovery blockers
        </dt>

        <dd>
          {
            recovery
              ?.authorization
              .blockers
              .join(", ")
            || "None"
          }
        </dd>


        <dt>
          Post-recovery conditions
        </dt>

        <dd>
          {
            recovery
              ?.authorization
              .post_recovery_conditions
              .join(", ")
            || "None"
          }
        </dd>
      </dl>


      <div
        className="safety-supervisor-warning"
      >
        Software STOP is not the physical
        Layer02-13 E-stop. This dashboard
        cannot clear or reset the physical
        E-stop latch.
      </div>
    </section>
  );
}
