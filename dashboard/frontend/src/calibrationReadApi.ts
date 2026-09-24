import {
  assertCalibrationTableContract,
  isCalibrationCommandJointName,
  type CalibrationCanNumber,
  type CalibrationCommandJointName,
  type CalibrationContractResponse,
  type CalibrationDirection,
  type CalibrationJointRecord,
  type CalibrationTableResponse,
} from "./calibrationDataModel";

const BASE = "/api/calibration";

type UnknownRecord = Record<string, unknown>;

function isRecord(
  value: unknown,
): value is UnknownRecord {
  return (
    typeof value === "object"
    && value !== null
    && !Array.isArray(value)
  );
}

function finiteNumber(
  value: unknown,
  field: string,
): number {
  const number = Number(value);

  if (!Number.isFinite(number)) {
    throw new Error(
      `Invalid finite number for ${field}`,
    );
  }

  return number;
}

function nullableFiniteNumber(
  value: unknown,
  field: string,
): number | null {
  if (value === null || value === undefined) {
    return null;
  }

  return finiteNumber(
    value,
    field,
  );
}

function integerNumber(
  value: unknown,
  field: string,
): number {
  const number = Number(value);

  if (
    !Number.isInteger(number)
  ) {
    throw new Error(
      `Invalid integer for ${field}`,
    );
  }

  return number;
}

function nullableInteger(
  value: unknown,
  field: string,
): number | null {
  if (value === null || value === undefined) {
    return null;
  }

  return integerNumber(
    value,
    field,
  );
}

function asDirection(
  value: unknown,
): CalibrationDirection {
  if (value === 1 || value === -1) {
    return value;
  }

  throw new Error(
    `Invalid calibration direction: ${String(value)}`,
  );
}

function asCanNumber(
  value: unknown,
): CalibrationCanNumber | null {
  if (value === null || value === undefined) {
    return null;
  }

  if (value === 0 || value === 1) {
    return value;
  }

  throw new Error(
    `Invalid CAN number: ${String(value)}`,
  );
}

function rowValue(
  row: UnknownRecord,
  key: string,
  fallback?: string,
): unknown {
  if (key in row) {
    return row[key];
  }

  if (
    fallback
    && fallback in row
  ) {
    return row[fallback];
  }

  return undefined;
}

function normalizeJointRow(
  value: unknown,
  fallbackIndex: number,
): CalibrationJointRecord {
  if (!isRecord(value)) {
    throw new Error(
      `Calibration row ${fallbackIndex} is not an object`,
    );
  }

  const rawJointName =
    rowValue(
      value,
      "joint_name",
      "name",
    );

  if (
    typeof rawJointName !== "string"
    || !isCalibrationCommandJointName(
      rawJointName,
    )
  ) {
    throw new Error(
      `Invalid calibration joint name: ${String(rawJointName)}`,
    );
  }

  const rawIndex =
    rowValue(
      value,
      "index",
    );

  const index =
    rawIndex === undefined
      ? fallbackIndex
      : integerNumber(
          rawIndex,
          `${rawJointName}.index`,
        );

  const originalMin =
    rowValue(
      value,
      "original_min_rad",
      "engineering_min_rad",
    );

  const originalMax =
    rowValue(
      value,
      "original_max_rad",
      "engineering_max_rad",
    );

  const effectiveMin =
    rowValue(
      value,
      "effective_min_rad",
    );

  const effectiveMax =
    rowValue(
      value,
      "effective_max_rad",
    );

  return {
    ...value,

    index,
    joint_name: rawJointName,

    can_number: asCanNumber(
      rowValue(
        value,
        "can_number",
      ),
    ),

    motor_id: nullableInteger(
      rowValue(
        value,
        "motor_id",
      ),
      `${rawJointName}.motor_id`,
    ),

    direction: asDirection(
      rowValue(
        value,
        "direction",
      ),
    ),

    adjust_rad: finiteNumber(
      rowValue(
        value,
        "adjust_rad",
      ),
      `${rawJointName}.adjust_rad`,
    ),

    calibrated_limit_min_rad:
      nullableFiniteNumber(
        rowValue(
          value,
          "calibrated_limit_min_rad",
          "calibrated_min_rad",
        ),
        `${rawJointName}.calibrated_limit_min_rad`,
      ),

    calibrated_limit_max_rad:
      nullableFiniteNumber(
        rowValue(
          value,
          "calibrated_limit_max_rad",
          "calibrated_max_rad",
        ),
        `${rawJointName}.calibrated_limit_max_rad`,
      ),

    calibrated:
      rowValue(
        value,
        "calibrated",
      ) === true,

    original_min_rad: finiteNumber(
      originalMin,
      `${rawJointName}.original_min_rad`,
    ),

    original_max_rad: finiteNumber(
      originalMax,
      `${rawJointName}.original_max_rad`,
    ),

    effective_min_rad: finiteNumber(
      effectiveMin,
      `${rawJointName}.effective_min_rad`,
    ),

    effective_max_rad: finiteNumber(
      effectiveMax,
      `${rawJointName}.effective_max_rad`,
    ),
  };
}

