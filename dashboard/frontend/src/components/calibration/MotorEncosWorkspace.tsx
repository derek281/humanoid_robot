import {
  useMemo,
  useState,
} from "react";

import "../../styles/pages/motorEncosWorkspace.css";

type JointGroup =
  | "Left Leg"
  | "Right Leg"
  | "Left Arm"
  | "Right Arm"
  | "Neck"
  | "Waist";

type MappingStatus =
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "VALIDATED"
  | "VERIFIED";

type MotorEncosRecord = {
  index: number;
  jointName: string;
  displayName: string;
  group: JointGroup;

  canInterface: "can0" | "can1" | null;
  motorId: number | null;

  directionSign: -1 | 1 | null;
  zeroOffsetRad: number | null;

  rawMotorPositionRad: number | null;
  rosJointPositionRad: number | null;

  mappingVerified: boolean;
  directionVerified: boolean;
  zeroVerified: boolean;
  validationPassed: boolean;
  verified: boolean;

  status: MappingStatus;
};

const MOTOR_RECORDS: MotorEncosRecord[] = [
  { index: 1, jointName: "left_hip_pitch_joint", displayName: "Left Hip Pitch", group: "Left Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 2, jointName: "left_hip_roll_joint", displayName: "Left Hip Roll", group: "Left Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 3, jointName: "left_hip_yaw_joint", displayName: "Left Hip Yaw", group: "Left Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 4, jointName: "left_knee_joint", displayName: "Left Knee", group: "Left Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 5, jointName: "left_ankle_pitch_joint", displayName: "Left Ankle Pitch", group: "Left Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 6, jointName: "left_ankle_roll_joint", displayName: "Left Ankle Roll", group: "Left Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 7, jointName: "right_hip_pitch_joint", displayName: "Right Hip Pitch", group: "Right Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 8, jointName: "right_hip_roll_joint", displayName: "Right Hip Roll", group: "Right Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 9, jointName: "right_hip_yaw_joint", displayName: "Right Hip Yaw", group: "Right Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 10, jointName: "right_knee_joint", displayName: "Right Knee", group: "Right Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 11, jointName: "right_ankle_pitch_joint", displayName: "Right Ankle Pitch", group: "Right Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 12, jointName: "right_ankle_roll_joint", displayName: "Right Ankle Roll", group: "Right Leg", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 13, jointName: "waist_yaw_joint", displayName: "Waist Yaw", group: "Waist", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 14, jointName: "neck_yaw_joint", displayName: "Neck Yaw", group: "Neck", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 15, jointName: "neck_pitch_joint", displayName: "Neck Pitch", group: "Neck", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 16, jointName: "right_shoulder_pitch_joint", displayName: "Right Shoulder Pitch", group: "Right Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 17, jointName: "right_shoulder_roll_joint", displayName: "Right Shoulder Roll", group: "Right Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 18, jointName: "right_shoulder_yaw_joint", displayName: "Right Shoulder Yaw", group: "Right Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 19, jointName: "right_elbow_joint", displayName: "Right Elbow", group: "Right Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 20, jointName: "left_shoulder_pitch_joint", displayName: "Left Shoulder Pitch", group: "Left Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 21, jointName: "left_shoulder_roll_joint", displayName: "Left Shoulder Roll", group: "Left Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 22, jointName: "left_shoulder_yaw_joint", displayName: "Left Shoulder Yaw", group: "Left Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 23, jointName: "left_elbow_joint", displayName: "Left Elbow", group: "Left Arm", canInterface: null, motorId: null, directionSign: null, zeroOffsetRad: null, rawMotorPositionRad: null, rosJointPositionRad: null, mappingVerified: false, directionVerified: false, zeroVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
];

const GROUPS: Array<"All Groups" | JointGroup> = [
  "All Groups",
  "Left Leg",
  "Right Leg",
  "Left Arm",
  "Right Arm",
  "Neck",
  "Waist",
];

function formatNumber(
  value: number | null,
  digits = 4,
) {
  if (value === null || !Number.isFinite(value)) {
    return "—";
  }

  return value.toFixed(digits);
}

function formatMotorId(value: number | null) {
  return value === null ? "—" : String(value);
}

function formatCan(value: "can0" | "can1" | null) {
  return value ?? "—";
}

function formatDirection(value: -1 | 1 | null) {
  if (value === null) {
    return "—";
  }

  return value > 0 ? "+1" : "-1";
}

function statusClass(status: MappingStatus) {
  return status.toLowerCase().replace("_", "-");
}

function SummaryCell({
  label,
  value,
  helper,
}: {
  label: string;
  value: string;
  helper: string;
}) {
  return (
    <div className="motor-encos-summary-cell">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{helper}</small>
    </div>
  );
}

function VerificationRow({
  label,
  value,
}: {
  label: string;
  value: boolean;
}) {
  return (
    <div className="motor-encos-verification-row">
      <span>{label}</span>
      <strong className={value ? "yes" : "no"}>
        {value ? "YES" : "NO"}
      </strong>
    </div>
  );
}

export function MotorEncosWorkspace() {
  const [search, setSearch] = useState("");
  const [group, setGroup] =
    useState<(typeof GROUPS)[number]>("All Groups");
  const [selectedJointName, setSelectedJointName] =
    useState(MOTOR_RECORDS[0].jointName);

  const selected =
    MOTOR_RECORDS.find(
      (record) => record.jointName === selectedJointName,
    ) ?? MOTOR_RECORDS[0];

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();

    return MOTOR_RECORDS.filter((record) => {
      const groupMatches =
        group === "All Groups" ||
        record.group === group;

      const searchMatches =
        query.length === 0 ||
        record.jointName.toLowerCase().includes(query) ||
        record.displayName.toLowerCase().includes(query) ||
        record.group.toLowerCase().includes(query);

      return groupMatches && searchMatches;
    });
  }, [group, search]);

  const mappedCount =
    MOTOR_RECORDS.filter(
      (record) =>
        record.canInterface !== null &&
        record.motorId !== null &&
        record.mappingVerified,
    ).length;

  const directionCount =
    MOTOR_RECORDS.filter(
      (record) => record.directionVerified,
    ).length;

  const zeroCount =
    MOTOR_RECORDS.filter(
      (record) => record.zeroVerified,
    ).length;

  return (
    <section className="motor-encos-workspace">
      <header className="motor-encos-heading">
        <div className="motor-encos-heading-copy">
          <div className="motor-encos-eyebrow-row">
            <span className="motor-encos-eyebrow">
              HARDWARE INTERFACE
            </span>

            <span className="motor-encos-chip">
              ROS ↔ ENCOS
            </span>
          </div>

          <h3>Motor / ENCOS</h3>

          <p>
            Inspect the physical motor identity and the calibrated transform
            that maps each ROS command joint to its ENCOS actuator.
          </p>
        </div>

        <div className="motor-encos-runtime-state">
          <span>RUNTIME CALIBRATION</span>
          <strong>NOT LOADED</strong>
          <small>Frontend contract view</small>
        </div>
      </header>

      <div className="motor-encos-signal-path">
        <div>
          <span>ROS JOINT</span>
          <strong>q_ROS</strong>
        </div>

        <i aria-hidden="true">→</i>

        <div>
          <span>CALIBRATION</span>
          <strong>sᵢ · q + bᵢ</strong>
        </div>

        <i aria-hidden="true">→</i>

        <div>
          <span>MOTOR SPACE</span>
          <strong>q_motor</strong>
        </div>

        <i aria-hidden="true">→</i>

        <div>
          <span>TRANSPORT</span>
          <strong>can0 / can1</strong>
        </div>

        <i aria-hidden="true">→</i>

        <div>
          <span>ACTUATOR</span>
          <strong>ENCOS</strong>
        </div>
      </div>

      <div className="motor-encos-summary">
        <SummaryCell
          label="MOTOR MAPPING"
          value={`${mappedCount} / 23`}
          helper="CAN interface + motor ID verified"
        />

        <SummaryCell
          label="DIRECTION"
          value={`${directionCount} / 23`}
          helper="Direction sign verified"
        />

        <SummaryCell
          label="ZERO OFFSET"
          value={`${zeroCount} / 23`}
          helper="Mechanical zero verified"
        />

        <SummaryCell
          label="ACTIVE CONFIG"
          value="NONE"
          helper="Unknown values remain —"
        />
      </div>

      <div className="motor-encos-toolbar">
        <div>
          <strong>Motor Mapping Overview</strong>
          <span>{filtered.length} of 23 command joints</span>
        </div>

        <div className="motor-encos-toolbar-controls">
          <label className="motor-encos-search">
            <span aria-hidden="true">⌕</span>
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search joint..."
              aria-label="Search motor mapping joints"
            />
          </label>

          <label className="motor-encos-filter">
            <span className="motor-encos-sr-only">
              Filter by body group
            </span>

            <select
              value={group}
              onChange={(event) =>
                setGroup(
                  event.target.value as (typeof GROUPS)[number],
                )
              }
            >
              {GROUPS.map((item) => (
                <option
                  key={item}
                  value={item}
                >
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <div className="motor-encos-main-grid">
        <section className="motor-encos-table-shell">
          <div className="motor-encos-table-scroll">
            <table className="motor-encos-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Joint</th>
                  <th>Group</th>
                  <th>CAN</th>
                  <th>Motor ID</th>
                  <th>Dir</th>
                  <th>Zero [rad]</th>
                  <th>q Motor [rad]</th>
                  <th>q ROS [rad]</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {filtered.map((record) => (
                  <tr
                    key={record.jointName}
                    className={
                      record.jointName === selected.jointName
                        ? "selected"
                        : undefined
                    }
                    onClick={() =>
                      setSelectedJointName(record.jointName)
                    }
                  >
                    <td>{record.index}</td>

                    <td>
                      <button
                        type="button"
                        className="motor-encos-joint-button"
                        onClick={() =>
                          setSelectedJointName(record.jointName)
                        }
                      >
                        <strong>{record.displayName}</strong>
                        <span>{record.jointName}</span>
                      </button>
                    </td>

                    <td>{record.group}</td>
                    <td>{formatCan(record.canInterface)}</td>
                    <td>{formatMotorId(record.motorId)}</td>
                    <td>{formatDirection(record.directionSign)}</td>
                    <td>{formatNumber(record.zeroOffsetRad)}</td>
                    <td>{formatNumber(record.rawMotorPositionRad)}</td>
                    <td>{formatNumber(record.rosJointPositionRad)}</td>

                    <td>
                      <span
                        className={
                          `motor-encos-status ${statusClass(record.status)}`
                        }
                      >
                        {record.status.replace("_", " ")}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <footer className="motor-encos-table-footer">
            <div>
              <span><i className="not-started" />Not started</span>
              <span><i className="in-progress" />In progress</span>
              <span><i className="validated" />Validated</span>
              <span><i className="verified" />Verified</span>
            </div>

            <span>
              Wrist yaw joints are state-only and excluded.
            </span>
          </footer>
        </section>

        <aside className="motor-encos-detail">
          <div className="motor-encos-detail-header">
            <div>
              <span>{selected.group}</span>
              <h4>{selected.displayName}</h4>
              <code>{selected.jointName}</code>
            </div>

            <span
              className={
                `motor-encos-status ${statusClass(selected.status)}`
              }
            >
              {selected.status.replace("_", " ")}
            </span>
          </div>

          <div className="motor-encos-hardware-strip">
            <div>
              <span>CAN INTERFACE</span>
              <strong>{formatCan(selected.canInterface)}</strong>
            </div>

            <div className="motor-encos-hardware-divider" />

            <div>
              <span>MOTOR ID</span>
              <strong>{formatMotorId(selected.motorId)}</strong>
            </div>
          </div>

          <div className="motor-encos-transform">
            <div className="motor-encos-section-title">
              <span>COORDINATE TRANSFORM</span>
              <strong>ROS ↔ motor</strong>
            </div>

            <div className="motor-encos-equation">
              <span>FORWARD TRANSFORM</span>
              <code>q_ROS = sᵢ · q_motor + bᵢ</code>
            </div>

            <div className="motor-encos-transform-values">
              <div>
                <span>Direction sign sᵢ</span>
                <strong>
                  {formatDirection(selected.directionSign)}
                </strong>
              </div>

              <div>
                <span>Zero offset bᵢ</span>
                <strong>
                  {formatNumber(selected.zeroOffsetRad)}
                </strong>
                <small>rad</small>
              </div>
            </div>
          </div>

          <div className="motor-encos-live">
            <div className="motor-encos-section-title">
              <span>ACTUATOR POSITION</span>
              <strong>Read-only</strong>
            </div>

            <div className="motor-encos-live-values">
              <div>
                <span>Raw motor position</span>
                <strong>
                  {formatNumber(selected.rawMotorPositionRad)}
                </strong>
                <small>rad</small>
              </div>

              <div>
                <span>ROS joint position</span>
                <strong>
                  {formatNumber(selected.rosJointPositionRad)}
                </strong>
                <small>rad</small>
              </div>
            </div>
          </div>

          <div className="motor-encos-verification">
            <div className="motor-encos-verification-heading">
              <span>QUALIFICATION STATE</span>
              <strong>Selected joint</strong>
            </div>

            <VerificationRow
              label="Mapping verified"
              value={selected.mappingVerified}
            />
            <VerificationRow
              label="Direction verified"
              value={selected.directionVerified}
            />
            <VerificationRow
              label="Zero verified"
              value={selected.zeroVerified}
            />
            <VerificationRow
              label="Validation passed"
              value={selected.validationPassed}
            />
            <VerificationRow
              label="Joint verified"
              value={selected.verified}
            />
          </div>

          <div className="motor-encos-note">
            <div className="motor-encos-section-title">
              <span>WHAT THIS PAGE IS FOR</span>
              <strong>Hardware identity + transform</strong>
            </div>

            <p>
              This view confirms which ENCOS actuator belongs to each ROS
              joint and shows the direction and zero-offset transform used
              by the hardware abstraction. It is not a second motor-command
              path.
            </p>
          </div>

          <div className="motor-encos-actions">
            <button
              type="button"
              disabled
              title="Enabled after runtime calibration persistence is integrated"
            >
              Load active calibration
            </button>

            <button
              type="button"
              disabled
              title="Enabled only for verified calibration data"
            >
              Export verified mapping
            </button>
          </div>

          <small className="motor-encos-helper">
            No backend write, ROS command, CAN frame, JTC goal, or ENCOS
            command is issued by this workspace.
          </small>
        </aside>
      </div>
    </section>
  );
}
