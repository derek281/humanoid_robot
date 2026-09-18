import type { Telemetry } from "../../types";

export function JointOverviewCard({
  t,
}: {
  t: Telemetry;
}) {
  const avg =
    t.joints.length > 0
      ? t.joints.reduce(
          (sum, joint) => sum + joint.temperature,
          0,
        ) / t.joints.length
      : 0;

  const max =
    t.joints.length > 0
      ? Math.max(...t.joints.map(j => j.temperature))
      : 0;

  return (
    <section className="overview-v3-card">
      <header className="overview-v3-header">
        <strong>Joint Status</strong>

        <span className={t.joints.length ? "state-good" : "state-wait"}>
          {t.joints.length ? "ACTIVE" : "WAITING"}
        </span>
      </header>

      <div className="overview-joint-content">
        <div className="overview-joint-robot">
          <img
            src="/robot1.png"
            alt="Humanoid robot joint layout"
          />
        </div>

        <div className="overview-v3-metrics">
          <div>
            <span>Command joints</span>
            <strong>23</strong>
          </div>

          <div>
            <span>State joints</span>
            <strong>{t.joints.length}</strong>
          </div>

          <div>
            <span>Average temperature</span>
            <strong>{avg.toFixed(1)} °C</strong>
          </div>

          <div>
            <span>Max temperature</span>
            <strong>{max.toFixed(1)} °C</strong>
          </div>
        </div>
      </div>
    </section>
  );
}
