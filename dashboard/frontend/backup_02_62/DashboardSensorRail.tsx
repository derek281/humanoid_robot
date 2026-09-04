import {
  RealSenseCameraCard,
} from "./RealSenseCameraCard";


export function DashboardSensorRail() {

  return (
    <aside
      className="dashboard-sensor-column"
    >
      <RealSenseCameraCard />


      <section
        className="dashboard-card"
      >
        <header
          className="dashboard-card-title"
        >
          RealSense Depth
        </header>


        <div
          className="dashboard-camera-frame"
          style={{
            display: "grid",
            placeItems: "center",
          }}
        >
          <span
            className="dashboard-muted"
          >
            Depth view — 02-62
          </span>
        </div>


        <div
          className="dashboard-telemetry-line"
          style={{
            marginTop: "8px",
          }}
        >
          <span>
            848×480 16UC1
          </span>

          <span>
            VIRTUAL
          </span>
        </div>
      </section>
    </aside>
  );
}
