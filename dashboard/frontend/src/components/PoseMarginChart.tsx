import {
  useEffect,
  useRef,
  useState,
} from "react";

import type { PoseStabilityPreviewResult } from "../api";


/*
  Static COM stability margin of every pose in an Action.

  One signed column per pose, growing from a zero baseline: up while
  the COM is inside the support polygon, down when it is outside. The
  10 mm threshold is a reference line. Status (pass / marginal / fail)
  is colour plus a symbol, never colour alone; the same values are
  printed in the pose matrix column headers.
*/

export type PoseMarginEntry = {
  index: number;
  name: string;
  result: PoseStabilityPreviewResult | null;
};

type PoseMarginChartProps = {
  poses: PoseMarginEntry[];
  minimumMarginM: number;
  selectedIndex: number | null;
  onSelect: (index: number) => void;
  loading: boolean;
  error: string | null;
  className?: string;
};


const OK_COLOR = "var(--dashboard-ok, #66d49b)";
const WARNING_COLOR = "var(--dashboard-warning, #e5b85c)";
const BAD_COLOR = "var(--dashboard-fault, #e66c6c)";
const ACCENT_COLOR = "var(--dashboard-accent, #53b7e8)";
const MUTED_COLOR = "var(--dashboard-muted, #8ea0b3)";
const TEXT_COLOR = "var(--dashboard-text, #edf4fa)";
const SURFACE_COLOR = "var(--dashboard-surface, #101821)";

const HEIGHT = 196;
const MARGIN = { top: 18, right: 80, bottom: 40, left: 46 };
const MAX_BAR_WIDTH = 24;
const END_RADIUS = 4;


export type MarginStatus = "pass" | "marginal" | "fail" | "unknown";


export function marginStatus(
  marginM: number | null | undefined,
  minimumMarginM: number,
): MarginStatus {

  if (
    typeof marginM !== "number"
    ||
    !Number.isFinite(marginM)
  ) {
    return "unknown";
  }

  if (marginM >= minimumMarginM) {
    return "pass";
  }

  return marginM >= 0
    ? "marginal"
    : "fail";
}


export const MARGIN_STATUS_STYLE: Record<
  MarginStatus,
  { color: string; symbol: string; label: string }
> = {
  pass: { color: OK_COLOR, symbol: "✓", label: "margin ≥ 10 mm" },
  marginal: { color: WARNING_COLOR, symbol: "!", label: "inside, < 10 mm" },
  fail: { color: BAD_COLOR, symbol: "✗", label: "COM outside support" },
  unknown: { color: MUTED_COLOR, symbol: "?", label: "no prediction" },
};


function marginOf(
  result: PoseStabilityPreviewResult | null,
): number | null {

  if (
    !result
    ||
    !result.ok
  ) {
    return null;
  }

  return result.com_margin_m;
}


function formatMm(
  marginM: number,
): string {

  const value = marginM * 1000;
  const sign = value < 0 ? "−" : "";

  return `${sign}${Math.abs(value).toFixed(1)} mm`;
}


function niceStep(
  spanMm: number,
): number {

  for (const step of [5, 10, 20, 25, 50, 100]) {
    if (spanMm / step <= 6) {
      return step;
    }
  }

  return 200;
}


/*
  Column with a rounded data end and a square baseline end.
*/
function columnPath(
  x: number,
  width: number,
  baselineY: number,
  valueY: number,
): string {

  const height = Math.abs(baselineY - valueY);
  const r = Math.min(END_RADIUS, height / 2, width / 2);
  const right = x + width;

  if (valueY <= baselineY) {
    // Positive: rounded top.
    return [
      `M ${x} ${baselineY}`,
      `V ${valueY + r}`,
      `Q ${x} ${valueY} ${x + r} ${valueY}`,
      `H ${right - r}`,
      `Q ${right} ${valueY} ${right} ${valueY + r}`,
      `V ${baselineY}`,
      "Z",
    ].join(" ");
  }

  // Negative: rounded bottom.
  return [
    `M ${x} ${baselineY}`,
    `V ${valueY - r}`,
    `Q ${x} ${valueY} ${x + r} ${valueY}`,
    `H ${right - r}`,
    `Q ${right} ${valueY} ${right} ${valueY - r}`,
    `V ${baselineY}`,
    "Z",
  ].join(" ");
}


