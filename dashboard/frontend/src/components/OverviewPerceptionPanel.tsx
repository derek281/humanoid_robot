import {
  useEffect,
  useRef,
  useState,
} from "react";

import {
  getRealSenseRgbFrameUrl,
} from "../realsenseRgbApi";

import {
  getRealSenseDepthFrameUrl,
} from "../realsenseDepthApi";


const API_BASE =
  import.meta.env.VITE_API_BASE ??
  "http://localhost:8000";


interface Detection {
  label: string;
  confidence: number;

  x: number;
  y: number;
  width: number;
  height: number;
}


interface PerceptionState {
  online: boolean;
  detections: Detection[];
}


function numberValue(
  value: unknown,
  fallback = 0,
): number {

  const converted =
    Number(
      value
    );

  return Number.isFinite(
    converted
  )
    ?
    converted
    :
    fallback;
}


function normalizeDetection(
  value: any,
): Detection | null {

  if (
    !value
    ||
    typeof value !== "object"
  ) {

    return null;
  }


  const box =
    value.bbox
    ??
    value.box
    ??
    value.bounding_box
    ??
    value;


  const x =
    numberValue(
      box.x
      ??
      box.left
      ??
      box.xmin
    );


  const y =
    numberValue(
      box.y
      ??
      box.top
      ??
      box.ymin
    );


  let width =
    numberValue(
      box.width
      ??
      box.w
    );


  let height =
    numberValue(
      box.height
      ??
      box.h
    );


  if (
    width <= 0
    &&
    box.xmax !== undefined
  ) {

    width =
      numberValue(
        box.xmax
      )
      -
      x;
  }


  if (
    height <= 0
    &&
    box.ymax !== undefined
  ) {

    height =
      numberValue(
        box.ymax
      )
      -
      y;
  }


  if (
    width <= 0
    ||
    height <= 0
  ) {

    return null;
  }


  return {
    label:
      String(
        value.label
        ??
        value.class_name
        ??
        value.class
        ??
        value.name
        ??
        "object"
      ),

    confidence:
      numberValue(
        value.confidence
        ??
        value.score
        ??
        value.probability
      ),

    x,
    y,
    width,
    height,
  };
}


function normalizePerception(
  payload: any,
): PerceptionState {

  const source =
    payload?.detections
    ??
    payload?.objects
    ??
    payload?.results
    ??
    payload?.object_detections
    ??
    [];


  const detections =
    Array.isArray(
      source
    )
      ?
      source
        .map(
          normalizeDetection
        )
        .filter(
          (
            value
          ): value is Detection =>
            value !== null
        )
      :
      [];


  return {
    online:
      payload?.online
      ??
      payload?.ok
      ??
      true,

    detections,
  };
}


