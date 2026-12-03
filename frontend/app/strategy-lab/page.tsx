'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  FlaskConical,
  TrendingUp,
  Activity,
  Zap,
  Cpu,
  Plus,
  ArrowRight,
  Code2,
  Sliders,
  Sparkles,
} from "lucide-react";

export default function StrategyLabPage() {
  const strategyArchetypes = [
    {
      title: "Trend Following",
      icon: TrendingUp,
      color: "blue",
      description: "Capture persistent multi-day or multi-week market direction with trailing stops.",
      examples: ["Moving Average Crossover (SMA/EMA)", "Donchian Channel Breakouts", "Supertrend Trend Filter"],
      complexity: "Beginner — Intermediate",
    },
    {
      title: "Mean Reversion",
      icon: Activity,
      color: "green",
      description: "Exploit temporary price divergences from statistical equilibrium and moving bands.",
      examples: ["Bollinger Bands Mean Reversion", "RSI Overbought / Oversold Divergence", "Statistical Arbitrage / Pairs"],
      complexity: "Intermediate",
    },
    {
      title: "Momentum & Volatility Breakout",
      icon: Zap,
      color: "purple",
      description: "Trigger entries during volatility expansion regimes and abnormal volume surges.",
      examples: ["MACD Histogram Momentum Surge", "ATR Volatility Channel Expansion", "Volume Weighted Price Action"],
      complexity: "Intermediate — Advanced",
    },
    {
      title: "Machine Learning & Quantitative Alpha",
      icon: Cpu,
      color: "amber",
      description: "Multi-factor feature engineering and predictive machine learning models.",
      examples: ["XGBoost Trend Classifier", "Reinforcement Learning Agent (PPO)", "Multi-Factor Scoring Engine"],
      complexity: "Advanced — Quantitative",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Strategy Research Lab
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Design, parameterize, and script quantitative algorithms using rule-based conditions or programmatic Python models.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Code2 className="w-3.5 h-3.5 text-purple-400" />}
          >
            Python API SDK
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Plus className="w-3.5 h-3.5" />}
          >
            Create Custom Strategy
          </Button>
        </div>
      </div>

      {/* Main Empty State Banner */}
      <Card>
        <EmptyState
          icon={FlaskConical}
          title="Strategy Lab"
          description="Build and configure trading strategies. Import market data first to get started."
          badge="Awaiting Strategy Definition"
          action={{
            label: "Create Custom Strategy",
            icon: <Plus className="w-4 h-4" />,
            onClick: () => {},
          }}
          secondaryAction={{
            label: "Import Market Data",
            href: "/market-data",
          }}
        />
      </Card>

      {/* Strategy Archetypes Grid */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-[#e4e4e7] tracking-tight">
              Pre-built Strategy Archetypes
            </h3>
          </div>
          <span className="text-xs text-[#6b7280]">
            Select a template framework to scaffold your logic
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {strategyArchetypes.map((strat, idx) => {
            const Icon = strat.icon;
            return (
              <Card
                key={idx}
                hoverEffect
                className="cursor-pointer group flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-lg bg-[#222639] border border-[#2a2d3a] flex items-center justify-center text-[#3b82f6] group-hover:scale-105 transition-transform">
                        <Icon className="w-5 h-5" />
                      </div>
                      <div>
                        <h4 className="text-sm font-semibold text-[#e4e4e7] group-hover:text-blue-400 transition-colors">
                          {strat.title}
                        </h4>
                        <span className="text-[11px] text-[#6b7280]">
                          {strat.complexity}
                        </span>
                      </div>
                    </div>
                    <ArrowRight className="w-4 h-4 text-[#6b7280] group-hover:text-blue-400 group-hover:translate-x-1 transition-all" />
                  </div>

                  <p className="text-xs text-[#9ca3af] mb-4">
                    {strat.description}
                  </p>

                  <div className="space-y-1.5 pt-3 border-t border-[#2a2d3a]/60">
                    <span className="text-[10px] font-semibold tracking-wider text-[#6b7280] uppercase">
                      Included Models:
                    </span>
                    <ul className="text-xs text-[#9ca3af] space-y-1">
                      {strat.examples.map((ex, eIdx) => (
                        <li key={eIdx} className="flex items-center gap-2">
                          <span className="w-1.5 h-1.5 rounded-full bg-blue-500/60" />
                          <span>{ex}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-[#2a2d3a]/60 flex items-center justify-between text-xs text-[#6b7280]">
                  <span className="flex items-center gap-1.5">
                    <Sliders className="w-3.5 h-3.5 text-blue-400" />
                    Customizable parameters
                  </span>
                  <span className="text-blue-400 font-medium group-hover:underline">
                    Use Template →
                  </span>
                </div>
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}