export function PoseMarginChart({
  poses,
  minimumMarginM,
  selectedIndex,
  onSelect,
  loading,
  error,
  className,
}: PoseMarginChartProps) {

  const containerRef = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(900);
  const [hovered, setHovered] = useState<number | null>(null);


  useEffect(
    () => {

      const element = containerRef.current;

      if (!element) {
        return;
      }

      const observer = new ResizeObserver(
        entries => {
          const next = Math.round(entries[0].contentRect.width);
          if (next > 0) {
            setWidth(next);
          }
        },
      );

      observer.observe(element);

      return () => observer.disconnect();
    },
    [],
  );


  const margins = poses.map(pose => marginOf(pose.result));
  const known = margins.filter(
    (value): value is number => value !== null,
  );

  const thresholdMm = minimumMarginM * 1000;
  const knownMm = known.map(value => value * 1000);

  // Headroom beyond the extreme bars keeps their direct labels in the plot.
  const LABEL_HEADROOM_MM = 8;
  const rawLow = Math.min(0, -thresholdMm, ...knownMm.map(mm => mm - LABEL_HEADROOM_MM));
  const rawHigh = Math.max(thresholdMm * 2, ...knownMm.map(mm => mm + LABEL_HEADROOM_MM));
  const step = niceStep(rawHigh - rawLow);
  const lowMm = Math.floor(rawLow / step) * step;
  const highMm = Math.ceil(rawHigh / step) * step;

  const plotWidth = Math.max(80, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;

  const y = (mm: number) =>
    MARGIN.top + ((highMm - mm) / (highMm - lowMm)) * plotHeight;

  const slot = poses.length > 0
    ? plotWidth / poses.length
    : plotWidth;

  const barWidth = Math.max(4, Math.min(MAX_BAR_WIDTH, slot * 0.55));
  const slotX = (index: number) => MARGIN.left + index * slot;

  // A direct label centred on its bar, kept clear of the axis labels and
  // the threshold label at the plot edges.
  const DIRECT_LABEL_HALF_WIDTH = 28;
  const directLabelPosition = (
    centre: number,
  ): { x: number; textAnchor: "start" | "middle" | "end" } =>
    centre - DIRECT_LABEL_HALF_WIDTH < MARGIN.left
      ? { x: MARGIN.left + 2, textAnchor: "start" }
      : centre + DIRECT_LABEL_HALF_WIDTH > MARGIN.left + plotWidth
        ? { x: MARGIN.left + plotWidth - 2, textAnchor: "end" }
        : { x: centre, textAnchor: "middle" };

  const ticks: number[] = [];
  for (let mm = lowMm; mm <= highMm + 1e-9; mm += step) {
    ticks.push(mm);
  }


  // Selective direct label: the worst pose. The selected pose's value
  // is shown in the support polygon panel.
  let worstIndex: number | null = null;
  for (let index = 0; index < margins.length; index += 1) {
    const value = margins[index];
    if (
      value !== null
      &&
      (worstIndex === null || value < (margins[worstIndex] as number))
    ) {
      worstIndex = index;
    }
  }

  const labelled = new Set<number>();
  if (worstIndex !== null) {
    labelled.add(worstIndex);
  }

  const belowThreshold = margins.filter(
    value => value !== null && value < minimumMarginM,
  ).length;

  const outside = margins.filter(
    value => value !== null && value < 0,
  ).length;


  const hoveredPose =
    hovered !== null
      ? poses[hovered]
      : null;

  const hoveredMargin =
    hovered !== null
      ? margins[hovered]
      : null;

  const hoveredStatus = marginStatus(hoveredMargin, minimumMarginM);


  return (
    <div
      className={className}
      style={{
        marginTop: 12,
        padding: 12,
        border: "1px solid var(--dashboard-border, rgba(142, 160, 179, 0.35))",
        borderRadius: 10,
      }}
    >

      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "baseline",
          justifyContent: "space-between",
          gap: 8,
        }}
      >
        <div>
          <strong>COM stability margin per pose</strong>
          <span
            className="hint"
            style={{ marginLeft: 8, fontSize: 12 }}
          >
            static prediction · distance from COM to the support-polygon edge
            {loading ? " · updating…" : ""}
          </span>
        </div>

        <span style={{ fontSize: 13 }}>
          {known.length === 0
            ? "—"
            : `${belowThreshold} of ${poses.length} poses below ${formatMm(minimumMarginM)}`
              + (outside > 0 ? ` · ${outside} with COM outside` : "")
              + (worstIndex !== null
                ? ` · worst Pose ${worstIndex + 1} (${formatMm(margins[worstIndex] as number)})`
                : "")}
        </span>
      </div>


      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: 14,
          marginTop: 6,
          fontSize: 12,
        }}
      >
        {(["pass", "marginal", "fail"] as const).map(status => (
          <span
            key={status}
            style={{ display: "inline-flex", alignItems: "center", gap: 5 }}
          >
            <span
              aria-hidden="true"
              style={{
                width: 10,
                height: 10,
                borderRadius: 2,
                background: MARGIN_STATUS_STYLE[status].color,
              }}
            />
            {MARGIN_STATUS_STYLE[status].symbol} {MARGIN_STATUS_STYLE[status].label}
          </span>
        ))}
        <span className="hint">click a bar to preview the pose</span>
      </div>


      {error && (
        <div style={{ color: BAD_COLOR, marginTop: 6, fontSize: 13 }}>
          Margin prediction failed: {error}
        </div>
      )}


      <div
        ref={containerRef}
        style={{ position: "relative", marginTop: 4 }}
        onPointerLeave={() => setHovered(null)}
      >
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={`COM stability margin of ${poses.length} poses`}
          style={{ display: "block", maxWidth: "100%" }}
        >

          {/* Gridlines and y-axis ticks */}
          {ticks.map(mm => (
            <g key={`tick-${mm}`}>
              <line
                x1={MARGIN.left}
                x2={MARGIN.left + plotWidth}
                y1={y(mm)}
                y2={y(mm)}
                stroke={MUTED_COLOR}
                strokeOpacity={mm === 0 ? 0.6 : 0.15}
                strokeWidth={1}
              />
              <text
                x={MARGIN.left - 8}
                y={y(mm)}
                fontSize={11}
                textAnchor="end"
                dominantBaseline="middle"
                fill={MUTED_COLOR}
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {mm}
              </text>
            </g>
          ))}

          <text
            x={12}
            y={MARGIN.top + plotHeight / 2}
            fontSize={11}
            fill={MUTED_COLOR}
            textAnchor="middle"
            transform={`rotate(-90 12 ${MARGIN.top + plotHeight / 2})`}
          >
            mm
          </text>


          {/* Selected pose band */}
          {selectedIndex !== null && selectedIndex < poses.length && (
            <rect
              x={slotX(selectedIndex)}
              y={MARGIN.top}
              width={slot}
              height={plotHeight}
              fill={ACCENT_COLOR}
              fillOpacity={0.1}
            />
          )}


          {/* Threshold reference */}
          <line
            x1={MARGIN.left}
            x2={MARGIN.left + plotWidth}
            y1={y(thresholdMm)}
            y2={y(thresholdMm)}
            stroke={TEXT_COLOR}
            strokeOpacity={0.55}
            strokeWidth={1}
          />
          <text
            x={MARGIN.left + plotWidth + 6}
            y={y(thresholdMm)}
            fontSize={11}
            dominantBaseline="middle"
            fill={MUTED_COLOR}
          >
            {formatMm(minimumMarginM).replace(".0", "")} min
          </text>


          {/* Columns */}
          {poses.map((pose, index) => {
            const marginM = margins[index];
            const status = marginStatus(marginM, minimumMarginM);
            const x = slotX(index) + (slot - barWidth) / 2;
            const isHovered = hovered === index;

            return (
              <g key={`bar-${index}`}>
                {marginM !== null ? (
                  <path
                    d={columnPath(x, barWidth, y(0), y(marginM * 1000))}
                    fill={MARGIN_STATUS_STYLE[status].color}
                    fillOpacity={isHovered ? 1 : 0.85}
                    stroke={isHovered ? TEXT_COLOR : "none"}
                    strokeWidth={1}
                  />
                ) : (
                  <text
                    x={slotX(index) + slot / 2}
                    y={y(0) - 6}
                    fontSize={11}
                    textAnchor="middle"
                    fill={MUTED_COLOR}
                  >
                    ?
                  </text>
                )}

                {marginM !== null && labelled.has(index) && (
                  <text
                    {...directLabelPosition(slotX(index) + slot / 2)}
                    y={
                      marginM >= 0
                        ? y(marginM * 1000) - 5
                        : y(marginM * 1000) + 12
                    }
                    fontSize={11}
                    fontWeight={600}
                    fill={TEXT_COLOR}
                    paintOrder="stroke"
                    stroke={SURFACE_COLOR}
                    strokeWidth={3}
                  >
                    {formatMm(marginM)}
                  </text>
                )}

                {/* X axis: pose number and support mode */}
                <text
                  x={slotX(index) + slot / 2}
                  y={MARGIN.top + plotHeight + 15}
                  fontSize={11}
                  fontWeight={selectedIndex === index ? 700 : 400}
                  textAnchor="middle"
                  fill={selectedIndex === index ? TEXT_COLOR : MUTED_COLOR}
                >
                  {index + 1}
                </text>
                <text
                  x={slotX(index) + slot / 2}
                  y={MARGIN.top + plotHeight + 29}
                  fontSize={10}
                  textAnchor="middle"
                  fill={MUTED_COLOR}
                >
                  {pose.result && pose.result.ok
                    ? pose.result.support_mode.charAt(0)
                    : ""}
                </text>

                {/* Hit target: the whole slot, bigger than the mark */}
                <rect
                  x={slotX(index)}
                  y={MARGIN.top}
                  width={slot}
                  height={plotHeight + MARGIN.bottom}
                  fill="transparent"
                  tabIndex={0}
                  role="button"
                  aria-label={
                    `Pose ${index + 1} ${pose.name}: `
                    + (marginM !== null
                      ? `${formatMm(marginM)}, ${MARGIN_STATUS_STYLE[status].label}`
                      : "no prediction")
                  }
                  style={{ cursor: "pointer", outline: "none" }}
                  onPointerEnter={() => setHovered(index)}
                  onFocus={() => setHovered(index)}
                  onBlur={() => setHovered(null)}
                  onClick={() => onSelect(index)}
                  onKeyDown={event => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelect(index);
                    }
                  }}
                />
              </g>
            );
          })}

          <text
            x={MARGIN.left - 8}
            y={MARGIN.top + plotHeight + 29}
            fontSize={10}
            textAnchor="end"
            fill={MUTED_COLOR}
          >
            support
          </text>

        </svg>


        {hoveredPose && hovered !== null && (
          <div
            role="status"
            style={{
              position: "absolute",
              left: Math.min(
                Math.max(0, slotX(hovered) + slot / 2 - 110),
                Math.max(0, width - 230),
              ),
              top: 0,
              width: 220,
              padding: "6px 8px",
              borderRadius: 6,
              background: "var(--dashboard-surface-2, #151f2b)",
              border: "1px solid var(--dashboard-border, rgba(142, 160, 179, 0.35))",
              fontSize: 12,
              pointerEvents: "none",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span
                aria-hidden="true"
                style={{
                  width: 10,
                  height: 2,
                  flex: "none",
                  background: MARGIN_STATUS_STYLE[hoveredStatus].color,
                }}
              />
              <strong style={{ fontSize: 14, whiteSpace: "nowrap" }}>
                {hoveredMargin !== null ? formatMm(hoveredMargin) : "—"}
              </strong>
            </div>
            <div>
              {MARGIN_STATUS_STYLE[hoveredStatus].symbol} {MARGIN_STATUS_STYLE[hoveredStatus].label}
            </div>
            <div className="hint">
              Pose {hovered + 1} · {hoveredPose.name}
            </div>
            <div className="hint">
              {hoveredPose.result && hoveredPose.result.ok
                ? `${hoveredPose.result.support_mode} support`
                : hoveredPose.result && !hoveredPose.result.ok
                  ? hoveredPose.result.error
                  : "waiting for prediction"}
            </div>
          </div>
        )}
      </div>

    </div>
  );
}
