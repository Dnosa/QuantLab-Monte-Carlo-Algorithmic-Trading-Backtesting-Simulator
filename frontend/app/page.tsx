'use client';

import React from "react";
import Link from "next/link";
import StatCard from "@/components/ui/StatCard";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import EquityChart from "@/components/charts/EquityChart";
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  Percent,
  Upload,
  FlaskConical,
  Play,
  FileText,
  Clock,
  ArrowRight,
  Sparkles,
  ShieldCheck,
  Zap,
} from "lucide-react";

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      {/* Welcome Banner / Status Alert */}
      <div className="relative overflow-hidden rounded-xl bg-gradient-to-r from-[#1a1d27] via-[#202538] to-[#1a1d27] border border-[#2a2d3a] p-5 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 relative z-10">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="flex h-2 w-2 rounded-full bg-blue-500 animate-pulse" />
              <span className="text-xs font-semibold text-blue-400 tracking-wider uppercase">
                Welcome to QuantLab Workspace
              </span>
            </div>
            <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-white">
              Institutional Quantitative Engine
            </h2>
            <p className="text-xs sm:text-sm text-[#9ca3af] max-w-2xl">
              Initialize your research workflow by importing historical price feeds or defining algorithmic strategy models.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <Link
              href="/market-data"
              className="inline-flex items-center gap-2 px-4 py-2 text-xs sm:text-sm font-semibold rounded-lg bg-[#3b82f6] hover:bg-[#2563eb] text-white shadow-lg shadow-blue-500/20 border border-blue-400/30 transition-all active:scale-[0.98]"
            >
              <Upload className="w-4 h-4" />
              <span>Import Market Data</span>
            </Link>
          </div>
        </div>

        {/* Decorative background glow */}
        <div className="pointer-events-none absolute -right-10 -bottom-10 w-60 h-60 bg-blue-500/10 rounded-full blur-3xl" />
      </div>

      {/* 4 StatCards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Portfolio Value"
          value="—"
          subtitle="Awaiting data import"
          icon={<Wallet className="w-4 h-4" />}
          iconColor="blue"
          trend={{ value: "No active capital", isNeutral: true }}
        />
        <StatCard
          title="Today's P&L"
          value="—"
          subtitle="No active trading session"
          icon={<TrendingUp className="w-4 h-4" />}
          iconColor="green"
          trend={{ value: "0.00%", isNeutral: true }}
        />
        <StatCard
          title="Max Drawdown"
          value="—"
          subtitle="No strategy backtested"
          icon={<TrendingDown className="w-4 h-4" />}
          iconColor="red"
          trend={{ value: "0.00%", isNeutral: true }}
        />
        <StatCard
          title="Win Rate"
          value="—"
          subtitle="0 trades recorded"
          icon={<Percent className="w-4 h-4" />}
          iconColor="purple"
          trend={{ value: "0 trades", isNeutral: true }}
        />
      </div>

      {/* Main Chart Section */}
      <EquityChart />

      {/* Bottom Grid: Quick Actions & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Quick Actions (2 Columns) */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-[#e4e4e7] tracking-tight">
              Research Quick Actions
            </h3>
            <span className="text-xs text-[#6b7280]">Select action to launch</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {/* Action 1: Import Data */}
            <Link
              href="/market-data"
              className="group p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a] hover:border-[#3b82f6]/50 hover:bg-[#222639]/60 transition-all duration-200 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="w-10 h-10 rounded-lg bg-blue-500/10 border border-blue-500/20 text-[#3b82f6] flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Upload className="w-5 h-5" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-[#6b7280] group-hover:text-[#3b82f6] group-hover:translate-x-1 transition-all" />
                </div>
                <h4 className="text-sm font-semibold text-[#e4e4e7] group-hover:text-blue-400 transition-colors">
                  Import Market Data
                </h4>
                <p className="text-xs text-[#9ca3af] mt-1 line-clamp-2">
                  Upload CSV, Excel, or Parquet datasets with historical OHLCV pricing and tick-level volumes.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-[#2a2d3a]/50 flex items-center gap-2 text-[11px] text-[#6b7280]">
                <Zap className="w-3.5 h-3.5 text-blue-400" />
                <span>Zero datasets loaded</span>
              </div>
            </Link>

            {/* Action 2: Create Strategy */}
            <Link
              href="/strategy-lab"
              className="group p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a] hover:border-[#3b82f6]/50 hover:bg-[#222639]/60 transition-all duration-200 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="w-10 h-10 rounded-lg bg-purple-500/10 border border-purple-500/20 text-[#8b5cf6] flex items-center justify-center group-hover:scale-105 transition-transform">
                    <FlaskConical className="w-5 h-5" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-[#6b7280] group-hover:text-purple-400 group-hover:translate-x-1 transition-all" />
                </div>
                <h4 className="text-sm font-semibold text-[#e4e4e7] group-hover:text-purple-400 transition-colors">
                  Create Strategy
                </h4>
                <p className="text-xs text-[#9ca3af] mt-1 line-clamp-2">
                  Build algorithmic models using trend-following, mean-reversion, or quantitative alpha logic.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-[#2a2d3a]/50 flex items-center gap-2 text-[11px] text-[#6b7280]">
                <Sparkles className="w-3.5 h-3.5 text-purple-400" />
                <span>Templates ready</span>
              </div>
            </Link>

            {/* Action 3: Run Backtest */}
            <Link
              href="/backtesting"
              className="group p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a] hover:border-[#3b82f6]/50 hover:bg-[#222639]/60 transition-all duration-200 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="w-10 h-10 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-[#10b981] flex items-center justify-center group-hover:scale-105 transition-transform">
                    <Play className="w-5 h-5" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-[#6b7280] group-hover:text-emerald-400 group-hover:translate-x-1 transition-all" />
                </div>
                <h4 className="text-sm font-semibold text-[#e4e4e7] group-hover:text-emerald-400 transition-colors">
                  Run Backtest
                </h4>
                <p className="text-xs text-[#9ca3af] mt-1 line-clamp-2">
                  Simulate order fills against historical data with dynamic slippage and realistic commissions.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-[#2a2d3a]/50 flex items-center gap-2 text-[11px] text-[#6b7280]">
                <Clock className="w-3.5 h-3.5 text-emerald-400" />
                <span>Event-driven simulator</span>
              </div>
            </Link>

            {/* Action 4: Generate Report */}
            <Link
              href="/reports"
              className="group p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a] hover:border-[#3b82f6]/50 hover:bg-[#222639]/60 transition-all duration-200 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="w-10 h-10 rounded-lg bg-amber-500/10 border border-amber-500/20 text-[#f59e0b] flex items-center justify-center group-hover:scale-105 transition-transform">
                    <FileText className="w-5 h-5" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-[#6b7280] group-hover:text-amber-400 group-hover:translate-x-1 transition-all" />
                </div>
                <h4 className="text-sm font-semibold text-[#e4e4e7] group-hover:text-amber-400 transition-colors">
                  Generate Report
                </h4>
                <p className="text-xs text-[#9ca3af] mt-1 line-clamp-2">
                  Export institutional performance sheets, risk attribution tables, and prop firm certificates.
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-[#2a2d3a]/50 flex items-center gap-2 text-[11px] text-[#6b7280]">
                <ShieldCheck className="w-3.5 h-3.5 text-amber-400" />
                <span>PDF / Excel formats</span>
              </div>
            </Link>
          </div>
        </div>

        {/* Recent Activity Section (1 Column) */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-[#e4e4e7] tracking-tight">
              Recent Activity
            </h3>
            <span className="text-xs text-[#6b7280]">Audit log</span>
          </div>

          <Card className="p-0 h-[calc(100%-2rem)] flex items-center justify-center min-h-[260px]">
            <EmptyState
              icon={Clock}
              title="No Recent Activity"
              description="Your backtest runs, data imports, and optimizations will appear here as they occur."
              className="border-none bg-transparent p-6"
            />
          </Card>
        </div>
      </div>
    </div>
  );
}
