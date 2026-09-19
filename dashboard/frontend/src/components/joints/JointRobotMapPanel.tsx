import { useMemo } from 'react';

import type {
  Telemetry,
} from '../../types';


type JointTelemetry =
  Telemetry['joints'][number];


type Side =
  | 'left'
  | 'right';


type JointStatus =
  | 'online'
  | 'stale'
  | 'offline';


type SideJoint = {
  joint: string;
  label: string;
  row: number;
  anchorX: number;
  anchorY: number;
  side: Side;
  stateOnly?: boolean;
};


type CenterJoint = {
  joint: string;
  label: string;
  boxX: number;
  anchorX: number;
  anchorY: number;
};


const STALE_AFTER_SEC = 2.5;

const LEFT_JOINTS: SideJoint[] = [
  { joint: 'right_shoulder_pitch_joint', label: 'R Shoulder Pitch', row: 0, side: 'left', anchorX: 43.9, anchorY: 23.3 },
  { joint: 'right_shoulder_roll_joint', label: 'R Shoulder Roll', row: 1, side: 'left', anchorX: 42.9, anchorY: 25.1 },
  { joint: 'right_shoulder_yaw_joint', label: 'R Shoulder Yaw', row: 2, side: 'left', anchorX: 42.8, anchorY: 28.8 },
  { joint: 'right_elbow_joint', label: 'R Elbow', row: 3, side: 'left', anchorX: 42.8, anchorY: 39.0 },
  { joint: 'right_wrist_yaw_joint', label: 'R Wrist Yaw', row: 4, side: 'left', anchorX: 42.8, anchorY: 45.9, stateOnly: true },
  { joint: 'right_hip_roll_joint', label: 'R Hip Roll', row: 5, side: 'left', anchorX: 46.3, anchorY: 52.0 },
  { joint: 'right_hip_yaw_joint', label: 'R Hip Yaw', row: 6, side: 'left', anchorX: 45.7, anchorY: 56.0 },
  { joint: 'right_hip_pitch_joint', label: 'R Hip Pitch', row: 7, side: 'left', anchorX: 45.8, anchorY: 60.5 },
  { joint: 'right_knee_joint', label: 'R Knee', row: 8, side: 'left', anchorX: 45.8, anchorY: 70.4 },
  { joint: 'right_ankle_pitch_joint', label: 'R Ankle Pitch', row: 9, side: 'left', anchorX: 45.5, anchorY: 82.3 },
  { joint: 'right_ankle_roll_joint', label: 'R Ankle Roll', row: 10, side: 'left', anchorX: 45.5, anchorY: 86.9 },
];

const RIGHT_JOINTS: SideJoint[] = [
  { joint: 'left_shoulder_pitch_joint', label: 'L Shoulder Pitch', row: 0, side: 'right', anchorX: 56.1, anchorY: 23.3 },
  { joint: 'left_shoulder_roll_joint', label: 'L Shoulder Roll', row: 1, side: 'right', anchorX: 57.1, anchorY: 25.1 },
  { joint: 'left_shoulder_yaw_joint', label: 'L Shoulder Yaw', row: 2, side: 'right', anchorX: 57.2, anchorY: 28.8 },
  { joint: 'left_elbow_joint', label: 'L Elbow', row: 3, side: 'right', anchorX: 57.2, anchorY: 39.0 },
  { joint: 'left_wrist_yaw_joint', label: 'L Wrist Yaw', row: 4, side: 'right', anchorX: 57.2, anchorY: 45.9, stateOnly: true },
  { joint: 'left_hip_roll_joint', label: 'L Hip Roll', row: 5, side: 'right', anchorX: 53.7, anchorY: 52.0 },
  { joint: 'left_hip_yaw_joint', label: 'L Hip Yaw', row: 6, side: 'right', anchorX: 54.3, anchorY: 56.0 },
  { joint: 'left_hip_pitch_joint', label: 'L Hip Pitch', row: 7, side: 'right', anchorX: 54.2, anchorY: 60.5 },
  { joint: 'left_knee_joint', label: 'L Knee', row: 8, side: 'right', anchorX: 54.2, anchorY: 70.4 },
  { joint: 'left_ankle_pitch_joint', label: 'L Ankle Pitch', row: 9, side: 'right', anchorX: 54.5, anchorY: 82.3 },
  { joint: 'left_ankle_roll_joint', label: 'L Ankle Roll', row: 10, side: 'right', anchorX: 54.5, anchorY: 86.9 },
];

const CENTER_JOINTS: CenterJoint[] = [
  {
    joint: 'neck_pitch_joint',
    label: 'Neck Pitch',
    boxX: 20.8,
    anchorX: 50.0,
    anchorY: 13.7,
  },
  {
    joint: 'neck_yaw_joint',
    label: 'Neck Yaw',
    boxX: 40.7,
    anchorX: 50.0,
    anchorY: 17.2,
  },
  {
    joint: 'waist_yaw_joint',
    label: 'Waist Yaw',
    boxX: 60.6,
    anchorX: 50.0,
    anchorY: 43.6,
  },
];

