import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ??
  "http://localhost:8000";

type SpeakerState = {
  online?: boolean;
  device_connected?: boolean;
  playback_active?: boolean;
  gain?: number;
  muted?: boolean;
  playback_state?: string;
  queue_frames?: number;
  frames_received?: number;
  frames_played?: number;
  dropped_frames?: number;
  stale_frames?: number;
  sample_rate?: number;
  channels?: number;
  samples_per_channel?: number;
  encoding?: string;
  backend?: string;
  device?: string;
  status?: string;
  state_topic?: string;
};

async function apiJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(
    `${API_BASE}${path}`,
    {
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      ...init,
    },
  );

  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) message = String(body.detail);
    } catch {}
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

function Row({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        gap: 16,
        padding: "7px 0",
        borderBottom: "1px solid rgba(255,255,255,.06)",
      }}
    >
      <span style={{ opacity: 0.68 }}>{label}</span>
      <strong style={{ textAlign: "right" }}>{value}</strong>
    </div>
  );
}

export function SpeakerControlBox() {
  const [state, setState] = useState<SpeakerState | null>(null);
  const [gain, setGain] = useState(0.7);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const editing = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const next = await apiJson<SpeakerState>(
        "/api/speaker/state",
      );
      setState(next);
      setError(null);

      if (!editing.current && typeof next.gain === "number") {
        setGain(next.gain);
      }
    } catch (exc) {
      setError(
        exc instanceof Error
          ? exc.message
          : "Speaker state unavailable",
      );
    }
  }, []);

  useEffect(() => {
    void refresh();

    const id = window.setInterval(
      () => void refresh(),
      500,
    );

    return () => window.clearInterval(id);
  }, [refresh]);

  const applyGain = async () => {
    setBusy(true);
    try {
      await apiJson(
        "/api/speaker/gain",
        {
          method: "POST",
          body: JSON.stringify({ gain }),
        },
      );
      setError(null);
      window.setTimeout(() => void refresh(), 150);
    } catch (exc) {
      setError(
        exc instanceof Error ? exc.message : "Gain command failed",
      );
    } finally {
      editing.current = false;
      setBusy(false);
    }
  };

  const toggleMute = async () => {
    setBusy(true);
    try {
      await apiJson(
        "/api/speaker/mute",
        {
          method: "POST",
          body: JSON.stringify({
            mute: !(state?.muted === true),
          }),
        },
      );
      setError(null);
      window.setTimeout(() => void refresh(), 150);
    } catch (exc) {
      setError(
        exc instanceof Error ? exc.message : "Mute command failed",
      );
    } finally {
      setBusy(false);
    }
  };

  const stopPlayback = async () => {
    setBusy(true);
    try {
      await apiJson(
        "/api/speaker/stop",
        {
          method: "POST",
          body: "{}",
        },
      );
      setError(null);
      window.setTimeout(() => void refresh(), 150);
    } catch (exc) {
      setError(
        exc instanceof Error ? exc.message : "Stop command failed",
      );
    } finally {
      setBusy(false);
    }
  };

  const online = state?.online === true;
  const muted = state?.muted === true;

  return (
    <section className="card" style={{ padding: 20 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          gap: 16,
          alignItems: "flex-start",
          marginBottom: 18,
        }}
      >
        <div>
          <h3 style={{ margin: 0 }}>Speaker Control</h3>
          <p style={{ margin: "5px 0 0", opacity: 0.62 }}>
            Layer 02-07 · /speaker/state
          </p>
        </div>

        <span className={online ? "badge good" : "badge warn"}>
          {online ? "ONLINE" : "OFFLINE"}
        </span>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns:
            "repeat(auto-fit,minmax(270px,1fr))",
          gap: 22,
        }}
      >
        <div>
          <label
            style={{
              display: "flex",
              justifyContent: "space-between",
              fontWeight: 700,
              marginBottom: 8,
            }}
          >
            <span>Volume / Gain</span>
            <span>{Math.round(gain * 100)}%</span>
          </label>

          <input
            type="range"
            min="0"
            max="1"
            step="0.01"
            value={gain}
            disabled={busy}
            onPointerDown={() => {
              editing.current = true;
            }}
            onChange={(e) => {
              editing.current = true;
              setGain(Number(e.target.value));
            }}
            onPointerUp={() => void applyGain()}
            onKeyUp={() => void applyGain()}
            style={{
              width: "100%",
              marginBottom: 16,
            }}
          />

          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: 10,
              marginBottom: 18,
            }}
          >
            <button
              className={muted ? "button primary" : "button"}
              disabled={busy || !online}
              onClick={() => void toggleMute()}
            >
              {muted ? "Unmute" : "Mute"}
            </button>

            <button
              className="button danger"
              disabled={busy || !online}
              onClick={() => void stopPlayback()}
            >
              Stop Playback
            </button>

            <button
              className="button"
              disabled={busy}
              onClick={() => void refresh()}
            >
              Refresh
            </button>
          </div>

          <Row label="Backend" value={state?.backend ?? "--"} />
          <Row label="Device" value={state?.device ?? "--"} />
          <Row
            label="Device connected"
            value={state?.device_connected ? "YES" : "NO"}
          />
          <Row
            label="Playback"
            value={state?.playback_state ?? "--"}
          />
          <Row label="Status" value={state?.status ?? "--"} />
        </div>

        <div>
          <Row
            label="PCM"
            value={
              state?.sample_rate &&
              state?.channels &&
              state?.samples_per_channel
                ? `${state.sample_rate} Hz · ${state.channels} ch · ${state.samples_per_channel} samples`
                : "--"
            }
          />
          <Row label="Encoding" value={state?.encoding ?? "--"} />
          <Row
            label="Frames received"
            value={String(state?.frames_received ?? "--")}
          />
          <Row
            label="Frames played"
            value={String(state?.frames_played ?? "--")}
          />
          <Row
            label="Dropped"
            value={String(state?.dropped_frames ?? "--")}
          />
          <Row
            label="Stale"
            value={String(state?.stale_frames ?? "--")}
          />
          <Row
            label="Queue"
            value={String(state?.queue_frames ?? "--")}
          />
          <Row
            label="ROS state topic"
            value={state?.state_topic ?? "--"}
          />
        </div>
      </div>

      {error && (
        <div
          style={{
            marginTop: 14,
            padding: 10,
            borderRadius: 8,
            background: "rgba(239,107,115,.1)",
          }}
        >
          {error}
        </div>
      )}
    </section>
  );
}

export function SettingsTab() {
  return (
    <div
      className="settings-page-stack"
      style={{
        display: "grid",
        gap: 16,
      }}
    >
      <SpeakerControlBox />
    </div>
  );
}

export default SettingsTab;
