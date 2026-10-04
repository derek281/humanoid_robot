import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { ReactNode } from 'react';

import { api } from '../api';
import type {
  PoseStabilityPreview,
  PoseStabilityPreviewResult,
} from '../api';
import { MujocoLauncher } from '../components/MujocoLauncher';
import {
  MARGIN_STATUS_STYLE,
  PoseMarginChart,
  marginStatus,
} from '../components/PoseMarginChart';
import { SupportPolygonPanel } from '../components/PoseStabilityPreview';

import type {
  ActionStep,
  JointCommand,
  MotionAction,
  Pose,
  Telemetry,
} from '../types';


const Card = ({
  title,
  children,
}: {
  title?: string;
  children: ReactNode;
}) => (
  <section className="card">
    {title && (
      <div className="card-header">
        <div className="card-title-row">
          <span className="card-accent" />
          <h3 className="card-title">
            {title}
          </h3>
        </div>
      </div>
    )}

    <div className="card-content">
      {children}
    </div>
  </section>
);


function formatFixed5(
  value: number,
): string {
  return Number.isFinite(
    value,
  )
    ? value.toFixed(
        5,
      )
    : '0.00000';
}


function Fixed5NumberInput({
  value,
  onValueChange,
  min,
  max,
  style,
}: {
  value: number;
  onValueChange: (value: number) => void;
  min?: number;
  max?: number;
  style?: React.CSSProperties;
}) {
  const [
    text,
    setText,
  ] = useState(
    formatFixed5(
      value,
    ),
  );


  const [
    editing,
    setEditing,
  ] = useState(
    false,
  );


  useEffect(
    () => {

      if (!editing) {

        setText(
          formatFixed5(
            value,
          ),
        );
      }

    },
    [
      value,
      editing,
    ],
  );


  const commit = () => {

    const parsed =
      Number(
        text,
      );


    if (
      !Number.isFinite(
        parsed,
      )
    ) {

      setText(
        formatFixed5(
          value,
        ),
      );

      return;
    }


    let next =
      parsed;


    if (
      min !== undefined
      &&
      next < min
    ) {

      next = min;
    }


    if (
      max !== undefined
      &&
      next > max
    ) {

      next = max;
    }


    onValueChange(
      next,
    );


    setText(
      formatFixed5(
        next,
      ),
    );
  };


  return (
    <input
      type="text"
      inputMode="decimal"
      value={
        text
      }
      onFocus={() =>
        setEditing(
          true,
        )
      }
      onChange={
        event =>
          setText(
            event.target.value,
          )
      }
      onBlur={() => {

        commit();

        setEditing(
          false,
        );
      }}
      onKeyDown={
        event => {

          if (
            event.key
            ===
            'Enter'
          ) {

            event.currentTarget.blur();
          }


          if (
            event.key
            ===
            'Escape'
          ) {

            setText(
              formatFixed5(
                value,
              ),
            );

            event.currentTarget.blur();
          }
        }
      }
      style={
        style
      }
    />
  );
}


function fixed5(
  value: number,
): string {
  return Number.isFinite(value)
    ? value.toFixed(5)
    : '0.00000';
}


function Fixed5Input({
  value,
  onValueChange,
  width = 110,
  color,
  min,
  max,
}: {
  value: number;
  onValueChange: (value: number) => void;
  width?: number;
  color?: string;
  min?: number;
  max?: number;
}) {
  const [
    localValue,
    setLocalValue,
  ] = useState(
    fixed5(value),
  );


  useEffect(
    () => {
      setLocalValue(
        fixed5(value),
      );
    },
    [
      value,
    ],
  );


  const commit = () => {

    const parsed =
      Number(
        localValue,
      );


    if (
      !Number.isFinite(
        parsed,
      )
    ) {

      setLocalValue(
        fixed5(
          value,
        ),
      );

      return;
    }


    let next =
      parsed;


    /*
      Clamp the entered joint position to the closest
      allowed static Layer 05-03 joint limit.

      Examples:

          below minimum -> minimum
          above maximum -> maximum
          inside range  -> unchanged
    */

    if (
      min !== undefined
      &&
      next < min
    ) {

      next =
        min;
    }


    if (
      max !== undefined
      &&
      next > max
    ) {

      next =
        max;
    }


    onValueChange(
      next,
    );


    setLocalValue(
      fixed5(
        next,
      ),
    );
  };


  return (
    <input
      type="text"
      inputMode="decimal"
      value={
        localValue
      }
      onChange={
        event =>
          setLocalValue(
            event.target.value,
          )
      }
      onBlur={
        commit
      }
      onKeyDown={
        event => {

          if (
            event.key === 'Enter'
          ) {
            event.currentTarget.blur();
          }

          if (
            event.key === 'Escape'
          ) {

            setLocalValue(
              fixed5(value),
            );

            event.currentTarget.blur();
          }
        }
      }
      style={{
        width,
        textAlign:
          'right',
        color,
      }}
    />
  );
}


const POSITION_COMMAND_JOINTS = [
  'left_hip_pitch_joint',
  'left_hip_roll_joint',
  'left_hip_yaw_joint',
  'left_knee_joint',
  'left_ankle_pitch_joint',
  'left_ankle_roll_joint',

  'right_hip_pitch_joint',
  'right_hip_roll_joint',
  'right_hip_yaw_joint',
  'right_knee_joint',
  'right_ankle_pitch_joint',
  'right_ankle_roll_joint',

  'waist_yaw_joint',

  'neck_yaw_joint',
  'neck_pitch_joint',

  'right_shoulder_pitch_joint',
  'right_shoulder_roll_joint',
  'right_shoulder_yaw_joint',
  'right_elbow_joint',

  'left_shoulder_pitch_joint',
  'left_shoulder_roll_joint',
  'left_shoulder_yaw_joint',
  'left_elbow_joint',
] as const;


const POSITION_COMMAND_JOINT_COUNT =
  POSITION_COMMAND_JOINTS.length;

const POSITION_LIMITS_RAD: Record<
  string,
  readonly [number, number]
> = {
  left_hip_pitch_joint: [-2.094395, 1.0],
  left_hip_roll_joint: [-0.785398, 0.785398],
  left_hip_yaw_joint: [-0.785398, 0.785398],
  left_knee_joint: [0.0, 1.5],
  left_ankle_pitch_joint: [-0.35, 0.35],
  left_ankle_roll_joint: [-0.1, 0.1],

  right_hip_pitch_joint: [-1.0, 2.094395],
  right_hip_roll_joint: [-0.785398, 0.785398],
  right_hip_yaw_joint: [-0.785398, 0.785398],
  right_knee_joint: [-1.5, 0.0],
  right_ankle_pitch_joint: [-0.35, 0.35],
  right_ankle_roll_joint: [-0.1, 0.1],

  waist_yaw_joint: [-1.570796, 1.570796],

  neck_yaw_joint: [-1.570796, 1.570796],
  neck_pitch_joint: [-0.785398, 0.785398],

  right_shoulder_pitch_joint: [-0.872665, 3.141593],
  right_shoulder_roll_joint: [0.0, 1.570796],
  right_shoulder_yaw_joint: [-1.570796, 1.570796],
  right_elbow_joint: [-2.443461, 0.0],

  left_shoulder_pitch_joint: [-3.141593, 0.872665],
  left_shoulder_roll_joint: [-1.570796, 0.0],
  left_shoulder_yaw_joint: [-1.570796, 1.570796],
  left_elbow_joint: [0.0, 2.443461],
};

function isJointPositionOutOfRange(
  jointName: string,
  position: number,
): boolean {
  const limit =
    POSITION_LIMITS_RAD[
      jointName
    ];

  if (!limit) {
    return false;
  }

  const [
    min,
    max,
  ] = limit;

  return (
    position < min
    ||
    position > max
  );
}

const DEFAULT_PROTECTED_ACTION_ORDER = [
  'Walk forward',
  'Walk Backward',
  'Turn Left',
  'Turn Right',
] as const;


const DEFAULT_PROTECTED_ACTION_NAMES =
  new Set<string>(
    DEFAULT_PROTECTED_ACTION_ORDER,
  );


function isProtectedDefaultAction(
  actionName: string | null | undefined,
): boolean {
  if (!actionName) {
    return false;
  }

  return DEFAULT_PROTECTED_ACTION_NAMES.has(
    actionName.trim(),
  );
}


const DEFAULT_POSITION_TRANSITION_SEC = 1.0;


function normalizePositionJointName(
  name: string,
) {
  return name.endsWith('_joint')
    ? name
    : `${name}_joint`;
}


function telemetryJointForCommand(
  t: Telemetry,
  commandName: string,
) {
  const withoutSuffix =
    commandName.replace(
      /_joint$/,
      '',
    );

  return t.joints.find(
    joint =>
      joint.name === commandName
      ||
      joint.name === withoutSuffix,
  );
}


function normalizePoseForPositionControl(
  pose: Pose,
  t: Telemetry,
): Pose {
  const byName = new Map(
    pose.joints.map(
      joint => [
        normalizePositionJointName(
          joint.joint_name,
        ),
        joint,
      ],
    ),
  );

  return {
    ...structuredClone(pose),

    joints:
      POSITION_COMMAND_JOINTS.map(
        jointName => {
          const existing =
            byName.get(
              jointName,
            );

          const measured =
            telemetryJointForCommand(
              t,
              jointName,
            );

          return {
            joint_name:
              jointName,

            position:
              existing?.position
              ??
              measured?.q
              ??
              0,

            /*
             * These fields remain in the persisted Pose schema
             * for backward compatibility.
             *
             * They are NOT active Position Control inputs.
             */
            velocity:
              null,

            kp:
              null,

            kd:
              null,

            tau_ff:
              0,
          };
        },
      ),
  };
}


function positionPoseFromMeasuredState(
  t: Telemetry,
) {
  return POSITION_COMMAND_JOINTS.map(
    jointName => {
      const measured =
        telemetryJointForCommand(
          t,
          jointName,
        );

      return {
        joint_name:
          jointName,

        position:
          measured?.q
          ??
          0,

        velocity:
          null,

        kp:
          null,

        kd:
          null,

        tau_ff:
          0,
      };
    },
  );
}


