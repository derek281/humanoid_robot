import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";

import type { PoseStabilityPreview } from "../api";


/*
  "Support Polygon & CoM" panel: the static prediction of one pose
  column, drawn from above, from the side or from behind.

  Coordinates come from the backend in metres in the ground frame under
  the pelvis: x forward, y left, z up from the ground.
*/

type ViewMode = "top" | "side" | "rear";

type SupportPolygonPanelProps = {
  poseIndex: number | null;
  poseCount: number;
  poseName: string | null;
  preview: PoseStabilityPreview | null;
  loading: boolean;
  error: string | null;
  onSelectPose: (index: number) => void;
  className?: string;
};


const GEOMETRY_COLOR = "rgb(var(--motion-cyan, 74, 205, 255))";
const OK_COLOR = "var(--dashboard-ok, #66d49b)";
const BAD_COLOR = "var(--dashboard-fault, #e66c6c)";
const WARNING_COLOR = "var(--dashboard-warning, #e5b85c)";
const MUTED_COLOR = "var(--dashboard-muted, #8ea0b3)";
const TEXT_COLOR = "var(--dashboard-text, #edf4fa)";
const SURFACE_COLOR = "var(--dashboard-surface, #101821)";
const PANEL_BORDER = "1px solid rgba(78, 172, 220, 0.27)";

const PLOT_MARGIN = { top: 12, right: 14, bottom: 38, left: 48 };
const DATA_PAD_M = 0.04;
const TICK_STEPS_M = [0.05, 0.1, 0.2, 0.25, 0.5];
const MAX_TICKS = 7;
const FOOT_CORNER_PX = 9;
const FOOT_BAR_PX = 8;

const VIEW_OPTIONS: { value: ViewMode; label: string }[] = [
  { value: "top", label: "Top View" },
  { value: "side", label: "Side View" },
  { value: "rear", label: "Rear View" },
];

const SUPPORT_MODE_LABEL: Record<PoseStabilityPreview["support_mode"], string> = {
  DOUBLE: "Double Support",
  LEFT: "Left Support",
  RIGHT: "Right Support",
  FLIGHT: "No Support",
};


type Point = [number, number];

type MarginState = {
  color: string;
  symbol: string;
  label: string;
};


function metres(value: number, digits = 3): string {
  return `${value.toFixed(digits)} m`;
}


function millimetres(value: number | null): string {
  return value === null || !Number.isFinite(value)
    ? "--"
    : `${(value * 1000).toFixed(1)} mm`;
}


function marginState(preview: PoseStabilityPreview): MarginState {
  const margin = preview.com_margin_m;

  if (margin === null) {
    return { color: MUTED_COLOR, symbol: "?", label: "no support polygon" };
  }

  if (margin >= preview.minimum_com_margin_m) {
    return { color: OK_COLOR, symbol: "✓", label: "safe" };
  }

  return margin >= 0
    ? { color: WARNING_COLOR, symbol: "!", label: "inside, below minimum" }
    : { color: BAD_COLOR, symbol: "✗", label: "CoM outside support" };
}


function tickStep(span: number): number {
  return TICK_STEPS_M.find(step => span / step <= MAX_TICKS)
    ?? TICK_STEPS_M[TICK_STEPS_M.length - 1];
}


function ticks(min: number, max: number, step: number): number[] {
  const values: number[] = [];

  for (
    let value = Math.ceil(min / step - 1e-9) * step;
    value <= max + 1e-9;
    value += step
  ) {
    values.push(Math.abs(value) < 1e-9 ? 0 : value);
  }

  return values;
}


/*
  Mapping from plot coordinates (h right, v up, metres) to pixels.
  With `equal`, both axes share one scale and the data range is widened
  to fill the plot area; otherwise each axis is stretched to its range.
*/
type Frame = {
  px: (h: number, v: number) => Point;
  hMin: number;
  hMax: number;
  vMin: number;
  vMax: number;
  left: number;
  right: number;
  top: number;
  bottom: number;
};


