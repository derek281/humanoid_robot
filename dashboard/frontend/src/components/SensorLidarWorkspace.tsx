import { LidarScanCard } from "./LidarScanCard";

export default function SensorLidarWorkspace() {
  return (
    <section
      className="sensor-lidar-workspace"
      aria-label="SLAMTEC LPX-T1M4 LiDAR workspace"
    >
      <div className="sensor-lidar-main-layout">
        <div className="sensor-lidar-visual-column">
          <LidarScanCard />
        </div>

        <aside
          className="sensor-lidar-info-column"
          aria-label="LiDAR information panel"
        >
          <div className="sensor-lidar-info-header">
            <span className="sensor-lidar-info-kicker">
              LiDAR telemetry
            </span>
            <h4 className="sensor-lidar-info-title">
              Spatial ranging details
            </h4>
            <p className="sensor-lidar-info-subtitle">
              Runtime configuration and observation values for the
              SLAMTEC LPX-T1M4 sensor workspace.
            </p>
          </div>

          <div className="sensor-lidar-side-grid">
            <div className="sensor-lidar-side-card">
              <span>ROS topic</span>
              <strong>/lidar/scan</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Frame</span>
              <strong>lidar_link</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Range</span>
              <strong>0.15-40.0 m</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Coverage</span>
              <strong>360° planar</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Scan mode</span>
              <strong>Sensitivity</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Transport</span>
              <strong>UDP 192.168.11.2:8089</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Status</span>
              <strong>Observation only</strong>
            </div>

            <div className="sensor-lidar-side-card">
              <span>Role</span>
              <strong>Primary spatial awareness</strong>
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}