function previewPositionPose(
  joints: JointCommand[],
) {
  /*
   * Current browser MuJoCo preview still uses the historical
   * unsuffixed joint naming convention.
   *
   * This conversion is preview-only.
   * The saved Layer 05-03 command contract keeps full *_joint names.
   */
  return joints.map(
    joint => ({
      ...joint,

      joint_name:
        joint.joint_name.replace(
          /_joint$/,
          '',
        ),
    }),
  );
}


function isPositionActionTerminalStage(
  stage:
    string
    |
    null
    |
    undefined,
): boolean {
  return (
    stage === 'SUCCEEDED'
    ||
    stage === 'FAILED'
    ||
    stage === 'ABORTED'
    ||
    stage === 'REJECTED'
    ||
    stage === 'CANCELED'
  );
}


// Walk-pose validation acceptance threshold; the backend reports the same.
const DEFAULT_MINIMUM_COM_MARGIN_M = 0.010;

// Stability predictions kept per joint-value set before the cache resets.
const STABILITY_CACHE_LIMIT = 500;


/*
  Cache key of a pose: its joint values, so identical values share one
  prediction and any edit makes a new one.
*/
function poseStabilityKey(
  pose: Pose,
): string {

  return JSON.stringify(
    pose.joints.map(
      joint => [
        joint.joint_name,
        joint.position,
      ],
    ),
  );
}


function stabilityRequest(
  key: string,
) {

  const joints =
    JSON.parse(
      key,
    ) as [string, number][];

  return {
    joint_names:
      joints.map(
        ([name]) => name,
      ),
    positions:
      joints.map(
        ([, position]) => position,
      ),
  };
}


/*
  Readable message from a failed api request.

  request() throws "<status> <body>", where the body is the dashboard
  error envelope {"ok": false, "error": {"message": ...}}.
*/
function apiErrorMessage(
  error: unknown,
): string {

  const raw =
    error instanceof Error
      ? error.message
      : String(error);

  try {

    const parsed =
      JSON.parse(
        raw.replace(
          /^\d{3}\s+/,
          '',
        ),
      );

    const message =
      parsed?.error?.message
      ??
      parsed?.detail;

    if (
      typeof message === 'string'
      &&
      message
    ) {
      return message;
    }
  }
  catch {
    // Not a JSON error body.
  }

  return raw;
}


/*
  True when the editor shows anything that would execute differently
  from the saved Action: step order, pose, duration, or any joint
  position of a pose used by the Action.

  Run executes the SAVED Action from the database, so it must not be
  offered while the editor differs from it.
*/
function hasUnsavedActionChanges(
  draft: MotionAction | undefined,
  saved: MotionAction | undefined,
  poseDrafts: Record<number, Pose>,
  savedPoses: Pose[],
): boolean {
  if (
    !draft
    ||
    !saved
    ||
    draft.id !== saved.id
  ) {
    return false;
  }

  if (
    draft.steps.length
    !==
    saved.steps.length
  ) {
    return true;
  }

  const stepsDiffer =
    draft.steps.some(
      (
        step,
        index,
      ) =>
        step.pose_id
        !==
        saved.steps[index].pose_id
        ||
        step.duration
        !==
        saved.steps[index].duration,
    );

  if (stepsDiffer) {
    return true;
  }

  return draft.steps.some(
    step => {
      const draftPose =
        poseDrafts[
          step.pose_id
        ];

      const savedPose =
        savedPoses.find(
          pose =>
            pose.id
            ===
            step.pose_id,
        );

      if (
        !draftPose
        ||
        !savedPose
      ) {
        return true;
      }

      const savedPositions =
        new Map(
          savedPose.joints.map(
            joint => [
              normalizePositionJointName(
                joint.joint_name,
              ),
              joint.position,
            ],
          ),
        );

      // A joint missing from the saved Pose is filled in the editor
      // from live telemetry, so the saved Pose still differs.
      return draftPose.joints.some(
        joint =>
          savedPositions.get(
            joint.joint_name,
          )
          !==
          joint.position,
      );
    },
  );
}


function formatJointLimit(
  value: number,
): string {
  return Number.isFinite(
    value,
  )
    ? value.toFixed(
        5,
      )
    : '—';
}


/*
  Static COM margin printed in a pose column header, so every value in
  the margin chart is also readable without hovering.
*/
function ColumnMarginLabel({
  result,
  minimumMarginM,
}: {
  result: PoseStabilityPreviewResult | null;
  minimumMarginM: number;
}) {

  const margin =
    result?.ok
      ? result.com_margin_m
      : null;

  const status =
    marginStatus(
      margin,
      minimumMarginM,
    );

  return (
    <div
      title={
        result && !result.ok
          ? result.error
          : `Static COM stability margin · ${MARGIN_STATUS_STYLE[status].label}`
      }
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 5,
        fontSize: 12,
        marginBottom: 5,
      }}
    >
      <span
        aria-hidden="true"
        style={{
          width: 8,
          height: 8,
          borderRadius: '50%',
          background: MARGIN_STATUS_STYLE[status].color,
          flex: 'none',
        }}
      />
      {margin === null
        ? 'margin —'
        : `${MARGIN_STATUS_STYLE[status].symbol} ${(margin * 1000).toFixed(1)} mm`}
    </div>
  );
}


export function MotionsTab({
  t,
  poses,
  actions,
  refresh,
  log,
  preview,
  onPreview,
}: {
  t: Telemetry;
  poses: Pose[];
  actions: MotionAction[];
  refresh: () => Promise<void>;
  log: (s: string) => void;
  preview?: JointCommand[];
  onPreview: (j?: JointCommand[]) => void;
}) {
  return (
    <PositionActionWorkspace
      t={t}
      poses={poses}
      actions={actions}
      refresh={refresh}
      log={log}
      preview={preview}
      onPreview={onPreview}
    />
  );
}


