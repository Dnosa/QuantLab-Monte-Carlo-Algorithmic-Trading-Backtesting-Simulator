'use client';

import React from "react";
import dynamic from "next/dynamic";
type Obj = Record<string, unknown>;
export type PlotData = Obj[];
export type PlotLayout = Obj & { xaxis?: Obj; yaxis?: Obj };

const Plot = dynamic(() => import("react-plotly.js"), {
  ssr: false,
  loading: () => (
    <div className="h-full w-full flex items-center justify-center text-xs text-[#6b7280]">
      Initializing chart engine...
    </div>
  ),
});

const baseLayout: PlotLayout = {
  autosize: true,
  margin: { l: 56, r: 20, t: 16, b: 40 },
  paper_bgcolor: "transparent",
  plot_bgcolor: "transparent",
  font: { family: "Inter, sans-serif", color: "#9ca3af", size: 11 },
  legend: { orientation: "h", x: 0, y: 1.12, font: { color: "#9ca3af", size: 11 } },
  xaxis: { gridcolor: "#222639", zeroline: false, linecolor: "#2a2d3a" },
  yaxis: { gridcolor: "#222639", zeroline: false, linecolor: "#2a2d3a" },
  hovermode: "x unified",
};

/** Dark-themed interactive Plotly chart. `layout` is shallow-merged over the base theme. */
export function PlotlyChart({
  data,
  layout,
  height = 320,
  testId,
}: {
  data: PlotData;
  layout?: PlotLayout;
  height?: number;
  testId?: string;
}) {
  return (
    <div style={{ height }} className="w-full" data-testid={testId}>
      <Plot
        data={data}
        layout={{
          ...baseLayout,
          ...layout,
          xaxis: { ...baseLayout.xaxis, ...layout?.xaxis },
          yaxis: { ...baseLayout.yaxis, ...layout?.yaxis },
        }}
        config={{ responsive: true, displayModeBar: false }}
        style={{ width: "100%", height: "100%" }}
        useResizeHandler
      />
    </div>
  );
}

export default PlotlyChart;

