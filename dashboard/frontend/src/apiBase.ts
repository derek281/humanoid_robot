/**
 * Base URL of the dashboard FastAPI backend.
 *
 * The production dashboard is served by the same FastAPI process that
 * serves the API (runtime/windevpc.sh, FASTAPI_PORT), so the default is
 * same-origin ("" -> relative "/api/..." URLs). This keeps the dashboard
 * working on whatever port the backend uses and prevents it from talking
 * to another robot's backend that happens to own a hard-coded port
 * (e.g. the Booster T2 dashboard on :8000).
 *
 * VITE_API_BASE (or the legacy VITE_API_BASE_URL) overrides it at build time.
 */
const configured: string | undefined =
  import.meta.env.VITE_API_BASE || import.meta.env.VITE_API_BASE_URL || undefined;

export const API_BASE: string = (configured ?? "").replace(/\/$/, "");
