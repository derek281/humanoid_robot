import type { Telemetry } from "../types";

import { ObjectDetectionOverviewCard, } from "../components/overview/ObjectDetectionOverviewCard";

import { DepthOverviewCard, } from "../components/overview/DepthOverviewCard";

import { BatteryOverviewCard, } from "../components/overview/BatteryOverviewCard";

import { RobotStateOverviewCard } from "../components/overview/RobotStateOverviewCard";

import { DistributedHealthCard, } from "../components/DistributedHealthCard";

import { NanoPcStatusCard, } from "../components/NanoPcStatusCard";

import { JetsonComputeCard, } from "../components/JetsonComputeCard";

import { ImuOrientationCard, } from "../components/ImuOrientationCard";

import { LidarScanCard, } from "../components/LidarScanCard";

import { MicrophoneArrayCard, } from "../components/MicrophoneArrayCard";

import "../styles/pages/overviewFourRows.css";

export function OverviewPage({ t,
}: { t: Telemetry;
  logs?: string[];
}) { return (
    <div className="overview-four-layout overview-premium-final premium-sensor-suite-page">

      {/* ROW 1 */}
      <div className="overview-four-row overview-row-1">
        <ObjectDetectionOverviewCard />

        <DepthOverviewCard />

        <RobotStateOverviewCard t={t} />
      </div>

      {/* ROW 2 */}
      <div className="overview-four-row overview-row-2">
        <div className="overview-reused-card overview-card-distributed">
          <DistributedHealthCard />
        </div>

        <div className="overview-reused-card overview-card-nanopc">
          <NanoPcStatusCard />
        </div>

        <div className="overview-reused-card overview-card-jetson">
          <JetsonComputeCard />
        </div>

        <div className="overview-reused-card overview-card-battery">
          <BatteryOverviewCard t={t} />
        </div>


      </div>

      {/* ROW 3 */}
      <div className="overview-four-row overview-row-3">
        <div className="overview-reused-card">
          <ImuOrientationCard compact />
        </div>

        <div className="overview-reused-card">
          <LidarScanCard />
        </div>

        <div className="overview-reused-card overview-xvf">
          <MicrophoneArrayCard />
        </div>
      </div>


    </div>
  );
}
