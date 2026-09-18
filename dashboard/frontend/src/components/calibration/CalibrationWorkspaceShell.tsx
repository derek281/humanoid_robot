import {
  useState,
  type ReactNode,
} from "react";

import "../../styles/pages/calibrationWorkspace.css";

export type CalibrationWorkspaceTab =
  | "overview"
  | "joint-calibration"
  | "joint-limits"
  | "motor-encos"
  | "validation"
  | "history";

type CalibrationWorkspaceShellProps = {
  children: ReactNode;
  commandJointCount?: number;
  verifiedJointCount?: number;
};

type TabDefinition = {
  id: CalibrationWorkspaceTab;
  label: string;
  shortLabel: string;
};

const tabs: TabDefinition[] = [
  { id: "overview", label: "Overview", shortLabel: "Overview" },
  { id: "joint-calibration", label: "Joint Calibration", shortLabel: "Joint" },
  { id: "joint-limits", label: "Joint Limits", shortLabel: "Limits" },
  { id: "motor-encos", label: "Motor / ENCOS", shortLabel: "ENCOS" },
  { id: "validation", label: "Validation", shortLabel: "Validate" },
  { id: "history", label: "History", shortLabel: "History" },
];

function CalibrationStatusMetric({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div className="calibration-status-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function CalibrationProgressMetric({
  label,
  completed,
  total,
}: {
  label: string;
  completed: number;
  total: number;
}) {
  const ratio =
    total > 0
      ? Math.min(100, Math.max(0, (completed / total) * 100))
      : 0;

  return (
    <div className="calibration-status-progress">
      <span>{label}</span>
      <div
        className="calibration-status-progress-track"
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={completed}
      >
        <div
          className="calibration-status-progress-value"
          style={{ width: `${ratio}%` }}
        />
      </div>
    </div>
  );
}

function CalibrationGroupProgress({
  label,
  completed,
  total,
  totalStyle = false,
}: {
  label: string;
  completed: number;
  total: number;
  totalStyle?: boolean;
}) {
  const ratio =
    total > 0
      ? Math.min(100, Math.max(0, (completed / total) * 100))
      : 0;

  return (
    <article
      className={
        totalStyle
          ? "calibration-group-card total"
          : "calibration-group-card"
      }
    >
      <span>{label}</span>
      <div
        className="calibration-group-progress-track"
        role="progressbar"
        aria-label={`${label} calibration progress`}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={completed}
      >
        <div
          className="calibration-group-progress-value"
          style={{ width: `${ratio}%` }}
        />
      </div>
      <small>Calibration progress</small>
    </article>
  );
}

function CalibrationOverviewShell({
  commandJointCount,
  verifiedJointCount,
}: {
  commandJointCount: number;
  verifiedJointCount: number;
}) {
  const progress =
    commandJointCount > 0
      ? Math.min(100, Math.max(0, (verifiedJointCount / commandJointCount) * 100))
      : 0;

  return (
    <div className="calibration-overview-shell">
      <section className="calibration-overview-hero">
        <div className="calibration-overview-copy">
          <span className="calibration-section-kicker">
            ROBOT CALIBRATION
          </span>

          <h3>Humanoid calibration status</h3>

          <p>
            Motor mapping, joint direction, mechanical zero, position limits
            and validation are managed from this Dashboard workspace.
          </p>

          <div className="calibration-progress-summary">
            <div className="calibration-progress-heading">
              <span>Verified joints</span>
              <strong>{verifiedJointCount} / {commandJointCount}</strong>
            </div>

            <div
              className="calibration-progress-track"
              aria-label="Calibration progress"
            >
              <div
                className="calibration-progress-value"
                style={{ width: `${progress}%` }}
              />
            </div>

            <small>
              Whole-robot calibration remains unqualified until every required
              command joint has completed the verification workflow.
            </small>
          </div>
        </div>

        <div
          className="calibration-overview-robot"
          aria-label="Humanoid calibration overview"
        >
          <div className="calibration-robot-halo" />
          <img src="/robot1.png" alt="Humanoid robot calibration overview" />
          <span className="calibration-robot-label">ROBOT-01</span>
        </div>
      </section>

      <section className="calibration-group-grid">
        <CalibrationGroupProgress label="LEFT LEG" completed={0} total={6} />
        <CalibrationGroupProgress label="RIGHT LEG" completed={0} total={6} />
        <CalibrationGroupProgress label="ARMS" completed={0} total={6} />
        <CalibrationGroupProgress label="NECK" completed={0} total={2} />
        <CalibrationGroupProgress label="WAIST" completed={0} total={1} />
        <CalibrationGroupProgress
          label="TOTAL"
          completed={verifiedJointCount}
          total={commandJointCount}
          totalStyle
        />
      </section>
    </div>
  );
}

