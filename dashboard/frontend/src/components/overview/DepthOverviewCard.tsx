import { useEffect, useState } from "react";

import {
  getRealSenseDepthFrameUrl,
} from "../../realsenseDepthApi";

export function DepthOverviewCard() {
  const [token, setToken] = useState(Date.now());
  const [live, setLive] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(
      () => setToken(Date.now()),
      250,
    );

    return () => window.clearInterval(timer);
  }, []);

  const base = getRealSenseDepthFrameUrl();
  const separator = base.includes("?") ? "&" : "?";

  return (
    <section className="overview-media-card premium-sensor-suite-card">
      <img
        className="overview-media-image"
        src={`${base}${separator}t=${token}`}
        alt="RealSense depth stream"
        onLoad={() => setLive(true)}
        onError={() => setLive(false)}
      />

      <div className="overview-media-gradient" />

      <div className="overview-media-top">
        <div>
          <strong>Depth Stream</strong>
          <span>Intel RealSense D435i</span>
        </div>

        <span className={`overview-media-live ${live ? "live" : "offline"}`}>
          ● {live ? "LIVE" : "OFFLINE"}
        </span>
      </div>

      <div className="overview-media-bottom">
        <span>/camera/depth/image_raw</span>
        <span>ROS 2 · DDS</span>
      </div>
    </section>
  );
}
