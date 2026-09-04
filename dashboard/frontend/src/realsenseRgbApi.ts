const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://127.0.0.1:8000";


export interface RealSenseRgbStatus {
  ok: boolean;
  online: boolean;
  age_sec?: number;
  frame_count?: number;
  width?: number;
  height?: number;
  encoding?: string;

  simulation_only: boolean;
  physical_camera: boolean;
  physical_output: boolean;
  physical_transport: boolean;
}


export async function getRealSenseRgbStatus():
  Promise<RealSenseRgbStatus> {

  const response = await fetch(
    `${API_BASE}/api/realsense/rgb/status`,
    {
      cache: "no-store",
    },
  );


  if (!response.ok) {
    throw new Error(
      `RealSense RGB status HTTP ${response.status}`,
    );
  }


  const data =
    (await response.json()) as RealSenseRgbStatus;


  if (
    data.physical_camera !== false ||
    data.physical_output !== false ||
    data.physical_transport !== false
  ) {

    throw new Error(
      "Unsafe RealSense RGB response contract",
    );
  }


  return data;
}


export function getRealSenseRgbFrameUrl(): string {

  return (
    `${API_BASE}/api/realsense/rgb/frame`
  );
}