function makeFrame(
  width: number,
  height: number,
  [hMin0, hMax0]: Point,
  [vMin0, vMax0]: Point,
  equal: boolean,
): Frame {
  const left = PLOT_MARGIN.left;
  const right = width - PLOT_MARGIN.right;
  const top = PLOT_MARGIN.top;
  const bottom = height - PLOT_MARGIN.bottom;

  const plotWidth = Math.max(right - left, 1);
  const plotHeight = Math.max(bottom - top, 1);

  let hScale = plotWidth / Math.max(hMax0 - hMin0, 1e-6);
  let vScale = plotHeight / Math.max(vMax0 - vMin0, 1e-6);

  if (equal) {
    hScale = vScale = Math.min(hScale, vScale);
  }

  const hCentre = (hMin0 + hMax0) / 2;
  const vCentre = (vMin0 + vMax0) / 2;
  const hHalf = plotWidth / hScale / 2;
  const vHalf = plotHeight / vScale / 2;

  const hMin = hCentre - hHalf;
  const vMin = vCentre - vHalf;

  return {
    px: (h, v) => [left + (h - hMin) * hScale, bottom - (v - vMin) * vScale],
    hMin,
    hMax: hCentre + hHalf,
    vMin,
    vMax: vCentre + vHalf,
    left,
    right,
    top,
    bottom,
  };
}


function range(values: number[], pad: number, minimum: Point): Point {
  return [
    Math.min(minimum[0], ...values.map(value => value - pad)),
    Math.max(minimum[1], ...values.map(value => value + pad)),
  ];
}


function pointsAttr(points: Point[]): string {
  return points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
}


// Closed path with the corners cut by quadratic curves (sole outline).
function roundedPath(points: Point[], radius: number): string {
  if (points.length < 3) {
    return "";
  }

  const corner = (index: number) => {
    const count = points.length;
    const [px, py] = points[(index - 1 + count) % count];
    const [cx, cy] = points[index];
    const [nx, ny] = points[(index + 1) % count];

    const inLength = Math.hypot(cx - px, cy - py) || 1;
    const outLength = Math.hypot(nx - cx, ny - cy) || 1;
    const rIn = Math.min(radius, inLength / 2);
    const rOut = Math.min(radius, outLength / 2);

    return {
      start: [cx - ((cx - px) / inLength) * rIn, cy - ((cy - py) / inLength) * rIn] as Point,
      end: [cx + ((nx - cx) / outLength) * rOut, cy + ((ny - cy) / outLength) * rOut] as Point,
      vertex: [cx, cy] as Point,
    };
  };

  const corners = points.map((_, index) => corner(index));
  const f = (value: number) => value.toFixed(1);

  return corners
    .map(({ start, end, vertex }, index) =>
      `${index === 0 ? "M" : "L"} ${f(start[0])} ${f(start[1])} `
      + `Q ${f(vertex[0])} ${f(vertex[1])} ${f(end[0])} ${f(end[1])}`,
    )
    .join(" ")
    + " Z";
}


/*
  Corners of a closed pixel polygon worth marking: Douglas-Peucker
  simplification, so a hull that follows a rounded toe is marked at its
  real corners rather than at every sample.
*/
function corners(points: Point[], tolerance: number): Point[] {
  if (points.length <= 4) {
    return points;
  }

  const simplify = (run: Point[]): Point[] => {
    const [ax, ay] = run[0];
    const [bx, by] = run[run.length - 1];
    const length = Math.hypot(bx - ax, by - ay) || 1;

    let farthest = 0;
    let farthestIndex = 0;
    for (let index = 1; index < run.length - 1; index++) {
      const [px, py] = run[index];
      const distance = Math.abs((bx - ax) * (ay - py) - (ax - px) * (by - ay)) / length;
      if (distance > farthest) {
        farthest = distance;
        farthestIndex = index;
      }
    }

    if (farthest <= tolerance) {
      return [run[0], run[run.length - 1]];
    }

    return [
      ...simplify(run.slice(0, farthestIndex + 1)).slice(0, -1),
      ...simplify(run.slice(farthestIndex)),
    ];
  };

  // Split the ring at its farthest-apart vertex pair.
  let split = 1;
  let longest = 0;
  points.forEach(([x, y], index) => {
    const distance = Math.hypot(x - points[0][0], y - points[0][1]);
    if (distance > longest) {
      longest = distance;
      split = index;
    }
  });

  return [
    ...simplify(points.slice(0, split + 1)).slice(0, -1),
    ...simplify([...points.slice(split), points[0]]).slice(0, -1),
  ];
}


/* ------------------------------------------------------------------
   Axes
   ------------------------------------------------------------------ */

