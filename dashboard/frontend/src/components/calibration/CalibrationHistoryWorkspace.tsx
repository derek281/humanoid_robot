import {
  useMemo,
  useState,
} from "react";

import "../../styles/pages/calibrationHistoryWorkspace.css";

type HistoryEventType =
  | "MAPPING"
  | "DIRECTION"
  | "ZERO"
  | "LIMIT"
  | "VALIDATION"
  | "VERIFICATION"
  | "SNAPSHOT"
  | "ROLLBACK";

type HistoryResult =
  | "INFO"
  | "PASS"
  | "FAILED"
  | "VERIFIED";

type CalibrationHistoryEvent = {
  id: string;
  timestamp: string;
  sessionId: string;
  jointName: string | null;
  displayName: string;
  eventType: HistoryEventType;
  field: string | null;
  previousValue: string | null;
  newValue: string | null;
  result: HistoryResult;
  operator: string | null;
  source: string;
  note: string | null;
};

/*
 * IMPORTANT:
 * History is intentionally empty until persistence/audit integration exists.
 * Do not fabricate calibration measurements, timestamps, revisions, operators,
 * or verification events.
 */
const HISTORY_EVENTS: CalibrationHistoryEvent[] = [];

const EVENT_FILTERS: Array<"ALL" | HistoryEventType> = [
  "ALL",
  "MAPPING",
  "DIRECTION",
  "ZERO",
  "LIMIT",
  "VALIDATION",
  "VERIFICATION",
  "SNAPSHOT",
  "ROLLBACK",
];

function formatValue(value: string | null) {
  return value ?? "—";
}

function resultClass(result: HistoryResult) {
  return result.toLowerCase();
}

function eventTypeLabel(eventType: HistoryEventType) {
  switch (eventType) {
    case "MAPPING":
      return "Motor mapping";
    case "DIRECTION":
      return "Direction";
    case "ZERO":
      return "Mechanical zero";
    case "LIMIT":
      return "Joint limit";
    case "VALIDATION":
      return "Validation";
    case "VERIFICATION":
      return "Verification";
    case "SNAPSHOT":
      return "Snapshot";
    case "ROLLBACK":
      return "Rollback";
  }
}

function SummaryCell({
  label,
  value,
  helper,
}: {
  label: string;
  value: string;
  helper: string;
}) {
  return (
    <div className="calibration-history-summary-cell">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{helper}</small>
    </div>
  );
}

