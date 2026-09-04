import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  getCommandHistory,
  getConfigVersions,
  getFaultHistory,
  getFaultSummary,
  getRuntimeConfig,
  healthWebSocketUrl,
  updateRuntimeConfig,
  type CommandEvent,
  type FaultEvent,
  type FaultSummary,
  type RuntimeConfig,
} from "../operationsApi";


function timestampText(
  value: number,
) {

  return new Date(
    value * 1000
  ).toLocaleTimeString();
}


export function FaultHistoryPanel() {

  const [
    summary,
    setSummary,
  ] =
    useState<FaultSummary | null>(
      null
    );


  const [
    history,
    setHistory,
  ] =
    useState<FaultEvent[]>(
      []
    );


  useEffect(
    () => {

      let active = true;


      const refresh = async () => {

        try {

          const [
            nextSummary,
            nextHistory,
          ] =
            await Promise.all(
              [
                getFaultSummary(),
                getFaultHistory(),
              ]
            );


          if (active) {

            setSummary(
              nextSummary
            );

            setHistory(
              nextHistory
            );
          }

        } catch {

          if (active) {

            setSummary(
              null
            );
          }
        }
      };


      void refresh();


      const timer =
        window.setInterval(
          () => void refresh(),
          1000,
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
      className="dashboard-card operations-panel"
    >

      <header
        className="operations-panel-header"
      >

        <div>
          <div className="dashboard-card-title">
            Fault Summary
          </div>

          <div className="dashboard-muted">
            Current faults and transition history
          </div>
        </div>


        <span
          className={
            summary?.active_count === 0
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >
          {
            summary
              ?
              (
                summary.active_count === 0
                  ?
                  "NO ACTIVE FAULTS"
                  :
                  `${summary.active_count} ACTIVE`
              )
              :
              "OFFLINE"
          }
        </span>

      </header>


      <div className="fault-summary-grid">

        <div>
          <span>ERROR</span>
          <strong>{summary?.counts.ERROR ?? "--"}</strong>
        </div>

        <div>
          <span>WARN</span>
          <strong>{summary?.counts.WARN ?? "--"}</strong>
        </div>

        <div>
          <span>HIGHEST</span>
          <strong>{summary?.highest_severity ?? "--"}</strong>
        </div>

      </div>


      {
        summary
        &&
        summary.active.length > 0
        &&
        (
          <div className="operations-list">

            {
              summary.active.map(
                fault => (
                  <div
                    key={fault.code}
                    className="operations-list-row"
                  >
                    <strong>{fault.code}</strong>
                    <span>{fault.summary}</span>
                    <small>{fault.severity}</small>
                  </div>
                )
              )
            }

          </div>
        )
      }


      <h4>
        Fault History
      </h4>


      <div className="operations-table-wrap">

        <table className="operations-table">

          <thead>
            <tr>
              <th>Time</th>
              <th>Fault</th>
              <th>Transition</th>
              <th>Severity</th>
            </tr>
          </thead>

          <tbody>

            {
              history.length === 0
                ?
                (
                  <tr>
                    <td colSpan={4}>
                      No fault transitions recorded.
                    </td>
                  </tr>
                )
                :
                history.slice(
                  0,
                  30
                ).map(
                  event => (
                    <tr key={event.id}>
                      <td>{timestampText(event.timestamp)}</td>
                      <td>{event.code}</td>
                      <td>{event.transition}</td>
                      <td>{event.severity}</td>
                    </tr>
                  )
                )
            }

          </tbody>

        </table>

      </div>

    </section>
  );
}


export function CommandHistoryPanel() {

  const [
    events,
    setEvents,
  ] =
    useState<CommandEvent[]>(
      []
    );


  useEffect(
    () => {

      let active = true;


      const refresh = async () => {

        try {

          const next =
            await getCommandHistory();


          if (active) {

            setEvents(
              next
            );
          }

        } catch {

          // Keep previous entries visible.
        }
      };


      void refresh();


      const timer =
        window.setInterval(
          () => void refresh(),
          1000,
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
      className="dashboard-card operations-panel"
    >

      <header className="operations-panel-header">

        <div>
          <div className="dashboard-card-title">
            Command History
          </div>

          <div className="dashboard-muted">
            State-changing Dashboard HTTP operations
          </div>
        </div>

        <span>
          {events.length} EVENTS
        </span>

      </header>


      <div className="operations-table-wrap">

        <table className="operations-table">

          <thead>
            <tr>
              <th>Time</th>
              <th>Method</th>
              <th>Path</th>
              <th>Status</th>
            </tr>
          </thead>

          <tbody>

            {
              events.length === 0
                ?
                (
                  <tr>
                    <td colSpan={4}>
                      No command events recorded.
                    </td>
                  </tr>
                )
                :
                events.slice(
                  0,
                  50
                ).map(
                  event => (
                    <tr key={event.id}>
                      <td>{timestampText(event.timestamp)}</td>
                      <td>{event.method}</td>
                      <td>{event.path}</td>
                      <td>{event.status_code}</td>
                    </tr>
                  )
                )
            }

          </tbody>

        </table>

      </div>

    </section>
  );
}


export function RuntimeConfigPanel() {

  const [
    version,
    setVersion,
  ] =
    useState<number | null>(
      null
    );


  const [
    config,
    setConfig,
  ] =
    useState<RuntimeConfig | null>(
      null
    );


  const [
    message,
    setMessage,
  ] =
    useState(
      ""
    );


  const refresh = async () => {

    const current =
      await getRuntimeConfig();


    setVersion(
      current.version
    );

    setConfig(
      current.config
    );
  };


  useEffect(
    () => {

      void refresh();

    },
    []
  );


  const save = async () => {

    if (!config) {

      return;
    }


    try {

      const result =
        await updateRuntimeConfig(
          {
            frontend_poll_ms:
              config.frontend_poll_ms,

            fault_refresh_ms:
              config.fault_refresh_ms,

            distributed_stale_after_sec:
              config.distributed_stale_after_sec,

            history_limit:
              config.history_limit,
          }
        );


      setVersion(
        result.version
      );

      setConfig(
        result.config
      );

      setMessage(
        `Saved version ${result.version}`
      );


    } catch (exception) {

      setMessage(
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


  return (
    <section
      className="dashboard-card operations-panel"
    >

      <header className="operations-panel-header">

        <div>
          <div className="dashboard-card-title">
            Runtime Configuration
          </div>

          <div className="dashboard-muted">
            Validated and versioned configuration
          </div>
        </div>

        <span>
          VERSION {version ?? "--"}
        </span>

      </header>


      {
        config
        &&
        (
          <div className="config-grid">

            <label>
              Frontend poll (ms)

              <input
                type="number"
                min={100}
                max={10000}
                value={config.frontend_poll_ms}
                onChange={
                  event =>
                    setConfig(
                      {
                        ...config,

                        frontend_poll_ms:
                          Number(
                            event.target.value
                          ),
                      }
                    )
                }
              />
            </label>


            <label>
              Fault refresh (ms)

              <input
                type="number"
                min={250}
                max={10000}
                value={config.fault_refresh_ms}
                onChange={
                  event =>
                    setConfig(
                      {
                        ...config,

                        fault_refresh_ms:
                          Number(
                            event.target.value
                          ),
                      }
                    )
                }
              />
            </label>


            <label>
              Distributed stale threshold (sec)

              <input
                type="number"
                min={0.5}
                max={30}
                step={0.5}
                value={config.distributed_stale_after_sec}
                onChange={
                  event =>
                    setConfig(
                      {
                        ...config,

                        distributed_stale_after_sec:
                          Number(
                            event.target.value
                          ),
                      }
                    )
                }
              />
            </label>


            <label>
              History limit

              <input
                type="number"
                min={10}
                max={500}
                value={config.history_limit}
                onChange={
                  event =>
                    setConfig(
                      {
                        ...config,

                        history_limit:
                          Number(
                            event.target.value
                          ),
                      }
                    )
                }
              />
            </label>

          </div>
        )
      }


      <div className="config-safety-contract">

        <span>
          simulation_only=true
        </span>

        <span>
          physical_output=false
        </span>

        <span>
          physical_transport=false
        </span>

      </div>


      <button
        className="button"
        onClick={
          () => void save()
        }
      >
        Save Configuration
      </button>


      {
        message
        &&
        (
          <div className="dashboard-muted">
            {message}
          </div>
        )
      }

    </section>
  );
}


export function BackendConnectionPanel() {

  const [
    connected,
    setConnected,
  ] =
    useState(
      false
    );


  const [
    sequence,
    setSequence,
  ] =
    useState(
      0
    );


  const [
    reconnectCount,
    setReconnectCount,
  ] =
    useState(
      0
    );


  const [
    lastHeartbeat,
    setLastHeartbeat,
  ] =
    useState<number | null>(
      null
    );


  const retry =
    useRef<number | null>(
      null
    );


  useEffect(
    () => {

      let active = true;

      let socket:
        WebSocket
        |
        null = null;

      let attempts = 0;


      const connect = () => {

        if (!active) {

          return;
        }


        socket = new WebSocket(
          healthWebSocketUrl()
        );


        socket.onopen = () => {

          attempts = 0;

          setConnected(
            true
          );
        };


        socket.onmessage = event => {

          try {

            const data =
              JSON.parse(
                event.data
              );


            if (
              data.type
              ===
              "heartbeat"
            ) {

              setSequence(
                Number(
                  data.sequence
                )
              );

              setLastHeartbeat(
                Date.now()
              );
            }

          } catch {

            // Ignore malformed frame.
          }
        };


        socket.onerror = () => {

          socket?.close();

        };


        socket.onclose = () => {

          setConnected(
            false
          );


          if (!active) {

            return;
          }


          attempts += 1;


          setReconnectCount(
            value =>
              value
              +
              1
          );


          const delay =
            Math.min(
              10000,
              500
              *
              Math.pow(
                2,
                Math.min(
                  attempts,
                  4
                )
              )
            );


          retry.current =
            window.setTimeout(
              connect,
              delay,
            );
        };
      };


      connect();


      return () => {

        active = false;


        if (
          retry.current
          !==
          null
        ) {

          window.clearTimeout(
            retry.current
          );
        }


        socket?.close();
      };
    },
    []
  );


  const age =
    lastHeartbeat
      ?
      (
        Date.now()
        -
        lastHeartbeat
      )
      /
      1000
      :
      null;


  return (
    <section
      className="dashboard-card operations-panel"
    >

      <header className="operations-panel-header">

        <div>

          <div className="dashboard-card-title">
            Backend Connection
          </div>

          <div className="dashboard-muted">
            WebSocket heartbeat and automatic reconnection
          </div>

        </div>


        <span
          className={
            connected
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >
          {
            connected
              ?
              "CONNECTED"
              :
              "RECONNECTING"
          }
        </span>

      </header>


      <div className="connection-grid">

        <div>
          <span>HEARTBEAT</span>
          <strong>#{sequence}</strong>
        </div>

        <div>
          <span>AGE</span>
          <strong>
            {
              age === null
                ?
                "--"
                :
                `${age.toFixed(1)} s`
            }
          </strong>
        </div>

        <div>
          <span>RECONNECTS</span>
          <strong>{reconnectCount}</strong>
        </div>

      </div>


      <div className="config-safety-contract">

        <span>mode=simulation</span>
        <span>physical_output=false</span>
        <span>physical_transport=false</span>

      </div>

    </section>
  );
}
