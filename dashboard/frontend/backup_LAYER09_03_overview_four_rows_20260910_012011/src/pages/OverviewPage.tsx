import {
  useEffect,
  useMemo,
  useState,
} from "react";

import type {
  ReactNode,
} from "react";

import type {
  Telemetry,
} from "../types";

import {
  getRealSenseRgbFrameUrl,
} from "../realsenseRgbApi";

import {
  getRealSenseDepthFrameUrl,
} from "../realsenseDepthApi";

import {
  DistributedHealthCard,
} from "../components/DistributedHealthCard";

import {
  NanoPcComputeCard,
} from "../components/NanoPcComputeCard";

import {
  JetsonComputeCard,
} from "../components/JetsonComputeCard";

import {
  ImuOrientationCard,
} from "../components/ImuOrientationCard";

import {
  LidarScanCard,
} from "../components/LidarScanCard";

import {
  MicrophoneArrayCard,
} from "../components/MicrophoneArrayCard";

import "../styles/pages/overview.css";


type OverviewPageProps = {
  t: Telemetry;
  logs: string[];
};


type StreamKind =
  | "rgb"
  | "depth";


function StreamCard({
  title,
  kind,
  fps,
}: {
  title: string;
  kind: StreamKind;
  fps: number;
}) {

  const [
    frameToken,
    setFrameToken,
  ] =
    useState(
      Date.now(),
    );


  const [
    live,
    setLive,
  ] =
    useState(
      true,
    );


  useEffect(
    () => {

      const timer =
        window.setInterval(
          () =>
            setFrameToken(
              Date.now(),
            ),
          250,
        );


      return () =>
        window.clearInterval(
          timer,
        );

    },
    [],
  );


  const baseUrl =
    kind === "rgb"
      ?
      getRealSenseRgbFrameUrl()
      :
      getRealSenseDepthFrameUrl();


  const frameUrl =
    `${baseUrl}${
      baseUrl.includes("?")
        ?
        "&"
        :
        "?"
    }t=${frameToken}`;


  return (
    <section
      className="
        overview-stream-card
        overview-equal-card
      "
    >
      <img
        className="overview-stream-image"
        src={frameUrl}
        alt={title}
        onLoad={() => setLive(true)}
        onError={() => setLive(false)}
      />

      <div
        className="overview-stream-shade"
      />

      <div
        className="
          overview-stream-overlay
          overview-stream-overlay-top
        "
      >
        <div
          className="overview-stream-title"
        >
          <span
            className="overview-stream-icon"
          >
            {
              kind === "rgb"
                ?
                "▣"
                :
                "◒"
            }
          </span>

          {title}
        </div>

        <div
          className="overview-stream-meta"
        >
          <span
            className={
              live
                ?
                "overview-live is-live"
                :
                "overview-live is-offline"
            }
          >
            <i />
            {
              live
                ?
                "Live"
                :
                "Offline"
            }
          </span>

          <span>
            {Math.round(fps)} FPS
          </span>
        </div>
      </div>

      <div
        className="
          overview-stream-overlay
          overview-stream-overlay-bottom
        "
      >
        <span>
          RealSense D435i
        </span>

        <span>
          ROS 2 · DDS
        </span>
      </div>
    </section>
  );
}


function RobotStatusCard({
  t,
}: {
  t: Telemetry;
}) {

  return (
    <section
      className="
        overview-standard-card
        overview-equal-card
      "
    >
      <div
        className="overview-standard-header"
      >
        <strong>
          Robot Status
        </strong>

        <span
          className={
            t.safety.safe
              ?
              "overview-pill good"
              :
              "overview-pill danger"
          }
        >
          {
            t.safety.safe
              ?
              "Operational"
              :
              "Attention"
          }
        </span>
      </div>

      <div
        className="overview-robot-status-body"
      >
        <div
          className="overview-robot-image-wrap"
        >
          <img
            src="/robot1.png"
            alt="Humanoid robot joint layout"
            className="overview-robot-image"
          />
        </div>

        <div
          className="overview-status-list"
        >
          <div>
            <span>Mode</span>
            <strong>{t.robot_mode}</strong>
          </div>

          <div>
            <span>E-Stop</span>
            <strong
              className={
                t.safety.estop_ok
                  ?
                  "overview-good"
                  :
                  "overview-danger"
              }
            >
              {
                t.safety.estop_ok
                  ?
                  "Clear"
                  :
                  "Active"
              }
            </strong>
          </div>

          <div>
            <span>
              Balance / Standing
            </span>
            <strong>
              {
                t.safety.fall_detector_ok
                  ?
                  "Stable"
                  :
                  "Check"
              }
            </strong>
          </div>

          <div>
            <span>Controller</span>
            <strong>
              {
                t.safety.safe
                  ?
                  "Active"
                  :
                  "Inhibited"
              }
            </strong>
          </div>

          <div>
            <span>Action State</span>
            <strong>
              {
                t.action_player.state
                ||
                "Idle"
              }
            </strong>
          </div>
        </div>
      </div>
    </section>
  );
}