function Axes({
  frame,
  hLabel,
  vLabel,
  hValue,
}: {
  frame: Frame;
  hLabel: string;
  vLabel: string;
  // Value printed for a horizontal tick (top/rear views show y = -h).
  hValue: (h: number) => number;
}) {
  const hStep = tickStep(frame.hMax - frame.hMin);
  const vStep = tickStep(frame.vMax - frame.vMin);
  const hTicks = ticks(frame.hMin, frame.hMax, hStep);
  const vTicks = ticks(frame.vMin, frame.vMax, vStep);
  const hDigits = hStep < 0.1 ? 2 : 1;
  const vDigits = vStep < 0.1 ? 2 : 1;

  return (
    <g>
      {hTicks.map(h => {
        const [x] = frame.px(h, 0);
        return (
          <g key={`h${h.toFixed(3)}`}>
            <line
              x1={x}
              x2={x}
              y1={frame.top}
              y2={frame.bottom}
              stroke={MUTED_COLOR}
              strokeOpacity={0.14}
            />
            <text
              x={x}
              y={frame.bottom + 14}
              textAnchor="middle"
              fontSize={11}
              fill={MUTED_COLOR}
            >
              {(hValue(h) + 0).toFixed(hDigits)}
            </text>
          </g>
        );
      })}

      {vTicks.map(v => {
        const [, y] = frame.px(0, v);
        return (
          <g key={`v${v.toFixed(3)}`}>
            <line
              x1={frame.left}
              x2={frame.right}
              y1={y}
              y2={y}
              stroke={MUTED_COLOR}
              strokeOpacity={0.14}
            />
            <text
              x={frame.left - 6}
              y={y}
              textAnchor="end"
              dominantBaseline="middle"
              fontSize={11}
              fill={MUTED_COLOR}
            >
              {v.toFixed(vDigits)}
            </text>
          </g>
        );
      })}

      <path
        d={`M ${frame.left} ${frame.top} V ${frame.bottom} H ${frame.right}`}
        fill="none"
        stroke={MUTED_COLOR}
        strokeOpacity={0.45}
      />

      <text
        x={(frame.left + frame.right) / 2}
        y={frame.bottom + 31}
        textAnchor="middle"
        fontSize={11}
        fill={TEXT_COLOR}
      >
        {hLabel}
      </text>

      <text
        transform={`translate(12 ${(frame.top + frame.bottom) / 2}) rotate(-90)`}
        textAnchor="middle"
        fontSize={11}
        fill={TEXT_COLOR}
      >
        {vLabel}
      </text>
    </g>
  );
}


function ComMarker({
  at,
  color,
  label,
  labelAt,
  anchor,
}: {
  at: Point;
  color: string;
  label: string;
  labelAt: Point;
  anchor: "start" | "middle" | "end";
}) {
  return (
    <g>
      <circle
        cx={at[0]}
        cy={at[1]}
        r={6}
        fill={color}
        stroke={SURFACE_COLOR}
        strokeWidth={2}
      />
      <OutlinedText x={labelAt[0]} y={labelAt[1]} anchor={anchor}>
        {label}
      </OutlinedText>
    </g>
  );
}


function OutlinedText({
  x,
  y,
  anchor = "start",
  weight = 600,
  children,
}: {
  x: number;
  y: number;
  anchor?: "start" | "middle" | "end";
  weight?: number;
  children: ReactNode;
}) {
  return (
    <text
      x={x}
      y={y}
      textAnchor={anchor}
      dominantBaseline="middle"
      fontSize={12}
      fontWeight={weight}
      fill={TEXT_COLOR}
      paintOrder="stroke"
      stroke={SURFACE_COLOR}
      strokeWidth={3}
      strokeLinejoin="round"
    >
      {children}
    </text>
  );
}


/* ------------------------------------------------------------------
   Top view: screen right = robot right (-y), screen up = forward (+x)
   ------------------------------------------------------------------ */

