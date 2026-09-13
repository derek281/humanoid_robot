const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface JetsonComputeTelemetry {
  schema_version: string;

  timestamp_unix: number;
  sequence: number;
  online: boolean;

  hostname: string;
  mode: "virtual" | "physical";

  cpu_percent: number;
  gpu_percent: number;
  ram_percent: number;
  disk_percent: number;

  cpu_temperature_c: number;
  gpu_temperature_c: number;

  gpu_architecture: string;

  thermal_state: string;
  throttled: boolean;
  throttled_source?: string;

  power_w: number;

  ram_used_mb: number;
  ram_total_mb: number;

  load_1m: number;
  load_5m?: number;
  load_15m?: number;

  uptime_sec: number;

  observed_rate_hz:
    number
    |
    null;

  metrics_source?: string;
  gpu_source?: string;
  tegrastats_available?: boolean;

  simulation_only: boolean;
  virtual_fixture: boolean;
  physical_jetson: boolean;
  host_metrics: boolean;

  actuator_authority: boolean;
  physical_output: boolean;
  physical_transport: boolean;

  source_topic?: string;
  bridge_received_unix?: number;

  /*
   * Legacy optional fields.
   * Keep these optional so older UI sections do not break
   * while the v2 schema is being adopted.
   */
  target?: string;
  role?: string;
  soc?: string;
  architecture?: string;
  cpu_cores?: number;
}


export async function getJetsonComputeTelemetry():
  Promise<JetsonComputeTelemetry> {

  const response = await fetch(
    `${API_BASE}/api/compute/jetson/telemetry`,
    {
      cache: "no-store",
    },
  );


  if (!response.ok) {

    throw new Error(
      `Jetson compute HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as JetsonComputeTelemetry;


  const commonSafe =
    data.actuator_authority === false
    &&
    data.physical_output === false
    &&
    data.host_metrics === true;


  const virtualSafe =
    data.mode === "virtual"
    &&
    data.simulation_only === true
    &&
    data.physical_jetson === false
    &&
    data.physical_transport === false;


  const physicalSafe =
    data.mode === "physical"
    &&
    data.simulation_only === false
    &&
    data.physical_jetson === true
    &&
    data.physical_transport === true;


  if (
    !commonSafe
    ||
    (
      !virtualSafe
      &&
      !physicalSafe
    )
  ) {

    throw new Error(
      "Unsafe Jetson compute contract",
    );
  }


  return data;
}
