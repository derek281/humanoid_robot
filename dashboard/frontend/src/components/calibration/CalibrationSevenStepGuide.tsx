import {
  useEffect,
  useMemo,
  useState,
} from "react";

import "../../styles/pages/calibrationSevenStepGuide.css";

type GuideStep = {
  number: number;
  shortTitle: string;
  title: string;
  purpose: string;
  prerequisites: string[];
  procedure: string[];
  acceptance: string[];
  stopConditions: string[];
  output: string[];
};

const GUIDE_STEPS: GuideStep[] = [
  {
    number: 1,
    shortTitle: "Mapping",
    title: "Verify Motor Mapping",
    purpose:
      "Identify which physical ENCOS actuator belongs to the selected ROS command joint. This establishes the physical identity of the joint before direction, zero and limits are measured.",
    prerequisites: [
      "The selected joint must be one of the 23 command joints.",
      "The two wrist-yaw state-only joints must not be used as calibration targets.",
      "The physical CAN interface and motor ID must be observed from the real hardware; do not guess them from UI order or CAD position.",
      "No direction sign, zero offset or limit value is implied by a successful mapping.",
    ],
    procedure: [
      "Select the joint directly from the robot image.",
      "Confirm the ROS joint name shown in the Active Joint panel.",
      "Identify the CAN adapter that carries feedback for the physical actuator: can0 or can1.",
      "Identify the ENCOS motor ID associated with the selected physical joint.",
      "Compare the selected ROS joint with the observed actuator feedback and confirm that the mapping is physically correct.",
      "Enter the CAN interface and motor ID into the calibration workflow.",
      "Use VERIFY MOTOR MAPPING only after the physical identity has been confirmed.",
    ],
    acceptance: [
      "Exactly one physical ENCOS actuator is associated with the selected ROS joint.",
      "CAN interface is known.",
      "Motor ID is known.",
      "mapping_verified becomes true only after explicit confirmation.",
    ],
    stopConditions: [
      "More than one actuator appears to match the selected joint.",
      "The observed motor ID is uncertain.",
      "The ankle A/B physical axis cannot yet be mapped confidently to pitch/roll.",
      "Any value would have to be guessed.",
    ],
    output: [
      "can_interface",
      "motor_id",
      "mapping_verified = true",
    ],
  },
  {
    number: 2,
    shortTitle: "Direction",
    title: "Determine Joint Direction",
    purpose:
      "Determine whether positive ROS joint motion corresponds to positive or negative raw motor motion. The result is the direction sign sᵢ ∈ {-1, +1}.",
    prerequisites: [
      "Motor mapping must already be verified.",
      "The selected joint must have enough physical clearance for a very small test movement.",
      "Joint-limit authorization must be healthy before any later physical test motion.",
      "The physical E-stop remains an independent hardware power-cut function and must remain available to the operator.",
    ],
    procedure: [
      "Read q_actual for all 23 command joints.",
      "Copy q_actual into q_target for all 23 command joints.",
      "Change only the selected joint by a small configured test delta Δq.",
      "When physical execution is enabled in a later layer, send the complete 23-joint target through the normal JointTrajectoryController path.",
      "Observe the selected joint encoder response.",
      "Determine whether the measured response has the expected ROS-positive direction.",
      "Record direction_sign as +1 or -1 from the measured response.",
      "Explicitly confirm the direction result before it is saved.",
    ],
    acceptance: [
      "Only the selected joint changes during the direction test.",
      "The other 22 command joints hold their current measured positions.",
      "direction_sign is either +1 or -1.",
      "direction_verified is explicit and is never inferred from a default value.",
    ],
    stopConditions: [
      "The wrong physical joint moves.",
      "More than one joint moves unexpectedly.",
      "The joint approaches a mechanical obstruction.",
      "The encoder response is inconsistent or too small to determine the sign.",
      "The direction would have to be guessed.",
    ],
    output: [
      "observed_delta_rad",
      "direction_sign = -1 or +1",
      "direction_verified = true",
    ],
  },
  {
    number: 3,
    shortTitle: "Zero",
    title: "Capture Mechanical Zero",
    purpose:
      "Establish the mechanical reference position for the selected joint and calculate the zero offset bᵢ that converts raw motor position into calibrated ROS joint position.",
    prerequisites: [
      "Motor mapping must be verified.",
      "Direction must be verified first.",
      "A clear mechanical reference pose must exist for the selected joint.",
      "The operator must know what ROS reference value q_ref corresponds to the physical zero/reference pose.",
    ],
    procedure: [
      "Move or place the physical mechanism at the agreed mechanical reference position.",
      "Confirm that the mechanism is actually at the intended reference and not merely visually close.",
      "Read the raw motor reference position q_motor,ref.",
      "Use the frozen relation bᵢ = q_ref - sᵢ · q_motor,ref.",
      "Review the calculated zero offset before accepting it.",
      "Capture the reference value.",
      "Explicitly verify the zero after checking that ROS-space feedback is consistent with the physical reference.",
    ],
    acceptance: [
      "Direction is already known.",
      "Raw motor reference position is measured, not fabricated.",
      "zero_offset_rad is calculated from the measured reference.",
      "At the reference pose, calibrated q_ROS corresponds to q_ref.",
    ],
    stopConditions: [
      "The mechanical reference pose is ambiguous.",
      "Direction is not yet verified.",
      "The raw encoder position is unstable.",
      "The calculated offset cannot be reconciled with the physical reference.",
    ],
    output: [
      "raw_position_rad",
      "zero_offset_rad",
      "zero_verified = true",
    ],
  },
  {
    number: 4,
    shortTitle: "Min Limit",
    title: "Measure Minimum Limit",
    purpose:
      "Measure the physical minimum travel of the selected joint and define the lower operating limit inside the mechanical boundary.",
    prerequisites: [
      "Motor mapping, direction and zero must be verified.",
      "The physical mechanism must be accessible and observable.",
      "The operator must distinguish the true mechanical boundary from temporary interference such as cables, covers or fixtures.",
    ],
    procedure: [
      "Approach the negative/lower travel direction carefully.",
      "Observe the physical mechanism continuously.",
      "Stop before applying excessive force to a hard stop.",
      "Record the measured mechanical minimum in calibrated ROS coordinates.",
      "Choose an operating minimum inside the mechanical boundary with an engineering margin.",
      "Review the relationship between mechanical minimum and operating minimum.",
      "Explicitly verify the minimum limit only after the measured boundary is credible.",
    ],
    acceptance: [
      "mechanical_min_rad is measured.",
      "operating_min_rad is inside the mechanical range.",
      "The operating limit does not equal a fabricated default such as -π.",
      "minimum_verified is explicit.",
    ],
    stopConditions: [
      "The mechanism binds before the expected boundary.",
      "Cable or structure interference is encountered.",
      "The physical stop cannot be identified confidently.",
      "The measured minimum is inconsistent with the mechanism.",
    ],
    output: [
      "mechanical_min_rad",
      "operating_min_rad",
      "minimum_verified = true",
    ],
  },
  {
    number: 5,
    shortTitle: "Max Limit",
    title: "Measure Maximum Limit",
    purpose:
      "Measure the physical maximum travel of the selected joint and define the upper operating limit inside the mechanical boundary.",
    prerequisites: [
      "Motor mapping, direction and zero must be verified.",
      "Minimum-limit data should already be available so the complete range can be checked.",
      "The mechanism must have clear physical travel in the positive/upper direction.",
    ],
    procedure: [
      "Approach the positive/upper travel direction carefully.",
      "Observe the physical mechanism continuously.",
      "Stop before applying excessive force to a hard stop.",
      "Record the measured mechanical maximum in calibrated ROS coordinates.",
      "Choose an operating maximum inside the mechanical boundary with an engineering margin.",
      "Confirm mechanical_min < operating_min < operating_max < mechanical_max.",
      "Explicitly verify the maximum limit.",
    ],
    acceptance: [
      "mechanical_max_rad is measured.",
      "operating_max_rad is inside the mechanical range.",
      "The complete minimum/maximum ordering is valid.",
      "maximum_verified is explicit.",
    ],
    stopConditions: [
      "The mechanism binds.",
      "A cable, cover or neighboring link becomes the limiting feature unexpectedly.",
      "mechanical_max is not greater than mechanical_min.",
      "operating range would cross a mechanical boundary.",
    ],
    output: [
      "mechanical_max_rad",
      "operating_max_rad",
      "maximum_verified = true",
    ],
  },
  {
    number: 6,
    shortTitle: "Validation",
    title: "Validate the Calibration",
    purpose:
      "Test the combined mapping, direction, zero and limits as one calibration record. Validation checks whether the calibrated ROS-space behavior is consistent and acceptable.",
    prerequisites: [
      "Motor mapping verified.",
      "Direction verified.",
      "Mechanical zero verified.",
      "Minimum limit verified.",
      "Maximum limit verified.",
      "The operating range must be valid and remain inside the mechanical range.",
    ],
    procedure: [
      "Review the complete selected-joint calibration record.",
      "Check the forward transform q_ROS = sᵢ · q_motor + bᵢ.",
      "Check the inverse command transform q_motor,cmd = sᵢ · (q_ROS,cmd - bᵢ).",
      "Test representative positions inside the operating range when physical validation is enabled.",
      "Compare commanded/expected ROS position with measured calibrated feedback.",
      "Record the maximum validation error.",
      "Mark validation PASS only if all required checks satisfy the acceptance criteria.",
    ],
    acceptance: [
      "All prerequisite calibration fields are present and verified.",
      "Mechanical and operating ranges are logically ordered.",
      "Measured behavior is consistent with the calibrated transform.",
      "validation_passed may become true.",
      "Validation PASS does not automatically verify the joint.",
    ],
    stopConditions: [
      "Any prerequisite is missing.",
      "Feedback moves in the wrong direction.",
      "Zero reference is inconsistent.",
      "A commanded point violates the operating range.",
      "Tracking/calibration error exceeds the eventual acceptance tolerance.",
    ],
    output: [
      "validation_passed",
      "max_error_rad",
      "phase = READY_TO_VERIFY when validation succeeds",
    ],
  },
  {
    number: 7,
    shortTitle: "Verification",
    title: "Explicitly Verify the Joint",
    purpose:
      "Perform the final operator qualification of the selected joint. Verification is a deliberate acceptance action and must remain separate from automated validation.",
    prerequisites: [
      "Steps 01–05 must be verified.",
      "Step 06 validation must have passed.",
      "All required measured values must be known.",
      "The operator must review the selected joint record before verification.",
    ],
    procedure: [
      "Review CAN interface and motor ID.",
      "Review direction sign.",
      "Review zero offset.",
      "Review mechanical and operating limits.",
      "Review validation result and maximum error.",
      "Confirm that no required value is UNKNOWN or represented by a placeholder.",
      "Use VERIFY JOINT as the explicit qualification action.",
      "Repeat the complete workflow for every remaining command joint.",
    ],
    acceptance: [
      "verified = true only after explicit operator confirmation.",
      "The selected joint enters VERIFIED state.",
      "Robot-wide verified count increments by one.",
      "Robot calibration is complete only when all 23 command joints are verified.",
    ],
    stopConditions: [
      "Validation has not passed.",
      "Any calibration value is unknown.",
      "Any individual verification flag is false.",
      "The operator has not reviewed the final record.",
    ],
    output: [
      "verified = true",
      "verified_joint_count += 1",
      "calibration_complete = true only at 23 / 23",
    ],
  },
];

