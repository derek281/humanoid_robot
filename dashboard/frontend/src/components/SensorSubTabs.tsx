import {
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";

type SensorSubTab =
  | "lidar"
  | "imu"
  | "realsense"
  | "microphone";

interface SensorTabDefinition {
  id: SensorSubTab;
  index: string;
  title: string;
  subtitle: string;
  type: string;
  glyph: string;
}

const SENSOR_TABS: SensorTabDefinition[] = [
  {
    id: "lidar",
    index: "01",
    title: "SLAMTEC LPX-T1M4",
    subtitle: "360° spatial ranging",
    type: "LiDAR",
    glyph: "◎",
  },
  {
    id: "imu",
    index: "02",
    title: "MicroStrain 3DM-GX5-25",
    subtitle: "Attitude · motion · acceleration",
    type: "IMU",
    glyph: "✥",
  },
  {
    id: "realsense",
    index: "03",
    title: "Intel RealSense D435i",
    subtitle: "Color · depth perception",
    type: "RGB-D",
    glyph: "◉",
  },
  {
    id: "microphone",
    index: "04",
    title: "XVF3800 4-MIC",
    subtitle: "DOA · VAD · channel levels",
    type: "AUDIO",
    glyph: "≋",
  },
];

function initialSensorTab(): SensorSubTab {
  try {
    const stored =
      window.sessionStorage.getItem(
        "humanoid.sensorSubTab",
      );

    if (
      stored === "lidar"
      ||
      stored === "imu"
      ||
      stored === "realsense"
      ||
      stored === "microphone"
    ) {
      return stored;
    }
  } catch {
    // sessionStorage is optional.
  }

  return "lidar";
}

export default function SensorSubTabs() {
  const [
    activeTab,
    setActiveTab,
  ] = useState<SensorSubTab>(
    initialSensorTab,
  );

  const refs =
    useRef<
      Partial<
        Record<
          SensorSubTab,
          HTMLButtonElement
        >
      >
    >({});

  useLayoutEffect(
    () => {
      const page =
        document.querySelector<HTMLElement>(
          ".sensors-page-stack.sensor-mission-control",
        );

      if (!page) {
        return;
      }

      page.dataset.sensorSubtab =
        activeTab;

      try {
        window.sessionStorage.setItem(
          "humanoid.sensorSubTab",
          activeTab,
        );
      } catch {
        // sessionStorage is optional.
      }
    },
    [
      activeTab,
    ],
  );

  const activate =
    (
      id: SensorSubTab,
    ) => {
      setActiveTab(
        id,
      );
    };

  const onKeyDown =
    (
      event:
        KeyboardEvent<HTMLButtonElement>,
      current:
        SensorSubTab,
    ) => {
      const currentIndex =
        SENSOR_TABS.findIndex(
          tab =>
            tab.id === current,
        );

      let nextIndex =
        currentIndex;

      if (
        event.key === "ArrowRight"
        ||
        event.key === "ArrowDown"
      ) {
        nextIndex =
          (
            currentIndex
            +
            1
          )
          %
          SENSOR_TABS.length;
      } else if (
        event.key === "ArrowLeft"
        ||
        event.key === "ArrowUp"
      ) {
        nextIndex =
          (
            currentIndex
            -
            1
            +
            SENSOR_TABS.length
          )
          %
          SENSOR_TABS.length;
      } else if (
        event.key === "Home"
      ) {
        nextIndex = 0;
      } else if (
        event.key === "End"
      ) {
        nextIndex =
          SENSOR_TABS.length
          -
          1;
      } else {
        return;
      }

      event.preventDefault();

      const next =
        SENSOR_TABS[
          nextIndex
        ];

      activate(
        next.id,
      );

      window.requestAnimationFrame(
        () => {
          refs.current[
            next.id
          ]?.focus();
        },
      );
    };

  return (
    <nav
      className="sensor-subtabs-shell"
      aria-label="Sensor sub-tabs"
    >
      <div
        className="sensor-subtabs-rail"
        role="tablist"
        aria-label="Sensor cards"
      >
        {
          SENSOR_TABS.map(
            tab => {
              const active =
                tab.id === activeTab;

              return (
                <button
                  key={tab.id}
                  ref={
                    element => {
                      refs.current[
                        tab.id
                      ] =
                        element
                        ??
                        undefined;
                    }
                  }
                  type="button"
                  role="tab"
                  aria-selected={active}
                  tabIndex={
                    active
                      ? 0
                      : -1
                  }
                  className={
                    active
                      ? "sensor-subtab is-active"
                      : "sensor-subtab"
                  }
                  onClick={
                    () =>
                      activate(
                        tab.id,
                      )
                  }
                  onKeyDown={
                    event =>
                      onKeyDown(
                        event,
                        tab.id,
                      )
                  }
                >
                  <span
                    className="sensor-subtab-index"
                  >
                    {tab.index}
                  </span>

                  <span
                    className="sensor-subtab-glyph"
                    aria-hidden="true"
                  >
                    {tab.glyph}
                  </span>

                  <span
                    className="sensor-subtab-copy"
                  >
                    <strong>
                      {tab.title}
                    </strong>

                    <small>
                      {tab.subtitle}
                    </small>
                  </span>

                  <span
                    className="sensor-subtab-type"
                  >
                    {tab.type}
                  </span>
                </button>
              );
            },
          )
        }
      </div>
    </nav>
  );
}
