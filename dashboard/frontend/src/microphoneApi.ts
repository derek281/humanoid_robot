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
    !Number.isFinite(
      data.timestamp_unix
    )
    ||
    !Number.isFinite(
      data.frame_count
    )
    ||
    !Number.isFinite(
      data.channel_count
    )
    ||
    !Number.isFinite(
      data.configured_rate_hz
    )
    ||
    !Number.isFinite(
      data.doa_deg
    )
    ||
    !Number.isFinite(
      data.average_level
    )
    ||
    !Array.isArray(
      data.levels
    )
  ) {

    throw new Error(
      "Invalid microphone API contract",
    );
  }


  if (
    data.physical_microphone
    &&
    data.virtual_fixture
  ) {

    throw new Error(
      "Conflicting microphone source contract",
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
