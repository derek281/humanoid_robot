import { useMemo, useState } from 'react';
import type { Telemetry } from '../types';

type JointTelemetry = Telemetry['joints'][number];

type MotorGroup =
  | 'All Motors'
  | 'Left Leg'
  | 'Right Leg'
  | 'Left Arm'
  | 'Right Arm'
  | 'Torso / Neck';

type MotorDefinition = {
  id: number;
  joint: string;
  group: Exclude<MotorGroup, 'All Motors'>;
};

const MOTORS: MotorDefinition[] = [
  { id: 1,  joint: 'left_hip_yaw_joint',       group: 'Left Leg' },
  { id: 2,  joint: 'left_hip_roll_joint',      group: 'Left Leg' },
  { id: 3,  joint: 'left_hip_pitch_joint',     group: 'Left Leg' },
  { id: 4,  joint: 'left_knee_joint',          group: 'Left Leg' },
  { id: 5,  joint: 'left_ankle_pitch_joint',   group: 'Left Leg' },
  { id: 6,  joint: 'left_ankle_roll_joint',    group: 'Left Leg' },

  { id: 7,  joint: 'right_hip_yaw_joint',      group: 'Right Leg' },
  { id: 8,  joint: 'right_hip_roll_joint',     group: 'Right Leg' },
  { id: 9,  joint: 'right_hip_pitch_joint',    group: 'Right Leg' },
  { id: 10, joint: 'right_knee_joint',         group: 'Right Leg' },
  { id: 11, joint: 'right_ankle_pitch_joint',  group: 'Right Leg' },
  { id: 12, joint: 'right_ankle_roll_joint',   group: 'Right Leg' },

  { id: 13, joint: 'left_shoulder_pitch_joint', group: 'Left Arm' },
  { id: 14, joint: 'left_shoulder_roll_joint',  group: 'Left Arm' },
  { id: 15, joint: 'left_shoulder_yaw_joint',   group: 'Left Arm' },
  { id: 16, joint: 'left_elbow_joint',          group: 'Left Arm' },

  { id: 17, joint: 'right_shoulder_pitch_joint', group: 'Right Arm' },
  { id: 18, joint: 'right_shoulder_roll_joint',  group: 'Right Arm' },
  { id: 19, joint: 'right_shoulder_yaw_joint',   group: 'Right Arm' },
  { id: 20, joint: 'right_elbow_joint',          group: 'Right Arm' },

  { id: 21, joint: 'neck_yaw_joint',   group: 'Torso / Neck' },
  { id: 22, joint: 'neck_pitch_joint', group: 'Torso / Neck' },
  { id: 23, joint: 'waist_yaw_joint',  group: 'Torso / Neck' },
];

const GROUPS: MotorGroup[] = [
  'All Motors',
  'Left Leg',
  'Right Leg',
  'Left Arm',
  'Right Arm',
  'Torso / Neck',
];

function normalizeJointName(name: string): string {
  return name.endsWith('_joint')
    ? name.slice(0, -6)
    : name;
}

