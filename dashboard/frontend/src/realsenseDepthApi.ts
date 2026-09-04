const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://127.0.0.1:8000";


export interface RealSenseDepthStatus {

  ok: boolean;

  online: boolean;

  age_sec?: number;

  frame_count?: number;

  width?: number;

  height?: number;

  source_encoding?: string;

  browser_encoding?: string;

  depth_unit?: string;

  minimum_depth_mm?: number;

  maximum_depth_mm?: number;

  valid_pixels?: number;

  total_pixels?: number;

  valid_ratio?: number;

  visualization_min_mm?: number;

  visualization_max_mm?: number;

  simulation_only: boolean;

  virtual_fixture?: boolean;

  physical_camera: boolean;

  physical_output: boolean;

  physical_transport: boolean;
}


export async function getRealSenseDepthStatus():
  Promise<RealSenseDepthStatus> {

  const response=await fetch(
    `${API_BASE}/api/realsense/depth/status`,
    {
      cache: "no-store",
    },
  );


  if (!response.ok) {

    throw new Error(
      `RealSense depth status HTTP ${response.status}`,
    );
  }


  const data=
    (
      await response.json()
    ) as RealSenseDepthStatus;


  if (
    data.physical_camera !== false
    ||
    data.physical_output !== false
    ||
    data.physical_transport !== false
  ) {

    throw new Error(
      "Unsafe RealSense depth response contract",
    );
  }


  return data;
}


export function getRealSenseDepthFrameUrl():
  string {

  return (
    `${API_BASE}/api/realsense/depth/frame`
  );
}
