import {
  useMemo,
  useState,
} from "react";

import "../../styles/pages/jointLimitsWorkspace.css";

type JointGroup =
  | "Left Leg"
  | "Right Leg"
  | "Left Arm"
  | "Right Arm"
  | "Neck"
  | "Waist";

type LimitStatus =
  | "NOT_STARTED"
  | "IN_PROGRESS"
  | "VALIDATED"
  | "VERIFIED";

type JointLimitRecord = {
  index: number;
  jointName: string;
  displayName: string;
  group: JointGroup;
  mechanicalMinRad: number | null;
  mechanicalMaxRad: number | null;
  operatingMinRad: number | null;
  operatingMaxRad: number | null;
  currentPositionRad: number | null;
  minimumVerified: boolean;
  maximumVerified: boolean;
  validationPassed: boolean;
  verified: boolean;
  status: LimitStatus;
};

const JOINTS: JointLimitRecord[] = [
  { index: 1, jointName: "left_hip_pitch_joint", displayName: "Left Hip Pitch", group: "Left Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 2, jointName: "left_hip_roll_joint", displayName: "Left Hip Roll", group: "Left Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 3, jointName: "left_hip_yaw_joint", displayName: "Left Hip Yaw", group: "Left Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 4, jointName: "left_knee_joint", displayName: "Left Knee", group: "Left Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 5, jointName: "left_ankle_pitch_joint", displayName: "Left Ankle Pitch", group: "Left Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 6, jointName: "left_ankle_roll_joint", displayName: "Left Ankle Roll", group: "Left Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 7, jointName: "right_hip_pitch_joint", displayName: "Right Hip Pitch", group: "Right Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 8, jointName: "right_hip_roll_joint", displayName: "Right Hip Roll", group: "Right Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 9, jointName: "right_hip_yaw_joint", displayName: "Right Hip Yaw", group: "Right Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 10, jointName: "right_knee_joint", displayName: "Right Knee", group: "Right Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 11, jointName: "right_ankle_pitch_joint", displayName: "Right Ankle Pitch", group: "Right Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 12, jointName: "right_ankle_roll_joint", displayName: "Right Ankle Roll", group: "Right Leg", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 13, jointName: "waist_yaw_joint", displayName: "Waist Yaw", group: "Waist", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 14, jointName: "neck_yaw_joint", displayName: "Neck Yaw", group: "Neck", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 15, jointName: "neck_pitch_joint", displayName: "Neck Pitch", group: "Neck", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 16, jointName: "right_shoulder_pitch_joint", displayName: "Right Shoulder Pitch", group: "Right Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 17, jointName: "right_shoulder_roll_joint", displayName: "Right Shoulder Roll", group: "Right Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 18, jointName: "right_shoulder_yaw_joint", displayName: "Right Shoulder Yaw", group: "Right Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 19, jointName: "right_elbow_joint", displayName: "Right Elbow", group: "Right Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },

  { index: 20, jointName: "left_shoulder_pitch_joint", displayName: "Left Shoulder Pitch", group: "Left Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 21, jointName: "left_shoulder_roll_joint", displayName: "Left Shoulder Roll", group: "Left Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 22, jointName: "left_shoulder_yaw_joint", displayName: "Left Shoulder Yaw", group: "Left Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
  { index: 23, jointName: "left_elbow_joint", displayName: "Left Elbow", group: "Left Arm", mechanicalMinRad: null, mechanicalMaxRad: null, operatingMinRad: null, operatingMaxRad: null, currentPositionRad: null, minimumVerified: false, maximumVerified: false, validationPassed: false, verified: false, status: "NOT_STARTED" },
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

function formatRad(value: number | null) {
  if (value === null || !Number.isFinite(value)) {
    return "—";
  }

  return value.toFixed(4);
}

function statusClass(status: LimitStatus) {
  return status.toLowerCase().replace("_", "-");
}

function SummaryMetric({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note: string;
}) {
  return (
    <article className="joint-limits-summary-card">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  );
}

function LimitRangeGraphic({
  record,
}: {
  record: JointLimitRecord;
}) {
  const hasMechanical =
    record.mechanicalMinRad !== null &&
    record.mechanicalMaxRad !== null;

  const hasOperating =
    record.operatingMinRad !== null &&
    record.operatingMaxRad !== null;

  if (!hasMechanical) {
    return (
      <div className="joint-limit-range-empty">
        <div className="joint-limit-range-empty-line" />
        <strong>Mechanical range not measured</strong>
        <span>
          Complete Minimum Limit and Maximum Limit in Joint Calibration.
        </span>
      </div>
    );
  }

  const mechanicalMin = record.mechanicalMinRad as number;
  const mechanicalMax = record.mechanicalMaxRad as number;
  const span = mechanicalMax - mechanicalMin;

  const operatingLeft =
    hasOperating && span > 0
      ? (
          ((record.operatingMinRad as number) - mechanicalMin) /
          span
        ) * 100
      : 0;

  const operatingWidth =
    hasOperating && span > 0
      ? (
          ((record.operatingMaxRad as number) -
            (record.operatingMinRad as number)) /
          span
        ) * 100
      : 0;

  const currentLeft =
    record.currentPositionRad !== null && span > 0
      ? (
          (record.currentPositionRad - mechanicalMin) /
          span
        ) * 100
      : null;

  return (
    <div className="joint-limit-range-graphic">
      <div className="joint-limit-scale-row">
        <span>{formatRad(record.mechanicalMinRad)}</span>
        <span>Mechanical range</span>
        <span>{formatRad(record.mechanicalMaxRad)}</span>
      </div>

      <div className="joint-limit-mechanical-track">
        {hasOperating && (
          <div
            className="joint-limit-operating-range"
            style={{
              left: `${Math.max(0, Math.min(100, operatingLeft))}%`,
              width: `${Math.max(0, Math.min(100, operatingWidth))}%`,
            }}
          />
        )}

        {currentLeft !== null && (
          <div
            className="joint-limit-current-marker"
            style={{
              left: `${Math.max(0, Math.min(100, currentLeft))}%`,
            }}
          />
        )}
      </div>

      <div className="joint-limit-scale-row joint-limit-scale-row-bottom">
        <span>{formatRad(record.operatingMinRad)}</span>
        <span>Operating range</span>
        <span>{formatRad(record.operatingMaxRad)}</span>
      </div>
    </div>
  );
}

export function JointLimitsWorkspace() {
  const [search, setSearch] = useState("");
  const [group, setGroup] =
    useState<(typeof GROUPS)[number]>("All Groups");
  const [selectedJointName, setSelectedJointName] =
    useState(JOINTS[0].jointName);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();

    return JOINTS.filter((joint) => {
      const groupMatch =
        group === "All Groups" ||
        joint.group === group;

      const searchMatch =
        query.length === 0 ||
        joint.jointName.toLowerCase().includes(query) ||
        joint.displayName.toLowerCase().includes(query) ||
        joint.group.toLowerCase().includes(query);

      return groupMatch && searchMatch;
    });
  }, [group, search]);

  const selected =
    JOINTS.find(
      (joint) => joint.jointName === selectedJointName,
    ) ?? JOINTS[0];

  const verifiedCount =
    JOINTS.filter((joint) => joint.verified).length;

  const measuredCount =
    JOINTS.filter(
      (joint) =>
        joint.mechanicalMinRad !== null &&
        joint.mechanicalMaxRad !== null,
    ).length;

  const missingCount = JOINTS.length - measuredCount;

  return (
    <section className="joint-limits-workspace">
      <div className="joint-limits-heading">
        <div className="joint-limits-heading-copy">
          <div className="joint-limits-eyebrow-row">
            <span className="calibration-section-kicker">
              JOINT CHARACTERIZATION
            </span>
            <span className="joint-limits-live-chip">
              LIMIT ENVELOPE
            </span>
          </div>

          <h3>Joint Limits</h3>

          <p>
            Mechanical travel, software operating envelope, verification
            state and per-joint calibration readiness for all 23 command
            joints.
          </p>
        </div>

        <div className="joint-limits-mode">
          <span>CALIBRATION DATA SOURCE</span>
          <strong>Runtime file not loaded</strong>
          <small>Read-only engineering view</small>
        </div>
      </div>

      <div className="joint-limits-envelope-strip">
        <div className="joint-limits-envelope-label">
          <span>CALIBRATED ENVELOPE</span>
          <strong>
            Mechanical travel → Operating range → Verified motion
          </strong>
        </div>

        <div className="joint-limits-envelope-rail" aria-hidden="true">
          <span className="joint-limits-envelope-mechanical" />
          <span className="joint-limits-envelope-operating" />
          <span className="joint-limits-envelope-center" />
        </div>

        <div className="joint-limits-envelope-note">
          <span>23 joints</span>
          <strong>Unknown values stay —</strong>
        </div>
      </div>

      <div className="joint-limits-summary-grid">
        <SummaryMetric
          label="MEASURED"
          value={`${measuredCount} / 23`}
          note="Mechanical min + max captured"
        />
        <SummaryMetric
          label="VERIFIED"
          value={`${verifiedCount} / 23`}
          note="Explicitly verified joints"
        />
        <SummaryMetric
          label="MISSING"
          value={String(missingCount)}
          note="Joints requiring limit calibration"
        />
        <SummaryMetric
          label="ACTIVE FILE"
          value="NOT LOADED"
          note="Unknown values remain —"
        />
      </div>

      <div className="joint-limits-toolbar">
        <div>
          <strong>Joint Limit Overview</strong>
          <span>{filtered.length} of 23 command joints</span>
        </div>

        <div className="joint-limits-toolbar-controls">
          <label className="joint-limits-search">
            <span aria-hidden="true">⌕</span>
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search joint..."
              aria-label="Search joints"
            />
          </label>

          <label className="joint-limits-filter">
            <span className="sr-only">Filter by body group</span>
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

      <div className="joint-limits-main-grid">
        <div className="joint-limits-table-shell">
          <div className="joint-limits-table-scroll">
            <table className="joint-limits-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Joint</th>
                  <th>Group</th>
                  <th>Mechanical Min</th>
                  <th>Mechanical Max</th>
                  <th>Operating Min</th>
                  <th>Operating Max</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {filtered.map((joint) => {
                  const selectedRow =
                    joint.jointName === selected.jointName;

                  return (
                    <tr
                      key={joint.jointName}
                      className={
                        selectedRow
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
                          className="joint-limits-joint-button"
                          onClick={() =>
                            setSelectedJointName(joint.jointName)
                          }
                        >
                          <strong>{joint.displayName}</strong>
                          <span>{joint.jointName}</span>
                        </button>
                      </td>

                      <td>{joint.group}</td>
                      <td>{formatRad(joint.mechanicalMinRad)}</td>
                      <td>{formatRad(joint.mechanicalMaxRad)}</td>
                      <td>{formatRad(joint.operatingMinRad)}</td>
                      <td>{formatRad(joint.operatingMaxRad)}</td>

                      <td>
                        <span
                          className={
                            `joint-limit-status ${statusClass(joint.status)}`
                          }
                        >
                          {joint.status.replace("_", " ")}
                        </span>
                      </td>
                    </tr>
                  );
                })}

                {filtered.length === 0 && (
                  <tr>
                    <td
                      colSpan={8}
                      className="joint-limits-empty-row"
                    >
                      No joints match the current search/filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="joint-limits-table-footer">
            <div className="joint-limit-legend">
              <span><i className="not-started" />Not started</span>
              <span><i className="in-progress" />In progress</span>
              <span><i className="validated" />Validated</span>
              <span><i className="verified" />Verified</span>
            </div>

            <span>
              Wrist yaw joints are state-only and excluded.
            </span>
          </div>
        </div>

        <aside className="joint-limit-detail-panel">
          <div className="joint-limit-detail-header">
            <div>
              <span>{selected.group}</span>
              <h4>{selected.displayName}</h4>
              <code>{selected.jointName}</code>
            </div>

            <span
              className={
                `joint-limit-status ${statusClass(selected.status)}`
              }
            >
              {selected.status.replace("_", " ")}
            </span>
          </div>

          <LimitRangeGraphic record={selected} />

          <div className="joint-limit-detail-values">
            <div>
              <span>Mechanical min</span>
              <strong>{formatRad(selected.mechanicalMinRad)}</strong>
              <small>rad</small>
            </div>
            <div>
              <span>Mechanical max</span>
              <strong>{formatRad(selected.mechanicalMaxRad)}</strong>
              <small>rad</small>
            </div>
            <div>
              <span>Operating min</span>
              <strong>{formatRad(selected.operatingMinRad)}</strong>
              <small>rad</small>
            </div>
            <div>
              <span>Operating max</span>
              <strong>{formatRad(selected.operatingMaxRad)}</strong>
              <small>rad</small>
            </div>
          </div>

          <div className="joint-limit-verification">
            <div>
              <span>Minimum verified</span>
              <strong>
                {selected.minimumVerified ? "YES" : "NO"}
              </strong>
            </div>
            <div>
              <span>Maximum verified</span>
              <strong>
                {selected.maximumVerified ? "YES" : "NO"}
              </strong>
            </div>
            <div>
              <span>Validation</span>
              <strong>
                {selected.validationPassed ? "PASS" : "NOT RUN"}
              </strong>
            </div>
            <div>
              <span>Joint verified</span>
              <strong>
                {selected.verified ? "YES" : "NO"}
              </strong>
            </div>
          </div>

          <div className="joint-limit-information">
            <div className="joint-limit-information-title">
              <span>ENGINEERING NOTE</span>
              <strong>Mechanical vs operating range</strong>
            </div>

            <p>
              Mechanical limits represent measured physical travel.
              Operating limits are the reduced software envelope used for
              normal motion. Measurements originate in Joint Calibration;
              this page is the review and qualification surface.
            </p>
          </div>

          <div className="joint-limit-actions">
            <button
              type="button"
              disabled
              title="Enabled after backend calibration persistence is integrated"
            >
              Load active calibration
            </button>

            <button
              type="button"
              disabled
              title="Only verified calibration will be exportable"
            >
              Save verified limits
            </button>
          </div>

          <small className="joint-limit-action-note">
            No backend, ROS 2, CAN, JTC, or ENCOS command is issued by this
            frontend workspace.
          </small>
        </aside>
      </div>
    </section>
  );
}
