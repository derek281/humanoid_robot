import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  fetchSafetyEvents,
  type SafetyEvent,
  type SafetyEventHistory,
} from "../safetySupervisorApi";


function valueText(
  value: unknown,
): string {

  if (value === null) {
    return "UNKNOWN";
  }

  if (value === undefined) {
    return "—";
  }

  if (
    typeof value === "string"
    ||
    typeof value === "number"
    ||
    typeof value === "boolean"
  ) {
    return String(
      value,
    );
  }

  return JSON.stringify(
    value,
  );
}


function eventChanges(
  event: SafetyEvent,
): string[] {

  return Object.entries(
    event.changes,
  ).map(
    (
      [
        name,
        change,
      ],
    ) => (
      `${name}: `
      + `${valueText(change.previous)}`
      + " → "
      + `${valueText(change.current)}`
    ),
  );
}


export default function SafetyEventHistoryPanel() {

  const [
    history,
    setHistory,
  ] = useState<
    SafetyEventHistory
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

      let active=true;
      let controller:
        AbortController
        | null = null;


      const update=async () => {

        controller?.abort();

        controller=(
          new AbortController()
        );


        try {

          const result=(
            await fetchSafetyEvents(
              50,
              controller.signal,
            )
          );


          if (!active) {
            return;
          }


          setHistory(
            result,
          );

          setError(
            null,
          );


        } catch (exc) {

          if (!active) {
            return;
          }


          if (
            exc instanceof DOMException
            &&
            exc.name==="AbortError"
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


      const timer=window.setInterval(
        () => {
          void update();
        },
        1500,
      );


      return () => {

        active=false;

        window.clearInterval(
          timer,
        );

        controller?.abort();
      };
    },
    [],
  );


  const events=useMemo(
    () => (
      [
        ...(
          history?.events
          ?? []
        ),
      ].reverse()
    ),
    [
      history,
    ],
  );


  return (
    <section
      className="safety-event-history"
    >
      <div
        className="safety-event-history-heading"
      >
        <div>
          <h3>
            Safety Event History
          </h3>

          <div>
            Software supervisory
            state transitions only
          </div>
        </div>

        <div>
          {
            history
              ? `${history.count} events`
              : "Loading"
          }
        </div>
      </div>


      {error && (
        <div
          className="safety-supervisor-error"
        >
          Event-history error:
          {" "}
          {error}
        </div>
      )}


      {!error && events.length===0 && (
        <div
          className="safety-event-empty"
        >
          No recorded safety-state
          transitions in the current
          backend process.
        </div>
      )}


      {events.length > 0 && (
        <div
          className="safety-event-table-wrap"
        >
          <table
            className="safety-event-table"
          >
            <thead>
              <tr>
                <th>
                  Seq
                </th>

                <th>
                  Time
                </th>

                <th>
                  Source
                </th>

                <th>
                  Changes
                </th>
              </tr>
            </thead>

            <tbody>
              {events.map(
                event => (
                  <tr
                    key={
                      event.sequence
                    }
                  >
                    <td>
                      {
                        event.sequence
                      }
                    </td>

                    <td>
                      {
                        new Date(
                          event.timestamp,
                        ).toLocaleTimeString()
                      }
                    </td>

                    <td>
                      {
                        event.source
                      }
                    </td>

                    <td>
                      <div
                        className="safety-event-changes"
                      >
                        {
                          eventChanges(
                            event,
                          ).map(
                            (
                              change,
                              index,
                            ) => (
                              <div
                                key={
                                  `${event.sequence}-${index}`
                                }
                              >
                                {change}
                              </div>
                            ),
                          )
                        }
                      </div>
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      )}


      <div
        className="safety-event-footer"
      >
        Maximum retained events:
        {" "}
        {
          history
            ?.max_entries
          ?? 256
        }.

        {" "}
        This is not a physical
        safety certification log.
      </div>
    </section>
  );
}
