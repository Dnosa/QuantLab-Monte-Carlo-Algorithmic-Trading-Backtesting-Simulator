'use client';

import React, { useState } from "react";
import Card from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import { Field, inputClass } from "@/components/ui/Field";
import AuthGate from "@/components/auth/AuthGate";
import PlotlyChart from "@/components/charts/PlotlyChart";
import { useBacktestRuns } from "@/lib/hooks";
import { dateTime, num, pct, signClass } from "@/lib/format";
import { ShieldAlert } from "lucide-react";

function RiskAnalysis() {
  const runs = useBacktestRuns();
  const done = runs.items.filter((r) => r.status === "completed");
  const [runId, setRunId] = useState("");
  const run = done.find((r) => r.id === runId) ?? done[0];

  let drawdown: number[] | null = null;
  if (run) {
    let peak = -Infinity;
    drawdown = run.results.equity_curve.values.map((v) => {
      peak = Math.max(peak, v);
      return (v / peak - 1) * 100;
    });
  }

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Risk Analysis</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Drawdown and tail-risk statistics computed from a backtest&apos;s equity curve and trades.
        </p>
      </div>

      {!run ? (
        <Card>
          <EmptyState
            icon={ShieldAlert}
            title="No backtest to analyse"
            description="Risk metrics are derived from completed backtests. Run one first."
            action={{ label: "Go to Backtesting", href: "/backtesting" }}
          />
        </Card>
      ) : (
        <div className="space-y-6" data-testid="risk-result">
          <Field label="Backtest run">
            <select className={`${inputClass} max-w-md`} value={run.id} onChange={(e) => setRunId(e.target.value)} aria-label="Backtest run">
              {done.map((r) => (
                <option key={r.id} value={r.id}>
                  {dateTime(r.completed_at)} Â· {r.results.strategy_type} {JSON.stringify(r.results.parameters)}
                </option>
              ))}
            </select>
          </Field>

          <Card title="Drawdown" subtitle={`Max ${pct(run.results.metrics.max_drawdown)} Â· longest underwater ${run.results.metrics.max_drawdown_duration_bars} bars`}>
            <PlotlyChart
              testId="drawdown-chart"
              data={[
                {
                  x: run.results.equity_curve.timestamps,
                  y: drawdown ?? [],
                  type: "scatter",
                  mode: "lines",
                  fill: "tozeroy",
                  fillcolor: "rgba(239,68,68,0.15)",
                  line: { color: "#ef4444", width: 1.5 },
                  name: "Drawdown",
                },
              ]}
              layout={{ showlegend: false, yaxis: { ticksuffix: "%" } }}
            />
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card title="Historical VaR / CVaR" subtitle="Per bar, empirical, as a loss fraction of equity">
              {Object.keys(run.results.metrics.historical_var_per_bar).length === 0 ? (
                <p className="text-xs text-[#6b7280]">Not enough bars to estimate tail risk.</p>
              ) : (
                <table className="w-full text-left text-xs" data-testid="var-table">
                  <thead>
                    <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                      <th className="pb-2 font-semibold">Confidence</th>
                      <th className="pb-2 font-semibold text-right">VaR</th>
                      <th className="pb-2 font-semibold text-right">CVaR</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(run.results.metrics.historical_var_per_bar).map(([lvl, v]) => (
                      <tr key={lvl} className="border-b border-[#2a2d3a]/50">
                        <td className="py-2">{pct(Number(lvl), 0)}</td>
                        <td className="py-2 text-right font-mono">{pct(v.var)}</td>
                        <td className="py-2 text-right font-mono">{pct(v.cvar)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Card>
            <Card title="Risk-adjusted performance" subtitle={`Annualised with ${num(run.results.metrics.periods_per_year, 0)} bars/year`}>
              <dl className="grid grid-cols-2 gap-y-2 text-xs">
                {[
                  ["Annualised volatility", pct(run.results.metrics.annualized_volatility), undefined],
                  ["Sharpe", num(run.results.metrics.sharpe_ratio), undefined],
                  ["Sortino", num(run.results.metrics.sortino_ratio), undefined],
                  ["Calmar", num(run.results.metrics.calmar_ratio), undefined],
                  ["Total return", pct(run.results.metrics.total_return), run.results.metrics.total_return],
                  ["Max drawdown", pct(run.results.metrics.max_drawdown), run.results.metrics.max_drawdown],
                ].map(([k, v, s]) => (
                  <React.Fragment key={String(k)}>
                    <dt className="text-[#9ca3af]">{k}</dt>
                    <dd className={`text-right font-mono ${signClass(s as number | undefined)}`}>{v}</dd>
                  </React.Fragment>
                ))}
              </dl>
              {run.results.warnings.map((w, i) => (
                <p key={i} className="text-xs text-[#f59e0b] mt-3">âš  {w}</p>
              ))}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}

export default function RiskAnalysisPage() {
  return (
    <AuthGate>
      <RiskAnalysis />
    </AuthGate>
  );
}