export function CalibrationHistoryWorkspace() {
  const [search, setSearch] = useState("");
  const [eventFilter, setEventFilter] =
    useState<(typeof EVENT_FILTERS)[number]>("ALL");
  const [selectedEventId, setSelectedEventId] =
    useState<string | null>(null);

  const filteredEvents = useMemo(() => {
    const query = search.trim().toLowerCase();

    return HISTORY_EVENTS.filter((event) => {
      const eventMatches =
        eventFilter === "ALL" ||
        event.eventType === eventFilter;

      const searchMatches =
        query.length === 0 ||
        event.displayName.toLowerCase().includes(query) ||
        (event.jointName ?? "").toLowerCase().includes(query) ||
        event.sessionId.toLowerCase().includes(query) ||
        eventTypeLabel(event.eventType).toLowerCase().includes(query);

      return eventMatches && searchMatches;
    });
  }, [eventFilter, search]);

  const selectedEvent =
    HISTORY_EVENTS.find(
      (event) => event.id === selectedEventId,
    ) ?? null;

  const sessionCount = new Set(
    HISTORY_EVENTS.map((event) => event.sessionId),
  ).size;

  const verificationEvents =
    HISTORY_EVENTS.filter(
      (event) => event.eventType === "VERIFICATION",
    ).length;

  const snapshotEvents =
    HISTORY_EVENTS.filter(
      (event) => event.eventType === "SNAPSHOT",
    ).length;

  const rollbackEvents =
    HISTORY_EVENTS.filter(
      (event) => event.eventType === "ROLLBACK",
    ).length;

  return (
    <section className="calibration-history-workspace">
      <header className="calibration-history-heading">
        <div className="calibration-history-heading-copy">
          <div className="calibration-history-eyebrow-row">
            <span className="calibration-history-eyebrow">
              AUDIT
            </span>

            <span className="calibration-history-chip">
              REVISION TRACE
            </span>
          </div>

          <h3>Calibration History</h3>

          <p>
            Trace calibration sessions, measured-value changes, validation
            results, verification events and configuration snapshots without
            altering the active robot calibration.
          </p>
        </div>

        <div className="calibration-history-state-card">
          <span>AUDIT DATA SOURCE</span>
          <strong>NOT CONNECTED</strong>
          <small>Persistence integration pending</small>
        </div>
      </header>

      <div className="calibration-history-flow">
        <div>
          <span>01</span>
          <strong>Measure</strong>
        </div>

        <i>→</i>

        <div>
          <span>02</span>
          <strong>Validate</strong>
        </div>

        <i>→</i>

        <div>
          <span>03</span>
          <strong>Verify</strong>
        </div>

        <i>→</i>

        <div>
          <span>04</span>
          <strong>Snapshot</strong>
        </div>

        <i>→</i>

        <div>
          <span>05</span>
          <strong>Audit</strong>
        </div>
      </div>

      <div className="calibration-history-summary">
        <SummaryCell
          label="AUDIT EVENTS"
          value={String(HISTORY_EVENTS.length)}
          helper="No synthetic events inserted"
        />

        <SummaryCell
          label="SESSIONS"
          value={String(sessionCount)}
          helper="Commissioning sessions recorded"
        />

        <SummaryCell
          label="VERIFICATIONS"
          value={String(verificationEvents)}
          helper="Explicit operator verification events"
        />

        <SummaryCell
          label="SNAPSHOTS"
          value={String(snapshotEvents)}
          helper={`${rollbackEvents} rollback events`}
        />
      </div>

      <div className="calibration-history-toolbar">
        <div>
          <strong>Calibration Audit Log</strong>
          <span>
            {filteredEvents.length} of {HISTORY_EVENTS.length} events
          </span>
        </div>

        <div className="calibration-history-toolbar-controls">
          <label className="calibration-history-search">
            <span aria-hidden="true">⌕</span>

            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search joint, session, event..."
              aria-label="Search calibration history"
            />
          </label>

          <label className="calibration-history-filter">
            <span className="calibration-history-sr-only">
              Filter calibration history by event type
            </span>

            <select
              value={eventFilter}
              onChange={(event) =>
                setEventFilter(
                  event.target.value as
                    (typeof EVENT_FILTERS)[number],
                )
              }
            >
              {EVENT_FILTERS.map((item) => (
                <option
                  key={item}
                  value={item}
                >
                  {item === "ALL" ? "All events" : eventTypeLabel(item)}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="calibration-history-main-grid">
        <section className="calibration-history-table-shell">
          <div className="calibration-history-table-scroll">
            <table className="calibration-history-table">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Session</th>
                  <th>Joint</th>
                  <th>Event</th>
                  <th>Field</th>
                  <th>Previous</th>
                  <th>New</th>
                  <th>Result</th>
                </tr>
              </thead>

              <tbody>
                {filteredEvents.map((event) => (
                  <tr
                    key={event.id}
                    className={
                      selectedEventId === event.id
                        ? "selected"
                        : undefined
                    }
                    onClick={() =>
                      setSelectedEventId(event.id)
                    }
                  >
                    <td>{event.timestamp}</td>
                    <td><code>{event.sessionId}</code></td>

                    <td>
                      <button
                        type="button"
                        className="calibration-history-event-button"
                        onClick={() =>
                          setSelectedEventId(event.id)
                        }
                      >
                        <strong>{event.displayName}</strong>
                        <span>{event.jointName ?? "robot-level event"}</span>
                      </button>
                    </td>

                    <td>{eventTypeLabel(event.eventType)}</td>
                    <td>{formatValue(event.field)}</td>
                    <td>{formatValue(event.previousValue)}</td>
                    <td>{formatValue(event.newValue)}</td>

                    <td>
                      <span
                        className={
                          `calibration-history-result ${resultClass(event.result)}`
                        }
                      >
                        {event.result}
                      </span>
                    </td>
                  </tr>
                ))}

                {filteredEvents.length === 0 && (
                  <tr className="calibration-history-empty-row">
                    <td colSpan={8}>
                      <div className="calibration-history-empty">
                        <div className="calibration-history-empty-symbol">
                          ↺
                        </div>

                        <strong>No calibration history recorded</strong>

                        <p>
                          Audit entries will appear here after calibration
                          persistence and revision logging are integrated.
                          No fake sessions or measurements are displayed.
                        </p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <footer className="calibration-history-table-footer">
            <div>
              <span><i className="measurement" />Measurement</span>
              <span><i className="validation" />Validation</span>
              <span><i className="verification" />Verification</span>
              <span><i className="snapshot" />Snapshot</span>
            </div>

            <span>
              Audit history is read-only from this workspace.
            </span>
          </footer>
        </section>

        <aside className="calibration-history-detail">
          <div className="calibration-history-detail-header">
            <div>
              <span>EVENT INSPECTOR</span>
              <h4>
                {selectedEvent
                  ? eventTypeLabel(selectedEvent.eventType)
                  : "No event selected"}
              </h4>

              <code>
                {selectedEvent
                  ? selectedEvent.id
                  : "history event details"}
              </code>
            </div>

            <span
              className={
                selectedEvent
                  ? `calibration-history-result ${resultClass(selectedEvent.result)}`
                  : "calibration-history-result info"
              }
            >
              {selectedEvent?.result ?? "EMPTY"}
            </span>
          </div>

          <div className="calibration-history-session">
            <div className="calibration-history-section-title">
              <span>SESSION</span>
              <strong>Audit identity</strong>
            </div>

            <div className="calibration-history-pair-grid">
              <div>
                <span>Session ID</span>
                <strong>
                  {selectedEvent?.sessionId ?? "—"}
                </strong>
              </div>

              <div>
                <span>Timestamp</span>
                <strong>
                  {selectedEvent?.timestamp ?? "—"}
                </strong>
              </div>

              <div>
                <span>Operator</span>
                <strong>
                  {selectedEvent?.operator ?? "—"}
                </strong>
              </div>

              <div>
                <span>Source</span>
                <strong>
                  {selectedEvent?.source ?? "—"}
                </strong>
              </div>
            </div>
          </div>

          <div className="calibration-history-change">
            <div className="calibration-history-section-title">
              <span>CHANGESET</span>
              <strong>Before → after</strong>
            </div>

            <div className="calibration-history-change-row">
              <div>
                <span>Field</span>
                <strong>
                  {selectedEvent?.field ?? "—"}
                </strong>
              </div>

              <i>→</i>

              <div>
                <span>Previous</span>
                <strong>
                  {selectedEvent?.previousValue ?? "—"}
                </strong>
              </div>

              <i>→</i>

              <div>
                <span>New</span>
                <strong>
                  {selectedEvent?.newValue ?? "—"}
                </strong>
              </div>
            </div>
          </div>

          <div className="calibration-history-joint">
            <div className="calibration-history-section-title">
              <span>TARGET</span>
              <strong>Joint / robot</strong>
            </div>

            <div className="calibration-history-target">
              <span>Calibration target</span>

              <strong>
                {selectedEvent?.displayName ?? "—"}
              </strong>

              <code>
                {selectedEvent?.jointName ?? "—"}
              </code>
            </div>
          </div>

          <div className="calibration-history-note">
            <div className="calibration-history-section-title">
              <span>AUDIT NOTE</span>
              <strong>Read-only record</strong>
            </div>

            <p>
              {selectedEvent?.note ??
                "Select an audit event to inspect its session, target, changed field and verification context. History must never silently modify the active calibration."}
            </p>
          </div>

          <div className="calibration-history-actions">
            <button
              type="button"
              disabled
              title="Enabled after audit persistence is integrated"
            >
              Export audit record
            </button>

            <button
              type="button"
              disabled
              title="Rollback requires a separate explicit reviewed workflow"
            >
              Prepare rollback
            </button>
          </div>

          <small className="calibration-history-helper">
            This page is an audit surface only. It does not write calibration,
            issue ROS commands, send CAN frames, submit JTC goals, or command
            ENCOS actuators.
          </small>
        </aside>
      </div>
    </section>
  );
}
