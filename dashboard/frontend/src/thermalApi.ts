const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export type ThermalSeverity =
  | "normal"
  | "warning"
  | "critical"
  | "unknown";


export interface ThermalStatus {
  ok: boolean;
  online: boolean;
  age_sec?: number;

  thermal_status_name?: string;
  observed_thermal_status_name?: string;

  warning_sources?: string[];
  critical_sources?: string[];
  invalid_sources?: string[];

  source_results?: Record<
    string,
    Record<string, unknown>
  >;

  dashboard_only: boolean;
  trajectory_gate_integration: boolean;
  controller_activation: boolean;
  physical_output_control: boolean;
}


export type ThermalVisual = {
  rowBackground: string;
  foreground: string;
  border: string;
};


function normalize(
  value: unknown,
): string {

  return String(value ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}


function sourceMatchesJoint(
  source: unknown,
  jointName: string,
): boolean {

  const sourceName = normalize(source);
  const joint = normalize(jointName);

  if (!sourceName || !joint) {
    return false;
  }

  return (
    sourceName === joint
    ||
    sourceName.includes(joint)
  );
}


function severityFromText(
  value: unknown,
): ThermalSeverity | null {

  const text =
    String(value ?? "").toUpperCase();

  if (
    text.includes("CRITICAL")
    ||
    text.includes("FAULT")
    ||
    text.includes("OVERHEAT")
  ) {
    return "critical";
  }

  if (
    text.includes("WARNING")
    ||
    text.includes("WARN")
    ||
    text.includes("HOT")
  ) {
    return "warning";
  }

  if (
    text.includes("UNKNOWN")
    ||
    text.includes("INVALID")
    ||
    text.includes("STALE")
    ||
    text.includes("OFFLINE")
  ) {
    return "unknown";
  }

  if (
    text === "OK"
    ||
    text === "NORMAL"
    ||
    text === "CLEAR"
  ) {
    return "normal";
  }

  return null;
}


function strongest(
  current: ThermalSeverity,
  next: ThermalSeverity,
): ThermalSeverity {

  const rank: Record<ThermalSeverity, number> = {
    normal: 0,
    unknown: 1,
    warning: 2,
    critical: 3,
  };

  return rank[next] > rank[current]
    ? next
    : current;
}


function globalSeverity(
  status: ThermalStatus | null,
): ThermalSeverity {

  if (
    !status
    ||
    status.online !== true
  ) {
    return "unknown";
  }

  return (
    severityFromText(
      status.thermal_status_name
      ??
      status.observed_thermal_status_name
    )
    ??
    "unknown"
  );
}


export function jointThermalSeverity(
  jointName: string,
  status: ThermalStatus | null,
): ThermalSeverity {

  if (
    !status
    ||
    status.online !== true
  ) {
    return "unknown";
  }

  let severity: ThermalSeverity =
    "normal";

  let jointSpecificDataFound =
    false;


  for (
    const source
    of status.critical_sources ?? []
  ) {

    if (
      sourceMatchesJoint(
        source,
        jointName,
      )
    ) {
      jointSpecificDataFound = true;
      severity = strongest(
        severity,
        "critical",
      );
    }
  }


  for (
    const source
    of status.warning_sources ?? []
  ) {

    if (
      sourceMatchesJoint(
        source,
        jointName,
      )
    ) {
      jointSpecificDataFound = true;
      severity = strongest(
        severity,
        "warning",
      );
    }
  }


  for (
    const source
    of status.invalid_sources ?? []
  ) {

    if (
      sourceMatchesJoint(
        source,
        jointName,
      )
    ) {
      jointSpecificDataFound = true;
      severity = strongest(
        severity,
        "unknown",
      );
    }
  }


  for (
    const [sourceName, result]
    of Object.entries(
      status.source_results ?? {},
    )
  ) {

    const candidates = [
      sourceName,
      result?.joint_name,
      result?.joint,
      result?.source,
      result?.name,
    ];

    if (
      !candidates.some(
        candidate =>
          sourceMatchesJoint(
            candidate,
            jointName,
          ),
      )
    ) {
      continue;
    }

    jointSpecificDataFound = true;

    const sourceSeverity =
      severityFromText(
        result?.thermal_status_name
        ??
        result?.status_name
        ??
        result?.state
        ??
        result?.severity
        ??
        result?.status
      );

    if (sourceSeverity) {
      severity = strongest(
        severity,
        sourceSeverity,
      );
    }
  }


  if (jointSpecificDataFound) {
    return severity;
  }


  const hasPerSourceInformation =
    (status.critical_sources?.length ?? 0) > 0
    ||
    (status.warning_sources?.length ?? 0) > 0
    ||
    (status.invalid_sources?.length ?? 0) > 0
    ||
    Object.keys(
      status.source_results ?? {},
    ).length > 0;


  // If the checker knows which sources are affected,
  // unaffected joints remain normal.
  if (hasPerSourceInformation) {
    return "normal";
  }


  // If no per-joint/source information exists, use the
  // global thermal state for every joint. This makes
  // UNKNOWN telemetry visible rather than silently green.
  return globalSeverity(status);
}


export function thermalVisualForSeverity(
  severity: ThermalSeverity,
): ThermalVisual {

  switch (severity) {

    case "critical":
      return {
        rowBackground:
          "rgba(255, 76, 76, 0.16)",
        foreground:
          "#ff6b6b",
        border:
          "rgba(255, 76, 76, 0.75)",
      };

    case "warning":
      return {
        rowBackground:
          "rgba(255, 171, 64, 0.14)",
        foreground:
          "#ffb74d",
        border:
          "rgba(255, 171, 64, 0.75)",
      };

    case "unknown":
      return {
        rowBackground:
          "rgba(255, 213, 79, 0.10)",
        foreground:
          "#ffd54f",
        border:
          "rgba(255, 213, 79, 0.60)",
      };

    default:
      return {
        rowBackground:
          "transparent",
        foreground:
          "inherit",
        border:
          "rgba(255,255,255,0.12)",
      };
  }
}


export async function getThermalStatus():
  Promise<ThermalStatus> {

  const response = await fetch(
    `${API_BASE}/api/thermal/status`,
    {
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw new Error(
      `Thermal HTTP ${response.status}`,
    );
  }

  const data =
    await response.json() as ThermalStatus;

  if (
    data.dashboard_only !== true
    ||
    data.trajectory_gate_integration !== false
    ||
    data.controller_activation !== false
    ||
    data.physical_output_control !== false
  ) {
    throw new Error(
      "Unsafe thermal dashboard contract",
    );
  }

  return data;
}
