const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface DistributedHealthTelemetry {

  timestamp_unix: number;

  overall_state: string;

  overall_ready: boolean;

  reason: string;

  nanopc: {
    online: boolean;
    age_sec: number | null;
    role: string | null;
    cpu_percent: number | null;
  };

  jetson: {
    online: boolean;
    age_sec: number | null;
    role: string | null;
    gpu_percent: number | null;
    actuator_authority: boolean;
  };

  network: {
    online: boolean;
    age_sec: number | null;
    link_state: string | null;
    rtt_ms: number | null;
    jitter_ms: number | null;
    packet_loss_pct: number | null;
    dds_peer_visible: boolean;
  };

  observed_rate_hz:
    number
    |
    null;

  simulation_only: boolean;

  physical_network: boolean;

  physical_nanopc: boolean;

  physical_jetson: boolean;

  physical_output: boolean;

  physical_transport: boolean;
}


export async function getDistributedHealth():
  Promise<DistributedHealthTelemetry> {

  const response = await fetch(
    `${API_BASE}/api/distributed/health/telemetry`,
    {
      cache:
        "no-store",
    },
  );


  if (!response.ok) {

    throw new Error(
      `Distributed health HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as DistributedHealthTelemetry;


  if (
    data.simulation_only !== true
    ||
    data.physical_network !== false
    ||
    data.physical_nanopc !== false
    ||
    data.physical_jetson !== false
    ||
    data.physical_output !== false
    ||
    data.physical_transport !== false
    ||
    data.jetson.actuator_authority !== false
  ) {

    throw new Error(
      "Unsafe distributed health contract",
    );
  }


  return data;
}
