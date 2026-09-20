import type {
  Telemetry,
} from '../types';

import {
  JointRobotMapPanel,
} from '../components/joints/JointRobotMapPanel';

import '../styles/pages/jointsRobotMap.css';


export function JointsTab({
  t,
}: {
  t: Telemetry;
}) {
  return (
    <div
      className="joints-visual-page"
    >
      <JointRobotMapPanel
        t={t}
      />

    </div>
  );
}
