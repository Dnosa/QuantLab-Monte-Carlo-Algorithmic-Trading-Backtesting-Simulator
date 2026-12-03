'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  Dice5,
  Play,
  RotateCcw,
  Sliders,
  TrendingDown,
  ShieldCheck,
  AlertTriangle,
  Info,
  BarChart,
} from "lucide-react";

export default function MonteCarloPage() {
  const simulationModes = [
    {
      title: "Trade Order Reshuffling",
      description: "Permutes historical trade order without replacement to evaluate sequence risk and path dependency.",
      recommended: "Best for fixed-risk models",
    },
    {
      title: "Return Bootstrapping",
      description: "Randomly samples percentage returns with replacement to simulate non-historical trade clusters.",
      recommended: "Standard for statistical robustness",
    },
    {
      title: "Block Bootstrapping",
      description: "Resamples consecutive blocks of returns to preserve autocorrelation and volatility clustering.",
      recommended: "Essential for regime-dependent strategies",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Monte Carlo Robustness Engine
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Simulate thousands of alternative synthetic market equity trajectories to uncover hidden tail risks, ruin probabilities, and drawdown distributions.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Sliders className="w-3.5 h-3.5 text-blue-400" />}
          >
            Bootstrap Settings
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Play className="w-3.5 h-3.5" />}
          >
            Run 5,000 Simulations
          </Button>
        </div>
      </div>

      {/* Main Empty State */}
      <Card>
        <EmptyState
          icon={Dice5}
          title="Monte Carlo Simulation"
          description="Run Monte Carlo simulations to assess strategy robustness. Complete a backtest first to generate trade logs and return series."
          badge="Awaiting Backtest Results"
          action={{
            label: "Go to Backtesting",
            href: "/backtesting",
          }}
          secondaryAction={{
            label: "Configure Strategies",
            href: "/strategy-lab",
          }}
        />
      </Card>

      {/* Resampling Methods & Risk Metrics Explanation Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {simulationModes.map((mode, idx) => (
          <Card key={idx} hoverEffect className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[#3b82f6]">
                Method 0{idx + 1}
              </span>
              <span className="text-[10px] px-2 py-0.5 rounded bg-[#222639] text-[#9ca3af] border border-[#2a2d3a]">
                {mode.recommended}
              </span>
            </div>
            <h4 className="text-sm font-semibold text-[#e4e4e7]">
              {mode.title}
            </h4>
            <p className="text-xs text-[#9ca3af] leading-relaxed">
              {mode.description}
            </p>
          </Card>
        ))}
      </div>

      {/* Robustness Metric Metrics Preview */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card
          title="Risk of Ruin"
          subtitle="Probability of terminal equity falling below threshold"
          icon={<AlertTriangle className="w-4 h-4 text-red-400" />}
        >
          <div className="py-2">
            <span className="text-2xl font-bold text-[#e4e4e7]">—</span>
            <p className="text-xs text-[#6b7280] mt-1">
              Evaluated across 1,000 - 10,000 random paths
            </p>
          </div>
        </Card>

        <Card
          title="95% Confidence Max DD"
          subtitle="Expected 95th percentile worst-case drawdown"
          icon={<TrendingDown className="w-4 h-4 text-amber-400" />}
        >
          <div className="py-2">
            <span className="text-2xl font-bold text-[#e4e4e7]">—</span>
            <p className="text-xs text-[#6b7280] mt-1">
              Accounting for trade sequencing variance
            </p>
          </div>
        </Card>

        <Card
          title="Terminal Wealth CI"
          subtitle="Median expected capital at termination"
          icon={<ShieldCheck className="w-4 h-4 text-emerald-400" />}
        >
          <div className="py-2">
            <span className="text-2xl font-bold text-[#e4e4e7]">—</span>
            <p className="text-xs text-[#6b7280] mt-1">
              95% and 99% bootstrap confidence bounds
            </p>
          </div>
        </Card>
      </div>
    </div>
  );
}
