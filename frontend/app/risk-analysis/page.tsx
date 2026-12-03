'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  ShieldAlert,
  Sliders,
  TrendingDown,
  Activity,
  PieChart,
  BarChart2,
  AlertTriangle,
  Info,
} from "lucide-react";

export default function RiskAnalysisPage() {
  const riskCategories = [
    {
      title: "Value at Risk (VaR)",
      subtitle: "Capital at risk over defined holding periods",
      metrics: [
        { label: "Historical VaR (95%)", value: "—", desc: "Empirical percentile loss" },
        { label: "Parametric VaR (99%)", value: "—", desc: "Gaussian assumption" },
        { label: "Cornish-Fisher VaR", value: "—", desc: "Adjusted for skew & kurtosis" },
      ],
    },
    {
      title: "Tail Risk & Expected Shortfall",
      subtitle: "Conditional expectation beyond VaR cutoff",
      metrics: [
        { label: "Conditional VaR / CVaR (95%)", value: "—", desc: "Expected tail shortfall" },
        { label: "Return Distribution Skewness", value: "—", desc: "Asymmetry of returns" },
        { label: "Excess Kurtosis", value: "—", desc: "Fat-tail probability weight" },
      ],
    },
    {
      title: "Risk-Adjusted Performance Ratios",
      subtitle: "Excess return relative to risk dimensions",
      metrics: [
        { label: "Sharpe Ratio (Annualized)", value: "—", desc: "Risk-free rate: 4.5%" },
        { label: "Sortino Ratio", value: "—", desc: "Downside deviation denominator" },
        { label: "Calmar Ratio", value: "—", desc: "CAGR divided by Max Drawdown" },
        { label: "Omega Ratio", value: "—", desc: "Probability weighted gain/loss" },
      ],
    },
    {
      title: "Exposure & Factor Sensitivities",
      subtitle: "Gross exposure, market beta, and concentration",
      metrics: [
        { label: "Market Beta (vs SPY)", value: "—", desc: "Covariance relative to market" },
        { label: "Max Consecutive Losses", value: "—", desc: "Peak drawdown run length" },
        { label: "Gross Leverage", value: "—", desc: "Peak invested margin" },
        { label: "Underwater Duration", value: "—", desc: "Days to recover high-water mark" },
      ],
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Quantitative Risk & Exposure Analysis
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Audit portfolio fragility, non-normal return distributions, expected shortfall, and factor sensitivities across multi-regime environments.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Sliders className="w-3.5 h-3.5 text-blue-400" />}
          >
            Confidence: 95%
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<ShieldAlert className="w-3.5 h-3.5" />}
          >
            Compute Risk Report
          </Button>
        </div>
      </div>

      {/* Main Empty State */}
      <Card>
        <EmptyState
          icon={ShieldAlert}
          title="Risk Analysis"
          description="Analyse risk metrics including VaR, CVaR, Sharpe ratio, and drawdown analysis. Run a historical backtest to compute risk analytics."
          badge="No Risk Data Computed"
          action={{
            label: "Run Backtest",
            href: "/backtesting",
          }}
          secondaryAction={{
            label: "Define Strategy",
            href: "/strategy-lab",
          }}
        />
      </Card>

      {/* 4 Risk Categories Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {riskCategories.map((cat, idx) => (
          <Card
            key={idx}
            title={cat.title}
            subtitle={cat.subtitle}
            hoverEffect
          >
            <div className="space-y-3">
              {cat.metrics.map((m, mIdx) => (
                <div
                  key={mIdx}
                  className="flex items-center justify-between p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]"
                >
                  <div>
                    <span className="text-xs font-medium text-[#e4e4e7] block">
                      {m.label}
                    </span>
                    <span className="text-[11px] text-[#6b7280]">
                      {m.desc}
                    </span>
                  </div>
                  <span className="text-base font-semibold text-[#9ca3af] font-mono">
                    {m.value}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>

      {/* Informational Guidance Banner */}
      <div className="p-4 rounded-xl bg-[#1a1d27]/60 border border-[#2a2d3a] flex items-start gap-3">
        <Info className="w-5 h-5 text-blue-400 shrink-0 mt-0.5" />
        <div className="text-xs space-y-1">
          <span className="font-semibold text-[#e4e4e7]">
            Institutional Risk Model Notes:
          </span>
          <p className="text-[#9ca3af]">
            QuantLab utilizes Cornish-Fisher expansions to correct standard parametric Value at Risk for skewness and excess kurtosis observed in financial asset returns. For fat-tailed asset classes (crypto, leveraged futures), Conditional Value at Risk (Expected Shortfall) is the authoritative risk standard.
          </p>
        </div>
      </div>
    </div>
  );
}
