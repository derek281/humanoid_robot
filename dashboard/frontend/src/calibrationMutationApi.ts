import type {
  CalibrationCommandJointName,
} from "./calibrationDataModel";

const API_ROOT = "/api/calibration";

async function requestJson(
  path: string,
  method: "POST" | "PUT",
  body: unknown,
): Promise<unknown> {
  const response = await fetch(
    `${API_ROOT}${path}`,
    {
      method,
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    },
  );

  const rawText = await response.text();
  let payload: unknown = null;

  if (rawText.length > 0) {
    try {
      payload = JSON.parse(rawText);
    } catch {
      payload = rawText;
    }
  }

  if (!response.ok) {
    let message =
      `${method} ${path} failed (${response.status})`;

    if (
      typeof payload === "object"
      && payload !== null
      && "detail" in payload
    ) {
      const detail =
        (payload as { detail?: unknown }).detail;

      if (typeof detail === "string") {
        message = detail;
      }
    } else if (typeof payload === "string") {
      message = payload;
    }

    throw new Error(message);
  }

  return payload;
}

function jointPath(
  jointName: CalibrationCommandJointName,
): string {
  return `/joints/${encodeURIComponent(jointName)}`;
}

export const calibrationMutationApi = {
  updateMapping(
    jointName: CalibrationCommandJointName,
    canNumber: 0 | 1,
    motorId: number,
  ): Promise<unknown> {
    return requestJson(
      `${jointPath(jointName)}/mapping`,
      "PUT",
      {
        can_number: canNumber,
        motor_id: motorId,
      },
    );
  },

  clearMapping(
    jointName: CalibrationCommandJointName,
  ): Promise<unknown> {
    return requestJson(
      `${jointPath(jointName)}/mapping`,
      "PUT",
      {
        can_number: null,
        motor_id: null,
      },
    );
  },

  calibrateAdjustment(
    jointName: CalibrationCommandJointName,
    rawPositionRad: number,
  ): Promise<unknown> {
    return requestJson(
      `${jointPath(jointName)}/calibrate`,
      "POST",
      {
        raw_position_rad: rawPositionRad,
      },
    );
  },

  updateLimits(
    jointName: CalibrationCommandJointName,
    minimum: number,
    maximum: number,
  ): Promise<unknown> {
    return requestJson(
      `${jointPath(jointName)}/limits`,
      "PUT",
      {
        calibrated_limit_min_rad: minimum,
        calibrated_limit_max_rad: maximum,
      },
    );
  },

  clearLimits(
    jointName: CalibrationCommandJointName,
  ): Promise<unknown> {
    return requestJson(
      `${jointPath(jointName)}/limits`,
      "PUT",
      {
        calibrated_limit_min_rad: null,
        calibrated_limit_max_rad: null,
      },
    );
  },
};
