import { useEffect, useState } from "react";

const API_BASE =
  import.meta.env.VITE_API_BASE ??
  `http://${window.location.hostname}:8000`;

export function ObjectDetectionOverviewCard() {
  const [token, setToken] = useState(Date.now());
  const [live, setLive] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(
      () => setToken(Date.now()),
      200,
    );

    return () => window.clearInterval(timer);
  }, []);

  return (
    <section className="overview-media-card premium-sensor-suite-card">
      <img
        className="overview-media-image"
        src={`${API_BASE}/api/realsense/rgb/frame?t=${token}`}
        alt="Object detection stream"
        onLoad={() => setLive(true)}
        onError={() => setLive(false)}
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
        <span>/camera/color/image_raw</span>
        <span>ROS 2 · DDS</span>
      </div>
    </section>
  );
}
