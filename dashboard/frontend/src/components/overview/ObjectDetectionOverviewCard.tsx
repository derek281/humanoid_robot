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
    <section className="overview-media-card">
      <img
        className="overview-media-image"
        src={`${API_BASE}/api/perception/debug/frame?t=${token}`}
        alt="Object detection stream"
        onLoad={() => setLive(true)}
        onError={() => setLive(false)}
      />

      <div className="overview-media-gradient" />

      <div className="overview-media-top">
        <div>
          <strong>Object Detection</strong>
          <span>Jetson Orin NX · YOLO</span>
        </div>

        <span className={`overview-media-live ${live ? "live" : "offline"}`}>
          ● {live ? "LIVE" : "OFFLINE"}
        </span>
      </div>

      <div className="overview-media-bottom">
        <span>/perception/debug_image</span>
        <span>ROS 2 · DDS</span>
      </div>
    </section>
  );
}
