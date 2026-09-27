import { PublishRateCorner } from "./PublishRateCorner";
import {
  useEffect,
  useRef,
  useState,
} from "react";
import { getRealSenseRgbFrameUrl } from "../realsenseRgbApi";
import { PerceptionResultBanner } from "./PerceptionResultBanner";
import { buildObjectDetectionSentence } from "../perceptionResultText";
import { UnifiedPerceptionPanel } from "./UnifiedPerceptionPanel";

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


export function ObjectDetectionView() {
  return (
    <UnifiedPerceptionPanel />
  );
}


export function OverviewPerceptionPanel() {

  return (
    <div
      className="
        overview-perception-grid
        overview-perception-grid-single
      "
    >

      <ObjectDetectionView />

    </div>
  );
}
