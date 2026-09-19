import {
  RealSenseCameraCard,
} from "./RealSenseCameraCard";

import {
  RealSenseDepthCard,
} from "./RealSenseDepthCard";


export function DashboardSensorRail() {

  return (
    <aside
      className="dashboard-sensor-column premium-sensor-suite-card"
    >

      <RealSenseCameraCard />

      <RealSenseDepthCard />

    </aside>
  );
}
