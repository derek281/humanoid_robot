import type { Telemetry } from "../../types";

export function BatteryOverviewCard({
  t,
}: {
  t: Telemetry;
}) {
  const percentage = Math.max(
    0,
    Math.min(100, Math.round(t.battery.percentage)),
  );

  return (
    <section className="overview-v3-card">
      <header className="overview-v3-header">
        <strong>Battery / BMS</strong>

        <span className={t.battery.bms_ok ? "state-good" : "state-fault"}>
          {t.battery.bms_ok ? "HEALTHY" : "FAULT"}
        </span>
      </header>

      <div className="overview-bms-content">
        <div
          className="overview-battery-ring"
          style={{
            background:
              `conic-gradient(
                #32d98f 0deg,
                #2f9dff ${percentage * 3.6}deg,
                rgba(255,255,255,.08) ${percentage * 3.6}deg
              )`,
          }}
        >
          <div>
            <strong>{percentage}%</strong>
            <span>{t.battery.state}</span>
          </div>
        </div>

        <div className="overview-v3-metrics">
          <div>
            <span>Voltage</span>
            <strong>{t.battery.voltage.toFixed(1)} V</strong>
          </div>

          <div>
            <span>Current</span>
            <strong>{t.battery.current.toFixed(1)} A</strong>
          </div>

          <div>
            <span>Temperature</span>
            <strong>{t.battery.temperature.toFixed(1)} °C</strong>
          </div>

          <div>
            <span>State</span>
            <strong>{t.battery.state}</strong>
          </div>
        </div>
      </div>
    </section>
  );
}
