'use client';

import React, { useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import AuthGate from "@/components/auth/AuthGate";
import PlotlyChart from "@/components/charts/PlotlyChart";
import api from "@/lib/api";
import { useBacktestRuns } from "@/lib/hooks";
import { dash, dateTime, num, pct, signClass } from "@/lib/format";
import type { CompareResponse } from "@/lib/types";
import { GitCompare } from "lucide-react";

const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#8b5cf6", "#ef4444", "#06b6d4", "#ec4899", "#84cc16"];

function StrategyComparison() {
  const runs = useBacktestRuns();
  const completed = runs.items.filter((r) => r.status === "completed");

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CompareResponse | null>(null);

  function toggle(id: string) {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  async function compare() {
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<CompareResponse>("/backtests/compare", { run_ids: selectedIds });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Strategy Comparison Matrix</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Compare completed backtest runs side by side: normalized equity curves (base 100), risk-adjusted metrics, and
          pairwise return correlation on overlapping timestamps.
        </p>
      </div>

      {completed.length < 2 && !runs.loading ? (
        <Card>
          <EmptyState
            icon={GitCompare}
            title="Need at least two completed backtests"
            description="Run two or more backtests (different strategies or parameter sets) to compare them here."
            action={{ label: "Go to Backtesting", href: "/backtesting" }}
          />
        </Card>
      ) : (
        <Card
          title="Select runs to compare"
          subtitle={`Selected ${selectedIds.length} of ${completed.length} completed runs (pick 2 to 10)`}
          headerAction={
            <Button
              size="sm"
              disabled={selectedIds.length < 2 || selectedIds.length > 10}
              isLoading={busy}
              leftIcon={<GitCompare className="w-3.5 h-3.5" />}
              onClick={() => void compare()}
              data-testid="compare-button"
            >
              Compare ({selectedIds.length})
            </Button>
          }
        >
          {error && <p role="alert" className="text-xs text-[#ef4444] mb-3">{error}</p>}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs" data-testid="compare-picker">
              <thead>
                <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                  <th className="pb-2 w-8"></th>
                  <th className="pb-2 font-semibold">Completed</th>
                  <th className="pb-2 font-semibold">Strategy</th>
                  <th className="pb-2 font-semibold">Timeframe</th>
                  <th className="pb-2 font-semibold text-right">Return</th>
                  <th className="pb-2 font-semibold text-right">Sharpe</th>
                  <th className="pb-2 font-semibold text-right">Max DD</th>
                </tr>
              </thead>
              <tbody>
                {completed.map((r) => {
                  const checked = selectedIds.includes(r.id);
                  return (
                    <tr
                      key={r.id}
                      onClick={() => toggle(r.id)}
                      className={`cursor-pointer border-b border-[#2a2d3a]/50 hover:bg-[#222639]/50 ${checked ? "bg-[#222639]/70" : ""}`}
                    >
                      <td className="py-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggle(r.id)}
                          onClick={(e) => e.stopPropagation()}
                          aria-label={`Select run ${r.id}`}
                        />
                      </td>
                      <td className="py-2">{dateTime(r.completed_at)}</td>
                      <td className="py-2 font-mono">
                        {r.results.strategy_type} {JSON.stringify(r.results.parameters)}
                      </td>
                      <td className="py-2 font-mono">{r.results.timeframe}</td>
                      <td className={`py-2 text-right font-mono ${signClass(r.results.metrics.total_return)}`}>
                        {pct(r.results.metrics.total_return)}
                      </td>
                      <td className="py-2 text-right font-mono">{num(r.results.metrics.sharpe_ratio)}</td>
                      <td className="py-2 text-right font-mono">{pct(r.results.metrics.max_drawdown)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {result && (
        <div className="space-y-6" data-testid="compare-result">
          <Card title="Normalized equity curves" subtitle="Rebased to 100 at each run's initial capital">
            <PlotlyChart
              testId="compare-chart"
              data={result.normalized_equity.map((c, idx) => ({
                x: c.timestamps,
                y: c.values,
                type: "scatter",
                mode: "lines",
                name: c.label,
                line: { color: COLORS[idx % COLORS.length], width: 2 },
              }))}
              layout={{ yaxis: { title: { text: "Base = 100" } } }}
            />
          </Card>

          <Card title="Side-by-side metrics">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs" data-testid="compare-metrics-table">
                <thead>
                  <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                    <th className="pb-2 font-semibold">Run</th>
                    <th className="pb-2 font-semibold text-right">Return</th>
                    <th className="pb-2 font-semibold text-right">CAGR</th>
                    <th className="pb-2 font-semibold text-right">Max DD</th>
                    <th className="pb-2 font-semibold text-right">Sharpe</th>
                    <th className="pb-2 font-semibold text-right">Sortino</th>
                    <th className="pb-2 font-semibold text-right">Win Rate</th>
                    <th className="pb-2 font-semibold text-right">Profit Factor</th>
                    <th className="pb-2 font-semibold text-right">Trades</th>
                  </tr>
                </thead>
                <tbody>
                  {result.runs.map((r) => (
                    <tr key={r.id} className="border-b border-[#2a2d3a]/50">
                      <td className="py-2 font-mono text-[#e4e4e7]">{r.label}</td>
                      <td className={`py-2 text-right font-mono ${signClass(r.metrics.total_return)}`}>
                        {pct(r.metrics.total_return)}
                      </td>
                      <td className={`py-2 text-right font-mono ${signClass(r.metrics.cagr)}`}>{pct(r.metrics.cagr)}</td>
                      <td className="py-2 text-right font-mono text-[#ef4444]">{pct(r.metrics.max_drawdown)}</td>
                      <td className="py-2 text-right font-mono">{num(r.metrics.sharpe_ratio)}</td>
                      <td className="py-2 text-right font-mono">{num(r.metrics.sortino_ratio)}</td>
                      <td className="py-2 text-right font-mono">{pct(r.metrics.win_rate)}</td>
                      <td className="py-2 text-right font-mono">{num(r.metrics.profit_factor)}</td>
                      <td className="py-2 text-right font-mono">{r.metrics.num_trades}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card
            title="Return correlation matrix"
            subtitle="Pearson correlation on overlapping bar timestamps (— when fewer than 3 bars overlap)"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs" data-testid="correlation-table">
                <thead>
                  <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                    <th className="pb-2 font-semibold">Run</th>
                    {result.correlation_matrix.labels.map((lbl) => (
                      <th key={lbl} className="pb-2 font-semibold text-right font-mono">
                        {lbl}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.correlation_matrix.labels.map((lbl, rIdx) => (
                    <tr key={lbl} className="border-b border-[#2a2d3a]/50">
                      <td className="py-2 font-mono text-[#9ca3af]">{lbl}</td>
                      {result.correlation_matrix.values[rIdx].map((val, cIdx) => (
                        <td key={cIdx} className="py-2 text-right font-mono">
                          {val === null ? dash : val.toFixed(2)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function StrategyComparisonPage() {
  return (
    <AuthGate>
      <StrategyComparison />
    </AuthGate>
  );
}
