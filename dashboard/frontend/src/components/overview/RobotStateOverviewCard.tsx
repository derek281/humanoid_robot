import {
  useEffect,
  useState,
} from "react";

import type {
  Telemetry,
} from "../../types";

import {
  getRobotState,
  type RobotStateSnapshot,
} from "../../robotStateApi";


type Props = {
  t: Telemetry;
};


function boolLabel(
  value: boolean | null | undefined,
  trueLabel: string,
  falseLabel: string,
): string {

  if (
    typeof value !== "boolean"
  ) {
    return "--";
  }

  return value
    ?
    trueLabel
    :
    falseLabel;
}


function fallTone(
  state: string | undefined,
): string {

  switch (
    state
  ) {

    case "UPRIGHT":
      return "robot-state-good";

    case "TILTING":
    case "RECOVERING":
      return "robot-state-watch";

    case "FALLING":
    case "FALLEN":
      return "robot-state-danger";

    default:
      return "robot-state-unknown";
  }
}


function supportTone(
  support: string | undefined,
): string {

  switch (
    support
  ) {

    case "DOUBLE":
      return "robot-state-good";

    case "LEFT":
    case "RIGHT":
      return "robot-state-info";

    case "NONE":
      return "robot-state-watch";

    default:
      return "robot-state-unknown";
  }
}


function Metric({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: string;
}) {

  return (
    <div
      className="robot-state-metric"
    >
      <span>
        {label}
      </span>

      <strong
        className={
          tone
          ??
          ""
        }
      >
        {value}
      </strong>
    </div>
  );
}


export function RobotStateOverviewCard({
  t,
}: Props) {

  const [
    state,
    setState,
  ] =
    useState<RobotStateSnapshot | null>(
      null
    );


  const [
    error,
    setError,
  ] =
    useState<string | null>(
      null
    );


  useEffect(
    () => {

      let active = true;


      const refresh =
        async () => {

          try {

            const next =
              await getRobotState();


            if (!active) {
              return;
            }


            setState(
              next
            );

            setError(
              null
            );

          } catch (exception) {

            if (!active) {
              return;
            }


            setState(
              null
            );

            setError(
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


      void refresh();


      const timer =
        window.setInterval(
          () => {
            void refresh();
          },
          250,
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


  /*
   * Dashboard connectivity is based on the canonical
   * /joint_states -> /api/telemetry pipeline.
   *
   * RobotStateSnapshot remains responsible for:
   *   fall
   *   contact
   *   support
   *   state-estimate details
   *
   * It must not make the complete Robot State card OFFLINE
   * when live ROS joint state is already available.
   */
  const jointStateOnline =
    t.connected === true
    &&
    Array.isArray(
      t.joints
    )
    &&
    t.joints.length > 0;


  const online =
    jointStateOnline;


  const fall =
    state?.fall?.state_name
    ??
    "UNKNOWN";


  const support =
    state?.contact?.support_mode_name
    ??
    "UNKNOWN";


  const leftContact =
    state?.contact?.left_contact;


  const rightContact =
    state?.contact?.right_contact;


  const estimateValid =
    state?.state_estimate_valid
    ??
    false;


  const badge =
    online
      ?
      (
        fall !== "UNKNOWN"
          ?
          fall
          :
          "ONLINE"
      )
      :
      "OFFLINE";


  const badgeTone =
    online
      ?
      (
        fall !== "UNKNOWN"
          ?
          fallTone(
            fall
          )
          :
          "robot-state-good"
      )
      :
      "robot-state-unknown";


  return (
    <section
      className="overview-v3-card robot-state-card"
    >

      <header
        className="robot-state-header"
      >

        <div>

          <div
            className="robot-state-title"
          >
            Robot State
          </div>

          <div
            className="robot-state-subtitle"
          >
            Contact · Fall · Support
          </div>

        </div>


        <span
          className={
            `robot-state-badge ${badgeTone}`
          }
        >
          {badge}
        </span>

      </header>


      <div
        className="robot-state-body"
      >

        <div
          className="robot-state-visual"
        >

          <div
            className={
              `robot-state-halo ${badgeTone}`
            }
          />

          <img
            src="/robot1.png"
            alt="Humanoid robot state"
          />

          <div
            className="robot-state-ground"
          >

            <span
              className={
                leftContact
                  ?
                  "contact-on"
                  :
                  "contact-off"
              }
            >
              L
            </span>

            <span
              className={
                rightContact
                  ?
                  "contact-on"
                  :
                  "contact-off"
              }
            >
              R
            </span>

          </div>

        </div>


        <div
          className="robot-state-metrics"
        >

          <Metric
            label="Robot mode"
            value={
              t.robot_mode
              ??
              "--"
            }
          />

          <Metric
            label="Fall state"
            value={
              online
                ?
                fall
                :
                "--"
            }
            tone={
              online
                ?
                fallTone(
                  fall
                )
                :
                "robot-state-unknown"
            }
          />

          <Metric
            label="Support"
            value={
              online
                ?
                support
                :
                "--"
            }
            tone={
              online
                ?
                supportTone(
                  support
                )
                :
                "robot-state-unknown"
            }
          />

          <Metric
            label="Left foot"
            value={
              online
                ?
                boolLabel(
                  leftContact,
                  "CONTACT",
                  "FREE",
                )
                :
                "--"
            }
            tone={
              leftContact === true
                ?
                "robot-state-good"
                :
                "robot-state-unknown"
            }
          />

          <Metric
            label="Right foot"
            value={
              online
                ?
                boolLabel(
                  rightContact,
                  "CONTACT",
                  "FREE",
                )
                :
                "--"
            }
            tone={
              rightContact === true
                ?
                "robot-state-good"
                :
                "robot-state-unknown"
            }
          />

          <Metric
            label="State estimate"
            value={
              online
                ?
                (
                  estimateValid
                    ?
                    "VALID"
                    :
                    "INVALID"
                )
                :
                "--"
            }
            tone={
              estimateValid
                ?
                "robot-state-good"
                :
                "robot-state-watch"
            }
          />

        </div>

      </div>


      {
        error
        &&
        (
          <div
            className="robot-state-error"
            title={error}
          >
            Robot-state API unavailable
          </div>
        )
      }

    </section>
  );
}