function TopView({
  preview,
  width,
  height,
}: {
  preview: PoseStabilityPreview;
  width: number;
  height: number;
}) {
  const state = marginState(preview);
  const edge = preview.com_nearest_edge_point;

  const planPoints: Point[] = [
    ...preview.left_foot_polygon,
    ...preview.right_foot_polygon,
    [preview.com.x, preview.com.y],
    ...(edge ? [edge] : []),
  ];

  const frame = makeFrame(
    width,
    height,
    range(planPoints.map(([, y]) => -y), DATA_PAD_M, [-0.2, 0.2]),
    range(planPoints.map(([x]) => x), DATA_PAD_M, [-0.15, 0.15]),
    true,
  );

  const toPx = ([x, y]: Point): Point => frame.px(-y, x);

  const com = toPx([preview.com.x, preview.com.y]);
  const edgePx = edge ? toPx(edge) : null;

  // Labels sit on either side of the COM-to-edge line: "CoM" behind
  // the COM, the margin value beside the middle of the line.
  let away: Point = [1, 0];
  let side: Point = [0, -1];
  if (edgePx) {
    const dx = edgePx[0] - com[0];
    const dy = edgePx[1] - com[1];
    const length = Math.hypot(dx, dy);
    if (length > 1) {
      away = [-dx / length, -dy / length];
      side = [-dy / length, dx / length];
      if (side[0] < 0) {
        side = [-side[0], -side[1]];
      }
    }
  }

  const comLabelAt: Point = [com[0] + away[0] * 14, com[1] + away[1] * 14];
  const comLabelAnchor =
    away[0] > 0.4 ? "start" : away[0] < -0.4 ? "end" : "middle";

  const feet = [
    {
      key: "L",
      polygon: preview.left_foot_polygon,
      points: preview.left_contact_points,
      contact: preview.left_contact,
    },
    {
      key: "R",
      polygon: preview.right_foot_polygon,
      points: preview.right_contact_points,
      contact: preview.right_contact,
    },
  ];

  return (
    <>
      <Axes
        frame={frame}
        hLabel="Y (m) · left +"
        vLabel="X (m) · forward +"
        hValue={h => -h}
      />

      {feet.map(foot => (
        <path
          key={`sole-${foot.key}`}
          d={roundedPath(foot.polygon.map(toPx), FOOT_CORNER_PX)}
          fill={GEOMETRY_COLOR}
          fillOpacity={foot.contact ? 0.08 : 0}
          stroke={foot.contact ? GEOMETRY_COLOR : MUTED_COLOR}
          strokeOpacity={foot.contact ? 0.9 : 0.8}
          strokeDasharray={foot.contact ? undefined : "5 4"}
          strokeWidth={1.5}
        />
      ))}

      {preview.support_polygon.length >= 3 && (
        <polygon
          points={pointsAttr(preview.support_polygon.map(toPx))}
          fill={GEOMETRY_COLOR}
          fillOpacity={0.16}
          stroke={GEOMETRY_COLOR}
          strokeWidth={2}
          strokeLinejoin="round"
        />
      )}

      {preview.safe_polygon.length >= 3 && (
        <polygon
          points={pointsAttr(preview.safe_polygon.map(toPx))}
          fill="none"
          stroke={OK_COLOR}
          strokeWidth={1.25}
          strokeDasharray="4 3"
        />
      )}

      {feet.flatMap(foot =>
        foot.points.map(point => {
          const [cx, cy] = toPx(point);
          return (
            <circle
              key={`cp-${foot.key}-${cx.toFixed(1)}-${cy.toFixed(1)}`}
              cx={cx}
              cy={cy}
              r={2.5}
              fill={TEXT_COLOR}
              fillOpacity={0.75}
            />
          );
        }),
      )}

      {corners(preview.support_polygon.map(toPx), 4).map(([cx, cy]) => {
        return (
          <circle
            key={`sv-${cx.toFixed(1)}-${cy.toFixed(1)}`}
            cx={cx}
            cy={cy}
            r={4}
            fill={GEOMETRY_COLOR}
            stroke={SURFACE_COLOR}
            strokeWidth={2}
          />
        );
      })}

      {feet.map(foot => {
        if (foot.polygon.length === 0) {
          return null;
        }
        const [x, y] = toPx(
          foot.polygon.reduce<Point>(
            ([sx, sy], [px, py]) => [sx + px / foot.polygon.length, sy + py / foot.polygon.length],
            [0, 0],
          ),
        );
        // Label just outside the sole, on the robot's outer side.
        const outward = foot.key === "L" ? -1 : 1;
        const halfWidth = Math.max(
          ...foot.polygon.map(point => Math.abs(toPx(point)[0] - x)),
        );
        return (
          <text
            key={`fl-${foot.key}`}
            x={x + outward * (halfWidth + 6)}
            y={y}
            textAnchor={outward < 0 ? "end" : "start"}
            dominantBaseline="middle"
            fontSize={12}
            fontWeight={600}
            fill={MUTED_COLOR}
          >
            {foot.key}
          </text>
        );
      })}

      {/* Pelvis projection */}
      <path
        d={(() => {
          const [x, y] = toPx([0, 0]);
          return `M ${x - 6} ${y} H ${x + 6} M ${x} ${y - 6} V ${y + 6}`;
        })()}
        stroke={MUTED_COLOR}
        strokeWidth={1.5}
      />

      {edgePx && (
        <line
          x1={com[0]}
          y1={com[1]}
          x2={edgePx[0]}
          y2={edgePx[1]}
          stroke={state.color}
          strokeWidth={2}
          strokeLinecap="round"
        />
      )}

      <ComMarker
        at={com}
        color={state.color}
        label="CoM"
        labelAt={comLabelAt}
        anchor={comLabelAnchor}
      />

      {edgePx && preview.com_margin_m !== null && (
        <OutlinedText
          x={(com[0] + edgePx[0]) / 2 + side[0] * 10}
          y={(com[1] + edgePx[1]) / 2 + side[1] * 10}
          anchor={side[0] > 0.5 ? "start" : "middle"}
        >
          {millimetres(preview.com_margin_m)}
        </OutlinedText>
      )}
    </>
  );
}


