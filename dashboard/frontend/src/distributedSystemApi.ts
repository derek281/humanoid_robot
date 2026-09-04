const API_BASE = (
  import.meta.env.VITE_API_BASE
  ?? ""
).replace(
  /\/$/,
  "",
);


async function getJson<T>(
  path: string,
): Promise<T> {

  const response=await fetch(
    `${API_BASE}${path}`,
    {
      headers:{
        Accept:
          "application/json",
      },
    },
  );


  if (!response.ok) {

    throw new Error(
      `${path} returned HTTP ${response.status}`,
    );
  }


  return (
    await response.json()
  ) as T;
}


export interface DistributedHealth {

  mode:
    "simulation";

  physical_output:
    false;

  runtime_host:{
    current_environment:
      string;

    target_deployment_computer:
      "NANOPC_T6";

    dashboard_backend_alive:
      boolean;

    nanopc_physical_identity_validated:
      boolean;
  };

  nanopc_t6:{
    target_role:
      string;

    backend_process_alive:
      boolean;

    physical_board_validated:
      boolean;

    ros2_dds_peer_validated:
      boolean;
  };

  jetson_orin_nx:{
    computer:
      "JETSON_ORIN_NX";

    target_role:
      string;

    state:
      "NOT_CONNECTED"
      | "ONLINE"
      | "STALE";

    heartbeat_fresh:
      boolean;

    heartbeat_timeout_sec:
      number;

    heartbeat_age_sec:
      number
      | null;

    last_heartbeat:
      string
      | null;

    heartbeat_count:
      number;

    physical_connection_validated:
      boolean;

    ros2_dds_validated:
      boolean;
  };

  distributed_ready:
    boolean;

  physical_deployment_ready:
    false;
}


export interface PerceptionSubsystem {

  state:
    "NO_DATA"
    | "FRESH"
    | "STALE";

  fresh:
    boolean;

  age_sec:
    number
    | null;

  timeout_sec:
    number;

  sequence:
    number;

  last_update:
    string
    | null;

  payload:
    Record<string, unknown>
    | null;

  virtual:
    true;
}


export interface VirtualPerception {

  schema_version:
    string;

  mode:
    "simulation";

  source:
    string;

  target_computer:
    "JETSON_ORIN_NX";

  overall_state:
    string;

  required_for_autonomy:
    string[];

  required_for_autonomy_fresh:
    boolean;

  subsystems:
    Record<
      string,
      PerceptionSubsystem
    >;

  physical_jetson_present:
    false;

  ethernet_validated:
    false;

  ros2_dds_validated:
    false;

  physical_output:
    false;
}


export interface DistributedDataReadiness {

  schema_version:
    string;

  mode:
    "simulation";

  state:
    string;

  jetson_state:
    string;

  autonomy_allowed:
    boolean;

  perception_dependent_motion_allowed:
    boolean;

  blockers:
    string[];

  stale_required_subsystems:
    string[];

  missing_required_subsystems:
    string[];

  nanopc_control_authority_preserved:
    true;

  nanopc_safety_authority_preserved:
    true;

  software_stop_remains_available:
    true;

  jetson_direct_actuator_authority:
    false;

  browser_direct_actuator_authority:
    false;

  forces_robot_fault:
    false;

  forces_physical_estop:
    false;

  physical_output:
    false;
}


export function fetchDistributedHealth():

  Promise<DistributedHealth> {

  return getJson<
    DistributedHealth
  >(
    "/api/distributed/health",
  );
}


export function fetchVirtualPerception():

  Promise<VirtualPerception> {

  return getJson<
    VirtualPerception
  >(
    "/api/distributed/perception",
  );
}


export function fetchDistributedReadiness():

  Promise<DistributedDataReadiness> {

  return getJson<
    DistributedDataReadiness
  >(
    "/api/distributed/data-readiness",
  );
}
