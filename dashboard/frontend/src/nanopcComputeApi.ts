const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface NanoPcComputeTelemetry {
  timestamp_unix: number;

  sequence: number;

  target: string;

  hostname: string;

  role: string;

  soc: string;

  architecture: string;

  cpu_cores: number;

  cpu_percent: number;

  ram_percent: number;

  temperature_c: number;

  disk_percent: number;

  load_1m: number;

  uptime_sec: number;

  thermal_state: string;

  throttled: boolean;

  configured_rate_hz: number;

  observed_rate_hz:
    number
    |
    null;

  simulation_only: boolean;

  virtual_fixture: boolean;

  physical_nanopc: boolean;

  physical_output: boolean;

  physical_transport: boolean;

  host_metrics: boolean;
}


function verifyVirtualContract(
  data: NanoPcComputeTelemetry,
) {

  if (
    data.simulation_only !== true
    ||
    data.physical_nanopc !== false
    ||
    data.physical_output !== false
    ||
    data.physical_transport !== false
    ||
    data.host_metrics !== false
  ) {

    throw new Error(
      "Unsafe NanoPC compute contract",
    );
  }
}


export async function getNanoPcComputeTelemetry():
  Promise<NanoPcComputeTelemetry> {

  const response =
    await fetch(
      `${API_BASE}/api/compute/nanopc/telemetry`,
      {
        cache:
          "no-store",
      },
    );


  if (!response.ok) {

    throw new Error(
      `NanoPC compute HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as NanoPcComputeTelemetry;


  verifyVirtualContract(
    data
  );


  return data;
}
