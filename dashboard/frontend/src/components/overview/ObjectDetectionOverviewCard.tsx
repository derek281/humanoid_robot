import { useEffect, useState } from "react";

import {
  getRealSenseRgbFrameUrl,
  getRealSenseRgbStatus,
  type RealSenseRgbStatus,
} from "../../realsenseRgbApi";

const FRAME_REFRESH_MS = 200;
const STATUS_REFRESH_MS = 1000;
const EXPECTED_TOPIC = "/camera/color/image_raw";

export function ObjectDetectionOverviewCard() {
  const [token, setToken] = useState(Date.now());
  const [status, setStatus] = useState<RealSenseRgbStatus | null>(null);

  useEffect(() => {
    let active = true;

    const poll = async () => {
      try {
        const next = await getRealSenseRgbStatus();
        if (active) setStatus(next);
      } catch {
        if (active) setStatus(null);
      }
    };

    void poll();
    const statusTimer = window.setInterval(() => void poll(), STATUS_REFRESH_MS);
    const frameTimer = window.setInterval(() => setToken(Date.now()), FRAME_REFRESH_MS);

    return () => {
      active = false;
      window.clearInterval(statusTimer);
      window.clearInterval(frameTimer);
    };
  }, []);

  // LIVE only when the backend reports a fresh snapshot. The frame endpoint
  // serves an offline placeholder PNG when there is none, so "the image
  // loaded" is not evidence of a live camera.
  const live = status?.ok === true && status.online === true;
  const frameUrl = getRealSenseRgbFrameUrl();

  return (
    <section className="overview-media-card premium-sensor-suite-card">
      <img
        className="overview-media-image"
        src={live ? `${frameUrl}?t=${token}` : frameUrl}
        alt="Color image stream"
      />

      <div className="overview-media-gradient" />

      <div className="overview-media-top">
        <div>
          <strong>Color Image Stream</strong>
          <span>Intel Realsense D435i</span>
        </div>

        <span className={`overview-media-live ${live ? "live" : "offline"}`}>
          ● {live ? "LIVE" : "OFFLINE"}
        </span>
      </div>

      <div className="overview-media-bottom">
        <span>{status?.source_topic ?? EXPECTED_TOPIC}</span>
        <span>ROS 2 · DDS</span>
      </div>
    </section>
  );
}
