'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  GitCompare,
  Plus,
  Sliders,
  TrendingUp,
  BarChart,
  Check,
  Layers,
  ArrowUpDown,
} from "lucide-react";

export default function StrategyComparisonPage() {
  const benchmarkOptions = [
    { name: "S&P 500 ETF", symbol: "SPY", type: "Equity Benchmark" },
    { name: "Invesco QQQ Trust", symbol: "QQQ", type: "Tech Growth" },
    { name: "Bitcoin Spot", symbol: "BTC-USD", type: "Digital Asset" },
    { name: "US 3-Month T-Bill", symbol: "BIL", type: "Risk-Free Cash" },
  ];

  const comparisonMetrics = [
    { name: "Compound Annual Growth (CAGR)", desc: "Geometric annualized return" },
    { name: "Annualized Sharpe Ratio", desc: "Risk-adjusted performance vs risk-free" },
    { name: "Maximum Drawdown (Peak to Valley)", desc: "Deepest capital drawdown" },
    { name: "Win Rate %", desc: "Percentage of winning closed trades" },
    { name: "Profit Factor", desc: "Gross profits divided by gross losses" },
    { name: "Jensen's Alpha", desc: "Excess return above benchmark expected CAPM" },
    { name: "Calmar Ratio", desc: "Annual return divided by absolute max DD" },
    { name: "Average Trade Duration", desc: "Mean holding duration in bars/hours" },
  ];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Strategy Comparison Matrix
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Benchmarking, cross-strategy correlation analysis, and capital allocation optimization across multiple quantitative models.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Sliders className="w-3.5 h-3.5 text-blue-400" />}
          >
            Correlation Matrix
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Plus className="w-3.5 h-3.5" />}
          >
            Add Strategy to Compare
          </Button>
        </div>
      </div>

      {/* Main Empty State */}
      <Card>
        <EmptyState
          icon={GitCompare}
          title="Strategy Comparison"
          description="Compare multiple strategies side by side. Create at least two strategies first to evaluate relative performance and correlation."
          badge="Awaiting Strategy Models"
          action={{
            label: "Create First Strategy",
            href: "/strategy-lab",
          }}
          secondaryAction={{
            label: "Import Market Data",
            href: "/market-data",
          }}
        />
      </Card>

      {/* Benchmark Selector Preview */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-[#e4e4e7] tracking-tight">
              Select Comparison Benchmark
            </h3>
          </div>
          <span className="text-xs text-[#6b7280]">
            Relative baseline for Alpha & Beta attribution
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {benchmarkOptions.map((bench, idx) => (
            <div
              key={idx}
              className={`p-3.5 rounded-xl border transition-all cursor-pointer ${
                idx === 0
                  ? "bg-[#1a1d27] border-blue-500/50 shadow-md shadow-blue-500/5"
                  : "bg-[#1a1d27]/60 border-[#2a2d3a] hover:border-[#3b82f6]/30"
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-[#e4e4e7]">
                  {bench.symbol}
                </span>
                {idx === 0 && (
                  <span className="flex items-center justify-center w-4 h-4 rounded-full bg-blue-500 text-white">
                    <Check className="w-2.5 h-2.5" />
                  </span>
                )}
              </div>
              <div className="text-xs text-[#9ca3af]">{bench.name}</div>
              <div className="text-[10px] text-[#6b7280] mt-1">
                {bench.type}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Comparison Matrix Table Preview */}
      <Card
        title="Side-by-Side Metric Comparison"
        subtitle="Standardized performance attribution table"
        icon={<ArrowUpDown className="w-4 h-4" />}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                <th className="pb-3 font-semibold">Evaluation Metric</th>
                <th className="pb-3 font-semibold">Benchmark (SPY)</th>
                <th className="pb-3 font-semibold">Strategy Alpha (—)</th>
                <th className="pb-3 font-semibold">Strategy Beta (—)</th>
                <th className="pb-3 font-semibold text-right">Delta Spread</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2a2d3a]/50">
              {comparisonMetrics.map((metric, idx) => (
                <tr key={idx} className="hover:bg-[#222639]/30">
                  <td className="py-3">
                    <div className="font-medium text-[#e4e4e7]">
                      {metric.name}
                    </div>
                    <div className="text-[11px] text-[#6b7280]">
                      {metric.desc}
                    </div>
                  </td>
                  <td className="py-3 text-[#9ca3af] font-mono">—</td>
                  <td className="py-3 text-[#6b7280] font-mono">—</td>
                  <td className="py-3 text-[#6b7280] font-mono">—</td>
                  <td className="py-3 text-right text-[#6b7280] font-mono">—</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
