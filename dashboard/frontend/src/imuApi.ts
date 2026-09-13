const API_BASE =
  import.meta.env.VITE_API_BASE
  ??
  `${window.location.protocol}//${window.location.hostname}:8000`;


interface ImuVirtualSafetyContract {
  simulation_only: boolean;
  physical_sensor: boolean;
  physical_output: boolean;
  physical_transport: boolean;
}


export interface ImuStatus
  extends ImuVirtualSafetyContract {

  ok: boolean;
  online: boolean;

  age_sec?: number;

  model?: string;
  frame_id?: string;

  configured_rate_hz?: number;
  observed_rate_hz?: number;
  browser_snapshot_rate_hz?: number;

  virtual_fixture?: boolean;
}


export interface ImuOrientation
  extends ImuVirtualSafetyContract {

  timestamp_unix: number;

  frame_count: number;

  model: string;

  source_topic: string;

  frame_id: string;

  configured_rate_hz: number;

  observed_rate_hz:
    number | null;

  browser_snapshot_rate_hz:
    number;


  quaternion: {
    x: number;
    y: number;
    z: number;
    w: number;
  };


  euler_rad: {
    roll: number;
    pitch: number;
    yaw: number;
  };


  euler_deg: {
    roll: number;
    pitch: number;
    yaw: number;
  };


  angular_velocity_rad_s: {
    x: number;
    y: number;
    z: number;
  };


  linear_acceleration_m_s2: {
    x: number;
    y: number;
    z: number;
  };


  virtual_fixture: boolean;
}


function verifyVirtualSafety(
  data: ImuVirtualSafetyContract,
): void {

  if (
    data.simulation_only !== true
    ||
    data.physical_sensor !== false
    ||
    data.physical_output !== false
    ||
    data.physical_transport !== false
  ) {

    throw new Error(
      "Unsafe virtual IMU API contract",
    );
  }
}


export async function getImuStatus():
  Promise<ImuStatus> {

  const response =
    await fetch(
      `${API_BASE}/api/imu/status`,
      {
        cache: "no-store",
      },
    );


  if (!response.ok) {

    throw new Error(
      `IMU status HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as ImuStatus;


  verifyVirtualSafety(
    data,
  );


  return data;
}


export async function getImuOrientation():
  Promise<ImuOrientation> {

  const response =
    await fetch(
      `${API_BASE}/api/imu/orientation`,
      {
        cache: "no-store",
      },
    );


  if (!response.ok) {

    throw new Error(
      `IMU orientation HTTP ${response.status}`,
    );
  }


  const data =
    (
      await response.json()
    ) as ImuOrientation;


  verifyVirtualSafety(
    data,
  );


  return data;
}