function ObjectDetectionView() {

  const [
    perception,
    setPerception,
  ] =
    useState<PerceptionState>(
      {
        online:
          false,

        detections:
          [],
      }
    );


  const [
    frameNonce,
    setFrameNonce,
  ] =
    useState(
      Date.now()
    );


  const imageRef =
    useRef<HTMLImageElement | null>(
      null
    );


  useEffect(
    () => {

      let active = true;


      const refresh =
        async () => {

          try {

            const response =
              await fetch(
                `${API_BASE}/api/distributed/perception`,
                {
                  cache:
                    "no-store",
                }
              );


            if (
              response.ok
            ) {

              const payload =
                await response.json();


              if (
                active
              ) {

                setPerception(
                  normalizePerception(
                    payload
                  )
                );
              }
            }

          } catch {

            if (
              active
            ) {

              setPerception(
                previous => ({
                  ...previous,
                  online:
                    false,
                })
              );
            }
          }


          if (
            active
          ) {

            setFrameNonce(
              Date.now()
            );
          }
        };


      void refresh();


      const timer =
        window.setInterval(
          () => void refresh(),
          500,
        );


      return () => {

        active = false;

        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  return (
    <section
      className="
        dashboard-card
        overview-object-detection
      "
    >

      <header
        className="overview-perception-header"
      >

        <div>

          <div className="dashboard-card-title">
            Object Detection Results
          </div>

          <div className="dashboard-muted">
            RGB camera with perception overlay
          </div>

        </div>


        <span
          className={
            perception.online
              ?
              "dashboard-status-ok"
              :
              "dashboard-status-warning"
          }
        >
          {
            perception.online
              ?
              "YOLO ONLINE"
              :
              "OFFLINE"
          }
        </span>

      </header>


      <div
        className="object-detection-image-wrap"
      >

        <img
          ref={imageRef}
          src={
            `${
              (API_BASE + "/api/perception/debug/frame")
            }?t=${frameNonce}`
          }
          className="object-detection-image"
          alt="YOLO annotated debug frame"
        />


        <div
          className="object-detection-overlay object-detection-overlay-disabled"
        >

          {
            perception.detections.map(
              (
                detection,
                index,
              ) => {

                /*
                 * The perception contract may report
                 * normalized coordinates or pixel coordinates.
                 *
                 * Normalize values <=1 as fractions.
                 */

                const x =
                  detection.x <= 1
                    ?
                    detection.x * 100
                    :
                    detection.x / 1280 * 100;


                const y =
                  detection.y <= 1
                    ?
                    detection.y * 100
                    :
                    detection.y / 720 * 100;


                const width =
                  detection.width <= 1
                    ?
                    detection.width * 100
                    :
                    detection.width / 1280 * 100;


                const height =
                  detection.height <= 1
                    ?
                    detection.height * 100
                    :
                    detection.height / 720 * 100;


                return (
                  <div
                    key={
                      `${
                        detection.label
                      }-${index}`
                    }
                    className="object-detection-box"
                    style={{
                      left:
                        `${x}%`,

                      top:
                        `${y}%`,

                      width:
                        `${width}%`,

                      height:
                        `${height}%`,
                    }}
                  >

                    <span>
                      {
                        detection.label
                      }

                      {
                        detection.confidence > 0
                        &&
                        ` ${
                          (
                            detection.confidence
                            *
                            (
                              detection.confidence <= 1
                                ?
                                100
                                :
                                1
                            )
                          ).toFixed(
                            0
                          )
                        }%`
                      }
                    </span>

                  </div>
                );
              }
            )
          }

        </div>

      </div>


      <footer
        className="overview-perception-footer"
      >

        <span>
          Objects:
          {" "}
          {
            perception.detections.length
          }
        </span>

        <span>
          image=/perception/debug_image | metadata=/perception/objects
        </span>

      </footer>

    </section>
  );
}


function DepthView() {

  const [
    frameNonce,
    setFrameNonce,
  ] =
    useState(
      Date.now()
    );


  useEffect(
    () => {

      const timer =
        window.setInterval(
          () => {

            setFrameNonce(
              Date.now()
            );

          },
          500,
        );


      return () => {

        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  return (
    <section
      className="
        dashboard-card
        overview-depth-card
      "
    >

      <header
        className="overview-perception-header"
      >

        <div>

          <div className="dashboard-card-title">
            Depth Image Raw
          </div>

          <div className="dashboard-muted">
            RealSense D435i depth
          </div>

        </div>

        <span className="dashboard-status-ok">
          VIRTUAL ONLINE
        </span>

      </header>


      <div
        className="overview-half-image-wrap"
      >

        <img
          src={
            `${
              getRealSenseDepthFrameUrl()
            }?t=${frameNonce}`
          }
          alt="RealSense depth frame"
        />

      </div>

    </section>
  );
}


function RgbdMapView() {

  const [
    rgbNonce,
    setRgbNonce,
  ] =
    useState(
      Date.now()
    );


  useEffect(
    () => {

      const timer =
        window.setInterval(
          () => {

            setRgbNonce(
              Date.now()
            );

          },
          500,
        );


      return () => {

        window.clearInterval(
          timer
        );
      };

    },
    []
  );


  return (
    <section
      className="
        dashboard-card
        overview-rgbd-card
      "
    >

      <header
        className="overview-perception-header"
      >

        <div>

          <div className="dashboard-card-title">
            RGB-D Map
          </div>

          <div className="dashboard-muted">
            RGB-D perception visualization
          </div>

        </div>

        <span className="dashboard-status-ok">
          VIRTUAL
        </span>

      </header>


      <div
        className="rgbd-map-wrap"
      >

        <img
          src={
            `${
              getRealSenseRgbFrameUrl()
            }?t=${rgbNonce}`
          }
          alt="RGB-D visualization source"
          className="rgbd-map-rgb"
        />


        <img
          src={
            `${
              getRealSenseDepthFrameUrl()
            }?t=${rgbNonce}`
          }
          alt=""
          className="rgbd-map-depth"
        />


        <div
          className="rgbd-map-label"
        >
          RGB + DEPTH
        </div>

      </div>

    </section>
  );
}


export function OverviewPerceptionPanel() {

  return (
    <div
      className="overview-perception-grid"
    >

      <ObjectDetectionView />


      <div
        className="overview-perception-side"
      >

        <DepthView />

        <RgbdMapView />

      </div>

    </div>
  );
}