function PositionActionWorkspace({
  t,
  poses,
  actions,
  refresh,
  log,
  preview,
  onPreview,
}: {
  t: Telemetry;
  poses: Pose[];
  actions: MotionAction[];
  refresh: () => Promise<void>;
  log: (s: string) => void;
  preview?: JointCommand[];
  onPreview: (j?: JointCommand[]) => void;
}) {
  const [
    activeActionRequestId,
    setActiveActionRequestId,
  ] = useState<string | null>(null);


  const [
    actionExecutionRunning,
    setActionExecutionRunning,
  ] = useState(false);


  const [
    actionExecutionStage,
    setActionExecutionStage,
  ] = useState<string>('READY');


  const [
    actionExecutionStepIndex,
    setActionExecutionStepIndex,
  ] = useState(0);


  const [
    actionExecutionStepCount,
    setActionExecutionStepCount,
  ] = useState(0);


  const [
    actionExecutionPoseName,
    setActionExecutionPoseName,
  ] = useState<string | null>(null);


  const [
    actionExecutionReason,
    setActionExecutionReason,
  ] = useState<string | null>(null);


  const [poseExecution, setPoseExecution] = useState<{
    requestId: string; name: string; stage: string; reason: string;
  } | null>(null);
  const [poseGateReason, setPoseGateReason] = useState('Checking pose execution connection…');
  const poseSubmitGuard = useRef(false);
  const poseBusy = !!poseExecution && ['SUBMITTING', 'SUBMITTED', 'VALIDATED', 'GOAL_ACCEPTED', 'RUNNING'].includes(poseExecution.stage);

  useEffect(() => {
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const snapshot = await api.positionExecutionState(poseExecution?.requestId);
        if (disposed) return;
        const joints = [...(snapshot.joint_limits?.warning_joints ?? []), ...(snapshot.joint_limits?.violation_joints ?? [])];
        setPoseGateReason(!snapshot.gate
          ? 'Safety status unavailable'
          : snapshot.gate.effective_authorization ? ''
          : `${snapshot.joint_limits?.status_message ?? snapshot.gate.joint_limit_reason}${joints.map(j => ` · ${j.joint_name}: ${j.position_rad.toFixed(5)} rad`).join('')}`);
        if (snapshot.state) {
          const state = snapshot.state;
          setPoseExecution(current => current?.requestId === state.request_id
            ? { ...current, stage: state.stage, reason: state.reason } : current);
        }
      } catch (error) {
        if (!disposed) setPoseGateReason(`Pose status unavailable: ${String(error)}`);
      }
      if (!disposed) timer = setTimeout(poll, 500);
    };
    void poll();
    return () => { disposed = true; clearTimeout(timer); };
  }, [poseExecution?.requestId]);

  const actionSubmitGuard =
    useRef(false);

  const [
    actionId,
    setActionId,
  ] = useState<number | undefined>(
    actions[0]?.id,
  );


  const orderedActions =
    [...actions].sort(
      (
        a,
        b,
      ) => {

        const aIndex =
          DEFAULT_PROTECTED_ACTION_ORDER.indexOf(
            a.name as typeof DEFAULT_PROTECTED_ACTION_ORDER[number],
          );


        const bIndex =
          DEFAULT_PROTECTED_ACTION_ORDER.indexOf(
            b.name as typeof DEFAULT_PROTECTED_ACTION_ORDER[number],
          );


        const aProtected =
          aIndex !== -1;


        const bProtected =
          bIndex !== -1;


        /*
          The four default walking Actions are always first,
          in this exact order:

              Walk forward
              Walk Backward
              Turn Left
              Turn Right

          Non-default Actions retain their existing order.
        */
        if (
          aProtected
          &&
          bProtected
        ) {

          return aIndex - bIndex;
        }


        if (aProtected) {
          return -1;
        }


        if (bProtected) {
          return 1;
        }


        return 0;
      },
    );


  const sourceAction =
    orderedActions.find(
      action =>
        action.id === actionId,
    )
    ??
    orderedActions[0];


  const [
    draftAction,
    setDraftAction,
  ] = useState<MotionAction | undefined>();


  const [
    poseDrafts,
    setPoseDrafts,
  ] = useState<Record<number, Pose>>({});


  /*
    Poses saved in the selected action. The backend refuses to delete a
    pose that any action uses, so Delete is disabled for these.
  */
  const savedActionPoseIds =
    new Set(
      sourceAction?.steps.map(
        step =>
          step.pose_id,
      )
      ??
      [],
    );


  const unsavedActionChanges =
    hasUnsavedActionChanges(
      draftAction,
      sourceAction,
      poseDrafts,
      poses,
    );


  /*
    Static stability predictions, shared by the per-pose margin chart and
    the single-pose preview.
  */
  const stabilityCache =
    useRef(
      new Map<string, PoseStabilityPreviewResult>(),
    );

  const [
    stabilityCacheVersion,
    setStabilityCacheVersion,
  ] = useState(0);

  const storeStabilityResults = (
    entries: [string, PoseStabilityPreviewResult][],
  ) => {

    if (
      stabilityCache.current.size + entries.length
      >
      STABILITY_CACHE_LIMIT
    ) {
      stabilityCache.current.clear();
    }

    for (const [key, result] of entries) {
      stabilityCache.current.set(key, result);
    }

    setStabilityCacheVersion(
      version => version + 1,
    );
  };


  /*
    Static COM / support-polygon preview of one pose column.

    It predicts the pose from its joint values without moving the robot,
    and follows unsaved edits in the matrix.
  */
  const [
    stabilityPreviewIndex,
    setStabilityPreviewIndex,
  ] = useState<number | null>(null);

  const [
    stabilityPreview,
    setStabilityPreview,
  ] = useState<PoseStabilityPreview | null>(null);

  const [
    stabilityPreviewLoading,
    setStabilityPreviewLoading,
  ] = useState(false);

  const [
    stabilityPreviewError,
    setStabilityPreviewError,
  ] = useState<string | null>(null);


  const stabilityPreviewPose =
    stabilityPreviewIndex !== null
    &&
    draftAction
      ?
        poseDrafts[
          draftAction.steps[
            stabilityPreviewIndex
          ]?.pose_id
        ]
      :
        undefined;


  // The support panel always shows a pose: the first column by default,
  // and the nearest existing column when columns are removed.
  const stabilityStepCount =
    draftAction?.steps.length
    ??
    0;

  useEffect(
    () => {
      setStabilityPreviewIndex(
        current =>
          stabilityStepCount === 0
            ? null
            : current === null
              ? 0
              : Math.min(current, stabilityStepCount - 1),
      );
    },
    [
      stabilityStepCount,
      stabilityPreviewIndex,
    ],
  );


  // Request a new preview only when the previewed joint values change.
  const stabilityPreviewKey =
    stabilityPreviewPose
      ?
        poseStabilityKey(
          stabilityPreviewPose,
        )
      :
        '';


  useEffect(
    () => {

      if (!stabilityPreviewKey) {

        setStabilityPreview(
          null,
        );

        setStabilityPreviewError(
          null,
        );

        setStabilityPreviewLoading(
          false,
        );

        return;
      }


      const cached =
        stabilityCache.current.get(
          stabilityPreviewKey,
        );

      if (cached?.ok) {

        setStabilityPreview(
          cached,
        );

        setStabilityPreviewError(
          null,
        );

        setStabilityPreviewLoading(
          false,
        );

        return;
      }


      let cancelled =
        false;

      setStabilityPreviewLoading(
        true,
      );


      // Debounced, so typing in the matrix does not send every keystroke.
      const timer =
        window.setTimeout(
          async () => {

            try {

              const result =
                await api.poseStabilityPreview(
                  stabilityRequest(
                    stabilityPreviewKey,
                  ),
                );

              storeStabilityResults([
                [
                  stabilityPreviewKey,
                  result,
                ],
              ]);

              if (!cancelled) {

                setStabilityPreview(
                  result,
                );

                setStabilityPreviewError(
                  null,
                );
              }
            }
            catch (error) {

              if (!cancelled) {

                setStabilityPreview(
                  null,
                );

                setStabilityPreviewError(
                  error instanceof Error
                    ? error.message
                    : String(error),
                );
              }
            }
            finally {

              if (!cancelled) {

                setStabilityPreviewLoading(
                  false,
                );
              }
            }
          },
          250,
        );


      return () => {

        cancelled =
          true;

        window.clearTimeout(
          timer,
        );
      };
    },
    [
      stabilityPreviewKey,
    ],
  );


  /*
    Per-pose margins for the whole Action. Only poses whose joint values
    are not cached yet are requested, in one debounced batch.
  */
  const [
    marginLoading,
    setMarginLoading,
  ] = useState(false);

  const [
    marginError,
    setMarginError,
  ] = useState<string | null>(null);


  const stepPoseKeys =
    (draftAction?.steps ?? []).map(
      step => {
        const pose =
          poseDrafts[
            step.pose_id
          ];

        return pose
          ? poseStabilityKey(pose)
          : '';
      },
    );

  const stepPoseKeysJoined =
    JSON.stringify(
      stepPoseKeys,
    );


  useEffect(
    () => {

      const missing = [
        ...new Set(
          JSON.parse(
            stepPoseKeysJoined,
          ) as string[],
        ),
      ].filter(
        key =>
          key
          &&
          !stabilityCache.current.has(key),
      );

      if (missing.length === 0) {

        setMarginLoading(
          false,
        );

        return;
      }


      let cancelled =
        false;

      setMarginLoading(
        true,
      );


      const timer =
        window.setTimeout(
          async () => {

            try {

              const response =
                await api.poseStabilityPreviewBatch(
                  missing.map(
                    stabilityRequest,
                  ),
                );

              // Valid for these joint values even if the Action changed.
              storeStabilityResults(
                missing.map(
                  (
                    key,
                    index,
                  ) => [
                    key,
                    response.results[index],
                  ],
                ),
              );

              if (!cancelled) {
                setMarginError(
                  null,
                );
              }
            }
            catch (error) {

              if (!cancelled) {
                setMarginError(
                  apiErrorMessage(
                    error,
                  ),
                );
              }
            }
            finally {

              if (!cancelled) {
                setMarginLoading(
                  false,
                );
              }
            }
          },
          400,
        );


      return () => {

        cancelled =
          true;

        window.clearTimeout(
          timer,
        );
      };
    },
    [
      stepPoseKeysJoined,
    ],
  );


  const marginResults =
    useMemo(
      () =>
        (
          JSON.parse(
            stepPoseKeysJoined,
          ) as string[]
        ).map(
          key =>
            (key && stabilityCache.current.get(key))
            ||
            null,
        ),
      [
        stepPoseKeysJoined,
        stabilityCacheVersion,
      ],
    );


  const minimumComMarginM =
    marginResults.find(
      (result): result is PoseStabilityPreview =>
        Boolean(result?.ok),
    )?.minimum_com_margin_m
    ??
    DEFAULT_MINIMUM_COM_MARGIN_M;


  /*
    Layer 05-03.17I

    Latest action execution state is cached by FastAPI.
    Poll only while MotionsTab is mounted.

    100 ms gives useful pose-progress feedback without
    subscribing the browser directly to the volatile ROS topic.
  */
  const [
    positionActionSnapshot,
    setPositionActionSnapshot,
  ] = useState<
    Awaited<
      ReturnType<
        typeof api.positionActionExecutionState
      >
    >
    |
    null
  >(
    null,
  );


  const [
    positionActionStatusOnline,
    setPositionActionStatusOnline,
  ] = useState(
    true,
  );


  useEffect(
    () => {

      let cancelled =
        false;


      let timer:
        number
        |
        undefined;


      /*
        Each poll is scheduled 100 ms after the previous one
        finished, so requests never overlap and responses can
        never arrive out of order.
      */
      const poll =
        async () => {

          try {

            const next =
              await api.positionActionExecutionState();


            if (!cancelled) {

              setPositionActionSnapshot(
                next,
              );

              setPositionActionStatusOnline(
                true,
              );
            }

          }
          catch {

            if (!cancelled) {

              setPositionActionStatusOnline(
                false,
              );
            }
          }

          if (!cancelled) {

            timer =
              window.setTimeout(
                () => {
                  void poll();
                },
                100,
              );
          }
        };


      void poll();


      return () => {

        cancelled =
          true;

        window.clearTimeout(
          timer,
        );
      };

    },
    [],
  );


  /*
    A newly-selected action must not inherit execution
    ownership or progress from the previously selected action.
  */
  useEffect(
    () => {

      setActiveActionRequestId(
        null,
      );

      setActionExecutionRunning(
        false,
      );

      setActionExecutionStage(
        'READY',
      );

      setActionExecutionStepIndex(
        0,
      );

      setActionExecutionStepCount(
        0,
      );

      setActionExecutionPoseName(
        null,
      );

      setActionExecutionReason(
        null,
      );

      actionSubmitGuard.current =
        false;

      setStabilityPreviewIndex(
        null,
      );

    },
    [
      sourceAction?.id,
    ],
  );


  /*
    Layer 09-07.04 request ownership.

    FastAPI exposes the latest global Action state.
    Only the state whose request_id matches the request
    submitted by this Dashboard instance is allowed to
    update the visible execution session.
  */
  useEffect(
    () => {

      if (
        !activeActionRequestId
        ||
        !positionActionSnapshot?.available
        ||
        !positionActionSnapshot.state
      ) {
        return;
      }


      const state =
        positionActionSnapshot.state;


      if (
        state.request_id
        !==
        activeActionRequestId
      ) {
        return;
      }


      setActionExecutionStage(
        state.stage,
      );

      setActionExecutionStepIndex(
        state.step_index
        ??
        0,
      );

      setActionExecutionStepCount(
        state.step_count
        ??
        0,
      );

      setActionExecutionPoseName(
        state.pose_name
        ??
        null,
      );

      setActionExecutionReason(
        state.reason
        ??
        null,
      );


      if (
        isPositionActionTerminalStage(
          state.stage,
        )
      ) {

        setActionExecutionRunning(
          false,
        );

      } else {

        setActionExecutionRunning(
          true,
        );
      }

    },
    [
      activeActionRequestId,
      positionActionSnapshot,
    ],
  );


  /*
    Load a workspace draft only when the selected action
    identity changes.

    IMPORTANT:
    refreshLibraries() replaces the parent actions/poses
    arrays after Save/Delete/Create operations.

    Those refreshes must NOT overwrite an unsaved local
    pose name, matrix value, duration, or newly-created
    pose column.
  */
  useEffect(
    () => {

      if (!sourceAction) {

        setDraftAction(
          undefined,
        );

        setPoseDrafts(
          {},
        );

        return;
      }


      const nextAction =
        structuredClone(
          sourceAction,
        );


      const nextPoses:
        Record<number, Pose> = {};


      for (
        const step
        of nextAction.steps
      ) {

        const pose =
          poses.find(
            item =>
              item.id
              ===
              step.pose_id,
          );


        if (!pose) {
          continue;
        }


        nextPoses[
          pose.id
        ] =
          normalizePoseForPositionControl(
            pose,
            t,
          );
      }


      setDraftAction(
        nextAction,
      );


      setPoseDrafts(
        nextPoses,
      );

    },
    [
      /*
        Deliberately keyed only by selected action identity.

        Do not add actions/poses here: doing so causes a
        refresh to replace unsaved editor state.
      */
      sourceAction?.id,
    ],
  );


  const normalizeSteps = (
    steps: ActionStep[],
  ) =>
    steps.map(
      (
        step,
        index,
      ) => ({
        ...step,

        sequence:
          index + 1,
      }),
    );


  const patchStep = (
    index: number,
    patch: Partial<ActionStep>,
  ) => {
    if (!draftAction) {
      return;
    }


    const steps =
      structuredClone(
        draftAction.steps,
      );


    steps[index] = {
      ...steps[index],
      ...patch,
    };


    setDraftAction({
      ...draftAction,

      steps:
        normalizeSteps(
          steps,
        ),
    });
  };


  const moveStep = (
    index: number,
    delta: number,
  ) => {
    if (!draftAction) {
      return;
    }


    const target =
      index + delta;


    if (
      target < 0
      ||
      target >= draftAction.steps.length
    ) {
      return;
    }


    const steps =
      structuredClone(
        draftAction.steps,
      );


    [
      steps[index],
      steps[target],
    ] = [
      steps[target],
      steps[index],
    ];


    // Keep the preview on the same pose when its column moves.
    setStabilityPreviewIndex(
      current =>
        current === index
          ? target
          : current === target
            ? index
            : current,
    );


    setDraftAction({
      ...draftAction,

      steps:
        normalizeSteps(
          steps,
        ),
    });
  };


  const removeStep = (
    index: number,
  ) => {
    if (!draftAction) {
      return;
    }


    // Keep the preview on the same pose; if its column goes, show the
    // column that takes its place.
    setStabilityPreviewIndex(
      current =>
        current === null
          ? null
          : current > index
            || (current === index && index === draftAction.steps.length - 1)
            ? Math.max(current - 1, 0)
            : current,
    );


    setDraftAction({
      ...draftAction,

      steps:
        normalizeSteps(
          draftAction.steps.filter(
            (
              _,
              itemIndex,
            ) =>
              itemIndex !== index,
          ),
        ),
    });
  };


  const createAction =
    async () => {

      try {

        const created =
          await api.createAction({
            name:
              `position_action_${Date.now()}`,

            description:
              'Layer 05-03 synchronized position action',

            category:
              'position',

            action_type:
              'sequence',

            loopable:
              false,

            version:
              1,

            steps:
              [],
          });


        await refresh();


        setActionId(
          created.id,
        );


        log(
          `Created action ${created.name}`,
        );

      }
      catch {

        log(
          'New action creation failed',
        );
      }
    };


  const createPoseColumn =
    async () => {

      if (!draftAction) {
        return;
      }


      try {

        const created =
          await api.createPose({
            name:
              `pose_${Date.now()}`,

            description:
              'Layer 05-03 synchronized position pose',

            category:
              'position',

            default_duration:
              DEFAULT_POSITION_TRANSITION_SEC,

            version:
              1,

            joints:
              positionPoseFromMeasuredState(
                t,
              ),
          });


        const normalized =
          normalizePoseForPositionControl(
            created,
            t,
          );


        setPoseDrafts(
          previous => ({
            ...previous,

            [created.id]:
              normalized,
          }),
        );


        const step: ActionStep = {

          sequence:
            draftAction.steps.length + 1,

          pose_id:
            created.id,

          duration:
            DEFAULT_POSITION_TRANSITION_SEC,

          interpolation:
            'cubic',

          support_state:
            'DOUBLE',
        };


        setDraftAction(
          previous => {

            if (!previous) {
              return previous;
            }


            const nextStep = {
              ...step,

              sequence:
                previous.steps.length
                +
                1,
            };


            return {
              ...previous,

              steps: [
                ...previous.steps,
                nextStep,
              ],
            };
          },
        );


        log(
          `Created pose column ${created.name}`,
        );

      }
      catch {

        log(
          'New pose column creation failed',
        );
      }
    };


  const renamePose = (
    poseId: number,
    name: string,
  ) => {

    /*
      Always derive the pose from the latest React state.

      This prevents a fast rename/edit sequence from writing
      an older captured Pose object back over newer changes.
    */
    setPoseDrafts(
      previous => {

        const current =
          previous[
            poseId
          ];


        if (!current) {
          return previous;
        }


        return {
          ...previous,

          [poseId]: {
            ...current,

            name,
          },
        };
      },
    );
  };


  const changePoseForStep = (
    index: number,
    poseId: number,
  ) => {

    const pose =
      poses.find(
        item =>
          item.id === poseId,
      )
      ??
      poseDrafts[
        poseId
      ];


    if (!pose) {
      return;
    }


    const normalized =
      normalizePoseForPositionControl(
        pose,
        t,
      );


    setPoseDrafts(
      previous => ({
        ...previous,

        [pose.id]:
          normalized,
      }),
    );


    patchStep(
      index,
      {
        pose_id:
          pose.id,

        duration:
          pose.default_duration > 0
            ? pose.default_duration
            : DEFAULT_POSITION_TRANSITION_SEC,
      },
    );


    log(
      `Selected pose: ${pose.name}`,
    );
  };


  const handlePoseComboChange = (
    index: number,
    currentPoseId: number,
    value: string,
  ) => {

    /*
      TRUE EDITABLE COMBO BOX

      Every saved pose is available.

      Exact existing pose name:
          switch this action column to that saved pose.

      Other text:
          rename the current pose draft.
    */

    const allPoses = [
      ...poses,

      ...Object.values(
        poseDrafts,
      ).filter(
        draftPose =>
          !poses.some(
            savedPose =>
              savedPose.id
              ===
              draftPose.id,
          ),
      ),
    ];


    const selectedPose =
      allPoses.find(
        item =>
          item.name
          ===
          value,
      );


    if (
      selectedPose
      &&
      selectedPose.id
      !==
      currentPoseId
    ) {

      changePoseForStep(
        index,
        selectedPose.id,
      );

      return;
    }


    renamePose(
      currentPoseId,
      value,
    );
  };


  const updateMatrixCell = (
    poseId: number,
    jointIndex: number,
    position: number,
  ) => {

    const pose =
      poseDrafts[
        poseId
      ];


    if (!pose) {
      return;
    }


    const updated =
      structuredClone(
        pose,
      );


    updated.joints[
      jointIndex
    ] = {
      ...updated.joints[
        jointIndex
      ],

      position,
    };


    setPoseDrafts(
      previous => ({
        ...previous,

        [poseId]:
          updated,
      }),
    );
  };


  const capturePose = (
    poseId: number,
  ) => {

    const pose =
      poseDrafts[
        poseId
      ];


    if (!pose) {
      return;
    }


    setPoseDrafts(
      previous => ({
        ...previous,

        [poseId]: {
          ...pose,

          joints:
            positionPoseFromMeasuredState(
              t,
            ),
        },
      }),
    );


    log(
      `Captured current robot state into ${pose.name}`,
    );
  };


  const handleCaptureInitialPose = (
    poseId: number,
  ) => {

    const targetPose =
      poseDrafts[
        poseId
      ];

    if (!targetPose) {

      log(
        `Capture Initial Pose blocked · pose ${poseId} not found`,
      );

      return;
    }


    /*
     * The authoritative project initial pose is
     * the canonical stand_ready pose.
     *
     * Do NOT fabricate an all-zero pose here.
     *
     * The saved `poses` collection is used rather than
     * `poseDrafts`, so an unsaved local edit of another pose
     * cannot accidentally become the initial-pose source.
     */
    const initialPose =
      poses.find(
        pose =>
          pose.name === "stand_ready",
      );


    if (!initialPose) {

      log(
        "Capture Initial Pose blocked · authoritative stand_ready pose not found",
      );

      return;
    }


    const initialJointByName =
      new Map(
        initialPose.joints.map(
          joint => [
            joint.joint_name,
            joint,
          ],
        ),
      );


    const missingJoints =
      POSITION_COMMAND_JOINTS.filter(
        jointName =>
          !initialJointByName.has(
            jointName,
          ),
      );


    if (
      missingJoints.length > 0
    ) {

      log(
        `Capture Initial Pose blocked · initial pose missing ${missingJoints.length} command joints`,
      );

      return;
    }


    /*
     * Always rebuild the joint array in the canonical
     * POSITION_COMMAND_JOINTS order.
     *
     * This preserves the existing 23-joint command contract
     * and excludes the two wrist-yaw state-only joints.
     */
    const initialJoints =
      POSITION_COMMAND_JOINTS.map(
        jointName => {

          const source =
            initialJointByName.get(
              jointName,
            );

          return {
            ...source!,
            joint_name:
              jointName,
          };
        },
      );


    setPoseDrafts(
      previous => ({
        ...previous,

        [poseId]: {
          ...targetPose,

          joints:
            initialJoints,
        },
      }),
    );


    log(
      `Captured authoritative initial pose stand_ready into ${targetPose.name}`,
    );
  };


  const previewPose = (
    poseId: number,
  ) => {

    const pose =
      poseDrafts[
        poseId
      ];


    if (!pose) {
      return;
    }


    onPreview(
      previewPositionPose(
        pose.joints,
      ),
    );


    log(
      `Previewing ${pose.name}`,
    );
  };


  const executePose =
    async (
      stepIndex: number,
    ) => {

      if (poseSubmitGuard.current || poseBusy || actionExecutionRunning) return;
      log(
        `Execute pose clicked · step=${stepIndex}`,
      );


      if (!draftAction) {

        log(
          'Execute pose blocked · no draft action',
        );

        return;
      }


      const step =
        draftAction.steps[
          stepIndex
        ];


      if (!step) {

        log(
          `Execute pose blocked · step ${stepIndex} not found`,
        );

        return;
      }


      const pose =
        poseDrafts[
          step.pose_id
        ];


      if (!pose) {

        log(
          `Execute pose blocked · pose ${step.pose_id} not found`,
        );

        return;
      }


      log(
        `Submitting ${pose.name} · ${step.duration.toFixed(2)} s`,
      );


      const requestId = crypto.randomUUID();
      poseSubmitGuard.current = true;
      setPoseExecution({ requestId, name: pose.name, stage: 'SUBMITTING', reason: '' });
      try {

        const result =
          await api.executePositionPose({
            request_id: requestId,
            pose_id:
              pose.id,

            pose_name:
              pose.name,

            joint_names:
              [
                ...POSITION_COMMAND_JOINTS,
              ],

            positions:
              pose.joints.map(
                joint =>
                  joint.position,
              ),

            transition_duration_sec:
              step.duration,
          });


        setPoseExecution(current => current?.requestId === requestId && current.stage === 'SUBMITTING'
          ? { ...current, stage: 'SUBMITTED', reason: 'Waiting for execution result' } : current);
        log(
          `Submitted ${pose.name} · ${result.transition_duration_sec.toFixed(2)} s · request=${result.request_id}`,
        );

      }
      catch (error) {

        const message =
          error instanceof Error
          ?
          error.message
          :
          String(
            error,
          );


        setPoseExecution({ requestId, name: pose.name, stage: 'FAILED', reason: message });
        console.error(
          'Execute pose failed',
          error,
        );


        log(
          `Pose execution failed · ${pose.name} · ${message}`,
        );
      } finally {
        poseSubmitGuard.current = false;
      }
    };


  const deleteCurrentAction =
    async () => {

      if (!draftAction) {

        log(
          'Delete Action: no action selected',
        );

        return;
      }


      /*
        Sidebar selection is authoritative.

        draftAction is the editable copy and may contain
        unsaved changes, so do not rely on it alone for the
        database identity.
      */
      const deletingActionId =
        actionId
        ??
        draftAction.id;


      const deletingAction =
        actions.find(
          action =>
            action.id
            ===
            deletingActionId,
        );


      const deletingActionName =
        deletingAction?.name
        ??
        draftAction.name;


      /*
        Four factory/default walking actions are permanent.

        Frontend protection is not merely visual:
        deleteCurrentAction() also refuses the operation.
      */
      if (
        isProtectedDefaultAction(
          deletingActionName,
        )
      ) {

        log(
          `Delete blocked: "${deletingActionName}" is a protected default action`,
        );

        return;
      }


      const confirmed =
        window.confirm(
          `Delete action "${deletingActionName}"?\n\n`
          +
          'The action will be deleted. Saved poses will NOT be deleted.',
        );


      if (!confirmed) {

        log(
          'Delete Action cancelled',
        );

        return;
      }


      try {

        const result =
          await api.deleteAction(
            deletingActionId,
          );


        if (
          !result.ok
          ||
          result.deleted_action_id
          !==
          deletingActionId
        ) {

          throw new Error(
            'backend did not confirm action deletion',
          );
        }


        /*
          Verify against the backend before changing the
          browser selection. This makes a false UI-only
          deletion impossible.
        */
        const serverActions =
          await api.actions();


        if (
          serverActions.some(
            action =>
              action.id
              ===
              deletingActionId,
          )
        ) {

          throw new Error(
            `action ${deletingActionId} still exists after DELETE`,
          );
        }


        const nextAction =
          serverActions[
            0
          ];


        setDraftAction(
          undefined,
        );


        setPoseDrafts(
          {},
        );


        setActionId(
          nextAction?.id,
        );


        await refresh();


        log(
          `Deleted action: ${deletingActionName}`,
        );

      }
      catch (
        error
      ) {

        log(
          `Delete Action failed: ${
            error instanceof Error
              ? error.message
              : 'unknown error'
          }`,
        );
      }
    };


  const deletePoseFromDatabase =
    async (
      poseId: number,
    ) => {

      const pose =
        poseDrafts[
          poseId
        ]
        ??
        poses.find(
          item =>
            item.id
            ===
            poseId,
        );


      if (!pose) {

        log(
          `Delete Pose failed: pose ${poseId} not found`,
        );

        return;
      }


      const confirmed =
        window.confirm(
          `PERMANENTLY delete pose "${pose.name}" from the pose database?\n\n`
          +
          'This only succeeds when no saved action uses the pose. '
          +
          'Actions are never changed by this button.\n\n'
          +
          'This is different from ×, which only removes the '
          +
          'pose from the current action.',
        );


      if (!confirmed) {

        log(
          `Permanent pose deletion cancelled: ${pose.name}`,
        );

        return;
      }


      try {

        const result =
          await api.deletePose(
            poseId,
          );


        if (
          !result.ok
          ||
          result.deleted_pose_id
          !==
          poseId
        ) {

          throw new Error(
            'backend did not confirm permanent pose deletion',
          );
        }


        /*
          Immediately remove it from local pose drafts.
        */

        setPoseDrafts(
          previous => {

            const next = {
              ...previous,
            };


            delete next[
              poseId
            ];


            return next;
          },
        );


        /*
          Columns may be removed below, so the preview column
          index would point at a different pose.
        */

        setStabilityPreviewIndex(
          null,
        );


        /*
          Remove every occurrence from the currently open
          action as well.
        */

        setDraftAction(
          previous => {

            if (!previous) {
              return previous;
            }


            return {
              ...previous,

              steps:
                normalizeSteps(
                  previous.steps.filter(
                    step =>
                      step.pose_id
                      !==
                      poseId,
                  ),
                ),
            };
          },
        );


        /*
          Reload pose/action libraries from the database.
          Therefore the deleted pose also disappears from
          every combo-box suggestion list.
        */

        await refresh();


        log(
          `Permanently deleted pose: ${pose.name}`,
        );

      }
      catch (
        error
      ) {

        const message =
          apiErrorMessage(
            error,
          );

        log(
          `Permanent Delete Pose failed: ${message}`,
        );

        // The log is on another tab; show the refusal where it happened.
        window.alert(
          `Pose "${pose.name}" was not deleted.\n\n${message}`,
        );
      }
    };


  const saveWorkspace =
    async () => {

      if (!draftAction) {
        return;
      }


      try {

        if (
          draftAction.name.trim()
          ===
          ''
        ) {
          throw new Error(
            'Action name cannot be empty',
          );
        }


        for (
          const step
          of draftAction.steps
        ) {

          if (
            !Number.isFinite(
              step.duration,
            )
            ||
            step.duration <= 0
          ) {

            throw new Error(
              'Every transition duration must be finite and > 0',
            );
          }
        }


        const uniquePoseIds = [
          ...new Set(
            draftAction.steps.map(
              step =>
                step.pose_id,
            ),
          ),
        ];


        for (
          const poseId
          of uniquePoseIds
        ) {

          const pose =
            poseDrafts[
              poseId
            ];


          if (!pose) {

            throw new Error(
              `Pose ${poseId} is unavailable`,
            );
          }


          if (
            pose.name.trim()
            ===
            ''
          ) {

            throw new Error(
              'Pose name cannot be empty',
            );
          }


          if (
            pose.joints.length
            !==
            POSITION_COMMAND_JOINT_COUNT
          ) {

            throw new Error(
              `${pose.name} does not contain 23 command joints`,
            );
          }


          await api.updatePose(
            pose.id,
            pose,
          );
        }


        const saved =
          await api.updateAction(
            draftAction.id,
            draftAction,
          );


        setDraftAction(
          saved,
        );


        await refresh();


        log(
          `Saved action and pose matrix: ${saved.name}`,
        );

      }
      catch (
        error
      ) {

        log(
          `Save failed: ${
            error instanceof Error
              ? error.message
              : 'unknown error'
          }`,
        );
      }
    };

  const stopAction =
    async () => {

      /*
        The executor stops whatever Action is active. Only update
        this browser's execution session when it owns the run;
        otherwise the global state shown by STOP is updated by
        polling.
      */
      try {
        if (ownsRunningAction) {

          setActionExecutionStage(
            'CANCELING',
          );

          setActionExecutionReason(
            'Cancel request submitted',
          );
        }

        await api.stopMotionAction();

        log(
          `STOP requested · request=${activeActionRequestId ?? latestPositionActionState?.request_id ?? 'executor-active'}`,
        );
      }
      catch (error) {

        const message =
          error instanceof Error
            ? error.message
            : 'Cancel request failed';

        if (ownsRunningAction) {

          setActionExecutionStage(
            'CANCEL_FAILED',
          );

          setActionExecutionReason(
            message,
          );
        }

        log(
          `STOP request failed: ${message}`,
        );
      }
    };


  const executeAction =
    async () => {
      if (poseBusy || poseSubmitGuard.current) return;

      if (
        actionSubmitGuard.current
      ) {

        log(
          'Run Action ignored: submission already in progress',
        );

        return;
      }


      if (
        actionExecutionRunning
      ) {

        log(
          'Run Action ignored: an action is already running',
        );

        return;
      }


      if (!draftAction) {
        return;
      }


      if (unsavedActionChanges) {

        log(
          'Run Action rejected: unsaved changes. Run executes the saved Action — save first.',
        );

        return;
      }


      actionSubmitGuard.current =
        true;


      try {

        if (
          draftAction.steps.length
          ===
          0
        ) {

          log(
            'Run Action rejected: action contains no poses',
          );

          return;
        }


        const actionSteps = [];


        for (
          let index = 0;
          index < draftAction.steps.length;
          index += 1
        ) {

          const step =
            draftAction.steps[
              index
            ];


          const pose =
            poseDrafts[
              step.pose_id
            ];


          if (!pose) {

            log(
              `Run Action rejected: pose ${index + 1} is unavailable`,
            );

            return;
          }


          const names =
            pose.joints.map(
              joint =>
                joint.joint_name,
            );


          const jointContractOk =
            pose.joints.length
            ===
            POSITION_COMMAND_JOINT_COUNT
            &&
            POSITION_COMMAND_JOINTS.every(
              (
                name,
                jointIndex,
              ) =>
                names[
                  jointIndex
                ]
                ===
                name,
            );


          if (!jointContractOk) {

            log(
              `Run Action rejected: ${pose.name} does not satisfy the 23-joint controller order`,
            );

            return;
          }


          if (
            !Number.isFinite(
              step.duration,
            )
            ||
            step.duration <= 0
          ) {

            log(
              `Run Action rejected: ${pose.name} has invalid transition duration`,
            );

            return;
          }


          actionSteps.push({
            sequence:
              index + 1,

            pose_id:
              pose.id,

            pose_name:
              pose.name,

            joint_names:
              [
                ...POSITION_COMMAND_JOINTS,
              ],

            positions:
              pose.joints.map(
                joint =>
                  joint.position,
              ),

            transition_duration_sec:
              step.duration,
          });
        }


        setActionExecutionStage(
          'SUBMITTING',
        );

        setActionExecutionReason(
          'Submitting Action to FastAPI',
        );

        setActionExecutionStepIndex(
          0,
        );

        setActionExecutionStepCount(
          actionSteps.length,
        );

        setActionExecutionPoseName(
          null,
        );


        if (
          !Number.isInteger(
            draftAction.id,
          )
          ||
          draftAction.id <= 0
        ) {
          throw new Error(
            'Run Action requires a saved authoritative Action',
          );
        }

        const result =
          await api.startMotionAction(
            draftAction.id,
          );


        if (!result.request_id) {
          throw new Error(
            'FastAPI did not return a request_id',
          );
        }


        setActiveActionRequestId(
          result.request_id,
        );

        setActionExecutionRunning(
          true,
        );

        setActionExecutionStage(
          'VALIDATED',
        );

        setActionExecutionStepIndex(
          0,
        );

        setActionExecutionStepCount(
          result.step_count
          ??
          actionSteps.length,
        );

        setActionExecutionPoseName(
          null,
        );

        setActionExecutionReason(
          'Action submitted',
        );


        log(
          `Saved Action submitted: ${draftAction.name} · ${result.step_count} poses · request ${result.request_id}`,
        );

      }
      catch (
        error
      ) {

        const message =
          error instanceof Error
            ?
              error.message
            :
              String(
                error,
              );


        setActionExecutionRunning(
          false,
        );

        setActionExecutionStage(
          'FAILED',
        );

        setActionExecutionReason(
          message,
        );


        console.error(
          'Saved Action execution failed',
          error,
        );


        log(
          `Saved Action execution failed: ${draftAction.name} · ${message}`,
        );

      }
      finally {

        actionSubmitGuard.current =
          false;
      }
    };


  const latestPositionActionState =
    positionActionSnapshot?.available
      ?
        positionActionSnapshot.state
      :
        null;


  /*
    Strict request ownership.

    The backend endpoint contains the latest global Action
    state. Never fall back to action_name matching because
    another execution of the same saved Action could otherwise
    overwrite this browser's active execution state.
  */
  const positionActionStateMatchesSelection =
    Boolean(
      latestPositionActionState
      &&
      activeActionRequestId
      &&
      latestPositionActionState.request_id
      ===
      activeActionRequestId
    );


  const visiblePositionActionState =
    positionActionStateMatchesSelection
      ?
        latestPositionActionState
      :
        null;


  /*
    STOP follows the GLOBAL executor state, not request ownership.

    A running Action must stay stoppable after a page reload, after
    another Action is selected, when another browser started it, or
    when the start request timed out after the executor accepted it.
  */
  const globalActionActive =
    Boolean(
      latestPositionActionState
      &&
      !isPositionActionTerminalStage(
        latestPositionActionState.stage,
      )
    );


  const ownsRunningAction =
    actionExecutionRunning
    &&
    Boolean(
      activeActionRequestId,
    );


  const stopCanceling =
    actionExecutionStage === 'CANCELING'
    ||
    latestPositionActionState?.stage === 'CANCELING';


  const rawPositionActionStage =
    visiblePositionActionState?.stage
    ??
    actionExecutionStage;


  const positionActionDisplayStage =
    rawPositionActionStage
    ===
    'VALIDATED'
      ?
        'VALIDATING'
      :
        [
          'STEP_SENT',
          'STEP_VALIDATED',
          'STEP_ACTIVE',
          'STEP_SUCCEEDED',
        ].includes(
          rawPositionActionStage,
        )
          ?
            'RUNNING'
          :
            rawPositionActionStage;


  const positionActionRunning =
    actionExecutionRunning;


  /*
    Resolve the executing table column safely.

    The action-state payload includes both step_index and
    pose_id. Accept either 1-based or 0-based step_index by
    checking that its pose_id agrees with the table step.
  */
  const activePoseIndex =
    (() => {

      if (
        !positionActionRunning
        ||
        !visiblePositionActionState
        ||
        !draftAction
      ) {

        return -1;
      }


      const reportedIndex =
        visiblePositionActionState.step_index;


      const reportedPoseId =
        visiblePositionActionState.pose_id;


      if (
        typeof reportedIndex
        ===
        'number'
      ) {

        const oneBasedIndex =
          reportedIndex
          -
          1;


        if (
          oneBasedIndex
          >=
          0
          &&
          oneBasedIndex
          <
          draftAction.steps.length
          &&
          (
            reportedPoseId
            ===
            null
            ||
            draftAction.steps[
              oneBasedIndex
            ].pose_id
            ===
            reportedPoseId
          )
        ) {

          return oneBasedIndex;
        }


        if (
          reportedIndex
          >=
          0
          &&
          reportedIndex
          <
          draftAction.steps.length
          &&
          (
            reportedPoseId
            ===
            null
            ||
            draftAction.steps[
              reportedIndex
            ].pose_id
            ===
            reportedPoseId
          )
        ) {

          return reportedIndex;
        }
      }


      if (
        reportedPoseId
        !==
        null
      ) {

        return draftAction.steps.findIndex(
          step =>
            step.pose_id
            ===
            reportedPoseId,
        );
      }


      return -1;

    })();


  const actionProgressPoseNumber =
    activePoseIndex
    >=
    0
      ?
        activePoseIndex
        +
        1
      :
        actionExecutionStepIndex
        >
        0
          ?
            actionExecutionStepIndex
          :
            null;


  const actionProgressPoseCount =
    visiblePositionActionState?.step_count
    ??
    (
      actionExecutionStepCount
      >
      0
        ?
          actionExecutionStepCount
        :
          draftAction?.steps.length
    )
    ??
    0;


  const actionProgressText =
    positionActionDisplayStage
    ===
    'SUCCEEDED'
      ?
        `${actionProgressPoseCount} / ${actionProgressPoseCount} poses complete`
      :
        actionProgressPoseNumber
        !==
        null
          ?
            `Pose ${actionProgressPoseNumber} / ${actionProgressPoseCount}`
          :
            actionProgressPoseCount
            >
            0
              ?
                `${actionProgressPoseCount} poses`
              :
                'No poses';


  const workspaceBorder =
    '1px solid rgba(130, 145, 170, 0.18)';


  return (
    <Card title="Motions">

      <div
        style={{
          display:
            'flex',

          alignItems:
            'center',

          justifyContent:
            'space-between',

          gap:
            16,

          marginBottom:
            14,
        }}
      >

        <div className="motions-premium-title-block">

          <strong>
            Synchronized Position Motion Editor
          </strong>

          <div
            className="hint"
            style={{
              marginTop:
                4,
            }}
          >
            23 command joints · pose columns · common arrival timing
          </div>

        </div>


        <div
          style={{
            display:
              'flex',

            gap:
              8,

            alignItems:
              'center',
          }}
        >

          <button
            className="button primary"
          >
            Position Control
          </button>

          <button
            className="button"
            disabled
          >
            Impedance — Pending
          </button>

        </div>

      </div>


      <div
        style={{
          display:
            'grid',

          gridTemplateColumns:
            '230px minmax(0, 1fr)',

          minHeight:
            650,

          border:
            workspaceBorder,

          borderRadius:
            12,

          overflow:
            'hidden',
        }}
       className="motions-premium-editor-grid">

        {/* ==================================================
            LEFT ACTION SIDEBAR
           ================================================== */}

        <aside
          className="motions-premium-action-sidebar"
          style={{
            borderRight:
              workspaceBorder,

            padding:
              12,

            minWidth:
              0,
          }}
        >

          <div
            style={{
              display:
                'flex',

              alignItems:
                'center',

              justifyContent:
                'space-between',

              marginBottom:
                12,
            }}
          >

            <strong>
              Actions
            </strong>

            <button
              className="button"
              onClick={
                createAction
              }
              title="Create action"
            >
              +
            </button>

          </div>


          <div
            style={{
              display:
                'flex',

              flexDirection:
                'column',

              gap:
                5,

              maxHeight:
                720,

              overflowY:
                'auto',
            }}
          >

            {orderedActions.map(
              action => {

                const isSelected =
                  action.id === actionId;


                return (

                  <button
                    key={
                      action.id
                    }
                    type="button"
                    aria-pressed={
                      isSelected
                    }
                    className={
                      isSelected
                        ? 'selected'
                        : ''
                    }
                    onClick={() =>
                      setActionId(
                        action.id,
                      )
                    }
                    style={{
                      width:
                        '100%',

                      textAlign:
                        'left',

                      padding:
                        '10px 11px',

                      borderRadius:
                        8,

                      cursor:
                        'pointer',

                      transition:
                        'background 120ms ease, border-color 120ms ease, box-shadow 120ms ease, transform 120ms ease',

                      border:
                        isSelected
                          ?
                            '2px solid #3b82f6'
                          :
                            '1px solid rgba(130, 145, 170, 0.24)',

                      background:
                        isSelected
                          ?
                            'rgba(59, 130, 246, 0.18)'
                          :
                            'transparent',

                      boxShadow:
                        isSelected
                          ?
                            'inset 4px 0 0 #3b82f6, 0 0 0 1px rgba(59, 130, 246, 0.16)'
                          :
                            'none',

                      transform:
                        isSelected
                          ?
                            'translateX(2px)'
                          :
                            'none',
                    }}
                  >

                    <div>
                      <b>
                        {action.name}
                      </b>
                    </div>

                    <small
                      style={{
                        display:
                          'block',

                        marginTop:
                          2,

                        opacity:
                          isSelected
                            ?
                              0.95
                            :
                              0.7,
                      }}
                    >
                      {action.steps.length}
                      {' poses'}
                    </small>

                  </button>
                );
              },
            )}

          </div>

        </aside>


        {/* ==================================================
            MAIN ACTION WORKSPACE
           ================================================== */}

        <main
          className={
            draftAction
              ? 'motions-premium-workspace has-support-panel'
              : 'motions-premium-workspace'
          }
          style={{
            minWidth:
              0,

            padding:
              14,
          }}
        >

          {!draftAction && (

            <div className="hint">
              Select an action from the Action Bar,
              or create a new action.
            </div>

          )}


          {draftAction && (
            <>

              {/* --------------------------------------------
                  ACTION HEADER
                 -------------------------------------------- */}

              <div
          className="motions-premium-action-header"
                style={{
                  display:
                    'grid',

                  gridTemplateColumns:
                    'minmax(220px, 1fr) 180px auto',

                  gap:
                    10,

                  alignItems:
                    'end',

                  paddingBottom:
                    12,

                  borderBottom:
                    workspaceBorder,
                }}
              >

                <label>
                  Action name

                  <input
                    value={
                      draftAction.name
                    }
                    onChange={
                      event =>
                        setDraftAction({
                          ...draftAction,

                          name:
                            event.target.value,
                        })
                    }
                  />
                </label>


                <label>
                  Category

                  <input
                    value={
                      draftAction.category
                    }
                    onChange={
                      event =>
                        setDraftAction({
                          ...draftAction,

                          category:
                            event.target.value,
                        })
                    }
                  />
                </label>


                <div
                  style={{
                    display:
                      'flex',

                    gap:
                      7,

                    justifyContent:
                      'flex-end',

                    flexWrap:
                      'wrap',
                  }}
                >

                  <button
                    className="button"
                    onClick={
                      createPoseColumn
                    }
                  >
                    + Pose
                  </button>


                  <button
                    className="button primary"
                    onClick={
                      saveWorkspace
                    }
                  >
                    Save
                  </button>


                  <button
                    type="button"
                    className="button"
                    onClick={
                      deleteCurrentAction
                    }
                    disabled={
                      isProtectedDefaultAction(
                        draftAction.name,
                      )
                    }
                    title={
                      isProtectedDefaultAction(
                        draftAction.name,
                      )
                        ?
                          'Protected default action — cannot be deleted'
                        :
                          'Delete selected action. Saved poses are kept.'
                    }
                  >
                    Delete Action
                  </button>


                  <button
                    type="button"
                    className="button"
                    disabled={
                      actionExecutionRunning
                      || poseBusy
                      ||
                      actionSubmitGuard.current
                      ||
                      unsavedActionChanges
                    }
                    title={
                      unsavedActionChanges
                        ?
                          'Unsaved changes — Run executes the saved Action. Save first.'
                        :
                          'Run the saved Action'
                    }
                    onClick={() => {
                      void executeAction();
                    }}
                  >
                    {
                      actionExecutionRunning
                        ?
                          '▶ RUNNING...'
                        :
                          unsavedActionChanges
                            ?
                              '▶ Run Action (save first)'
                            :
                              '▶ Run Action'
                    }
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      void stopAction();
                    }}
                    disabled={
                      !(
                        ownsRunningAction
                        ||
                        globalActionActive
                      )
                      ||
                      stopCanceling
                    }
                    title={
                      globalActionActive
                      &&
                      !ownsRunningAction
                        ?
                          `Stop the running Action: ${latestPositionActionState?.action_name ?? 'unknown'}`
                        :
                          'Stop the running Action'
                    }
                  >
                    {
                      stopCanceling
                        ? '■ CANCELING...'
                        : '■ STOP'
                    }
                  </button>

                </div>

              </div>


              <div className="motions-premium-pose-status" role="status" aria-live="polite" style={{ margin: '12px 0', padding: '12px', border: workspaceBorder, borderRadius: 9 }}>
                <strong>Pose Status: {poseExecution?.stage ?? 'READY'}</strong>
                {poseExecution && <div className="hint">{poseExecution.name} · {poseExecution.reason}</div>}
                {poseGateReason && <div style={{ color: '#fbbf24', marginTop: 6 }}>Motion blocked: {poseGateReason}</div>}
              </div>

              {/* --------------------------------------------
                  ACTION EXECUTION STATUS
                 -------------------------------------------- */}

              <div
          className="motions-premium-execution-status"
                style={{
                  display:
                    'flex',

                  justifyContent:
                    'space-between',

                  alignItems:
                    'center',

                  gap:
                    14,

                  marginTop:
                    12,

                  marginBottom:
                    12,

                  padding:
                    '10px 12px',

                  border:
                    workspaceBorder,

                  borderRadius:
                    9,
                }}
              >

                <div
                  style={{
                    minWidth:
                      0,
                  }}
                >

                  <div
                    style={{
                      display:
                        'flex',

                      alignItems:
                        'center',

                      gap:
                        8,

                      flexWrap:
                        'wrap',
                    }}
                  >

                    <strong>
                      Action Status:
                      {' '}
                      {
                        positionActionStatusOnline
                          ?
                            positionActionDisplayStage
                          :
                            'STATUS BRIDGE OFFLINE'
                      }
                    </strong>


                    {positionActionRunning && (
                      <span className="badge">
                        ACTIVE
                      </span>
                    )}

                  </div>


                  <div
                    className="hint"
                    style={{
                      marginTop:
                        4,
                    }}
                  >

                    {
                      actionExecutionPoseName
                      ??
                      (
                        activeActionRequestId
                          ?
                            draftAction.name
                          :
                            'No Dashboard-owned action execution'
                      )
                    }

                    {
                      actionExecutionReason
                      &&
                      positionActionDisplayStage
                      !==
                      'RUNNING'
                      &&
                      positionActionDisplayStage
                      !==
                      'VALIDATING'
                        ?
                          ` · ${actionExecutionReason}`
                        :
                          ''
                    }

                    {
                      activeActionRequestId
                        ?
                          ` · request ${activeActionRequestId}`
                        :
                          ''
                    }

                  </div>

                </div>


                <div
                  style={{
                    textAlign:
                      'right',

                    whiteSpace:
                      'nowrap',
                  }}
                >

                  <strong>
                    {actionProgressText}
                  </strong>


                  <div
                    className="hint"
                    style={{
                      marginTop:
                        4,
                    }}
                  >

                    {
                      positionActionSnapshot?.available
                      &&
                      positionActionSnapshot.age_sec
                      !==
                      null
                        ?
                          `state age ${positionActionSnapshot.age_sec.toFixed(2)} s`
                        :
                          'no cached execution state'
                    }

                  </div>

                </div>

              </div>


              <SupportPolygonPanel
                className="motions-premium-support-panel"
                poseIndex={stabilityPreviewIndex}
                poseCount={draftAction.steps.length}
                poseName={stabilityPreviewPose?.name ?? null}
                preview={stabilityPreview}
                loading={stabilityPreviewLoading}
                error={stabilityPreviewError}
                onSelectPose={index =>
                  setStabilityPreviewIndex(
                    index,
                  )
                }
              />


              {draftAction.steps.length > 0 && (
                <PoseMarginChart
                  className="motions-premium-margin-chart"
                  poses={
                    draftAction.steps.map(
                      (
                        step,
                        index,
                      ) => ({
                        index,
                        name:
                          poseDrafts[step.pose_id]?.name
                          ??
                          `pose ${step.pose_id}`,
                        result:
                          marginResults[index]
                          ??
                          null,
                      }),
                    )
                  }
                  minimumMarginM={minimumComMarginM}
                  selectedIndex={stabilityPreviewIndex}
                  onSelect={index =>
                    setStabilityPreviewIndex(
                      index,
                    )
                  }
                  loading={marginLoading}
                  error={marginError}
                />
              )}


              {/* --------------------------------------------
                  23 x N POSE MATRIX
                 -------------------------------------------- */}

              <div
          className="motions-premium-matrix-wrap"
                style={{
                  overflowX:
                    'auto',

                  marginTop:
                    12,

                  border:
                    workspaceBorder,

                  borderRadius:
                    10,
                }}
              >

                <table
                  style={{
                    minWidth:
                      '100%',

                    borderCollapse:
                      'separate',

                    borderSpacing:
                      0,
                  }}
                >

                  {/*
                    ACTIVE POSE COLUMN BACKGROUND
                  */}
                  <colgroup>

                    <col />

                    {draftAction.steps.map(
                      (
                        step,
                        index,
                      ) => (

                        <col
                          key={
                            `progress-col-${step.sequence}-${step.pose_id}-${index}`
                          }
                          style={{
                            backgroundColor:
                              activePoseIndex
                              ===
                              index
                                ?
                                  'color-mix(in srgb, currentColor 8%, transparent)'
                                :
                                  undefined,
                          }}
                        />

                      ),
                    )}

                  </colgroup>


                  <thead>

                    <tr>

                      <th
                        style={{
                          minWidth:
                            225,

                          width:
                            225,

                          position:
                            'sticky',

                          left:
                            0,

                          zIndex:
                            5,

                          verticalAlign:
                            'bottom',
                        }}
                      >

                        <div>
                          Joint
                        </div>

                        <small>
                          q_des [rad]
                        </small>

                      </th>


                      {draftAction.steps.map(
                        (
                          step,
                          index,
                        ) => {

                          const pose =
                            poseDrafts[
                              step.pose_id
                            ];


                          return (

                            <th
                              key={
                                `${step.sequence}-${step.pose_id}-${index}`
                              }
                              style={{
                                minWidth:
                                  170,

                                width:
                                  170,

                                verticalAlign:
                                  'top',

                                padding:
                                  10,

                                outline:
                                  activePoseIndex
                                  ===
                                  index
                                    ?
                                      '2px solid currentColor'
                                    :
                                      undefined,

                                outlineOffset:
                                  activePoseIndex
                                  ===
                                  index
                                    ?
                                      -2
                                    :
                                      undefined,
                              }}
                            >

                              <div
                                style={{
                                  fontSize:
                                    12,

                                  opacity:
                                    0.7,

                                  marginBottom:
                                    5,
                                }}
                              >
                                Pose {index + 1}
                                {
                                  activePoseIndex
                                  ===
                                  index
                                    ?
                                      ' · ACTIVE'
                                    :
                                      ''
                                }
                                {
                                  stabilityPreviewIndex
                                  ===
                                  index
                                    ?
                                      ' · PREVIEW'
                                    :
                                      ''
                                }
                              </div>


                              <ColumnMarginLabel
                                result={
                                  marginResults[index]
                                  ??
                                  null
                                }
                                minimumMarginM={
                                  minimumComMarginM
                                }
                              />


                              {/*
                                EDITABLE POSE COMBO BOX

                                One visible control only:

                                - type text -> rename current pose
                                - choose suggestion -> switch to saved pose
                              */}

                              <input
                                type="text"
                                list={
                                  `pose-combo-${draftAction.id}-${index}`
                                }
                                value={
                                  pose?.name
                                  ??
                                  ''
                                }
                                placeholder="Select or type pose"
                                title="Select saved pose or type a new pose name"
                                autoComplete="off"
                                onChange={
                                  event =>
                                    handlePoseComboChange(
                                      index,
                                      step.pose_id,
                                      event.target.value,
                                    )
                                }
                                style={{
                                  width:
                                    '100%',

                                  minWidth:
                                    0,

                                  fontWeight:
                                    600,

                                  marginBottom:
                                    7,
                                }}
                              />


                              <datalist
                                id={
                                  `pose-combo-${draftAction.id}-${index}`
                                }
                              >

                                {[
                                  ...poses,

                                  ...Object.values(
                                    poseDrafts,
                                  ).filter(
                                    draftPose =>
                                      !poses.some(
                                        savedPose =>
                                          savedPose.id
                                          ===
                                          draftPose.id,
                                      ),
                                  ),
                                ]
                                  .sort(
                                    (
                                      a,
                                      b,
                                    ) =>
                                      a.name.localeCompare(
                                        b.name,
                                      ),
                                  )
                                  .map(
                                    item => (

                                      <option
                                        key={
                                          item.id
                                        }
                                        value={
                                          item.name
                                        }
                                        label={
                                          item.category
                                        }
                                      />

                                    ),
                                  )}

                              </datalist>


                              <div
                                style={{
                                  display:
                                    'flex',

                                  alignItems:
                                    'center',

                                  gap:
                                    5,

                                  marginBottom:
                                    7,
                                }}
                              >

                                <span>
                                  T
                                </span>

                                <Fixed5NumberInput
                                  value={
                                    step.duration
                                  }
                                  min={
                                    0.00001
                                  }
                                  onValueChange={
                                    value =>
                                      patchStep(
                                        index,
                                        {
                                          duration:
                                            value,
                                        },
                                      )
                                  }
                                  style={{
                                    width:
                                      96,

                                    textAlign:
                                      'right',
                                  }}
                                />

                                <span>
                                  s
                                </span>

                              </div>


                              <div
                                style={{
                                  display:
                                    'flex',

                                  gap:
                                    4,

                                  alignItems:
                                    'center',

                                  flexWrap:
                                    'wrap',
                                }}
                              >

                                <button
                                  title="Move pose left"
                                  onClick={() =>
                                    moveStep(
                                      index,
                                      -1,
                                    )
                                  }
                                >
                                  ←
                                </button>


                                <button
                                  title="Move pose right"
                                  onClick={() =>
                                    moveStep(
                                      index,
                                      1,
                                    )
                                  }
                                >
                                  →
                                </button>


                                <button
                                  title="Capture current robot state into this pose"
                                  onClick={() =>
                                    capturePose(
                                      step.pose_id,
                                    )
                                  }
                                >
                                  ●
                                </button>


                                <button
                                  title="Capture Initial Pose"
                                  onClick={() =>
                                    handleCaptureInitialPose(
                                      step.pose_id,
                                    )
                                  }
                                >
                                  ◇
                                </button>


                                <button
                                  title="Execute this pose"
                                  disabled={poseBusy || actionExecutionRunning}
                                  onClick={() =>
                                    executePose(
                                      index,
                                    )
                                  }
                                >
                                  ▶
                                </button>


                                <button
                                  title="Preview COM and support polygon for this pose (no motion)"
                                  aria-pressed={
                                    stabilityPreviewIndex
                                    ===
                                    index
                                  }
                                  style={
                                    stabilityPreviewIndex
                                    ===
                                    index
                                      ?
                                        {
                                          outline:
                                            '2px solid currentColor',
                                        }
                                      :
                                        undefined
                                  }
                                  onClick={() =>
                                    setStabilityPreviewIndex(
                                      index,
                                    )
                                  }
                                >
                                  ⊙
                                </button>


                                <button
                                  title="Remove pose from this action"
                                  onClick={() =>
                                    removeStep(
                                      index,
                                    )
                                  }
                                >
                                  ×
                                </button>


                                <button
                                  disabled={
                                    savedActionPoseIds.has(
                                      step.pose_id,
                                    )
                                  }
                                  title={
                                    savedActionPoseIds.has(
                                      step.pose_id,
                                    )
                                      ?
                                        'This pose is saved in this action, so it cannot be deleted. Remove it with × and Save first; other actions may also use it.'
                                      :
                                        'Permanently delete this pose from the database'
                                  }
                                  onClick={() =>
                                    deletePoseFromDatabase(
                                      step.pose_id,
                                    )
                                  }
                                >
                                  Delete
                                </button>

                              </div>

                            </th>
                          );
                        },
                      )}


                      <th
                        style={{
                          minWidth:
                            90,

                          verticalAlign:
                            'top',

                          padding:
                            10,
                        }}
                      >

                        <button
                          className="button"
                          onClick={
                            createPoseColumn
                          }
                        >
                          + Pose
                        </button>

                      </th>

                    </tr>

                  </thead>


                  <tbody>

                    {POSITION_COMMAND_JOINTS.map(
                      (
                        jointName,
                        jointIndex,
                      ) => (

                        <tr
                          key={
                            jointName
                          }
                        >

                          <td
                            style={{
                              minWidth:
                                225,

                              position:
                                'sticky',

                              left:
                                0,

                              zIndex:
                                4,

                              whiteSpace:
                                'nowrap',

                              fontWeight:
                                600,
                            }}
                          >

                            <div
                              style={{
                                display:
                                  'flex',

                                alignItems:
                                  'baseline',

                                justifyContent:
                                  'space-between',

                                gap:
                                  10,
                              }}
                            >

                              <span>
                                {jointName}
                              </span>


                              <small
                                title="Static Layer 05-03 position joint limit"
                                style={{
                                  fontWeight:
                                    500,

                                  opacity:
                                    0.68,

                                  whiteSpace:
                                    'nowrap',

                                  fontVariantNumeric:
                                    'tabular-nums',
                                }}
                              >
                                {(() => {

                                  const limit =
                                    POSITION_LIMITS_RAD[
                                      jointName
                                    ];


                                  if (!limit) {
                                    return '[— … —] rad';
                                  }


                                  return (
                                    `[${
                                      formatJointLimit(
                                        limit[0],
                                      )
                                    } … ${
                                      formatJointLimit(
                                        limit[1],
                                      )
                                    }] rad`
                                  );

                                })()}
                              </small>

                            </div>

                          </td>


                          {draftAction.steps.map(
                            (
                              step,
                              stepIndex,
                            ) => {

                              const pose =
                                poseDrafts[
                                  step.pose_id
                                ];


                              const joint =
                                pose
                                  ?.joints[
                                    jointIndex
                                  ];


                              return (

                                <td
                                  key={
                                    `${jointName}-${step.pose_id}-${stepIndex}`
                                  }
                                  style={{
                                    textAlign:
                                      'center',
                                  }}
                                >

                                  {joint
                                    ? (

                                      <Fixed5Input
                                        value={
                                          joint.position
                                        }
                                        onValueChange={
                                          value =>
                                            updateMatrixCell(
                                              step.pose_id,
                                              jointIndex,
                                              value,
                                            )
                                        }
                                        width={
                                          110
                                        }
                                        min={
                                          POSITION_LIMITS_RAD[
                                            jointName
                                          ]?.[0]
                                        }
                                        max={
                                          POSITION_LIMITS_RAD[
                                            jointName
                                          ]?.[1]
                                        }
                                        color={
                                          isJointPositionOutOfRange(
                                            jointName,
                                            joint.position,
                                          )
                                            ? '#ef4444'
                                            : undefined
                                        }
                                      />

                                    )
                                    :
                                      '—'
                                  }

                                </td>
                              );
                            },
                          )}


                          <td />

                        </tr>
                      ),
                    )}

                  </tbody>

                </table>

              </div>


              <div
                style={{
                  display:
                    'flex',

                  justifyContent:
                    'space-between',

                  gap:
                    12,

                  alignItems:
                    'center',

                  marginTop:
                    10,
                }}
              >

                <span className="hint">
                  {
                    POSITION_COMMAND_JOINT_COUNT
                  }
                  {' joint rows · '}
                  {
                    draftAction.steps.length
                  }
                  {' pose columns'}
                </span>


                <label className="checkline">

                  <input
                    type="checkbox"
                    checked={
                      draftAction.loopable
                    }
                    onChange={
                      event =>
                        setDraftAction({
                          ...draftAction,

                          loopable:
                            event.target.checked,
                        })
                    }
                  />

                  Loop action

                </label>

              </div>


              <details
                style={{
                  marginTop:
                    14,

                  borderTop:
                    workspaceBorder,

                  paddingTop:
                    10,
                }}
              >

                <summary
                  style={{
                    cursor:
                      'pointer',

                    fontWeight:
                      600,
                  }}
                >
                  3D Preview
                </summary>


                <div
                  style={{
                    marginTop:
                      10,
                  }}
                >

                  <MujocoLauncher
                    telemetry={
                      t
                    }
                    previewJoints={
                      preview
                    }
                  />

                </div>

              </details>

            </>
          )}

        </main>

      </div>

    </Card>
  );
}
