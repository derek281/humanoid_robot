import {
  useMemo,
  useState,
} from "react";

import "../../styles/pages/calibrationGuideWorkspace.css";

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
      "Identify the exact physical ENCOS actuator that belongs to the selected ROS command joint before any direction, zero or limit calibration is accepted.",
    prerequisites: [
      "Select one of the 23 command joints.",
      "Do not use left_wrist_yaw_joint or right_wrist_yaw_joint as command/calibration targets.",
      "Observe the real CAN interface and ENCOS motor ID; do not infer them from screen order.",
      "Unknown mapping values must remain — until physically confirmed.",
    ],
    procedure: [
      "Select the joint from the robot joint selector.",
      "Confirm the displayed ROS joint name.",
      "Identify whether feedback is received through can0 or can1.",
      "Identify the physical ENCOS motor ID.",
      "Confirm that the observed physical actuator corresponds to the selected ROS joint.",
      "Enter the CAN interface and motor ID.",
      "Use VERIFY MOTOR MAPPING only after the identity is physically confirmed.",
    ],
    acceptance: [
      "Exactly one physical actuator maps to the selected ROS joint.",
      "CAN interface is known.",
      "Motor ID is known.",
      "Mapping verification is an explicit action.",
    ],
    stopConditions: [
      "More than one actuator appears to match.",
      "Motor ID or CAN interface is uncertain.",
      "The ankle physical A/B axis cannot yet be identified reliably as pitch/roll.",
      "Any value would need to be guessed.",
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
      "Determine the sign sᵢ that relates raw motor motion to positive ROS joint motion.",
    prerequisites: [
      "Motor mapping is already verified.",
      "The selected joint has safe physical clearance.",
      "The normal joint-limit authorization path is healthy before later physical execution.",
      "The physical E-stop remains available as the independent power-cut mechanism.",
    ],
    procedure: [
      "Read q_actual for all 23 command joints.",
      "Set q_target = q_actual for all 23 command joints.",
      "Modify only the selected joint by a small test increment Δq.",
      "When physical execution is enabled later, send all 23 targets through the normal JTC trajectory path.",
      "Observe the selected joint encoder response.",
      "Determine whether motor-positive motion corresponds to ROS-positive or ROS-negative motion.",
      "Record direction_sign as +1 or -1.",
      "Explicitly verify the direction result.",
    ],
    acceptance: [
      "Only the selected joint changes during the test.",
      "The other 22 joints hold their current measured positions.",
      "direction_sign is exactly -1 or +1.",
      "The sign is measured, not defaulted.",
    ],
    stopConditions: [
      "The wrong joint moves.",
      "Multiple joints move unexpectedly.",
      "The joint approaches an obstruction.",
      "Encoder response is inconsistent or insufficient to determine the sign.",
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
      "Establish the physical reference pose and calculate the zero offset bᵢ used to convert motor-space position to ROS joint position.",
    prerequisites: [
      "Motor mapping is verified.",
      "Direction is verified.",
      "A repeatable mechanical reference pose exists.",
      "The corresponding ROS reference value q_ref is known.",
    ],
    procedure: [
      "Place the mechanism at the agreed physical reference position.",
      "Confirm the reference mechanically, not only visually.",
      "Read q_motor,ref from the actuator feedback.",
      "Calculate bᵢ = q_ref - sᵢ · q_motor,ref.",
      "Review the calculated offset.",
      "Capture the zero reference.",
      "Verify that calibrated q_ROS matches q_ref at the reference pose.",
    ],
    acceptance: [
      "q_motor,ref is measured.",
      "zero_offset_rad is calculated from measured data.",
      "The calibrated ROS position agrees with the reference pose.",
      "Zero verification is explicit.",
    ],
    stopConditions: [
      "The mechanical reference is ambiguous.",
      "Direction is not verified.",
      "Encoder feedback is unstable.",
      "The calculated offset is inconsistent with the physical reference.",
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
      "Measure the lower physical travel boundary and define a safer operating minimum inside the mechanical range.",
    prerequisites: [
      "Mapping, direction and zero are verified.",
      "The physical mechanism is observable.",
      "Cable, cover and fixture interference can be distinguished from the true joint boundary.",
    ],
    procedure: [
      "Approach the lower/negative travel direction carefully.",
      "Observe the mechanism continuously.",
      "Stop before applying excessive force to a hard stop.",
      "Record the mechanical minimum in calibrated ROS coordinates.",
      "Choose an operating minimum inside the mechanical boundary.",
      "Review the safety margin.",
      "Explicitly verify the minimum limit.",
    ],
    acceptance: [
      "mechanical_min_rad is measured.",
      "operating_min_rad lies inside the mechanical range.",
      "No fabricated -π default is used.",
      "minimum_verified is explicit.",
    ],
    stopConditions: [
      "Binding occurs.",
      "A cable, cover or neighboring link becomes the unexpected limiting feature.",
      "The physical lower boundary cannot be identified confidently.",
      "The measured limit conflicts with the mechanism.",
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
      "Measure the upper physical travel boundary and define a safer operating maximum inside the mechanical range.",
    prerequisites: [
      "Mapping, direction and zero are verified.",
      "Minimum-limit data is available.",
      "The mechanism has clear travel toward the positive/upper direction.",
    ],
    procedure: [
      "Approach the upper/positive travel direction carefully.",
      "Observe the mechanism continuously.",
      "Stop before excessive force is applied to a hard stop.",
      "Record the mechanical maximum in calibrated ROS coordinates.",
      "Choose an operating maximum inside the mechanical boundary.",
      "Confirm mechanical_min < operating_min < operating_max < mechanical_max.",
      "Explicitly verify the maximum limit.",
    ],
    acceptance: [
      "mechanical_max_rad is measured.",
      "operating_max_rad lies inside the mechanical range.",
      "The complete range ordering is valid.",
      "maximum_verified is explicit.",
    ],
    stopConditions: [
      "Binding occurs.",
      "Unexpected structural or cable interference occurs.",
      "mechanical_max is not greater than mechanical_min.",
      "The operating range would cross a mechanical boundary.",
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
      "Check the complete mapping, direction, zero and limit record as one calibrated joint model before final operator verification.",
    prerequisites: [
      "Mapping is verified.",
      "Direction is verified.",
      "Mechanical zero is verified.",
      "Minimum limit is verified.",
      "Maximum limit is verified.",
      "Operating range remains inside the measured mechanical range.",
    ],
    procedure: [
      "Review the complete calibration record.",
      "Check q_ROS = sᵢ · q_motor + bᵢ.",
      "Check q_motor,cmd = sᵢ · (q_ROS,cmd - bᵢ).",
      "When physical validation is enabled later, test representative positions inside the operating range.",
      "Compare expected ROS position against calibrated measured feedback.",
      "Record maximum validation error.",
      "Set validation PASS only when all acceptance checks succeed.",
    ],
    acceptance: [
      "All prerequisite fields are present and verified.",
      "Mechanical and operating ranges are logically ordered.",
      "Measured behavior is consistent with the transform.",
      "validation_passed may become true.",
      "Validation PASS does not verify the joint automatically.",
    ],
    stopConditions: [
      "Any prerequisite is missing.",
      "Feedback moves in the wrong direction.",
      "Zero reference is inconsistent.",
      "A test target leaves the operating range.",
      "Calibration error exceeds the eventual acceptance threshold.",
    ],
    output: [
      "validation_passed",
      "max_error_rad",
      "phase = READY_TO_VERIFY",
    ],
  },
  {
    number: 7,
    shortTitle: "Verification",
    title: "Explicitly Verify the Joint",
    purpose:
      "Perform the final deliberate operator acceptance of the selected joint after validation has passed.",
    prerequisites: [
      "Steps 01–05 are verified.",
      "Step 06 validation has passed.",
      "No required calibration value is UNKNOWN.",
      "The operator has reviewed the final record.",
    ],
    procedure: [
      "Review CAN interface and motor ID.",
      "Review direction sign.",
      "Review zero offset.",
      "Review mechanical and operating limits.",
      "Review validation result and maximum error.",
      "Confirm that no required field contains a placeholder.",
      "Use VERIFY JOINT as the explicit qualification action.",
      "Repeat the complete workflow for every remaining command joint.",
    ],
    acceptance: [
      "verified becomes true only after explicit operator confirmation.",
      "The selected joint enters VERIFIED state.",
      "The robot-wide verified count increments by one.",
      "Robot calibration completes only at 23 / 23 verified command joints.",
    ],
    stopConditions: [
      "Validation has not passed.",
      "Any required calibration value is unknown.",
      "Any prerequisite verification flag is false.",
      "The final calibration record has not been reviewed.",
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
  tone = "normal",
}: {
  title: string;
  items: string[];
  tone?: "normal" | "success" | "warning";
}) {
  return (
    <section
      className={
        `calibration-guide-workspace-list calibration-guide-workspace-list-${tone}`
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

export function CalibrationGuideWorkspace() {
  const [selectedStep, setSelectedStep] = useState(1);

  const step = useMemo(
    () =>
      GUIDE_STEPS.find(
        (candidate) => candidate.number === selectedStep,
      ) ?? GUIDE_STEPS[0],
    [selectedStep],
  );

  return (
    <section className="calibration-guide-workspace">
      <header className="calibration-guide-workspace-heading">
        <div>
          <span className="calibration-guide-workspace-eyebrow">
            OPERATOR GUIDE
          </span>

          <h3>7-Step Calibration Guide</h3>

          <p>
            Use this permanent guide while commissioning each command joint.
            Follow the steps sequentially and do not replace unknown physical
            measurements with convenient defaults.
          </p>
        </div>

        <div className="calibration-guide-workspace-state">
          <span>GUIDE MODE</span>
          <strong>READ ONLY</strong>
          <small>No motor output from this page</small>
        </div>
      </header>

      <nav
        className="calibration-guide-workspace-nav"
        aria-label="Seven calibration guide steps"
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

      <div className="calibration-guide-workspace-main">
        <section className="calibration-guide-workspace-content">
          <div className="calibration-guide-workspace-step-heading">
            <div>
              <span>
                STEP {String(step.number).padStart(2, "0")} / 07
              </span>
              <h4>{step.title}</h4>
            </div>

            <span className="calibration-guide-workspace-step-state">
              {step.number === 7 ? "FINAL" : "SEQUENTIAL"}
            </span>
          </div>

          <section className="calibration-guide-workspace-purpose">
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
            tone="success"
          />

          <GuideList
            title="Stop and investigate if"
            items={step.stopConditions}
            tone="warning"
          />

          <section className="calibration-guide-workspace-output">
            <h5>Data produced by this step</h5>

            <div>
              {step.output.map((item) => (
                <code key={item}>{item}</code>
              ))}
            </div>
          </section>
        </section>

        <aside className="calibration-guide-workspace-contract">
          <div className="calibration-guide-workspace-contract-heading">
            <span>CALIBRATION CONTRACT</span>
            <strong>Always applicable</strong>
          </div>

          <div>
            <span>COMMAND JOINTS</span>
            <strong>23 required</strong>
            <p>
              Whole-robot calibration is complete only when all 23 command
              joints are explicitly verified.
            </p>
          </div>

          <div>
            <span>STATE-ONLY</span>
            <strong>2 wrist yaw joints</strong>
            <p>
              left_wrist_yaw_joint and right_wrist_yaw_joint are never
              calibration command targets.
            </p>
          </div>

          <div>
            <span>UNKNOWN VALUES</span>
            <strong>null / UNKNOWN / —</strong>
            <p>
              Do not invent +1, 0, ±π, CAN IDs or motor IDs when physical
              calibration has not established them.
            </p>
          </div>

          <div>
            <span>CONTROL PATH</span>
            <strong>23-joint JTC</strong>
            <p>
              Future physical test motion must use the established trajectory
              path. Calibration must not create a direct CAN bypass.
            </p>
          </div>

          <div>
            <span>QUALIFICATION</span>
            <strong>Validation ≠ verification</strong>
            <p>
              Passing validation does not automatically verify a joint.
              Verification remains an explicit operator action.
            </p>
          </div>
        </aside>
      </div>

      <footer className="calibration-guide-workspace-footer">
        <button
          type="button"
          disabled={selectedStep === 1}
          onClick={() =>
            setSelectedStep(
              (current) => Math.max(1, current - 1),
            )
          }
        >
          ← Previous step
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
          Next step →
        </button>
      </footer>
    </section>
  );
}