function BatteryCard({
  t,
}: {
  t: Telemetry;
}) {

  const percentage =
    Math.max(
      0,
      Math.min(
        100,
        Math.round(
          t.battery.percentage,
        ),
      ),
    );


  const angle =
    percentage
    *
    3.6;


  return (
    <section
      className="
        overview-standard-card
        overview-equal-card
      "
    >
      <div
        className="overview-standard-header"
      >
        <strong>
          Battery / BMS
        </strong>
      </div>

      <div
        className="overview-battery-body"
      >
        <div
          className="overview-battery-gauge"
          style={{
            background:
              `conic-gradient(
                #28d98f 0deg,
                #2f9dff ${angle}deg,
                rgba(255,255,255,.08) ${angle}deg,
                rgba(255,255,255,.08) 360deg
              )`,
          }}
        >
          <div>
            <strong>
              {percentage}%
            </strong>

            <span>
              {t.battery.state}
            </span>
          </div>
        </div>

        <div
          className="overview-metrics"
        >
          <div>
            <span>Voltage</span>
            <strong>
              {t.battery.voltage.toFixed(1)} V
            </strong>
          </div>

          <div>
            <span>Current</span>
            <strong>
              {t.battery.current.toFixed(1)} A
            </strong>
          </div>

          <div>
            <span>Temperature</span>
            <strong>
              {t.battery.temperature.toFixed(1)} °C
            </strong>
          </div>

          <div>
            <span>BMS</span>
            <strong
              className={
                t.battery.bms_ok
                  ?
                  "overview-good"
                  :
                  "overview-danger"
              }
            >
              {
                t.battery.bms_ok
                  ?
                  "Healthy"
                  :
                  "Fault"
              }
            </strong>
          </div>
        </div>
      </div>
    </section>
  );
}


function JointSummaryCard({
  t,
}: {
  t: Telemetry;
}) {

  const averageTemp =
    useMemo(
      () => {

        if (
          t.joints.length
          ===
          0
        ) {
          return 0;
        }


        return (
          t.joints.reduce(
            (
              sum,
              joint,
            ) =>
              sum
              +
              joint.temperature,
            0,
          )
          /
          t.joints.length
        );

      },
      [
        t.joints,
      ],
    );


  const maxTemp =
    useMemo(
      () => {

        if (
          t.joints.length
          ===
          0
        ) {
          return 0;
        }


        return Math.max(
          ...t.joints.map(
            joint =>
              joint.temperature,
          ),
        );

      },
      [
        t.joints,
      ],
    );


  return (
    <section
      className="
        overview-standard-card
        overview-equal-card
      "
    >
      <div
        className="overview-standard-header"
      >
        <strong>
          Joint State Summary
        </strong>
      </div>

      <div
        className="overview-joint-body"
      >
        <div
          className="overview-joint-image-wrap"
        >
          <img
            src="/robot1.png"
            alt="Humanoid robot joints"
            className="overview-joint-image"
          />
        </div>

        <div
          className="overview-metrics"
        >
          <div>
            <span>Command joints</span>
            <strong>23</strong>
          </div>

          <div>
            <span>State joints</span>
            <strong>
              {t.joints.length}
            </strong>
          </div>

          <div>
            <span>joint_states</span>
            <strong
              className="overview-good"
            >
              {
                t.joints.length
                  >
                  0
                  ?
                  "Active"
                  :
                  "Waiting"
              }
            </strong>
          </div>

          <div>
            <span>Average temp</span>
            <strong>
              {averageTemp.toFixed(1)} °C
            </strong>
          </div>

          <div>
            <span>Max temp</span>
            <strong>
              {maxTemp.toFixed(1)} °C
            </strong>
          </div>
        </div>
      </div>
    </section>
  );
}


function ExistingCardSlot({
  children,
}: {
  children: ReactNode;
}) {

  return (
    <div
      className="
        overview-slot
        overview-equal-card
      "
    >
      {children}
    </div>
  );
}


export function OverviewPage({
  t,
  logs: _logs,
}: OverviewPageProps) {

  return (
    <div
      className="overview-dashboard-grid"
    >

      <div
        className="overview-top-row"
      >
        <StreamCard
          title="RealSense RGB"
          kind="rgb"
          fps={t.sensors.rgb_fps}
        />

        <StreamCard
          title="Depth View"
          kind="depth"
          fps={t.sensors.depth_fps}
        />

        <RobotStatusCard
          t={t}
        />
      </div>


      <div
        className="overview-middle-row"
      >
        <BatteryCard
          t={t}
        />

        <ExistingCardSlot>
          <DistributedHealthCard />
        </ExistingCardSlot>

        <ExistingCardSlot>
          <NanoPcComputeCard />
        </ExistingCardSlot>

        <ExistingCardSlot>
          <JetsonComputeCard />
        </ExistingCardSlot>
      </div>


      <div
        className="overview-bottom-row"
      >
        <JointSummaryCard
          t={t}
        />

        <ExistingCardSlot>
          <ImuOrientationCard />
        </ExistingCardSlot>

        <ExistingCardSlot>
          <LidarScanCard />
        </ExistingCardSlot>

        <ExistingCardSlot>
          <MicrophoneArrayCard />
        </ExistingCardSlot>
      </div>

    </div>
  );
}
