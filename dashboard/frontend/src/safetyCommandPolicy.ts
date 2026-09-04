import type {
  SafetySupervisorSnapshot,
} from "./safetySupervisorApi";


export type SafetyCommandKind =
  | "STOP"
  | "VELOCITY"
  | "CALIBRATION_ENTER"
  | "CALIBRATION_COMMAND"
  | "CALIBRATION_EXIT"
  | "ACTION_RUN";


export interface SafetyCommandDecision {
  command: SafetyCommandKind;
  allowed: boolean;
  reason: string;
}


function decision(
  command: SafetyCommandKind,
  allowed: boolean,
  reason: string,
): SafetyCommandDecision {

  return {
    command,
    allowed,
    reason,
  };
}


export function decideSafetyCommand(
  snapshot: SafetySupervisorSnapshot,
  command: SafetyCommandKind,
): SafetyCommandDecision {

  const readiness =
    snapshot.readiness;

  const ownership =
    snapshot.motion_ownership;

  const mode =
    snapshot.robot_mode.mode;


  // Software STOP must always remain available.
  if (command === "STOP") {

    return decision(
      command,
      true,
      "software STOP remains available in every software mode",
    );
  }


  if (
    snapshot.snapshot_consistent !== true
    ||
    ownership.invariant_ok !== true
  ) {

    return decision(
      command,
      false,
      "supervisor or motion-ownership consistency is not valid",
    );
  }


  if (
    readiness.state === "BLOCKED"
  ) {

    return decision(
      command,
      false,
      "supervisory readiness is BLOCKED",
    );
  }


  if (
    command === "VELOCITY"
  ) {

    if (
      readiness.state === "READY"
    ) {

      return decision(
        command,
        true,
        "READY permits a new velocity-control stream",
      );
    }


    if (
      readiness.state === "RECOVERY_ONLY"
      &&
      readiness
        .velocity_recovery_path_available
    ) {

      return decision(
        command,
        true,
        "RECOVERY_ONLY permits velocity recovery",
      );
    }


    if (
      readiness.state === "BUSY"
      &&
      mode === "WALKING"
      &&
      ownership.active_count === 1
      &&
      ownership.active_owners.length === 1
      &&
      ownership.active_owners[0] === "WALKING"
    ) {

      return decision(
        command,
        true,
        "existing WALKING owner may refresh velocity",
      );
    }


    return decision(
      command,
      false,
      "velocity is not admitted in the current ownership state",
    );
  }


  if (
    command === "CALIBRATION_ENTER"
  ) {

    return decision(
      command,
      (
        readiness.state === "READY"
        &&
        mode === "IDLE"
        &&
        ownership.active_count === 0
      ),
      (
        readiness.state === "READY"
        &&
        mode === "IDLE"
        &&
        ownership.active_count === 0
      )
        ? "READY/IDLE permits calibration entry"
        : "calibration entry requires READY + IDLE + no owner",
    );
  }


  if (
    command === "CALIBRATION_COMMAND"
  ) {

    const allowed = (
      readiness.state === "BUSY"
      &&
      mode === "CALIBRATION"
      &&
      ownership.active_count === 1
      &&
      ownership.active_owners.length === 1
      &&
      ownership.active_owners[0] === "CALIBRATION"
    );


    return decision(
      command,
      allowed,
      allowed
        ? "current CALIBRATION owner may command selected joint"
        : "calibration command requires CALIBRATION ownership",
    );
  }


  if (
    command === "CALIBRATION_EXIT"
  ) {

    const allowed = (
      mode === "CALIBRATION"
      ||
      ownership.active_owners.includes(
        "CALIBRATION",
      )
    );


    return decision(
      command,
      allowed,
      allowed
        ? "calibration exit remains available to release ownership"
        : "there is no active calibration ownership to exit",
    );
  }


  if (
    command === "ACTION_RUN"
  ) {

    const allowed = (
      readiness.state === "READY"
      &&
      mode === "IDLE"
      &&
      ownership.active_count === 0
    );


    return decision(
      command,
      allowed,
      allowed
        ? "READY/IDLE permits action execution"
        : "action execution requires READY + IDLE + no owner",
    );
  }


  return decision(
    command,
    false,
    "unknown command policy",
  );
}


export function buildSafetyCommandAdmission(
  snapshot: SafetySupervisorSnapshot,
): Record<
  SafetyCommandKind,
  SafetyCommandDecision
> {

  return {
    STOP:
      decideSafetyCommand(
        snapshot,
        "STOP",
      ),

    VELOCITY:
      decideSafetyCommand(
        snapshot,
        "VELOCITY",
      ),

    CALIBRATION_ENTER:
      decideSafetyCommand(
        snapshot,
        "CALIBRATION_ENTER",
      ),

    CALIBRATION_COMMAND:
      decideSafetyCommand(
        snapshot,
        "CALIBRATION_COMMAND",
      ),

    CALIBRATION_EXIT:
      decideSafetyCommand(
        snapshot,
        "CALIBRATION_EXIT",
      ),

    ACTION_RUN:
      decideSafetyCommand(
        snapshot,
        "ACTION_RUN",
      ),
  };
}
