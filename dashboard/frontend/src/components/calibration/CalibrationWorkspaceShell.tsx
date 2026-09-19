import {
  useState,
  type ReactNode,
} from "react";

import { JointLimitsWorkspace } from "./JointLimitsWorkspace";

import "../../styles/pages/calibrationWorkspace.css";

import { MotorEncosWorkspace } from "./MotorEncosWorkspace";
import { CalibrationValidationWorkspace } from "./CalibrationValidationWorkspace";
import { CalibrationHistoryWorkspace } from "./CalibrationHistoryWorkspace";
import { CalibrationGuideWorkspace } from "./CalibrationGuideWorkspace";
export type CalibrationWorkspaceTab =
  | "joint-calibration"
  | "guide"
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
  { id: "joint-calibration", label: "Joint Calibration", shortLabel: "Joint" },
    {
      id: "guide",
      label: "Guide",
      shortLabel: "Guide",
    },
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
    useState<CalibrationWorkspaceTab>("joint-calibration");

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
{activeTab === "joint-calibration" && (
          <div className="calibration-legacy-host">
            {children}
          </div>
        )}
        {activeTab === "guide" && (
          <CalibrationGuideWorkspace />
        )}


        {activeTab === "joint-limits" && (
          <JointLimitsWorkspace />
        )}

        {activeTab === "motor-encos" && (
          <MotorEncosWorkspace />
        )}

        {activeTab === "validation" && (
          <CalibrationValidationWorkspace />
        )}

        {activeTab === "history" && (
          <CalibrationHistoryWorkspace />
        )}
      </div>
    </section>
  );
}
