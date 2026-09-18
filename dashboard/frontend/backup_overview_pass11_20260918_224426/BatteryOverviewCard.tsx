import type { Telemetry } from "../../types";

export function BatteryOverviewCard({
  t,
}: {
  t: Telemetry;
}) {
  const percentage = Math.max(
    0,
    Math.min(
      100,
      Math.round(t.battery.percentage),
    ),
  );

  const degrees = percentage * 3.6;

  const stateClass =
    t.battery.bms_ok
      ? "is-good"
      : "is-fault";

  return (
    <section className="overview-v3-card overview-bms-harmonic">
      <header className="overview-v3-header overview-bms-header">
        <div className="overview-bms-title">
          <strong>Battery / BMS</strong>
          <span>Power System</span>
        </div>

        <span className={`overview-bms-health ${stateClass}`}>
          <i />
          {t.battery.bms_ok ? "HEALTHY" : "FAULT"}
        </span>
      </header>

      <div className="overview-bms-harmonic-body">

        <div className="overview-bms-gauge-column">
          <div
            className="overview-bms-gauge"
            style={{
              background:
                `conic-gradient(
                  #35dca0 0deg,
                  #36a9e8 ${degrees}deg,
                  rgba(118, 151, 177, .18) ${degrees}deg,
                  rgba(118, 151, 177, .18) 360deg
                )`,
            }}
          >
            <div className="overview-bms-gauge-center">
              <strong>{percentage}%</strong>

              <span>
                {t.battery.state}
              </span>
            </div>
          </div>

          <div className="overview-bms-soc-label">
            STATE OF CHARGE
          </div>
        </div>

        <div className="overview-bms-metric-list">

          <div className="overview-bms-metric-row">
            <span>Voltage</span>
            <strong>{t.battery.voltage.toFixed(1)} V</strong>
          </div>

          <div className="overview-bms-metric-row">
            <span>Current</span>
            <strong>{t.battery.current.toFixed(1)} A</strong>
          </div>

          <div className="overview-bms-metric-row">
            <span>Temperature</span>
            <strong>{t.battery.temperature.toFixed(1)} °C</strong>
          </div>

          <div className="overview-bms-metric-row">
            <span>State</span>
            <strong className="overview-bms-state-value">
              {t.battery.state}
            </strong>
          </div>

        </div>

      </div>
    </section>
  );
}
