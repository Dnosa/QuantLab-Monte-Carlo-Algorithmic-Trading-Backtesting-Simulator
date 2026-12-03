'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  Building2,
  ShieldCheck,
  AlertOctagon,
  Award,
  CheckCircle,
  Sliders,
  DollarSign,
  TrendingUp,
  Percent,
} from "lucide-react";

export default function PropFirmPage() {
  const firmProfiles = [
    {
      name: "FTMO Normal Challenge",
      accountSize: "$100,000",
      profitTarget: "10% ($10,000)",
      maxDailyLoss: "5% ($5,000)",
      maxTotalLoss: "10% ($10,000)",
      minTradingDays: "4 Days",
      drawdownType: "Static from initial balance",
      badgeColor: "border-blue-500/30 text-blue-400 bg-blue-500/10",
    },
    {
      name: "FundedNext Stellar 2-Step",
      accountSize: "$100,000",
      profitTarget: "8% Phase 1 / 5% Phase 2",
      maxDailyLoss: "5% ($5,000 balance-based)",
      maxTotalLoss: "10% ($10,000 overall)",
      minTradingDays: "5 Days",
      drawdownType: "Balance-based daily reset",
      badgeColor: "border-purple-500/30 text-purple-400 bg-purple-500/10",
    },
    {
      name: "Topstep Trading Combine",
      accountSize: "$50,000",
      profitTarget: "$3,000 Target",
      maxDailyLoss: "$1,000 Daily limit",
      maxTotalLoss: "$2,000 Trailing Max DD",
      minTradingDays: "2 Days",
      drawdownType: "Trailing high-water mark",
      badgeColor: "border-amber-500/30 text-amber-400 bg-amber-500/10",
    },
    {
      name: "Custom Prop Evaluation",
      accountSize: "Configurable",
      profitTarget: "User Defined",
      maxDailyLoss: "User Defined",
      maxTotalLoss: "User Defined",
      minTradingDays: "None",
      drawdownType: "Equity or balance trailing",
      badgeColor: "border-emerald-500/30 text-emerald-400 bg-emerald-500/10",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Prop Firm Challenge Simulator
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Audit your strategy against proprietary trading firm rule sets including strict intraday loss limits, trailing maximum drawdowns, and minimum trading days.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Sliders className="w-3.5 h-3.5 text-blue-400" />}
          >
            Custom Rule Builder
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<ShieldCheck className="w-3.5 h-3.5" />}
          >
            Evaluate Pass Rate
          </Button>
        </div>
      </div>

      {/* Main Empty State */}
      <Card>
        <EmptyState
          icon={Building2}
          title="Prop Firm Simulator"
          description="Evaluate your strategy against proprietary trading firm challenge rules. Execute a backtest first to test compliance against drawdown limits."
          badge="No Simulation Active"
          action={{
            label: "Run Backtest First",
            href: "/backtesting",
          }}
          secondaryAction={{
            label: "Browse Strategy Archetypes",
            href: "/strategy-lab",
          }}
        />
      </Card>

      {/* Popular Firm Profiles Grid */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Award className="w-4 h-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-[#e4e4e7] tracking-tight">
              Pre-Configured Firm Rulebooks
            </h3>
          </div>
          <span className="text-xs text-[#6b7280]">
            Select preset to test algorithmic compliance
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {firmProfiles.map((firm, idx) => (
            <Card key={idx} hoverEffect className="space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <h4 className="text-sm font-semibold text-[#e4e4e7]">
                    {firm.name}
                  </h4>
                  <span className="text-xs text-[#6b7280]">
                    Base Account: {firm.accountSize}
                  </span>
                </div>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${firm.badgeColor}`}
                >
                  Preset 0{idx + 1}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 pt-2 border-t border-[#2a2d3a]/60 text-xs">
                <div className="p-2 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                  <span className="text-[10px] text-[#6b7280] uppercase block">
                    Profit Target
                  </span>
                  <span className="font-semibold text-emerald-400">
                    {firm.profitTarget}
                  </span>
                </div>
                <div className="p-2 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                  <span className="text-[10px] text-[#6b7280] uppercase block">
                    Max Daily Loss
                  </span>
                  <span className="font-semibold text-red-400">
                    {firm.maxDailyLoss}
                  </span>
                </div>
                <div className="p-2 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                  <span className="text-[10px] text-[#6b7280] uppercase block">
                    Max Overall Loss
                  </span>
                  <span className="font-semibold text-red-400">
                    {firm.maxTotalLoss}
                  </span>
                </div>
                <div className="p-2 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                  <span className="text-[10px] text-[#6b7280] uppercase block">
                    Drawdown Type
                  </span>
                  <span className="font-medium text-[#e4e4e7] truncate block">
                    {firm.drawdownType}
                  </span>
                </div>
              </div>

              <div className="pt-2 flex items-center justify-between text-xs text-[#6b7280]">
                <span>Min Trading Days: {firm.minTradingDays}</span>
                <span className="text-blue-400 hover:underline cursor-pointer">
                  Select Preset →
                </span>
              </div>
            </Card>
          ))}
        </div>
      </div>

      {/* Rule Violation Telemetry Monitor (Empty) */}
      <Card
        title="Challenge Telemetry & Violation Tracker"
        subtitle="Intraday equity high-water mark and distance-to-breach monitors"
        icon={<AlertOctagon className="w-4 h-4 text-amber-400" />}
      >
        <div className="py-6 flex flex-col items-center justify-center text-center">
          <p className="text-xs text-[#9ca3af] max-w-md">
            No live challenge simulation is currently loaded. Run a backtest under a prop firm rule set to track drawdown envelopes and violation triggers.
          </p>
        </div>
      </Card>
    </div>
  );
}
