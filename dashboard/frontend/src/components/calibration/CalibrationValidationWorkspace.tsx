import {
  useMemo,
  useState,
} from "react";

import "../../styles/pages/calibrationValidationWorkspace.css";

type JointGroup =
  | "Left Leg"
  | "Right Leg"
  | "Left Arm"
  | "Right Arm"
  | "Neck"
  | "Waist";

type ValidationState =
  | "NOT_READY"
  | "READY"
  | "PASSED"
  | "VERIFIED";

type ValidationJoint = {
  index: number;
  jointName: string;
  displayName: string;
  group: JointGroup;

  mappingVerified: boolean;
  directionVerified: boolean;
  zeroVerified: boolean;
  minimumVerified: boolean;
  maximumVerified: boolean;

  validationPassed: boolean;
  maxErrorRad: number | null;

  verified: boolean;
  state: ValidationState;
};

const JOINTS: ValidationJoint[] = [
  { index: 1, jointName: "left_hip_pitch_joint", displayName: "Left Hip Pitch", group: "Left Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 2, jointName: "left_hip_roll_joint", displayName: "Left Hip Roll", group: "Left Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 3, jointName: "left_hip_yaw_joint", displayName: "Left Hip Yaw", group: "Left Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 4, jointName: "left_knee_joint", displayName: "Left Knee", group: "Left Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 5, jointName: "left_ankle_pitch_joint", displayName: "Left Ankle Pitch", group: "Left Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 6, jointName: "left_ankle_roll_joint", displayName: "Left Ankle Roll", group: "Left Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },

  { index: 7, jointName: "right_hip_pitch_joint", displayName: "Right Hip Pitch", group: "Right Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 8, jointName: "right_hip_roll_joint", displayName: "Right Hip Roll", group: "Right Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 9, jointName: "right_hip_yaw_joint", displayName: "Right Hip Yaw", group: "Right Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 10, jointName: "right_knee_joint", displayName: "Right Knee", group: "Right Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 11, jointName: "right_ankle_pitch_joint", displayName: "Right Ankle Pitch", group: "Right Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 12, jointName: "right_ankle_roll_joint", displayName: "Right Ankle Roll", group: "Right Leg", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },

  { index: 13, jointName: "waist_yaw_joint", displayName: "Waist Yaw", group: "Waist", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },

  { index: 14, jointName: "neck_yaw_joint", displayName: "Neck Yaw", group: "Neck", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 15, jointName: "neck_pitch_joint", displayName: "Neck Pitch", group: "Neck", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },

  { index: 16, jointName: "right_shoulder_pitch_joint", displayName: "Right Shoulder Pitch", group: "Right Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 17, jointName: "right_shoulder_roll_joint", displayName: "Right Shoulder Roll", group: "Right Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 18, jointName: "right_shoulder_yaw_joint", displayName: "Right Shoulder Yaw", group: "Right Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 19, jointName: "right_elbow_joint", displayName: "Right Elbow", group: "Right Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },

  { index: 20, jointName: "left_shoulder_pitch_joint", displayName: "Left Shoulder Pitch", group: "Left Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 21, jointName: "left_shoulder_roll_joint", displayName: "Left Shoulder Roll", group: "Left Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 22, jointName: "left_shoulder_yaw_joint", displayName: "Left Shoulder Yaw", group: "Left Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
  { index: 23, jointName: "left_elbow_joint", displayName: "Left Elbow", group: "Left Arm", mappingVerified: false, directionVerified: false, zeroVerified: false, minimumVerified: false, maximumVerified: false, validationPassed: false, maxErrorRad: null, verified: false, state: "NOT_READY" },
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

function formatError(value: number | null) {
  if (value === null || !Number.isFinite(value)) {
    return "—";
  }

  return value.toFixed(4);
}

function stateClass(value: ValidationState) {
  return value.toLowerCase().replace("_", "-");
}

function CheckMark({
  value,
}: {
  value: boolean;
}) {
  return (
    <span className={value ? "validation-check yes" : "validation-check no"}>
      {value ? "YES" : "NO"}
    </span>
  );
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
    <div className="validation-summary-cell">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{helper}</small>
    </div>
  );
}

export function CalibrationValidationWorkspace() {
  const [selectedJointName, setSelectedJointName] =
    useState(JOINTS[0].jointName);
  const [search, setSearch] = useState("");
  const [group, setGroup] =
    useState<(typeof GROUPS)[number]>("All Groups");

  const selected =
    JOINTS.find(
      (joint) => joint.jointName === selectedJointName,
    ) ?? JOINTS[0];

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();

    return JOINTS.filter((joint) => {
      const groupMatches =
        group === "All Groups" ||
        joint.group === group;

      const searchMatches =
        query.length === 0 ||
        joint.displayName.toLowerCase().includes(query) ||
        joint.jointName.toLowerCase().includes(query) ||
        joint.group.toLowerCase().includes(query);

      return groupMatches && searchMatches;
    });
  }, [group, search]);

  const readyCount =
    JOINTS.filter(
      (joint) =>
        joint.mappingVerified &&
        joint.directionVerified &&
        joint.zeroVerified &&
        joint.minimumVerified &&
        joint.maximumVerified,
    ).length;

  const passedCount =
    JOINTS.filter(
      (joint) => joint.validationPassed,
    ).length;

  const verifiedCount =
    JOINTS.filter(
      (joint) => joint.verified,
    ).length;

  const robotQualified =
    verifiedCount === 23;

  return (
    <section className="calibration-validation-workspace">
      <header className="calibration-validation-heading">
        <div className="calibration-validation-heading-copy">
          <div className="calibration-validation-eyebrow-row">
            <span className="calibration-validation-eyebrow">
              QUALIFICATION
            </span>

            <span className="calibration-validation-chip">
              23-JOINT GATE
            </span>
          </div>

          <h3>Calibration Validation</h3>

          <p>
            Review calibration prerequisites, validation results and
            explicit verification status before robot-level qualification.
          </p>
        </div>

        <div className="calibration-validation-state-card">
          <span>ROBOT QUALIFICATION</span>
          <strong>
            {robotQualified ? "QUALIFIED" : "NOT QUALIFIED"}
          </strong>
          <small>
            {verifiedCount} / 23 joints verified
          </small>
        </div>
      </header>

      <div className="calibration-validation-flow">
        <div>
          <span>01</span>
          <strong>Mapping</strong>
        </div>

        <i>→</i>

        <div>
          <span>02</span>
          <strong>Direction</strong>
        </div>

        <i>→</i>

        <div>
          <span>03</span>
          <strong>Zero</strong>
        </div>

        <i>→</i>

        <div>
          <span>04/05</span>
          <strong>Limits</strong>
        </div>

        <i>→</i>

        <div>
          <span>06</span>
          <strong>Validation</strong>
        </div>

        <i>→</i>

        <div>
          <span>07</span>
          <strong>Verification</strong>
        </div>
      </div>

      <div className="calibration-validation-summary">
        <SummaryCell
          label="READY TO VALIDATE"
          value={`${readyCount} / 23`}
          helper="All prerequisite steps complete"
        />

        <SummaryCell
          label="VALIDATION PASSED"
          value={`${passedCount} / 23`}
          helper="Validation is not verification"
        />

        <SummaryCell
          label="EXPLICITLY VERIFIED"
          value={`${verifiedCount} / 23`}
          helper="Operator verification required"
        />

        <SummaryCell
          label="ROBOT STATE"
          value={robotQualified ? "QUALIFIED" : "NOT QUALIFIED"}
          helper="Requires all 23 command joints"
        />
      </div>

      <div className="calibration-validation-toolbar">
        <div>
          <strong>Per-Joint Qualification Matrix</strong>
          <span>{filtered.length} of 23 command joints</span>
        </div>

        <div className="calibration-validation-toolbar-controls">
          <label className="calibration-validation-search">
            <span aria-hidden="true">⌕</span>
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search joint..."
              aria-label="Search validation joints"
            />
          </label>

          <label className="calibration-validation-filter">
            <span className="calibration-validation-sr-only">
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

      <div className="calibration-validation-main-grid">
        <section className="calibration-validation-table-shell">
          <div className="calibration-validation-table-scroll">
            <table className="calibration-validation-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Joint</th>
                  <th>Group</th>
                  <th>Mapping</th>
                  <th>Direction</th>
                  <th>Zero</th>
                  <th>Min</th>
                  <th>Max</th>
                  <th>Validation</th>
                  <th>Verified</th>
                </tr>
              </thead>

              <tbody>
                {filtered.map((joint) => (
                  <tr
                    key={joint.jointName}
                    className={
                      joint.jointName === selected.jointName
                        ? "selected"
                        : undefined
                    }
                    onClick={() =>
                      setSelectedJointName(joint.jointName)
                    }
                  >
                    <td>{joint.index}</td>

                    <td>
                      <button
                        type="button"
                        className="calibration-validation-joint-button"
                        onClick={() =>
                          setSelectedJointName(joint.jointName)
                        }
                      >
                        <strong>{joint.displayName}</strong>
                        <span>{joint.jointName}</span>
                      </button>
                    </td>

                    <td>{joint.group}</td>
                    <td><CheckMark value={joint.mappingVerified} /></td>
                    <td><CheckMark value={joint.directionVerified} /></td>
                    <td><CheckMark value={joint.zeroVerified} /></td>
                    <td><CheckMark value={joint.minimumVerified} /></td>
                    <td><CheckMark value={joint.maximumVerified} /></td>
                    <td>
                      <span
                        className={
                          `validation-state ${stateClass(joint.state)}`
                        }
                      >
                        {joint.validationPassed ? "PASS" : "NOT RUN"}
                      </span>
                    </td>
                    <td>
                      <CheckMark value={joint.verified} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <footer className="calibration-validation-table-footer">
            <div>
              <span><i className="not-ready" />Not ready</span>
              <span><i className="ready" />Ready</span>
              <span><i className="passed" />Passed</span>
              <span><i className="verified" />Verified</span>
            </div>

            <span>
              Validation passing does not automatically verify a joint.
            </span>
          </footer>
        </section>

        <aside className="calibration-validation-detail">
          <div className="calibration-validation-detail-header">
            <div>
              <span>{selected.group}</span>
              <h4>{selected.displayName}</h4>
              <code>{selected.jointName}</code>
            </div>

            <span
              className={
                `validation-state ${stateClass(selected.state)}`
              }
            >
              {selected.state.replace("_", " ")}
            </span>
          </div>

          <div className="calibration-validation-readiness">
            <div className="calibration-validation-section-title">
              <span>PREREQUISITES</span>
              <strong>Steps 01–05</strong>
            </div>

            <div className="calibration-validation-readiness-grid">
              <div>
                <span>Motor mapping</span>
                <CheckMark value={selected.mappingVerified} />
              </div>
              <div>
                <span>Direction</span>
                <CheckMark value={selected.directionVerified} />
              </div>
              <div>
                <span>Mechanical zero</span>
                <CheckMark value={selected.zeroVerified} />
              </div>
              <div>
                <span>Minimum limit</span>
                <CheckMark value={selected.minimumVerified} />
              </div>
              <div>
                <span>Maximum limit</span>
                <CheckMark value={selected.maximumVerified} />
              </div>
            </div>
          </div>

          <div className="calibration-validation-result">
            <div className="calibration-validation-section-title">
              <span>VALIDATION RESULT</span>
              <strong>Step 06</strong>
            </div>

            <div className="calibration-validation-result-main">
              <div>
                <span>Result</span>
                <strong>
                  {selected.validationPassed ? "PASS" : "NOT RUN"}
                </strong>
              </div>

              <div>
                <span>Max error</span>
                <strong>{formatError(selected.maxErrorRad)}</strong>
                <small>rad</small>
              </div>
            </div>
          </div>

          <div className="calibration-validation-verification">
            <div className="calibration-validation-section-title">
              <span>EXPLICIT VERIFICATION</span>
              <strong>Step 07</strong>
            </div>

            <div className="calibration-validation-verification-state">
              <div>
                <span>Joint verified</span>
                <strong>
                  {selected.verified ? "YES" : "NO"}
                </strong>
              </div>

              <button
                type="button"
                disabled
                title="Enabled only after physical validation and backend integration"
              >
                VERIFY JOINT
              </button>
            </div>
          </div>

          <div className="calibration-validation-note">
            <div className="calibration-validation-section-title">
              <span>QUALIFICATION RULE</span>
              <strong>All 23 required</strong>
            </div>

            <p>
              A validation pass proves the calibration record is acceptable.
              It does not qualify the joint automatically. Verification must
              be an explicit operator action, and robot-level qualification
              requires all 23 command joints to be verified.
            </p>
          </div>

          <small className="calibration-validation-helper">
            No backend write, ROS command, CAN frame, JTC goal, or ENCOS
            command is issued by this frontend workspace.
          </small>
        </aside>
      </div>
    </section>
  );
}
