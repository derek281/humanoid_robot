import {
  useEffect,
  useState,
} from "react";

import {
  getRealSenseRgbFrameUrl,
  getRealSenseRgbStatus,
  type RealSenseRgbStatus,
} from "../realsenseRgbApi";


export function RealSenseCameraCard() {

  const [
    status,
    setStatus,
  ] =
    useState<RealSenseRgbStatus | null>(
      null,
    );


  const [
    frameToken,
    setFrameToken,
  ] =
    useState(
      Date.now(),
    );


  const [
    error,
    setError,
  ] =
    useState<string | null>(
      null,
    );


  useEffect(
    () => {

      let active=true;


      const update =
        async () => {

          try {

            const next=
              await getRealSenseRgbStatus();


            if (!active) {
              return;
            }


            setStatus(next);

            setError(null);

          } catch (exception) {

            if (!active) {
              return;
            }


            setError(
              exception instanceof Error
                ? exception.message
                : String(exception),
            );
          }
        };


      void update();


      const statusTimer=
        window.setInterval(
          () => {
            void update();
          },
          1000,
        );


      const frameTimer=
        window.setInterval(
          () => {
            setFrameToken(
              Date.now(),
            );
          },
          500,
        );


      return () => {

        active=false;

        window.clearInterval(
          statusTimer,
        );

        window.clearInterval(
          frameTimer,
        );
      };
    },
    [],
  );


  const online=
    status?.ok === true &&
    status.online === true;


  return (
    <section
      className="dashboard-card premium-sensor-suite-card"
    >
      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: "10px",
        }}
      >
        <div>
          <div
            className="dashboard-card-title"
            style={{
              marginBottom: "2px",
            }}
          >
            RealSense D435i
          </div>

          <div
            className="dashboard-muted"
            style={{
              fontSize: "11px",
            }}
          >
            RGB Camera
          </div>
        </div>


        <span
          className={
            online
              ? "dashboard-status-ok"
              : "dashboard-status-warning"
          }
          style={{
            fontSize: "11px",
            fontWeight: 700,
          }}
        >
          {online
            ? "VIRTUAL ONLINE"
            : "OFFLINE"}
        </span>
      </header>


      <div
        className="dashboard-camera-frame"
      >
        {online ? (
          <img
            src={
              `${getRealSenseRgbFrameUrl()}?t=${frameToken}`
            }
            alt="Virtual Intel RealSense D435i RGB"
          />
        ) : (
          <div
            style={{
              width: "100%",
              height: "100%",
              display: "grid",
              placeItems: "center",
              color:
                "var(--dashboard-muted)",
              fontSize: "12px",
            }}
          >
            RGB frame unavailable
          </div>
        )}
      </div>


      <div
        className="dashboard-telemetry-line"
        style={{
          marginTop: "8px",
        }}
      >
        <span>
          {status
            ? `${status.width}×${status.height} ${status.encoding}`
            : "Waiting for telemetry"}
        </span>

        <span>
          SIMULATION
        </span>
      </div>


      <div
        className="dashboard-telemetry-line"
        style={{
          marginTop: "4px",
        }}
      >
        <span>
          Physical camera
        </span>

        <span>
          false
        </span>
      </div>


      {error && (
        <div
          className="dashboard-status-warning"
          style={{
            marginTop: "8px",
            fontSize: "11px",
          }}
        >
          {error}
        </div>
      )}
    </section>
  );
}