/* ------------------------------------------------------------------
   Side view (from the robot's right: forward to the right) and rear
   view (from behind: robot left on screen left)
   ------------------------------------------------------------------ */

function ElevationView({
  preview,
  width,
  height,
  mode,
}: {
  preview: PoseStabilityPreview;
  width: number;
  height: number;
  mode: "side" | "rear";
}) {
  const state = marginState(preview);

  // Horizontal plot coordinate of a ground-frame point.
  const h = ([x, y]: Point) => (mode === "side" ? x : -y);

  const feet = [
    {
      key: "L",
      polygon: preview.left_foot_polygon,
      contact: preview.left_contact,
      clearance: preview.left_foot_clearance_m,
    },
    {
      key: "R",
      polygon: preview.right_foot_polygon,
      contact: preview.right_contact,
      clearance: preview.right_foot_clearance_m,
    },
  ];

  const allFeetH = feet.flatMap(foot => foot.polygon.map(h));
  const comH = h([preview.com.x, preview.com.y]);
  const top = Math.max(preview.com.height, preview.pelvis_height_m);

  const frame = makeFrame(
    width,
    height,
    range(
      [...allFeetH, comH, 0],
      DATA_PAD_M,
      [-0.2, 0.2],
    ),
    [-0.04, top + 0.08],
    false,
  );

  const supportH = preview.support_polygon.map(h);
  const [groundX0] = frame.px(frame.hMin, 0);
  const [groundX1, groundY] = frame.px(frame.hMax, 0);
  const com = frame.px(comH, preview.com.height);
  const projection = frame.px(comH, 0);
  const pelvis = frame.px(0, preview.pelvis_height_m);
  // CoM and pelvis labels go on opposite sides.
  const comOnLeft = com[0] <= pelvis[0];

  return (
    <>
      <Axes
        frame={frame}
        hLabel={mode === "side" ? "X (m) · forward +" : "Y (m) · left +"}
        vLabel="Z (m) · height"
        hValue={value => (mode === "side" ? value : -value)}
      />

      <line
        x1={groundX0}
        x2={groundX1}
        y1={groundY}
        y2={groundY}
        stroke={MUTED_COLOR}
        strokeWidth={1.5}
      />

      {supportH.length >= 2 && (() => {
        const [x0] = frame.px(Math.min(...supportH), 0);
        const [x1] = frame.px(Math.max(...supportH), 0);
        return (
          <rect
            x={x0}
            y={groundY - 2}
            width={Math.max(x1 - x0, 1)}
            height={4}
            rx={2}
            fill={GEOMETRY_COLOR}
          />
        );
      })()}

      {feet.map((foot, index) => {
        if (foot.polygon.length === 0) {
          return null;
        }
        const values = foot.polygon.map(h);
        const [x0, yBase] = frame.px(Math.min(...values), foot.clearance);
        const [x1] = frame.px(Math.max(...values), foot.clearance);
        // In the side view the feet overlap: label L behind both feet
        // and R in front of both.
        const labelX = mode === "side"
          ? (index === 0 ? frame.px(Math.min(...allFeetH), 0)[0] - 5 : frame.px(Math.max(...allFeetH), 0)[0] + 5)
          : (x0 + x1) / 2;
        return (
          <g key={`foot-${foot.key}`}>
            <rect
              x={x0}
              y={yBase - FOOT_BAR_PX - 2}
              width={Math.max(x1 - x0, 1)}
              height={FOOT_BAR_PX}
              rx={3}
              fill={GEOMETRY_COLOR}
              fillOpacity={foot.contact ? 0.22 : 0}
              stroke={foot.contact ? GEOMETRY_COLOR : MUTED_COLOR}
              strokeDasharray={foot.contact ? undefined : "5 4"}
              strokeWidth={1.5}
            />
            <text
              x={labelX}
              y={yBase - FOOT_BAR_PX - 2 - (mode === "side" ? -FOOT_BAR_PX / 2 : 8)}
              textAnchor={mode === "side" ? (index === 0 ? "end" : "start") : "middle"}
              dominantBaseline="middle"
              fontSize={12}
              fontWeight={600}
              fill={MUTED_COLOR}
            >
              {foot.key}
            </text>
          </g>
        );
      })}

      <path
        d={`M ${pelvis[0] - 6} ${pelvis[1]} H ${pelvis[0] + 6} M ${pelvis[0]} ${pelvis[1] - 6} V ${pelvis[1] + 6}`}
        stroke={MUTED_COLOR}
        strokeWidth={1.5}
      />
      <text
        x={pelvis[0] + (comOnLeft ? 9 : -9)}
        y={pelvis[1]}
        textAnchor={comOnLeft ? "start" : "end"}
        dominantBaseline="middle"
        fontSize={11}
        fill={MUTED_COLOR}
      >
        pelvis
      </text>

      <line
        x1={com[0]}
        x2={projection[0]}
        y1={com[1]}
        y2={projection[1]}
        stroke={state.color}
        strokeWidth={1.25}
        strokeDasharray="4 3"
      />

      <circle
        cx={projection[0]}
        cy={projection[1]}
        r={5}
        fill={SURFACE_COLOR}
        stroke={state.color}
        strokeWidth={2}
      />
      <OutlinedText
        x={projection[0] + (comOnLeft ? -8 : 8)}
        y={projection[1] - FOOT_BAR_PX - 22}
        anchor={comOnLeft ? "end" : "start"}
        weight={500}
      >
        CoM projection
      </OutlinedText>

      <ComMarker
        at={com}
        color={state.color}
        label="CoM"
        labelAt={[com[0] + (comOnLeft ? -11 : 11), com[1]]}
        anchor={comOnLeft ? "end" : "start"}
      />
    </>
  );
}


