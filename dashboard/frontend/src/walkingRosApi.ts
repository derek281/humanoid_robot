const API_BASE =
  import.meta.env.VITE_API_BASE ?? "";


export type WalkingRosStatus = {
  ok: boolean;
  mode: string;
  topic: string;
  simulation_only: boolean;
  physical_output: boolean;
  physical_transport: boolean;
  real_robot: boolean;
};


export type WalkingCommandResponse = {
  ok: boolean;
  topic: string;
  simulation_only: boolean;
  physical_output: boolean;
  physical_transport: boolean;
  real_robot: boolean;
};


async function checkResponse(
  response: Response,
) {

  if (!response.ok) {

    const text =
      await response.text();

    throw new Error(
      `HTTP ${response.status}: ${text}`,
    );
  }

  return response;
}


export async function getWalkingRosStatus():
Promise<WalkingRosStatus> {

  const response =
    await fetch(
      `${API_BASE}/api/walking/ros/status`,
    );

  await checkResponse(
    response,
  );

  return response.json();
}


export async function sendWalkingCommand(
  linearX: number,
  linearY: number,
  angularZ: number,
):
Promise<WalkingCommandResponse> {

  const response =
    await fetch(
      `${API_BASE}/api/walking/ros/command`,
      {
        method: "POST",

        headers: {
          "Content-Type":
            "application/json",
        },

        body: JSON.stringify({
          linear_x: linearX,
          linear_y: linearY,
          angular_z: angularZ,
        }),
      },
    );

  await checkResponse(
    response,
  );

  return response.json();
}


export async function sendWalkingStop():
Promise<WalkingCommandResponse> {

  const response =
    await fetch(
      `${API_BASE}/api/walking/ros/stop`,
      {
        method: "POST",
      },
    );

  await checkResponse(
    response,
  );

  return response.json();
}