const ALL_JOINTS = [...LEFT_JOINTS, ...RIGHT_JOINTS, ...CENTER_JOINTS];

function finite(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function normalized(name: string): string {
  return name.endsWith('_joint') ? name.slice(0, -6) : name;
}

function getJoint(
  map: Map<string, JointTelemetry>,
  name: string,
): JointTelemetry | undefined {
  return map.get(name) ?? map.get(normalized(name));
}

function numberText(value: unknown, digits = 3): string {
  return finite(value) ? value.toFixed(digits) : '--';
}

function signedText(value: unknown, digits = 3): string {
  if (!finite(value)) {
    return '--';
  }
  const text = value.toFixed(digits);
  return value > 0 ? `+${text}` : text;
}

function torque(
  joint: JointTelemetry | undefined,
): number | undefined {
  if (!joint) {
    return undefined;
  }

  const extended = joint as JointTelemetry & {
    tau_measured?: number | null;
  };

  if (finite(extended.tau_measured)) {
    return extended.tau_measured;
  }

  return finite(joint.tau_cmd) ? joint.tau_cmd : undefined;
}

function telemetryAgeSec(value: unknown): number | undefined {
  if (typeof value === 'number' && Number.isFinite(value)) {
    if (value > 1e12) {
      return (Date.now() - value) / 1000;
    }
    if (value > 1e9) {
      return Date.now() / 1000 - value;
    }
    if (value >= 0) {
      return value;
    }
  }

  if (typeof value === 'string') {
    const parsed = Date.parse(value);
    if (Number.isFinite(parsed)) {
      return (Date.now() - parsed) / 1000;
    }
  }

  return undefined;
}

function jointStatus(
  joint: JointTelemetry | undefined,
  ageSec: number | undefined,
): JointStatus {
  const hasFinite = Boolean(joint && finite(joint.q) && finite(joint.dq));

  if (!hasFinite) {
    return 'offline';
  }

  if (finite(ageSec) && ageSec > STALE_AFTER_SEC) {
    return 'stale';
  }

  return 'online';
}

function sideRowY(row: number): number {
  const top = 10.0;
  const bottom = 98.0;
  const height = bottom - top;
  return top + ((row + 0.5) / 11) * height;
}

function sideLeaderPath(item: SideJoint): string {
  const sy = sideRowY(item.row);
  const sx = item.side === 'left' ? 28.7 : 71.3;
  const elbowX = item.side === 'left' ? 35.8 : 64.2;
  return `M ${sx} ${sy} L ${elbowX} ${sy} L ${item.anchorX} ${item.anchorY}`;
}

function centerLeaderPath(
  item: CenterJoint,
): string {

  /*
   * PASS 11:
   * center cards are 18.6% wide.
   * Start each leader line from the visual center
   * of its card.
   */
  const sx =
    item.boxX
    +
    9.3;

  const sy =
    11.15;

  return (
    `M ${sx} ${sy} `
    +
    `L ${sx} 11.9 `
    +
    `L ${item.anchorX} ${item.anchorY}`
  );
}

function statusText(status: JointStatus): string {
  switch (status) {
    case 'online':
      return 'LIVE';
    case 'stale':
      return 'STALE';
    default:
      return 'NO DATA';
  }
}

function JointValues({
  joint,
}: {
  joint:
    | JointTelemetry
    | undefined;
}) {

  /*
   * Mathematical joint-state convention:
   *
   *   q                 actual joint position
   *   q_d               desired joint position
   *   e_q = q_d - q     position tracking error
   *   q_dot             joint angular velocity
   *   tau               joint torque
   *   T                 joint temperature
   */

  const error =
    (
      joint
      &&
      finite(joint.q_des)
      &&
      finite(joint.q)
    )
      ? (
          joint.q_des
          -
          joint.q
        )
      : undefined;

  const tau =
    torque(
      joint,
    );

  return (
    <div
      className="joint-rail-values"
    >

      <span>
        <b className="joint-math-label">
          <span className="joint-math-symbol">
            q
          </span>
          <em>[rad]</em>
        </b>

        <strong>
          {
            signedText(
              joint?.q,
            )
          }
        </strong>
      </span>


      <span>
        <b className="joint-math-label">
          <span className="joint-math-symbol">
            q<sub>d</sub>
          </span>
          <em>[rad]</em>
        </b>

        <strong>
          {
            signedText(
              joint?.q_des,
            )
          }
        </strong>
      </span>


      <span>
        <b className="joint-math-label joint-math-error-label">
          <span className="joint-math-symbol">
            e<sub>q</sub>
            <span className="joint-math-definition">
              = q<sub>d</sub> − q
            </span>
          </span>
          <em>[rad]</em>
        </b>

        <strong>
          {
            signedText(
              error,
            )
          }
        </strong>
      </span>


      <span>
        <b className="joint-math-label">
          <span className="joint-math-symbol">
            q&#775;
          </span>
          <em>[rad/s]</em>
        </b>

        <strong>
          {
            signedText(
              joint?.dq,
            )
          }
        </strong>
      </span>


      <span>
        <b className="joint-math-label">
          <span className="joint-math-symbol">
            τ
          </span>
          <em>[N·m]</em>
        </b>

        <strong>
          {
            numberText(
              tau,
              2,
            )
          }
        </strong>
      </span>


      <span>
        <b className="joint-math-label">
          <span className="joint-math-symbol">
            T
          </span>
          <em>[°C]</em>
        </b>

        <strong>
          {
            finite(
              joint?.temperature,
            )
              ? (
                  joint.temperature.toFixed(1)
                )
              : '--'
          }
        </strong>
      </span>

    </div>
  );
}


function SideJointCard({
  item,
  joint,
  ageSec,
}: {
  item: SideJoint;
  joint: JointTelemetry | undefined;
  ageSec: number | undefined;
}) {
  const status = jointStatus(joint, ageSec);

  return (
    <article
      className={['joint-rail-card', `is-${item.side}`, `status-${status}`].join(' ')}
      style={{ gridRow: item.row + 1 }}
    >
      <header className="joint-rail-header">
        <span className="joint-rail-title">{item.label}</span>
        {item.stateOnly && <span className="joint-rail-state-only">STATE</span>}
        <span className={['joint-rail-status', `status-${status}`].join(' ')}>
          {statusText(status)}
        </span>
      </header>

      <JointValues joint={joint} />
    </article>
  );
}

function CenterJointCard({
  item,
  joint,
  ageSec,
}: {
  item: CenterJoint;
  joint: JointTelemetry | undefined;
  ageSec: number | undefined;
}) {
  const status = jointStatus(joint, ageSec);

  return (
    <article
      className={['joint-center-card', `status-${status}`].join(' ')}
      style={{ left: `${item.boxX}%` }}
    >
      <header className="joint-rail-header">
        <span className="joint-rail-title">{item.label}</span>
        <span className={['joint-rail-status', `status-${status}`].join(' ')}>
          {statusText(status)}
        </span>
      </header>

      <JointValues joint={joint} />
    </article>
  );
}

export function JointRobotMapPanel({
  t,
}: {
  t: Telemetry;
}) {
  const telemetryByName = useMemo(() => {
    const map = new Map<string, JointTelemetry>();

    for (const joint of t.joints) {
      map.set(joint.name, joint);
      map.set(normalized(joint.name), joint);
    }

    return map;
  }, [t.joints]);

  const ageSec = telemetryAgeSec((t as { timestamp?: unknown }).timestamp);

  return (
    <section className="joint-map-v2-shell" aria-label="Humanoid joint state map">
      <div className="joint-map-v2-stage">
        <img
          className="joint-map-v2-robot"
          src="/robot_joint_no_name.png"
          alt="Humanoid robot"
          draggable={false}
        />

        <svg
          className="joint-map-v2-lines"
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {LEFT_JOINTS.map(item => (
            <g key={`line-${item.joint}`}>
              <path
                className="joint-map-v2-line is-left"
                d={sideLeaderPath(item)}
              />
              <circle
                className="joint-map-v2-anchor is-left"
                cx={item.anchorX}
                cy={item.anchorY}
                r="0.40"
              />
            </g>
          ))}

          {RIGHT_JOINTS.map(item => (
            <g key={`line-${item.joint}`}>
              <path
                className="joint-map-v2-line is-right"
                d={sideLeaderPath(item)}
              />
              <circle
                className="joint-map-v2-anchor is-right"
                cx={item.anchorX}
                cy={item.anchorY}
                r="0.40"
              />
            </g>
          ))}

          {CENTER_JOINTS.map(item => (
            <g key={`line-${item.joint}`}>
              <path
                className="joint-map-v2-line is-center"
                d={centerLeaderPath(item)}
              />
              <circle
                className="joint-map-v2-anchor is-center"
                cx={item.anchorX}
                cy={item.anchorY}
                r="0.40"
              />
            </g>
          ))}
        </svg>

        <div className="joint-side-rail is-left">
          {LEFT_JOINTS.map(item => (
            <SideJointCard
              key={item.joint}
              item={item}
              joint={getJoint(telemetryByName, item.joint)}
              ageSec={ageSec}
            />
          ))}
        </div>

        <div className="joint-side-rail is-right">
          {RIGHT_JOINTS.map(item => (
            <SideJointCard
              key={item.joint}
              item={item}
              joint={getJoint(telemetryByName, item.joint)}
              ageSec={ageSec}
            />
          ))}
        </div>

        <div className="joint-center-rail">
          {CENTER_JOINTS.map(item => (
            <CenterJointCard
              key={item.joint}
              item={item}
              joint={getJoint(telemetryByName, item.joint)}
              ageSec={ageSec}
            />
          ))}
        </div>
      </div>
    </section>
  );
}

void ALL_JOINTS;
