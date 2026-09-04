const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface LidarStatus {
  ok: boolean;

  online: boolean;

  age_sec?: number;

  model?: string;

  scan_mode?: string;

  frame_id?: string;

  configured_rate_hz?: number;

  sample_count?: number;

  valid_count?: number;

  range_min_m?: number;

  range_max_m?: number;

  minimum_range_m?: number | null;

  maximum_range_m?: number | null;

  simulation_only: boolean;

  virtual_fixture?: boolean;

  physical_sensor: boolean;

  physical_output: boolean;

  physical_transport: boolean;
}


export interface LidarScan {
  schema_version?: string;

  timestamp_unix: number;

  frame_count: number;

  model: string;

  scan_mode: string;

  source_topic?: string;

  frame_id: string;

  angle_min: number;

  angle_max: number;

  angle_increment: number;

  scan_time: number;

  range_min_m: number;

  range_max_m: number;

  sample_count: number;

  valid_count: number;

  minimum_range_m: number | null;

  maximum_range_m: number | null;

  ranges: Array<number | null>;

  configured_rate_hz: number;

  simulation_only: boolean;

  virtual_fixture: boolean;

  physical_sensor: boolean;

  physical_output: boolean;

  physical_transport: boolean;
}


type VirtualLidarContract = {
  simulation_only: boolean;

  physical_sensor: boolean;

  physical_output: boolean;

  physical_transport: boolean;
};


function verifyVirtualSafety(
  value: VirtualLidarContract,
): void {

  if (
    value.simulation_only !== true
    ||
    value.physical_sensor !== false
    ||
    value.physical_output !== false
    ||
    value.physical_transport !== false
  ) {

    throw new Error(
      "Unsafe virtual LiDAR API contract",
    );
  }
}


export async function getLidarStatus():
  Promise<LidarStatus> {

  const response = await fetch(
    `${API_BASE}/api/lidar/status`,
    {
      cache: "no-store",
    },
  );


  if (!response.ok) {

    throw new Error(
      `LiDAR status HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as LidarStatus;


  verifyVirtualSafety(
    data,
  );


  return data;
}


export async function getLidarScan():
  Promise<LidarScan> {

  const response = await fetch(
    `${API_BASE}/api/lidar/scan`,
    {
      cache: "no-store",
    },
  );


  if (!response.ok) {

    throw new Error(
      `LiDAR scan HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as LidarScan;


  verifyVirtualSafety(
    data,
  );


  return data;
}
