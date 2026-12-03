'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  BarChart3,
  Play,
  Settings2,
  Calendar,
  DollarSign,
  Activity,
  History,
  Layers,
  ShieldAlert,
  Sliders,
} from "lucide-react";

export default function BacktestingPage() {
  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Event-Driven Backtesting Engine
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Simulate realistic order execution, tick latency, commission tiers, and dynamic slippage across historical market regimes.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Settings2 className="w-3.5 h-3.5 text-blue-400" />}
          >
            Engine Config
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Play className="w-3.5 h-3.5" />}
          >
            Run New Backtest
          </Button>
        </div>
      </div>

      {/* Main Empty State */}
      <Card>
        <EmptyState
          icon={BarChart3}
          title="Backtesting Engine"
          description="Run historical backtests on your strategies. Create a strategy first to configure execution parameters and evaluate returns."
          badge="Ready for Execution"
          action={{
            label: "Create Strategy First",
            href: "/strategy-lab",
          }}
          secondaryAction={{
            label: "Import Market Data",
            href: "/market-data",
          }}
        />
      </Card>

      {/* Two-Column Setup: Execution Configuration & Historical Backtest Queue */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Configuration Parameters Panel (1 Col) */}
        <div className="space-y-4">
          <Card
            title="Execution Parameters"
            subtitle="Default simulator environment"
            icon={<Sliders className="w-4 h-4" />}
          >
            <div className="space-y-3 text-xs">
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Selected Strategy
                </label>
                <div className="p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#6b7280]">
                  No strategy selected
                </div>
              </div>

              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Target Instrument / Symbol
                </label>
                <div className="p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#6b7280]">
                  No dataset selected
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#9ca3af] font-medium block mb-1">
                    Initial Capital
                  </label>
                  <div className="p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] font-mono">
                    $100,000.00
                  </div>
                </div>
                <div>
                  <label className="text-[#9ca3af] font-medium block mb-1">
                    Commission Model
                  </label>
                  <div className="p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7]">
                    $0.005 / share
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[#9ca3af] font-medium block mb-1">
                    Slippage Model
                  </label>
                  <div className="p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7]">
                    0.05% Spread
                  </div>
                </div>
                <div>
                  <label className="text-[#9ca3af] font-medium block mb-1">
                    Fill Latency
                  </label>
                  <div className="p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7]">
                    1 Bar / Next Open
                  </div>
                </div>
              </div>

              <div className="pt-2">
                <Button variant="secondary" size="sm" className="w-full" disabled>
                  Configure Advanced Slippage
                </Button>
              </div>
            </div>
          </Card>
        </div>

        {/* Right Column: Execution History & Runs (2 Cols) */}
        <div className="lg:col-span-2 space-y-4">
          <Card
            title="Backtest Run History"
            subtitle="Previous simulation sessions, tear sheets, and telemetry logs"
            icon={<History className="w-4 h-4" />}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                    <th className="pb-3 font-semibold">Run ID</th>
                    <th className="pb-3 font-semibold">Strategy</th>
                    <th className="pb-3 font-semibold">Symbol</th>
                    <th className="pb-3 font-semibold">Period</th>
                    <th className="pb-3 font-semibold">Net P&L</th>
                    <th className="pb-3 font-semibold">Sharpe</th>
                    <th className="pb-3 font-semibold text-right">Status</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td colSpan={7} className="py-10">
                      <EmptyState
                        icon={History}
                        title="No backtests executed"
                        description="Once you initiate a simulation, performance summaries, trades, and drawdown metrics will be logged here."
                        className="border-none bg-transparent py-4"
                      />
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
