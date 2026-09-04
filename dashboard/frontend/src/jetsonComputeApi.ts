const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface JetsonComputeTelemetry {
  target: string;
  hostname: string;
  role: string;
  soc: string;
  architecture: string;
  gpu_architecture: string;

  cpu_cores: number;

  cpu_percent: number;
  gpu_percent: number;
  ram_percent: number;

  cpu_temperature_c: number;
  gpu_temperature_c: number;

  disk_percent: number;
  load_1m: number;
  uptime_sec: number;

  thermal_state: string;
  throttled: boolean;

  observed_rate_hz:
    number
    |
    null;

  simulation_only: boolean;
  physical_jetson: boolean;
  host_metrics: boolean;
  actuator_authority: boolean;
  physical_output: boolean;
  physical_transport: boolean;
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


  if (
    data.simulation_only !== true
    ||
    data.physical_jetson !== false
    ||
    data.host_metrics !== false
    ||
    data.actuator_authority !== false
    ||
    data.physical_output !== false
    ||
    data.physical_transport !== false
  ) {

    throw new Error(
      "Unsafe Jetson compute contract",
    );
  }


  return data;
}
