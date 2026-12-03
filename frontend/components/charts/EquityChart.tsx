'use client';

import React from "react";
import dynamic from "next/dynamic";
import { LineChart, Upload, ArrowUpRight } from "lucide-react";
import Link from "next/link";

// Dynamic import with SSR disabled to prevent window is not defined error
const Plot = dynamic(() => import("react-plotly.js"), {
  ssr: false,
  loading: () => (
    <div className="h-[360px] w-full flex items-center justify-center bg-[#1a1d27] rounded-xl border border-[#2a2d3a]">
      <div className="flex flex-col items-center gap-3 text-[#6b7280]">
        <div className="w-8 h-8 rounded-full border-2 border-blue-500 border-t-transparent animate-spin" />
        <span className="text-xs">Initializing chart engine...</span>
      </div>
    </div>
  ),
});

export interface EquityChartProps {
  dataPoints?: Array<{ x: string | number; y: number }>;
  benchmarkPoints?: Array<{ x: string | number; y: number }>;
}

export const EquityChart: React.FC<EquityChartProps> = ({
  dataPoints = [],
  benchmarkPoints = [],
}) => {
  const hasData = dataPoints.length > 0;

  return (
    <div className="relative w-full rounded-xl bg-[#1a1d27] border border-[#2a2d3a] p-5 overflow-hidden">
      {/* Chart Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-[#2a2d3a]/60 gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-semibold text-[#e4e4e7] tracking-tight">
              Portfolio Equity Curve
            </h3>
            <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-[#222639] text-[#9ca3af] border border-[#2a2d3a]">
              USD Capital
            </span>
          </div>
          <p className="text-xs text-[#6b7280] mt-0.5">
            Cumulative strategy equity vs. benchmark asset
          </p>
        </div>

        {/* Timeframe selector pills */}
        <div className="flex items-center gap-1 bg-[#0f1117] p-1 rounded-lg border border-[#2a2d3a] self-start sm:self-auto">
          {["1D", "1W", "1M", "3M", "1Y", "ALL"].map((period, idx) => (
            <button
              key={period}
              type="button"
              className={`px-2.5 py-1 text-xs font-medium rounded-md transition-colors ${
                idx === 5
                  ? "bg-[#1a1d27] text-white shadow-sm border border-[#2a2d3a]"
                  : "text-[#6b7280] hover:text-[#e4e4e7]"
              }`}
            >
              {period}
            </button>
          ))}
        </div>
      </div>

      {/* Plotly Canvas Container */}
      <div className="relative h-[340px] w-full pt-2">
        <Plot
          data={
            hasData
              ? [
                  {
                    x: dataPoints.map((d) => d.x),
                    y: dataPoints.map((d) => d.y),
                    type: "scatter",
                    mode: "lines",
                    name: "Strategy Equity",
                    line: { color: "#3b82f6", width: 2.5 },
                    fill: "tozeroy",
                    fillcolor: "rgba(59, 130, 246, 0.08)",
                  },
                  ...(benchmarkPoints.length > 0
                    ? [
                        {
                          x: benchmarkPoints.map((d) => d.x),
                          y: benchmarkPoints.map((d) => d.y),
                          type: "scatter" as const,
                          mode: "lines" as const,
                          name: "Benchmark (SPY)",
                          line: {
                            color: "#6b7280",
                            width: 1.5,
                            dash: "dot" as const,
                          },
                        },
                      ]
                    : []),
                ]
              : [
                  {
                    x: [0, 1, 2, 3, 4, 5],
                    y: [100000, 100000, 100000, 100000, 100000, 100000],
                    type: "scatter",
                    mode: "lines",
                    line: { color: "rgba(42, 45, 58, 0.5)", width: 1, dash: "dot" },
                    hoverinfo: "none",
                  },
                ]
          }
          layout={{
            autosize: true,
            margin: { l: 50, r: 20, t: 20, b: 40 },
            paper_bgcolor: "transparent",
            plot_bgcolor: "transparent",
            font: { family: "Inter, sans-serif", color: "#6b7280", size: 11 },
            showlegend: hasData,
            legend: {
              orientation: "h",
              x: 0,
              y: 1.12,
              font: { color: "#9ca3af", size: 11 },
            },
            xaxis: {
              showgrid: true,
              gridcolor: "#222639",
              zeroline: false,
              linecolor: "#2a2d3a",
              tickfont: { color: "#6b7280" },
              visible: hasData,
            },
            yaxis: {
              showgrid: true,
              gridcolor: "#222639",
              zeroline: false,
              linecolor: "#2a2d3a",
              tickprefix: "$",
              tickfont: { color: "#6b7280" },
              visible: hasData,
            },
            hovermode: hasData ? "x unified" : false,
          }}
          config={{
            responsive: true,
            displayModeBar: false,
          }}
          style={{ width: "100%", height: "100%" }}
        />

        {/* Empty state overlay when no backtest has been performed */}
        {!hasData && (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#1a1d27]/75 backdrop-blur-[2px] p-6 text-center">
            <div className="w-12 h-12 rounded-xl bg-[#222639] border border-[#2a2d3a] flex items-center justify-center text-[#3b82f6] mb-3 shadow-inner shadow-blue-500/10">
              <LineChart className="w-6 h-6 stroke-[1.8]" />
            </div>
            <h4 className="text-sm font-semibold text-[#e4e4e7]">
              No Backtest Data Available
            </h4>
            <p className="text-xs text-[#9ca3af] max-w-sm mt-1 mb-4">
              Upload historical market data and execute a backtest run to view your strategy's equity curve, drawdowns, and benchmark comparison.
            </p>
            <div className="flex items-center gap-3">
              <Link
                href="/market-data"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-[#3b82f6] hover:bg-[#2563eb] text-white shadow-md shadow-blue-500/20 transition-all border border-blue-400/30"
              >
                <Upload className="w-3.5 h-3.5" />
                <span>Upload Market Data</span>
              </Link>
              <Link
                href="/strategy-lab"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-[#222639] hover:bg-[#2a2e45] text-[#e4e4e7] border border-[#2a2d3a] transition-all"
              >
                <span>Create Strategy</span>
                <ArrowUpRight className="w-3.5 h-3.5 text-[#9ca3af]" />
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default EquityChart;
