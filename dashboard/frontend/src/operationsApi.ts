import { fetchJson } from "./apiError";
const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


export interface FaultState {
  code: string;
  active: number;
  severity: string;
  source: string;
  summary: string;
  detail: string;
  first_seen: number;
  last_seen: number;
  last_change: number;
}


export interface FaultEvent {
  id: number;
  timestamp: number;
  code: string;
  transition: string;
  severity: string;
  source: string;
  summary: string;
  detail: string;
}


export interface FaultSummary {
  ok: boolean;
  active_count: number;
  highest_severity: string;

  counts: {
    ERROR: number;
    WARN: number;
    INFO: number;
  };

  active: FaultState[];

  simulation_only: boolean;
  physical_output: boolean;
  physical_transport: boolean;
}


export interface CommandEvent {
  id: number;
  timestamp: number;
  method: string;
  path: string;
  status_code: number;
  source: string;
}


export interface RuntimeConfig {
  schema_version: string;
  frontend_poll_ms: number;
  fault_refresh_ms: number;
  distributed_stale_after_sec: number;
  history_limit: number;
  simulation_only: boolean;
  physical_output: boolean;
  physical_transport: boolean;
}


async function jsonFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {

  return fetchJson<T>(
    `${API_BASE}${path}`,
    {
      cache:
        "no-store",

      ...init,
    },
  );
}


export async function getFaultSummary() {

  return jsonFetch<FaultSummary>(
    "/api/faults/summary"
  );
}


export async function getFaultHistory() {

  const result =
    await jsonFetch<{
      ok: boolean;
      events: FaultEvent[];
    }>(
      "/api/faults/history?limit=100"
    );


  return result.events;
}


export async function getCommandHistory() {

  const result =
    await jsonFetch<{
      ok: boolean;
      events: CommandEvent[];
    }>(
      "/api/commands/history?limit=100"
    );


  return result.events;
}


export async function getRuntimeConfig() {

  return jsonFetch<{
    ok: boolean;
    version: number;
    timestamp: number;
    config: RuntimeConfig;
  }>(
    "/api/config"
  );
}


export async function updateRuntimeConfig(
  update: Partial<RuntimeConfig>,
) {

  return jsonFetch<{
    ok: boolean;
    version: number;
    timestamp: number;
    config: RuntimeConfig;
  }>(
    "/api/config",
    {
      method:
        "POST",

      headers: {
        "Content-Type":
          "application/json",
      },

      body:
        JSON.stringify(
          update
        ),
    },
  );
}


export async function getConfigVersions() {

  return jsonFetch<{
    ok: boolean;

    versions: {
      version: number;
      timestamp: number;
      config: RuntimeConfig;
    }[];
  }>(
    "/api/config/versions?limit=20"
  );
}


export async function getConnectionStatus() {

  return jsonFetch<{
    ok: boolean;
    online: boolean;
    mode: string;
    uptime_sec: number;
    heartbeat_interval_sec: number;
    simulation_only: boolean;
    physical_output: boolean;
    physical_transport: boolean;
  }>(
    "/api/connection/status"
  );
}


export function healthWebSocketUrl() {

  const url = new URL(
    API_BASE,
    window.location.origin,
  );


  url.protocol =
    url.protocol === "https:"
      ?
      "wss:"
      :
      "ws:";


  url.pathname =
    "/ws/health";

  url.search =
    "";

  url.hash =
    "";


  return url.toString();
}
