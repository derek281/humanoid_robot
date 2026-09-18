import type { Telemetry } from "../types";

import { ObjectDetectionOverviewCard, } from "../components/overview/ObjectDetectionOverviewCard";

import { DepthOverviewCard, } from "../components/overview/DepthOverviewCard";

import { BatteryOverviewCard, } from "../components/overview/BatteryOverviewCard";

import { JointOverviewCard, } from "../components/overview/JointOverviewCard";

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
    <div className="overview-four-layout">

      {/* ROW 1 */}
      <div className="overview-four-row overview-row-1">
        <ObjectDetectionOverviewCard />

        <DepthOverviewCard />

        <BatteryOverviewCard t={t} />
      </div>

      {/* ROW 2 */}
      <div className="overview-four-row overview-row-2">
        <div className="overview-reused-card">
          <DistributedHealthCard />
        </div>

        <div className="overview-reused-card">
          <NanoPcStatusCard />
        </div>

        <div className="overview-reused-card">
          <JetsonComputeCard />
        </div>
      </div>

      {/* ROW 3 */}
      <div className="overview-four-row overview-row-3">
        <div className="overview-reused-card">
          <ImuOrientationCard
            compact
            basePosition={t.base.position}
            telemetryTimestamp={t.timestamp}
          />
        </div>

        <div className="overview-reused-card">
          <LidarScanCard />
        </div>
      </div>

      {/* ROW 4 */}
      <div className="overview-four-row overview-row-4">
        <div className="overview-reused-card overview-xvf">
          <MicrophoneArrayCard />
        </div>

        <JointOverviewCard t={t} />
      </div>

    </div>
  );
}
