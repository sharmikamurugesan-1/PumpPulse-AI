import React from "react";
import { EmptyState } from "./Common";

export interface TrendPoint {
  label: string;
  value: number;
}

interface TrendChartProps {
  points: TrendPoint[];
  stroke?: string;
  threshold?: number | null;
  unit?: string;
  emptyMessage?: string;
}

/**
 * Pure SVG trend line chart rendered strictly from real backend data points.
 * Displays an explicit empty state when fewer than 2 readings exist.
 */
export const TrendChart: React.FC<TrendChartProps> = ({
  points,
  stroke = "#4bd4cc",
  threshold = null,
  unit = "",
  emptyMessage = "No telemetry readings available yet for this chart.",
}) => {
  if (!points || points.length < 2) {
    return (
      <div className="chart" style={{ display: "grid", placeItems: "center" }}>
        <EmptyState message={emptyMessage} />
      </div>
    );
  }

  const width = 700;
  const height = 230;
  const padLeft = 46;
  const padRight = 14;
  const padTop = 20;
  const padBottom = 26;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  const vals = points.map((p) => p.value);
  if (threshold !== null && threshold !== undefined) vals.push(threshold);
  const minVal = Math.min(...vals);
  const maxVal = Math.max(...vals);
  const span = maxVal - minVal || 1;
  const yMin = minVal - span * 0.1;
  const yMax = maxVal + span * 0.1;
  const ySpan = yMax - yMin || 1;

  const xFor = (i: number) => padLeft + (i / (points.length - 1)) * plotW;
  const yFor = (v: number) => padTop + ((yMax - v) / ySpan) * plotH;

  const linePath = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${xFor(i).toFixed(1)} ${yFor(p.value).toFixed(1)}`)
    .join(" ");
  const areaPath = `${linePath} L${xFor(points.length - 1).toFixed(1)} ${(padTop + plotH).toFixed(1)} L${padLeft} ${(padTop + plotH).toFixed(1)} Z`;

  const gridLevels = 4;
  const yTicks = Array.from({ length: gridLevels + 1 }, (_, idx) => {
    const frac = idx / gridLevels;
    const val = yMax - frac * ySpan;
    return { y: padTop + frac * plotH, label: val.toFixed(1) };
  });

  const gradId = `fill-${stroke.replace("#", "")}`;

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-label="Trend chart">
        <defs>
          <linearGradient id={gradId} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={stroke} stopOpacity="0.25" />
            <stop offset="1" stopColor={stroke} stopOpacity="0" />
          </linearGradient>
        </defs>
        <g stroke="#d4e6f1">
          {yTicks.map((t) => (
            <path key={t.y} d={`M${padLeft} ${t.y.toFixed(1)}H${width - padRight}`} />
          ))}
        </g>
        <g fill="#4c6d85" fontSize="10">
          {yTicks.map((t) => (
            <text key={`lbl-${t.y}`} x="4" y={t.y + 3}>
              {t.label}
            </text>
          ))}
          <text x={padLeft} y={height - 6}>
            {points[0].label}
          </text>
          <text x={padLeft + plotW / 2 - 20} y={height - 6}>
            {points[Math.floor(points.length / 2)].label}
          </text>
          <text x={width - padRight - 46} y={height - 6}>
            {points[points.length - 1].label}
          </text>
        </g>
        <path d={areaPath} fill={`url(#${gradId})`} />
        <path
          d={linePath}
          fill="none"
          stroke={stroke}
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {threshold !== null && threshold !== undefined && (
          <path
            d={`M${padLeft} ${yFor(threshold).toFixed(1)}H${width - padRight}`}
            stroke="#ff737d"
            strokeDasharray="6 5"
            opacity="0.85"
          />
        )}
      </svg>
      <div className="legend">
        <span>
          <i style={{ background: stroke }} />
          Measured {unit ? `(${unit})` : ""}
        </span>
        {threshold !== null && threshold !== undefined && (
          <span>
            <i style={{ background: "#ff737d" }} />
            Configured threshold ({threshold})
          </span>
        )}
      </div>
    </div>
  );
};
