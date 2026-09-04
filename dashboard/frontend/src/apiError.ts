export interface ApiErrorEnvelope {
  ok: false;

  error: {
    code: string;
    message: string;
  };

  simulation_only?: boolean;
  physical_output?: boolean;
  physical_transport?: boolean;
}


export class DashboardApiError extends Error {

  readonly status: number;

  readonly code: string;


  constructor(
    status: number,
    code: string,
    message: string,
  ) {

    super(
      message
    );


    this.name =
      "DashboardApiError";

    this.status =
      status;

    this.code =
      code;
  }
}


export async function fetchJson<T>(
  url: string,
  init?: RequestInit,
): Promise<T> {

  let response: Response;


  try {

    response =
      await fetch(
        url,
        init,
      );


  } catch {

    throw new DashboardApiError(
      0,
      "NETWORK_ERROR",
      "Backend connection unavailable",
    );
  }


  let body:
    unknown = null;


  try {

    body =
      await response.json();


  } catch {

    throw new DashboardApiError(
      response.status,
      "INVALID_JSON_RESPONSE",
      "Backend returned non-JSON data",
    );
  }


  if (!response.ok) {

    const envelope =
      body as Partial<ApiErrorEnvelope>;


    throw new DashboardApiError(
      response.status,
      envelope.error?.code
      ??
      "HTTP_ERROR",
      envelope.error?.message
      ??
      `HTTP ${response.status}`,
    );
  }


  return body as T;
}
