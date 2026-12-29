'use client';

import React from "react";
import Link from "next/link";
import Card from "@/components/ui/Card";
import { ArrowRight, FlaskConical, TrendingUp, Zap, Activity, Upload, Code2 } from "lucide-react";

const IMPLEMENTED_STRATEGIES = [
  {
    id: "liquidity_sweep",
    name: "Liquidity Sweep / Turtle Soup",
    source: "Port of Strategy3_Liquidity_Sweep.mq5",
    icon: Zap,
    timeframe: "M15 (uses prior D1 High/Low)",
    summary:
      "Fades false breakouts beyond the previous completed UTC day's High/Low with MACD histogram confirmation, wick-buffer Stop-Loss, and Fair Value Gap (FVG) Take-Profit targeting (with R:R fallback).",
    params: ["risk_per_trade_pct", "pip_size", "min_sweep_pips", "sl_buffer_pips", "macd_fast/slow/signal", "fvg_lookback", "fallback_rr", "session hours"],
  },
  {
    id: "yield_trend",
    name: "Macro Yield Differential Trend",
    source: "Port of Strategy4_Yield_Trend.mq5",
    icon: TrendingUp,
    timeframe: "H1 (uses completed H4 structure)",
    summary:
      "Combines H4 200-EMA and linear-regression slope trend structure with H1 20-EMA pullback touches and Parabolic SAR directional entry, trailing stop ratchet, and SAR reversal exit.",
    params: ["h4_ema_period", "yield_lookback", "h1_ema_period", "sar_step", "sar_maximum", "risk_per_trade_pct"],
  },
  {
    id: "sma_crossover",
    name: "SMA Crossover",
    source: "Built-in baseline strategy",
    icon: Activity,
    timeframe: "Any timeframe",
    summary:
      "Simple moving-average crossover (fast SMA vs slow SMA) with optional short side and configurable equity fraction sizing.",
    params: ["fast_period", "slow_period", "allow_short"],
  },
];

export default function StrategyLabPage() {
  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Strategy Research Lab</h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
            Strategies currently available in QuantLab&apos;s Python backtesting engine. Run any strategy on your
            uploaded OHLCV datasets, then feed its trades into Monte Carlo, Risk Analysis, and the Prop Firm Simulator.
          </p>
        </div>
        <Link
          href="/backtesting"
          className="inline-flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-[#3b82f6] hover:bg-[#2563eb] text-white shrink-0"
        >
          <span>Open Backtesting</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {IMPLEMENTED_STRATEGIES.map((s) => {
          const Icon = s.icon;
          return (
            <Card key={s.id} title={s.name} subtitle={s.source} icon={<Icon className="w-4 h-4" />}>
              <div className="space-y-3 text-xs">
                <div className="inline-block px-2 py-0.5 rounded bg-[#0f1117] border border-[#2a2d3a] text-[#9ca3af] font-mono">
                  {s.timeframe}
                </div>
                <p className="text-[#9ca3af] leading-relaxed">{s.summary}</p>
                <div className="pt-2 border-t border-[#2a2d3a]/60">
                  <div className="text-[11px] font-semibold text-[#e4e4e7] mb-1">Configurable parameters</div>
                  <div className="flex flex-wrap gap-1.5">
                    {s.params.map((p) => (
                      <span key={p} className="px-2 py-0.5 rounded bg-[#0f1117] border border-[#2a2d3a] font-mono text-[11px] text-[#9ca3af]">
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="pt-2">
                  <Link
                    href="/backtesting"
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-[#3b82f6] hover:underline"
                  >
                    <FlaskConical className="w-3.5 h-3.5" />
                    <span>Configure &amp; backtest</span>
                  </Link>
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card
          title="Option 1: Import Any MT5 EA or Trade History Report"
          subtitle="Works immediately with any .mq5 / .ex5 EA or live account"
          icon={<Upload className="w-4 h-4" />}
        >
          <div className="space-y-3 text-xs text-[#9ca3af] leading-relaxed">
            <p>
              Run your Expert Advisor in MetaTrader 5&apos;s Strategy Tester (or open your live/demo{" "}
              <span className="text-[#e4e4e7]">Account History</span>), right-click the result, and choose{" "}
              <span className="text-[#e4e4e7]">Report → Open XML (.xlsx)</span> or <span className="text-[#e4e4e7]">HTML (.html)</span>.
            </p>
            <p>
              Upload that report in <span className="text-[#e4e4e7]">Backtesting → Import MT5 Results</span>. QuantLab
              reconstructs every closed trade (including partial closes, commissions, and swaps) so you can immediately
              run <span className="text-[#e4e4e7]">Monte Carlo</span>, <span className="text-[#e4e4e7]">Prop Firm Simulator</span>,{" "}
              <span className="text-[#e4e4e7]">Strategy Comparison</span>, and <span className="text-[#e4e4e7]">PDF/Excel Reports</span>.
            </p>
            <Link
              href="/backtesting"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#3b82f6] hover:underline"
            >
              <Upload className="w-3.5 h-3.5" />
              <span>Import an MT5 Report now</span>
            </Link>
          </div>
        </Card>

        <Card
          title="Option 2: Native Python Strategy Ports (.mq5 → Engine)"
          subtitle="Bar-by-bar simulation inside QuantLab on any uploaded OHLCV dataset"
          icon={<Code2 className="w-4 h-4" />}
        >
          <div className="space-y-3 text-xs text-[#9ca3af] leading-relaxed">
            <p>
              Because MetaTrader&apos;s MQL5 runtime cannot execute natively inside Python, porting an{" "}
              <span className="font-mono text-[#e4e4e7]">.mq5</span> strategy translates its indicator math, entry/exit
              rules, and SL/TP logic into <span className="font-mono text-[#e4e4e7]">backend/app/engine/ea_strategies.py</span>{" "}
              and registers it in <span className="font-mono text-[#e4e4e7]">EA_STRATEGY_REGISTRY</span>.
            </p>
            <p>
              Once registered, you can sweep its parameters directly inside QuantLab across all 33 Gold &amp; Forex
              datasets without opening MetaTrader 5.
            </p>
          </div>
        </Card>
      </div>
    </div>
  );
}
