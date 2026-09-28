import type {
  JointState,
  Telemetry,
} from "../../types";


type JointDefinition = {
  joint: string;
  label: string;
  stateOnly?: boolean;
};


const JOINTS: JointDefinition[] = [
  { joint: "neck_pitch_joint", label: "Neck Pitch" },
  { joint: "neck_yaw_joint", label: "Neck Yaw" },
  { joint: "waist_yaw_joint", label: "Waist Yaw" },

  { joint: "right_shoulder_pitch_joint", label: "R Shoulder Pitch" },
  { joint: "right_shoulder_roll_joint", label: "R Shoulder Roll" },
  { joint: "right_shoulder_yaw_joint", label: "R Shoulder Yaw" },
  { joint: "right_elbow_joint", label: "R Elbow" },
  {
    joint: "right_wrist_yaw_joint",
    label: "R Wrist Yaw",
    stateOnly: true,
  },

  { joint: "left_shoulder_pitch_joint", label: "L Shoulder Pitch" },
  { joint: "left_shoulder_roll_joint", label: "L Shoulder Roll" },
  { joint: "left_shoulder_yaw_joint", label: "L Shoulder Yaw" },
  { joint: "left_elbow_joint", label: "L Elbow" },
  {
    joint: "left_wrist_yaw_joint",
    label: "L Wrist Yaw",
    stateOnly: true,
  },

  { joint: "right_hip_roll_joint", label: "R Hip Roll" },
  { joint: "right_hip_yaw_joint", label: "R Hip Yaw" },
  { joint: "right_hip_pitch_joint", label: "R Hip Pitch" },
  { joint: "right_knee_joint", label: "R Knee" },
  { joint: "right_ankle_pitch_joint", label: "R Ankle Pitch" },
  { joint: "right_ankle_roll_joint", label: "R Ankle Roll" },

  { joint: "left_hip_roll_joint", label: "L Hip Roll" },
  { joint: "left_hip_yaw_joint", label: "L Hip Yaw" },
  { joint: "left_hip_pitch_joint", label: "L Hip Pitch" },
  { joint: "left_knee_joint", label: "L Knee" },
  { joint: "left_ankle_pitch_joint", label: "L Ankle Pitch" },
  { joint: "left_ankle_roll_joint", label: "L Ankle Roll" },
];


function normalizeJointName(
  name: string,
): string {
  return name.endsWith("_joint")
    ? name
    : `${name}_joint`;
}


function findJoint(
  joints: JointState[],
  name: string,
): JointState | undefined {

  const exact =
    joints.find(
      joint =>
        joint.name === name
    );

  if (exact) {
    return exact;
  }

  return joints.find(
    joint =>
      normalizeJointName(
        joint.name,
      ) === name
  );
}


function fmt(
  value: number | null | undefined,
  digits = 3,
  signed = false,
): string {

  if (
    value == null ||
    !Number.isFinite(value)
  ) {
    return "—";
  }

  const text =
    value.toFixed(digits);

  if (
    signed &&
    value > 0
  ) {
    return `+${text}`;
  }

  return text;
}


function rowStatus(
  joint: JointState | undefined,
  stateOnly: boolean | undefined,
) {

  if (!joint) {
    return {
      text: "OFFLINE",
      className: "offline",
    };
  }

  if (stateOnly) {
    return {
      text: "STATE",
      className: "state",
    };
  }

  if (
    joint.joint_aux_fresh === false
  ) {
    return {
      text: "STALE",
      className: "stale",
    };
  }

  return {
    text: "LIVE",
    className: "live",
  };
}


export function JointRobotMapPanel({
  t,
}: {
  t: Telemetry;
}) {

  return (
    <section
      className="joint-map-shell"
    >

      <div
        className="joint-map-header"
      >
        <div>
          <div
            className="joint-map-kicker"
          >
            HUMANOID STATE
          </div>

          <h2>
            Joint Status
          </h2>
        </div>

        <div
          className={
            t.connected
              ? "joint-map-system-state online"
              : "joint-map-system-state offline"
          }
        >
          <span />

          {t.connected
            ? "ROS LIVE"
            : "ROS OFFLINE"}
        </div>
      </div>


      <div
        className="joint-map-layout"
      >

        <div
          className="joint-map-robot-pane png-mode"
        >

          <div
            className="joint-map-image-header-spacer"
            aria-hidden="true"
          />

          <div
            className="joint-map-image-body"
          >
            <img
              src="/joint_robot_lines.png"
              alt="Humanoid robot joint connector map"
              className="joint-map-robot-lines-image"
            />
          </div>

          <div
            className="joint-map-robot-caption"
          >
            <strong>
              25
            </strong>

            <span>
              state joints
            </span>

            <i />

            <strong>
              23
            </strong>

            <span>
              command joints
            </span>
          </div>

        </div>


        <div
          className="joint-map-table-pane"
        >

          <div
            className="joint-map-table-head"
          >
            <div>Joint</div>

            <div>
              q
              <small>[rad]</small>
            </div>

            <div>
              q̇
              <small>[rad/s]</small>
            </div>

            <div>
              I
              <small>[A]</small>
            </div>

            <div>
              Tm
              <small>[°C]</small>
            </div>

            <div>
              Tmos
              <small>[°C]</small>
            </div>

            <div>
              Status
            </div>
          </div>


          <div
            className="joint-map-table-body"
          >

            {JOINTS.map(
              definition => {

                const joint =
                  findJoint(
                    t.joints,
                    definition.joint,
                  );


                const status =
                  rowStatus(
                    joint,
                    definition.stateOnly,
                  );


                const motorTemperature =
                  joint?.motor_temperature_c
                  ?? joint?.temperature
                  ?? null;


                const mosTemperature =
                  joint?.mos_temperature_c
                  ?? null;


                return (
                  <div
                    key={
                      definition.joint
                    }
                    className={[
                      "joint-map-row",
                      status.className,
                    ].join(" ")}
                  >

                    <div
                      className="joint-map-name"
                    >
                      <strong>
                        {definition.label}
                      </strong>

                      {definition.stateOnly && (
                        <em>
                          STATE
                        </em>
                      )}
                    </div>


                    <div
                      className="joint-map-value"
                    >
                      {fmt(
                        joint?.q,
                        3,
                        true,
                      )}
                    </div>


                    <div
                      className="joint-map-value"
                    >
                      {fmt(
                        joint?.dq,
                        3,
                        true,
                      )}
                    </div>


                    <div
                      className="joint-map-value"
                    >
                      {fmt(
                        joint?.current_a,
                        3,
                        true,
                      )}
                    </div>


                    <div
                      className="joint-map-value"
                    >
                      {fmt(
                        motorTemperature,
                        1,
                      )}
                    </div>


                    <div
                      className="joint-map-value"
                    >
                      {fmt(
                        mosTemperature,
                        1,
                      )}
                    </div>


                    <div
                      className="joint-map-status-cell"
                    >
                      <span
                        className={[
                          "joint-map-status",
                          status.className,
                        ].join(" ")}
                      >
                        {status.text}
                      </span>
                    </div>

                  </div>
                );
              },
            )}

          </div>

        </div>

      </div>

    </section>
  );
}
