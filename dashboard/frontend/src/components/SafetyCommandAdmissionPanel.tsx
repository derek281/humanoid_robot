import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  fetchSafetySupervisor,
  type SafetySupervisorSnapshot,
} from "../safetySupervisorApi";

import {
  buildSafetyCommandAdmission,
} from "../safetyCommandPolicy";


export default function SafetyCommandAdmissionPanel() {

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


      const update = async () => {

        try {

          const value =
            await fetchSafetySupervisor();


          if (!active) {
            return;
          }


          setSnapshot(
            value,
          );

          setError(
            null,
          );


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


      void update();


      const timer =
        window.setInterval(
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
      };
    },
    [],
  );


  const decisions = useMemo(
    () => (
      snapshot
        ? buildSafetyCommandAdmission(
            snapshot,
          )
        : null
    ),
    [
      snapshot,
    ],
  );


  return (
    <section
      className="safety-command-admission"
    >
      <div
        className="safety-command-admission-heading"
      >
        <h3>
          Command Admission
        </h3>

        <span>
          Frontend UX policy
        </span>
      </div>


      {error && (
        <div
          className="safety-supervisor-error"
        >
          {error}
        </div>
      )}


      {!decisions && !error && (
        <div>
          Loading command admission…
        </div>
      )}


      {decisions && (
        <div
          className="safety-command-admission-grid"
        >
          {
            Object.values(
              decisions,
            ).map(
              item => (
                <article
                  key={
                    item.command
                  }
                  className="safety-command-admission-item"
                >
                  <strong>
                    {
                      item.command
                    }
                  </strong>

                  <span>
                    {
                      item.allowed
                        ? "ALLOWED"
                        : "BLOCKED"
                    }
                  </span>

                  <small>
                    {
                      item.reason
                    }
                  </small>
                </article>
              ),
            )
          }
        </div>
      )}


      <div
        className="safety-event-footer"
      >
        Backend command interlocks remain
        authoritative even when this frontend
        policy reports ALLOWED.
      </div>
    </section>
  );
}