/* ------------------------------------------------------------------
   Panel
   ------------------------------------------------------------------ */

function KeySwatch({ children }: { children: ReactNode }) {
  return (
    <svg width={16} height={12} aria-hidden="true" style={{ flex: "none" }}>
      {children}
    </svg>
  );
}


function FootLegend({
  side,
  contact,
  clearance,
  align,
}: {
  side: string;
  contact: boolean;
  clearance: number;
  align: "left" | "right";
}) {
  return (
    <div style={{ display: "grid", gap: 2, justifyItems: align === "left" ? "start" : "end" }}>
      <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontWeight: 600 }}>
        <KeySwatch>
          <rect x={2} y={1} width={12} height={10} rx={4} fill={GEOMETRY_COLOR} fillOpacity={0.2} stroke={GEOMETRY_COLOR} />
        </KeySwatch>
        {side} Foot
      </span>
      <ContactState contact={contact} clearance={clearance} />
    </div>
  );
}


function ContactState({
  contact,
  clearance,
}: {
  contact: boolean;
  clearance: number;
}) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 12 }}>
      <svg width={10} height={10} aria-hidden="true">
        <circle
          cx={5}
          cy={5}
          r={4}
          fill={contact ? OK_COLOR : "none"}
          stroke={contact ? OK_COLOR : MUTED_COLOR}
          strokeWidth={1.5}
        />
      </svg>
      {contact ? "In Contact" : `Lifted ${(clearance * 1000).toFixed(0)} mm`}
    </span>
  );
}


function Stat({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div
      style={{
        display: "grid",
        gap: 3,
        padding: "8px 0",
        borderBottom: "1px solid rgba(130, 145, 170, 0.16)",
      }}
    >
      <span style={{ fontSize: 11, color: MUTED_COLOR }}>{label}</span>
      {children}
    </div>
  );
}