function CalibrationPlaceholder({
  eyebrow,
  title,
  description,
  nextSection,
}: {
  eyebrow: string;
  title: string;
  description: string;
  nextSection: string;
}) {
  return (
    <section className="calibration-placeholder">
      <div className="calibration-placeholder-icon">+</div>
      <div>
        <span className="calibration-section-kicker">{eyebrow}</span>
        <h3>{title}</h3>
        <p>{description}</p>
        <small>Implementation: {nextSection}</small>
      </div>
    </section>
  );
}

export function CalibrationWorkspaceShell({
  children,
  commandJointCount = 23,
  verifiedJointCount = 0,
}: CalibrationWorkspaceShellProps) {
  const [activeTab, setActiveTab] =
    useState<CalibrationWorkspaceTab>("overview");

  return (
    <section className="calibration-workspace">
      <header className="calibration-workspace-header">
        <div className="calibration-title-block">
          <span className="calibration-page-kicker">HUMANOID COMMISSIONING</span>
          <div className="calibration-title-line">
            <h2>Calibration</h2>
            <span className="calibration-version">MOTOR / JOINT</span>
          </div>
          <p>
            Dashboard-managed calibration, characterization and qualification
            for the humanoid joint system.
          </p>
        </div>

        <div className="calibration-status-strip">
          <CalibrationStatusMetric
            label="COMMAND JOINTS"
            value={String(commandJointCount)}
          />
          <CalibrationProgressMetric
            label="CALIBRATION"
            completed={verifiedJointCount}
            total={commandJointCount}
          />
          <CalibrationStatusMetric
            label="STATE"
            value={
              verifiedJointCount === commandJointCount
                ? "QUALIFIED"
                : "NOT QUALIFIED"
            }
          />
        </div>
      </header>

      <nav
        className="calibration-subnav"
        role="tablist"
        aria-label="Calibration workspace"
      >
        {tabs.map((tab) => {
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              className={
                active
                  ? "calibration-subnav-button active"
                  : "calibration-subnav-button"
              }
              onClick={() => setActiveTab(tab.id)}
            >
              <span className="calibration-tab-long">{tab.label}</span>
              <span className="calibration-tab-short">{tab.shortLabel}</span>
            </button>
          );
        })}
      </nav>

      <div className="calibration-workspace-body" role="tabpanel">
        {activeTab === "overview" && (
          <CalibrationOverviewShell
            commandJointCount={commandJointCount}
            verifiedJointCount={verifiedJointCount}
          />
        )}

        {activeTab === "joint-calibration" && (
          <div className="calibration-legacy-host">
            <div className="calibration-tab-heading">
              <div>
                <span className="calibration-section-kicker">JOINT WORKSPACE</span>
                <h3>Joint Calibration</h3>
              </div>
              <span className="calibration-current-note">
                Existing calibration controls preserved
              </span>
            </div>
            {children}
          </div>
        )}

        {activeTab === "joint-limits" && (
          <CalibrationPlaceholder
            eyebrow="JOINT CHARACTERIZATION"
            title="Joint Limits"
            description="Review measured mechanical limits and operating ranges for all 23 command joints."
            nextSection="Layer 09-08.13"
          />
        )}

        {activeTab === "motor-encos" && (
          <CalibrationPlaceholder
            eyebrow="HARDWARE"
            title="Motor / ENCOS"
            description="ENCOS motor mapping, CAN interface, identifiers and raw actuator telemetry will be displayed here."
            nextSection="Layer 09-08.14"
          />
        )}

        {activeTab === "validation" && (
          <CalibrationPlaceholder
            eyebrow="QUALIFICATION"
            title="Calibration Validation"
            description="Per-joint and whole-robot calibration qualification will be performed from this workspace."
            nextSection="Layer 09-08.15"
          />
        )}

        {activeTab === "history" && (
          <CalibrationPlaceholder
            eyebrow="AUDIT"
            title="Calibration History"
            description="Calibration measurements, revisions, verification events and qualification records will be retained here."
            nextSection="Layer 09-08.16"
          />
        )}
      </div>
    </section>
  );
}
