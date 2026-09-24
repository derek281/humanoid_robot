import {
  useEffect,
  useState,
} from "react";


type RateItem = {
  topic: string;
  online: boolean;
  rate_hz: number;
  age_sec: number | null;
  message_count: number;
};


type PublishRateResponse = {
  online?: boolean;

  items?: {
    realsense?: RateItem;
    lidar?: RateItem;
    imu?: RateItem;
    joint?: RateItem;
  };
};


const API_BASE =
  (
    import.meta.env.VITE_API_BASE
    ??
    import.meta.env.VITE_API_BASE_URL
    ??
    "http://127.0.0.1:8000"
  ).replace(
    /\/$/,
    "",
  );


function OfflineRate(
  topic: string,
): RateItem {

  return {
    topic,
    online:
      false,
    rate_hz:
      0.0,
    age_sec:
      null,
    message_count:
      0,
  };
}


function RateChip(
  {
    label,
    item,
  }:
  {
    label: string;
    item: RateItem;
  }
) {

  return (
    <div
      className={`${item.online
          ?
          "publish-rate-chip publish-rate-online"
          :
          "publish-rate-chip publish-rate-offline"} premium-sensor-suite-card`}
      title={item.topic}
     >

      <span
        className="publish-rate-label"
      >
        {label}
      </span>


      <strong>
        {
          item.online
            ?
            `ONLINE · ${item.rate_hz.toFixed(1)} Hz`
            :
            "OFFLINE"
        }
      </strong>

    </div>
  );
}


export function PublishRateCorner() {

  const [
    data,
    setData,
  ] =
    useState<
      PublishRateResponse | null
    >(
      null
    );


  useEffect(
    () => {

      let active =
        true;


      const refresh =
        async () => {

          try {

            const response =
              await fetch(
                `${API_BASE}/api/publish-rates`,
                {
                  cache:
                    "no-store",
                }
              );


            if (
              !response.ok
            ) {

              throw new Error(
                "publish-rate API unavailable"
              );
            }


            const payload =
              await response.json();


            if (
              active
            ) {

              setData(
                payload
              );
            }

          } catch {

            if (
              active
            ) {

              setData(
                null
              );
            }
          }
        };


      void refresh();


      const timer =
        window.setInterval(
          () => {

            void refresh();

          },
          200,
        );


      return () => {

        active =
          false;

        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  const realsense =
    data?.items?.realsense
    ??
    OfflineRate(
      "/camera/color/image_raw"
    );


  const lidar =
    data?.items?.lidar
    ??
    OfflineRate(
      "/lidar/scan"
    );


  const imu =
    data?.items?.imu
    ??
    OfflineRate(
      "/pelvis_imu_broadcaster/imu"
    );


  const joint =
    data?.items?.joint
    ??
    OfflineRate(
      "/joint_states"
    );


  return (
    <div
      className="publish-rate-corner"
    >

      <RateChip
        label="RealSense"
        item={realsense}
      />

      <RateChip
        label="LiDAR"
        item={lidar}
      />

      <RateChip
        label="IMU"
        item={imu}
      />

      <RateChip
        label="Joint"
        item={joint}
      />

    </div>
  );
}