function finite(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function numberText(
  value: unknown,
  digits = 3,
): string {
  return finite(value)
    ? value.toFixed(digits)
    : '—';
}

function motorOnline(joint?: JointTelemetry): boolean {
  if (!joint) {
    return false;
  }

  return finite(joint.q) && finite(joint.dq);
}

function measuredTorque(joint?: JointTelemetry): number | undefined {
  if (!joint) {
    return undefined;
  }

  if (
    'tau_measured' in joint &&
    finite(joint.tau_measured)
  ) {
    return joint.tau_measured;
  }

  if (finite(joint.tau_cmd)) {
    return joint.tau_cmd;
  }

  return undefined;
}

export function JointsTab({
  t,
}: {
  t: Telemetry;
}) {
  const [group, setGroup] =
    useState<MotorGroup>('All Motors');

  const telemetryByName = useMemo(() => {
    const map =
      new Map<string, JointTelemetry>();

    for (const joint of t.joints) {
      map.set(
        normalizeJointName(joint.name),
        joint,
      );
    }

    return map;
  }, [t.joints]);

  const visibleMotors = useMemo(() => {
    if (group === 'All Motors') {
      return MOTORS;
    }

    return MOTORS.filter(
      motor => motor.group === group,
    );
  }, [group]);

  const motorRows = MOTORS.map(motor => {
    const joint =
      telemetryByName.get(
        normalizeJointName(motor.joint),
      );

    return {
      motor,
      joint,
      online: motorOnline(joint),
    };
  });

  const onlineCount =
    motorRows.filter(row => row.online).length;

  const offlineCount =
    MOTORS.length - onlineCount;

  const visibleOnlineCount =
    visibleMotors.filter(motor => {
      const joint =
        telemetryByName.get(
          normalizeJointName(motor.joint),
        );

      return motorOnline(joint);
    }).length;

  return (
    <div
      style={{
        display: 'grid',
        gap: 16,
      }}
    >
      <div className="summary-grid">
        <div className="metric-box">
          <span>ENCOS Motors</span>
          <strong>23</strong>
        </div>

        <div className="metric-box">
          <span>Feedback Online</span>
          <strong>{onlineCount}</strong>
        </div>

        <div className="metric-box">
          <span>Feedback Offline</span>
          <strong>{offlineCount}</strong>
        </div>

        <div className="metric-box">
          <span>Current Group</span>
          <strong>
            {visibleOnlineCount}/{visibleMotors.length}
          </strong>
        </div>
      </div>

      <section className="card">
        <div className="card-header">
          <div className="card-title-row">
            <span className="card-accent" />
            <h3 className="card-title">
              Motor Groups
            </h3>
          </div>
        </div>

        <div className="card-content">
          <div
            className="subtabs"
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: 8,
            }}
          >
            {GROUPS.map(item => {
              const count =
                item === 'All Motors'
                  ? MOTORS.length
                  : MOTORS.filter(
                      motor =>
                        motor.group === item,
                    ).length;

              return (
                <button
                  key={item}
                  type="button"
                  className={
                    group === item
                      ? 'active'
                      : ''
                  }
                  onClick={() => setGroup(item)}
                >
                  {item} ({count})
                </button>
              );
            })}
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <div className="card-title-row">
            <span className="card-accent" />

            <h3 className="card-title">
              {group} Status
            </h3>
          </div>
        </div>

        <div className="card-content">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Motor ID</th>
                  <th>Status</th>
                  <th>Joint</th>
                  <th>Group</th>
                  <th>q [rad]</th>
                  <th>q_des [rad]</th>
                  <th>Error [rad]</th>
                  <th>dq [rad/s]</th>
                  <th>Torque [Nm]</th>
                  <th>Temp [°C]</th>
                </tr>
              </thead>

              <tbody>
                {visibleMotors.map(motor => {
                  const joint =
                    telemetryByName.get(
                      normalizeJointName(
                        motor.joint,
                      ),
                    );

                  const online =
                    motorOnline(joint);

                  const q =
                    joint?.q;

                  const qDes =
                    joint?.q_des;

                  const error =
                    finite(q) &&
                    finite(qDes)
                      ? qDes - q
                      : undefined;

                  const torque =
                    measuredTorque(joint);

                  return (
                    <tr key={motor.id}>
                      <td>
                        <strong>
                          {motor.id}
                        </strong>
                      </td>

                      <td>
                        <span
                          className={
                            online
                              ? 'badge good'
                              : 'badge warn'
                          }
                        >
                          {online
                            ? 'ONLINE'
                            : 'OFFLINE'}
                        </span>
                      </td>

                      <td>
                        <strong>
                          {motor.joint}
                        </strong>
                      </td>

                      <td>
                        {motor.group}
                      </td>

                      <td>
                        {numberText(
                          joint?.q,
                        )}
                      </td>

                      <td>
                        {numberText(
                          joint?.q_des,
                        )}
                      </td>

                      <td>
                        {numberText(
                          error,
                        )}
                      </td>

                      <td>
                        {numberText(
                          joint?.dq,
                        )}
                      </td>

                      <td>
                        {numberText(
                          torque,
                          2,
                        )}
                      </td>

                      <td>
                        {numberText(
                          joint?.temperature,
                          1,
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div
            style={{
              marginTop: 12,
              opacity: 0.7,
              fontSize: 12,
            }}
          >
            ONLINE currently means valid finite
            position and velocity feedback are
            present in dashboard telemetry.
          </div>
        </div>
      </section>
    </div>
  );
}
