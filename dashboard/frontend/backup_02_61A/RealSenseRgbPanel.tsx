import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  getRealSenseRgbFrameUrl,
  getRealSenseRgbStatus,
  type RealSenseRgbStatus,
} from "../realsenseRgbApi";


export function RealSenseRgbPanel() {

  const [
    status,
    setStatus,
  ] =
    useState<RealSenseRgbStatus | null>(
      null,
    );


  const [
    error,
    setError,
  ] =
    useState<string | null>(
      null,
    );


  const [
    refresh,
    setRefresh,
  ] =
    useState(
      Date.now(),
    );


  const frameBase =
    useMemo(
      () =>
        getRealSenseRgbFrameUrl(),
      [],
    );


  useEffect(
    () => {

      let active = true;


      const updateStatus =
        async () => {

          try {

            const next =
              await getRealSenseRgbStatus();


            if (active) {

              setStatus(
                next,
              );

              setError(
                null,
              );
            }

          } catch (exception) {

            if (active) {

              setError(
                exception instanceof Error
                  ? exception.message
                  : String(exception),
              );
            }
          }
        };


      void updateStatus();


      const statusTimer =
        window.setInterval(
          () => {
            void updateStatus();
          },
          1000,
        );


      const imageTimer =
        window.setInterval(
          () => {
            setRefresh(
              Date.now(),
            );
          },
          500,
        );


      return () => {

        active = false;

        window.clearInterval(
          statusTimer,
        );

        window.clearInterval(
          imageTimer,
        );
      };
    },
    [],
  );


  const online =
    status?.ok === true &&
    status.online === true;


  return (
    <section
      style={{
        position: "fixed",
        top: "16px",
        right: "16px",
        width: "420px",
        maxWidth: "calc(100vw - 32px)",
        padding: "12px",
        background:
          "rgba(15, 18, 24, 0.94)",
        border:
          "1px solid rgba(255,255,255,0.18)",
        borderRadius: "10px",
        zIndex: 9000,
        boxShadow:
          "0 8px 24px rgba(0,0,0,0.28)",
        color: "#f4f4f4",
        fontFamily:
          "system-ui, sans-serif",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent:
            "space-between",
          alignItems: "center",
          marginBottom: "8px",
        }}
      >
        <strong>
          RealSense D435i RGB
        </strong>

        <span>
          {online
            ? "VIRTUAL ONLINE"
            : "OFFLINE"}
        </span>
      </div>


      <div
        style={{
          overflow: "hidden",
          borderRadius: "6px",
          background: "#000",
          aspectRatio: "16 / 9",
        }}
      >
        {online ? (
          <img
            src={
              `${frameBase}?t=${refresh}`
            }
            alt="Virtual RealSense D435i RGB"
            style={{
              display: "block",
              width: "100%",
              height: "100%",
              objectFit: "contain",
            }}
          />
        ) : (
          <div
            style={{
              height: "100%",
              display: "grid",
              placeItems: "center",
            }}
          >
            RGB frame unavailable
          </div>
        )}
      </div>


      <div
        style={{
          marginTop: "8px",
          fontSize: "12px",
          opacity: 0.8,
        }}
      >
        {status
          ? (
              <>
                {status.width}
                ×
                {status.height}
                {" "}
                {status.encoding}

                {" | "}

                simulation only

                {" | "}

                physical camera: false
              </>
            )
          : "Waiting for telemetry"}
      </div>


      {error && (
        <div
          style={{
            marginTop: "8px",
            fontSize: "12px",
          }}
        >
          {error}
        </div>
      )}
    </section>
  );
}
