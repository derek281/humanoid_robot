import {
  useEffect,
  useRef,
  useState,
} from "react";

type SensorSubTab =
  | "lidar"
  | "imu"
  | "realsense"
  | "microphone";

interface SensorTabDefinition {
  id: SensorSubTab;
  index: string;
  shortLabel: string;
  title: string;
  subtitle: string;
  glyph: string;
}

const SENSOR_TABS: SensorTabDefinition[] = [
  {
    id: "lidar",
    index: "01",
    shortLabel: "LiDAR",
    title: "SLAMTEC LPX-T1M4",
    subtitle: "360° spatial ranging",
    glyph: "◎",
  },
  {
    id: "imu",
    index: "02",
    shortLabel: "IMU",
    title: "MicroStrain 3DM-GX5-25",
    subtitle: "Attitude · motion · acceleration",
    glyph: "✥",
  },
  {
    id: "realsense",
    index: "03",
    shortLabel: "RGB-D",
    title: "Intel RealSense D435i",
    subtitle: "Color · depth perception",
    glyph: "◉",
  },
  {
    id: "microphone",
    index: "04",
    shortLabel: "Audio",
    title: "XVF3800 4-MIC",
    subtitle: "DOA · VAD · channel levels",
    glyph: "≋",
  },
];

function getInitialTab(): SensorSubTab {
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
    getInitialTab,
  );

  const buttonRefs =
    useRef<
      Partial<
        Record<
          SensorSubTab,
          HTMLButtonElement
        >
      >
    >({});

  useEffect(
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

      return () => {
        if (
          page.dataset.sensorSubtab
          ===
          activeTab
        ) {
          delete page.dataset.sensorSubtab;
        }
      };
    },
    [
      activeTab,
    ],
  );

  const activate =
    (
      next: SensorSubTab,
    ) => {
      setActiveTab(
        next,
      );
    };

  const handleKeyDown =
    (
      event:
        React.KeyboardEvent<HTMLButtonElement>,
      current:
        SensorSubTab,
    ) => {
      const currentIndex =
        SENSOR_TABS.findIndex(
          item =>
            item.id === current,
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
          buttonRefs
            .current[
              next.id
            ]
            ?.focus();
        },
      );
    };

  return (
    <section
      className="sensor-subtabs-shell"
      aria-label="Sensor selector"
    >
      <div
        className="sensor-subtabs-heading"
      >
        <div>
          <span>
            SENSOR WORKSPACES
          </span>

          <strong>
            Select a sensor
          </strong>
        </div>

        <div
          className="sensor-subtabs-active-name"
        >
          {
            SENSOR_TABS.find(
              item =>
                item.id === activeTab,
            )?.title
          }
        </div>
      </div>

      <div
        className="sensor-subtabs-rail"
        role="tablist"
        aria-label="Sensor cards"
      >
        {
          SENSOR_TABS.map(
            item => {
              const active =
                item.id
                ===
                activeTab;

              return (
                <button
                  key={item.id}
                  ref={
                    element => {
                      buttonRefs.current[
                        item.id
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
                        item.id,
                      )
                  }
                  onKeyDown={
                    event =>
                      handleKeyDown(
                        event,
                        item.id,
                      )
                  }
                >
                  <span
                    className="sensor-subtab-index"
                  >
                    {item.index}
                  </span>

                  <span
                    className="sensor-subtab-glyph"
                    aria-hidden="true"
                  >
                    {item.glyph}
                  </span>

                  <span
                    className="sensor-subtab-copy"
                  >
                    <strong>
                      {item.title}
                    </strong>

                    <small>
                      {item.subtitle}
                    </small>
                  </span>

                  <span
                    className="sensor-subtab-type"
                  >
                    {item.shortLabel}
                  </span>
                </button>
              );
            },
          )
        }
      </div>
    </section>
  );
}
