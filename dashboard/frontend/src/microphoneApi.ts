const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface MicrophoneTelemetry {
  timestamp_unix: number;

  frame_count: number;

  model: string;

  channel_count: number;

  configured_rate_hz: number;

  vad: boolean;

  doa_deg: number;

  levels: number[];

  average_level: number;

  simulation_only: boolean;

  virtual_fixture: boolean;

  physical_microphone: boolean;

  physical_output: boolean;

  physical_transport: boolean;
}


function verify(
  data: MicrophoneTelemetry,
) {

  if (
    data.simulation_only !== true
    ||
    data.physical_microphone !== false
    ||
    data.physical_output !== false
    ||
    data.physical_transport !== false
  ) {

    throw new Error(
      "Unsafe microphone API contract",
    );
  }
}


export async function getMicrophoneTelemetry():
  Promise<MicrophoneTelemetry> {

  const response = await fetch(
    `${API_BASE}/api/microphone/telemetry`,
    {
      cache: "no-store",
    },
  );


  if (!response.ok) {

    throw new Error(
      `Microphone HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as MicrophoneTelemetry;


  verify(
    data
  );


  return data;
}