export function SupportPolygonPanel({
  poseIndex,
  poseCount,
  poseName,
  preview,
  loading,
  error,
  onSelectPose,
  className,
}: SupportPolygonPanelProps) {

  const [view, setView] = useState<ViewMode>("top");
  const [fullscreen, setFullscreen] = useState(false);
  const [size, setSize] = useState({ width: 0, height: 0 });

  const panelRef = useRef<HTMLElement | null>(null);
  const plotRef = useRef<HTMLDivElement | null>(null);


  useEffect(() => {
    const onChange = () =>
      setFullscreen(document.fullscreenElement === panelRef.current);

    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);


  useEffect(() => {
    const element = plotRef.current;
    if (!element) {
      return;
    }

    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize(current =>
        current.width === Math.round(width) && current.height === Math.round(height)
          ? current
          : { width: Math.round(width), height: Math.round(height) },
      );
    });

    observer.observe(element);
    return () => observer.disconnect();
  }, []);


  const toggleFullscreen = () => {
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else {
      void panelRef.current?.requestFullscreen();
    }
  };


  const state = preview ? marginState(preview) : null;
  const hasPose = poseIndex !== null && poseCount > 0;

  // Outside fullscreen the plot height follows its width.
  const plotStyle: CSSProperties = fullscreen
    ? { position: "relative", flex: 1, minHeight: 0 }
    : {
        position: "relative",
        height: Math.min(Math.max(Math.round(size.width * 0.78), 250), 380),
      };

  const buttonStyle: CSSProperties = {
    minWidth: 30,
    minHeight: 28,
    padding: "2px 8px",
  };


  return (
    <section
      ref={panelRef}
      className={className}
      aria-label="Support polygon and centre of mass"
      style={{
        display: "flex",
        flexDirection: "column",
        minWidth: 0,
        padding: 12,
        border: PANEL_BORDER,
        borderRadius: 12,
        background: fullscreen
          ? "var(--dashboard-bg, #080d14)"
          : "rgba(3, 15, 26, 0.78)",
        color: TEXT_COLOR,
        ...(fullscreen ? { height: "100vh", padding: 24 } : {}),
      }}
    >

      <header
        style={{
          display: "flex",
          alignItems: "center",
          gap: 10,
          flexWrap: "wrap",
          marginBottom: 8,
        }}
      >
        <span
          aria-hidden="true"
          style={{
            display: "grid",
            placeItems: "center",
            width: 26,
            height: 26,
            border: PANEL_BORDER,
            borderRadius: 7,
            color: GEOMETRY_COLOR,
          }}
        >
          ◈
        </span>

        <div style={{ minWidth: 0, flex: "1 1 160px" }}>
          <strong>Support Polygon &amp; CoM</strong>
          <div
            className="hint"
            style={{
              fontSize: 11,
              marginTop: 2,
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
            title={poseName ?? undefined}
          >
            {hasPose
              ? `Pose ${poseIndex + 1} / ${poseCount} · ${poseName ?? "unnamed"}`
              : "no pose selected"}
            {loading ? " · updating…" : " · static prediction"}
          </div>
        </div>

        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
          <button
            type="button"
            className="button"
            style={buttonStyle}
            title="Previous pose"
            disabled={!hasPose || poseIndex === 0}
            onClick={() => hasPose && onSelectPose(poseIndex - 1)}
          >
            ‹
          </button>
          <button
            type="button"
            className="button"
            style={buttonStyle}
            title="Next pose"
            disabled={!hasPose || poseIndex >= poseCount - 1}
            onClick={() => hasPose && onSelectPose(poseIndex + 1)}
          >
            ›
          </button>

          <select
            aria-label="View"
            value={view}
            onChange={event => setView(event.target.value as ViewMode)}
            style={{ minHeight: 28 }}
          >
            {VIEW_OPTIONS.map(option => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="button"
            style={buttonStyle}
            title={fullscreen ? "Exit full screen" : "Full screen"}
            aria-pressed={fullscreen}
            onClick={toggleFullscreen}
          >
            {fullscreen ? "⤡" : "⤢"}
          </button>
        </div>
      </header>


      <div
        style={{
          display: "grid",
          gridTemplateColumns: "minmax(0, 1fr) 160px",
          gap: 12,
          flex: fullscreen ? 1 : undefined,
          minHeight: 0,
        }}
      >

        <div style={{ display: "flex", flexDirection: "column", minWidth: 0, minHeight: 0 }}>

          {preview && (
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                gap: 8,
                padding: "0 4px 6px 48px",
                fontSize: 12,
              }}
            >
              <FootLegend
                side="Left"
                contact={preview.left_contact}
                clearance={preview.left_foot_clearance_m}
                align="left"
              />
              <FootLegend
                side="Right"
                contact={preview.right_contact}
                clearance={preview.right_foot_clearance_m}
                align="right"
              />
            </div>
          )}

          <div ref={plotRef} style={plotStyle}>
            {preview && size.width > 0 && size.height > 0 && (
              <svg
                width={size.width}
                height={size.height}
                role="img"
                aria-label={
                  `${VIEW_OPTIONS.find(option => option.value === view)?.label} of the support polygon and centre of mass`
                }
                style={{ position: "absolute", inset: 0, display: "block" }}
              >
                {view === "top"
                  ? <TopView preview={preview} width={size.width} height={size.height} />
                  : <ElevationView preview={preview} width={size.width} height={size.height} mode={view} />}
              </svg>
            )}

            {!preview && (
              <div
                className="hint"
                style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", textAlign: "center" }}
              >
                {error
                  ? null
                  : !hasPose
                    ? "Add a pose to see its support polygon."
                    : "Predicting…"}
              </div>
            )}
          </div>

          {preview && (
            <div
              className="hint"
              style={{ display: "flex", flexWrap: "wrap", gap: "4px 12px", marginTop: 6, fontSize: 11 }}
            >
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <KeySwatch>
                  <rect x={1} y={1} width={14} height={10} rx={2} fill={GEOMETRY_COLOR} fillOpacity={0.2} stroke={GEOMETRY_COLOR} strokeWidth={1.5} />
                </KeySwatch>
                {view === "top" ? "support polygon" : "support range"}
              </span>
              {view === "top" && (
                <>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <KeySwatch>
                  <rect x={1} y={1} width={14} height={10} rx={2} fill="none" stroke={OK_COLOR} strokeDasharray="3 2" />
                </KeySwatch>
                {millimetres(preview.minimum_com_margin_m).replace(".0", "")} safe zone
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <KeySwatch>
                  <circle cx={8} cy={6} r={2.5} fill={TEXT_COLOR} fillOpacity={0.75} />
                </KeySwatch>
                contact point
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <KeySwatch>
                  <line x1={1} x2={15} y1={6} y2={6} stroke={state?.color} strokeWidth={2} />
                </KeySwatch>
                margin to nearest edge
              </span>
                </>
              )}
              <span>+ pelvis</span>
              {view !== "top" && <span>height axis compressed</span>}
            </div>
          )}
        </div>


        <div style={{ display: "grid", alignContent: "start", fontSize: 13, minWidth: 0 }}>
          {preview && state ? (
            <>
              <Stat label="Support Mode">
                <strong style={{ fontSize: 15 }}>
                  {SUPPORT_MODE_LABEL[preview.support_mode]}
                </strong>
              </Stat>

              <Stat label="Support Polygon Area">
                <strong>{preview.support_area_m2.toFixed(3)} m²</strong>
              </Stat>

              <Stat label="CoM (ground frame)">
                <span>X: {metres(preview.com.x)}</span>
                <span>Y: {metres(preview.com.y)}</span>
                <span>Z: {metres(preview.com.height)}</span>
              </Stat>

              <Stat label="Stability Margin">
                <strong
                  style={{
                    fontSize: 16,
                    color: state.color,
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                  }}
                >
                  <span aria-hidden="true">{state.symbol}</span>
                  {millimetres(preview.com_margin_m)}
                </strong>
                <span style={{ fontSize: 11, color: MUTED_COLOR }}>
                  {state.label} · min {millimetres(preview.minimum_com_margin_m).replace(".0", "")}
                </span>
              </Stat>

              <Stat label="Contact State">
                <span style={{ display: "flex", justifyContent: "space-between", gap: 6 }}>
                  Left
                  <ContactState contact={preview.left_contact} clearance={preview.left_foot_clearance_m} />
                </span>
                <span style={{ display: "flex", justifyContent: "space-between", gap: 6 }}>
                  Right
                  <ContactState contact={preview.right_contact} clearance={preview.right_foot_clearance_m} />
                </span>
              </Stat>

              <Stat label="Pelvis">
                <span style={{ fontSize: 12 }}>
                  height {metres(preview.pelvis_height_m)}
                </span>
                <span style={{ fontSize: 12 }}>
                  roll {preview.pelvis_roll_deg.toFixed(1)}° · pitch {preview.pelvis_pitch_deg.toFixed(1)}°
                </span>
              </Stat>
            </>
          ) : (
            <span className="hint">--</span>
          )}
        </div>

      </div>


      {error && (
        <div role="alert" style={{ color: BAD_COLOR, marginTop: 8, fontSize: 13 }}>
          ✗ Prediction failed: {error}
        </div>
      )}

      {preview?.warnings.map(warning => (
        <div
          key={warning}
          style={{ color: WARNING_COLOR, marginTop: 6, fontSize: 12 }}
        >
          ⚠ {warning}
        </div>
      ))}

      {preview && !fullscreen && (
        <details className="hint" style={{ marginTop: 8, fontSize: 11 }}>
          <summary style={{ cursor: "pointer" }}>
            Static prediction — the robot can still fall when the pose is executed
          </summary>

          <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
            {preview.assumptions.map(assumption => (
              <li key={assumption}>{assumption}</li>
            ))}
            <li>
              joints held at zero: {preview.zero_assumed_joints.join(", ") || "none"}
            </li>
            <li>
              model mass {preview.total_mass_kg.toFixed(2)} kg · {preview.model.split("/").pop()}
            </li>
          </ul>
        </details>
      )}

    </section>
  );
}
