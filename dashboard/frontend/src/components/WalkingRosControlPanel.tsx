import {
  useEffect,
  useState,
} from "react";

import {
  getWalkingRosStatus,
  sendWalkingCommand,
  sendWalkingStop,
} from "../walkingRosApi";


type CommandState =
  | "IDLE"
  | "SENDING"
  | "COMMAND SENT"
  | "STOPPED"
  | "ERROR";


const panelStyle:
React.CSSProperties = {

  position: "relative",

  right: "18px",
  bottom: "18px",

  width: "310px",

  padding: "16px",

  border:
    "1px solid rgba(255,255,255,0.22)",

  borderRadius: "var(--dashboard-radius)",

  background:
    "rgba(20,20,25,0.94)",

  color: "white",

  zIndex: 10000,

  boxShadow:
    "0 8px 28px rgba(0,0,0,0.35)",
};


const gridStyle:
React.CSSProperties = {

  display: "grid",

  gridTemplateColumns:
    "repeat(3, 1fr)",

  gap: "8px",

  marginTop: "12px",
};


const buttonStyle:
React.CSSProperties = {

  padding: "10px 8px",

  cursor: "pointer",
};


export function WalkingRosControlPanel() {

  const [
    backendState,
    setBackendState,
  ] = useState(
    "CHECKING",
  );


  const [
    commandState,
    setCommandState,
  ] = useState<CommandState>(
    "IDLE",
  );


  const [
    details,
    setDetails,
  ] = useState(
    "",
  );


  useEffect(
    () => {

      getWalkingRosStatus()
        .then(
          (status) => {

            if (
              status.physical_output
              ||
              status.physical_transport
              ||
              status.real_robot
            ) {

              setBackendState(
                "UNSAFE CONFIGURATION",
              );

              return;
            }


            setBackendState(
              "WSL2 VIRTUAL",
            );
          },
        )
        .catch(
          (error) => {

            setBackendState(
              "BACKEND UNAVAILABLE",
            );

            setDetails(
              String(
                error,
              ),
            );
          },
        );
    },
    [],
  );


  async function walk(
    x: number,
    y: number,
    z: number,
  ) {

    try {

      setCommandState(
        "SENDING",
      );


      const result =
        await sendWalkingCommand(
          x,
          y,
          z,
        );


      if (
        result.physical_output
        ||
        result.physical_transport
        ||
        result.real_robot
      ) {

        throw new Error(
          "Unsafe response contract",
        );
      }


      setCommandState(
        "COMMAND SENT",
      );


      setDetails(
        `x=${x.toFixed(2)}, `
        +
        `y=${y.toFixed(2)}, `
        +
        `yaw=${z.toFixed(2)}`,
      );


    } catch (
      error
    ) {

      setCommandState(
        "ERROR",
      );

      setDetails(
        String(
          error,
        ),
      );
    }
  }


  async function stop() {

    try {

      setCommandState(
        "SENDING",
      );


      const result =
        await sendWalkingStop();


      if (
        result.physical_output
        ||
        result.physical_transport
        ||
        result.real_robot
      ) {

        throw new Error(
          "Unsafe STOP response contract",
        );
      }


      setCommandState(
        "STOPPED",
      );

      setDetails(
        "Virtual zero-velocity STOP sent",
      );


    } catch (
      error
    ) {

      setCommandState(
        "ERROR",
      );

      setDetails(
        String(
          error,
        ),
      );
    }
  }


  const disabled=
    backendState
    !==
    "WSL2 VIRTUAL";


  return (
    <section
      data-dashboard-section="02-55-walking-control"
      style={panelStyle}
    >

      <h3
        style={{
          marginTop: 0,
        }}
      >
        Virtual Walking Control
      </h3>


      <div>
        Backend:{" "}
        <strong>
          {backendState}
        </strong>
      </div>


      <div
        style={{
          marginTop: "5px",
          fontSize: "12px",
          opacity: 0.8,
        }}
      >
        WSL2 simulation only.
        No physical motor output.
      </div>


      <div
        style={gridStyle}
      >

        <div />

        <button
          style={buttonStyle}
          disabled={disabled}
          onClick={() =>
            walk(
              0.15,
              0.0,
              0.0,
            )
          }
        >
          Forward
        </button>

        <div />


        <button
          style={buttonStyle}
          disabled={disabled}
          onClick={() =>
            walk(
              0.0,
              0.0,
              0.30,
            )
          }
        >
          Left
        </button>


        <button
          style={{
            ...buttonStyle,
            fontWeight: 700,
          }}
          disabled={disabled}
          onClick={
            stop
          }
        >
          STOP
        </button>


        <button
          style={buttonStyle}
          disabled={disabled}
          onClick={() =>
            walk(
              0.0,
              0.0,
              -0.30,
            )
          }
        >
          Right
        </button>


        <div />

        <button
          style={buttonStyle}
          disabled={disabled}
          onClick={() =>
            walk(
              -0.10,
              0.0,
              0.0,
            )
          }
        >
          Back
        </button>

        <div />

      </div>


      <div
        style={{
          marginTop: "12px",
        }}
      >
        State:{" "}
        <strong>
          {commandState}
        </strong>
      </div>


      <div
        style={{
          marginTop: "5px",
          fontSize: "12px",
          minHeight: "18px",
          opacity: 0.85,
          wordBreak: "break-word",
        }}
      >
        {details}
      </div>

    </section>
  );
}