function GuideList({
  title,
  items,
  variant = "normal",
}: {
  title: string;
  items: string[];
  variant?: "normal" | "success" | "warning";
}) {
  return (
    <section
      className={
        `calibration-guide-list calibration-guide-list-${variant}`
      }
    >
      <h5>{title}</h5>

      <ol>
        {items.map((item, index) => (
          <li key={`${title}-${index}`}>
            <span>{index + 1}</span>
            <p>{item}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function CalibrationSevenStepGuide() {
  const [open, setOpen] = useState(false);
  const [selectedStep, setSelectedStep] = useState(1);

  const step = useMemo(
    () =>
      GUIDE_STEPS.find(
        (candidate) => candidate.number === selectedStep,
      ) ?? GUIDE_STEPS[0],
    [selectedStep],
  );

  useEffect(() => {
    if (!open) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <>
      <button
        type="button"
        className="calibration-guide-launcher"
        onClick={() => setOpen(true)}
        aria-expanded={open}
        aria-controls="calibration-seven-step-guide"
      >
        <span className="calibration-guide-launcher-icon">?</span>

        <span className="calibration-guide-launcher-copy">
          <strong>Calibration Guide</strong>
          <small>7-step operator procedure</small>
        </span>

        <span className="calibration-guide-launcher-count">
          01–07
        </span>
      </button>

      {open && (
        <div
          className="calibration-guide-overlay"
          role="presentation"
          onMouseDown={(event) => {
            if (event.currentTarget === event.target) {
              setOpen(false);
            }
          }}
        >
          <aside
            id="calibration-seven-step-guide"
            className="calibration-guide-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Seven-step calibration operator guide"
          >
            <header className="calibration-guide-header">
              <div>
                <span className="calibration-guide-eyebrow">
                  OPERATOR GUIDE
                </span>

                <h3>7-Step Joint Calibration</h3>

                <p>
                  Follow the sequence in order. Capturing data is not the
                  same as validation, and validation is not the same as
                  explicit verification.
                </p>
              </div>

              <button
                type="button"
                className="calibration-guide-close"
                onClick={() => setOpen(false)}
                aria-label="Close calibration guide"
              >
                ×
              </button>
            </header>

            <nav
              className="calibration-guide-step-nav"
              aria-label="Calibration guide steps"
            >
              {GUIDE_STEPS.map((item) => (
                <button
                  key={item.number}
                  type="button"
                  className={
                    item.number === selectedStep
                      ? "active"
                      : undefined
                  }
                  onClick={() => setSelectedStep(item.number)}
                >
                  <span>
                    {String(item.number).padStart(2, "0")}
                  </span>
                  <strong>{item.shortTitle}</strong>
                </button>
              ))}
            </nav>

            <div className="calibration-guide-content">
              <section className="calibration-guide-step-heading">
                <div>
                  <span>
                    STEP {String(step.number).padStart(2, "0")} / 07
                  </span>

                  <h4>{step.title}</h4>
                </div>

                <div className="calibration-guide-step-badge">
                  {step.number === 7 ? "FINAL" : "SEQUENTIAL"}
                </div>
              </section>

              <section className="calibration-guide-purpose">
                <span>PURPOSE</span>
                <p>{step.purpose}</p>
              </section>

              <GuideList
                title="Before you start"
                items={step.prerequisites}
              />

              <GuideList
                title="Operator procedure"
                items={step.procedure}
              />

              <GuideList
                title="Acceptance criteria"
                items={step.acceptance}
                variant="success"
              />

              <GuideList
                title="Stop and investigate if"
                items={step.stopConditions}
                variant="warning"
              />

              <section className="calibration-guide-output">
                <h5>Data produced by this step</h5>

                <div>
                  {step.output.map((item) => (
                    <code key={item}>{item}</code>
                  ))}
                </div>
              </section>

              <section className="calibration-guide-contract">
                <span>CALIBRATION CONTRACT</span>

                <div>
                  <strong>23 command joints required</strong>
                  <p>
                    left_wrist_yaw_joint and right_wrist_yaw_joint remain
                    state-only and are never calibration command targets.
                  </p>
                </div>

                <div>
                  <strong>Unknown means unknown</strong>
                  <p>
                    Unmeasured values stay null / UNKNOWN / —. Do not
                    substitute +1, 0 or ±π as convenient defaults.
                  </p>
                </div>

                <div>
                  <strong>Normal control path only</strong>
                  <p>
                    Future physical test motion must use the established
                    23-joint trajectory path. The guide itself sends no
                    backend, ROS, CAN, JTC or ENCOS command.
                  </p>
                </div>
              </section>
            </div>

            <footer className="calibration-guide-footer">
              <button
                type="button"
                disabled={selectedStep === 1}
                onClick={() =>
                  setSelectedStep(
                    (current) => Math.max(1, current - 1),
                  )
                }
              >
                ← Previous
              </button>

              <span>
                {String(selectedStep).padStart(2, "0")} / 07
              </span>

              <button
                type="button"
                disabled={selectedStep === 7}
                onClick={() =>
                  setSelectedStep(
                    (current) => Math.min(7, current + 1),
                  )
                }
              >
                Next →
              </button>
            </footer>
          </aside>
        </div>
      )}
    </>
  );
}