async function getJson(
  path: string,
): Promise<unknown> {
  const response = await fetch(
    `${BASE}${path}`,
    {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
    },
  );

  if (!response.ok) {
    const body = await response
      .text()
      .catch(
        () => "",
      );

    throw new Error(
      `Calibration GET ${path} failed: `
      + `${response.status} ${response.statusText}`
      + (
        body
          ? ` — ${body.slice(0, 300)}`
          : ""
      ),
    );
  }

  return response.json();
}

export function normalizeCalibrationTable(
  payload: unknown,
): CalibrationTableResponse {
  if (!isRecord(payload)) {
    throw new Error(
      "Calibration table response is not an object",
    );
  }

  const sourceRows =
    Array.isArray(payload.joints)
      ? payload.joints
      : Array.isArray(payload.rows)
        ? payload.rows
        : null;

  if (sourceRows === null) {
    throw new Error(
      "Calibration table response has no joints/rows array",
    );
  }

  const joints = sourceRows.map(
    normalizeJointRow,
  );

  const mappedCount =
    payload.mapped_count === undefined
      ? joints.filter(
          (row) => (
            row.can_number !== null
            && row.motor_id !== null
          ),
        ).length
      : integerNumber(
          payload.mapped_count,
          "mapped_count",
        );

  const calibratedCount =
    payload.calibrated_count === undefined
      ? joints.filter(
          (row) => row.calibrated,
        ).length
      : integerNumber(
          payload.calibrated_count,
          "calibrated_count",
        );

  const calibratedLimitCount =
    payload.calibrated_limit_count === undefined
      ? joints.filter(
          (row) => (
            row.calibrated_limit_min_rad !== null
            && row.calibrated_limit_max_rad !== null
          ),
        ).length
      : integerNumber(
          payload.calibrated_limit_count,
          "calibrated_limit_count",
        );

  const table: CalibrationTableResponse = {
    ...payload,
    joint_count: 23,
    mapped_count: mappedCount,
    calibrated_count: calibratedCount,
    calibrated_limit_count: calibratedLimitCount,
    joints,
  };

  assertCalibrationTableContract(
    table,
  );

  return table;
}

function normalizeContract(
  payload: unknown,
): CalibrationContractResponse {
  if (!isRecord(payload)) {
    throw new Error(
      "Calibration contract response is not an object",
    );
  }

  if (
    payload.command_joint_count !== 23
  ) {
    throw new Error(
      `Calibration contract joint count=${String(
        payload.command_joint_count,
      )}; expected 23`,
    );
  }

  if (
    payload.authorization_policy
    !== "JOINT_LIMIT_ONLY"
  ) {
    throw new Error(
      `Unexpected calibration authorization policy: ${String(
        payload.authorization_policy,
      )}`,
    );
  }

  return payload as unknown as CalibrationContractResponse;
}

export const calibrationReadApi = {
  contract: async (): Promise<CalibrationContractResponse> => (
    normalizeContract(
      await getJson(
        "/contract",
      ),
    )
  ),

  table: async (): Promise<CalibrationTableResponse> => (
    normalizeCalibrationTable(
      await getJson(
        "/table",
      ),
    )
  ),

  joint: async (
    jointName: CalibrationCommandJointName,
  ): Promise<CalibrationJointRecord> => (
    normalizeJointRow(
      await getJson(
        `/joints/${encodeURIComponent(jointName)}`,
      ),
      0,
    )
  ),
};
