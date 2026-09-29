import type { Telemetry } from "../../types";

export function BatteryOverviewCard({
  t,
}: {
  t: Telemetry;
}) {
  const battery = t.battery;

  const percentage =
    battery.percentage == null
      ? null
      : Math.max(
          0,
          Math.min(
            100,
            Math.round(
              battery.percentage,
            ),
          ),
        );

  const degrees =
    percentage == null
      ? 0
      : percentage * 3.6;

  const percentageText =
    percentage == null
      ? "N/A"
      : `${percentage}%`;

  const voltageText =
    battery.voltage == null
      ? "N/A"
      : `${battery.voltage.toFixed(1)} V`;

  const currentText =
    battery.current == null
      ? "N/A"
      : `${battery.current.toFixed(1)} A`;

  const temperatureText =
    battery.temperature == null
      ? "N/A"
      : `${battery.temperature.toFixed(1)} °C`;

  const valid =
    battery.bms_ok
    &&
    battery.state_valid
    &&
    battery.present
    &&
    battery.input_fresh;

  const stateClass =
    valid
      ? "is-good"
      : "is-fault";

  const healthText =
    valid
      ? "HEALTHY"
      : (
          battery.health_state_name
          &&
          battery.health_state_name !== "UNKNOWN"
            ? battery.health_state_name
            : "FAULT"
        );

  const stateText =
    battery.state
    ||
    battery.health_state_name
    ||
    "UNKNOWN";

  return (
    <section
      className="overview-v3-card overview-bms-harmonic"
    >
      <header
        className="overview-v3-header overview-bms-header"
      >
        <div className="overview-bms-title">
          <strong>Battery</strong>
          <span>Power System</span>
        </div>

        <span
          className={
            `overview-bms-health ${stateClass}`
          }
        >
          <i />
          {healthText}
        </span>
      </header>

      <div className="overview-bms-harmonic-body">

        <div className="overview-bms-gauge-column">
          <div
            className="overview-bms-gauge"
            style={{
              background:
                percentage == null
                  ?
                    `conic-gradient(
                      rgba(118, 151, 177, .18) 0deg,
                      rgba(118, 151, 177, .18) 360deg
                    )`
                  :
                    `conic-gradient(
                      #35dca0 0deg,
                      #36a9e8 ${degrees}deg,
                      rgba(118, 151, 177, .18) ${degrees}deg,
                      rgba(118, 151, 177, .18) 360deg
                    )`,
            }}
          >
            <div className="overview-bms-gauge-center">
              <strong>
                {percentageText}
              </strong>

              <span>
                {stateText}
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
            <strong>
              {voltageText}
            </strong>
          </div>

          <div className="overview-bms-metric-row">
            <span>Current</span>
            <strong>
              {currentText}
            </strong>
          </div>

          <div className="overview-bms-metric-row">
            <span>Temperature</span>
            <strong>
              {temperatureText}
            </strong>
          </div>

          <div className="overview-bms-metric-row">
            <span>State</span>

            <strong className="overview-bms-state-value">
              {stateText}
            </strong>
          </div>

        </div>
      </div>
    </section>
  );
}
