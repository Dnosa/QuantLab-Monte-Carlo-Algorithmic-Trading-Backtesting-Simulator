'use client';

import React, { useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import { Field, inputClass } from "@/components/ui/Field";
import AuthGate from "@/components/auth/AuthGate";
import PlotlyChart from "@/components/charts/PlotlyChart";
import api from "@/lib/api";
import { useBacktestRuns } from "@/lib/hooks";
import { dateTime, money, pct } from "@/lib/format";
import type { MonteCarloRun } from "@/lib/types";
import { Dice5, Play } from "lucide-react";

function MonteCarlo() {
  const runs = useBacktestRuns();
  const eligible = runs.items.filter((r) => r.status === "completed" && r.results.metrics.num_trades >= 2);

  const [runId, setRunId] = useState("");
  const [sims, setSims] = useState("1000");
  const [method, setMethod] = useState<"bootstrap" | "shuffle">("bootstrap");
  const [seed, setSeed] = useState("");
  const [ruin, setRuin] = useState("50");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<MonteCarloRun | null>(null);

  const chosen = runId || eligible[0]?.id || "";

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<MonteCarloRun>("/monte-carlo/run", {
        backtest_run_id: chosen,
        num_simulations: Number(sims),
        method,
        seed: seed === "" ? null : Number(seed),
        ruin_drawdown: Number(ruin) / 100,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setBusy(false);
    }
  }

  const mc = result?.results;

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Monte Carlo Robustness</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Re-samples the observed trades of a backtest to see how sensitive the outcome is to trade order and luck. No
          returns are synthesised from a fitted distribution.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Simulation setup" icon={<Dice5 className="w-4 h-4" />}>
          {eligible.length === 0 && !runs.loading ? (
            <EmptyState
              icon={Dice5}
              title="No eligible backtest"
              description="Run a backtest that produces at least 2 trades first."
              action={{ label: "Go to Backtesting", href: "/backtesting" }}
            />
          ) : (
            <form onSubmit={run} className="space-y-3" data-testid="mc-form">
              <Field label="Backtest run">
                <select className={inputClass} value={chosen} onChange={(e) => setRunId(e.target.value)} data-testid="mc-run-select">
                  {eligible.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.results.strategy_type} · {r.results.metrics.num_trades} trades · {dateTime(r.completed_at)}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Method" hint={method === "shuffle" ? "Shuffle keeps the same trades, so final equity is identical; only drawdown varies." : "Bootstrap samples trades with replacement."}>
                <select className={inputClass} value={method} onChange={(e) => setMethod(e.target.value as "bootstrap" | "shuffle")} aria-label="Method">
                  <option value="bootstrap">Bootstrap (with replacement)</option>
                  <option value="shuffle">Shuffle (reorder trades)</option>
                </select>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Simulations">
                  <input className={inputClass} type="number" min={1} max={100000} value={sims} onChange={(e) => setSims(e.target.value)} aria-label="Simulations" />
                </Field>
                <Field label="Seed (optional)">
                  <input className={inputClass} type="number" min={0} value={seed} onChange={(e) => setSeed(e.target.value)} aria-label="Seed" />
                </Field>
              </div>
              <Field label="Ruin = drawdown of (%)">
                <input className={inputClass} type="number" min={1} max={100} value={ruin} onChange={(e) => setRuin(e.target.value)} aria-label="Ruin drawdown" />
              </Field>
              {error && <p role="alert" className="text-xs text-[#ef4444]">{error}</p>}
              <Button type="submit" className="w-full" isLoading={busy} disabled={!chosen} leftIcon={<Play className="w-3.5 h-3.5" />} data-testid="run-mc">
                Run simulation
              </Button>
            </form>
          )}
        </Card>

        <div className="lg:col-span-2">
          {!mc ? (
            <Card>
              <EmptyState icon={Dice5} title="No simulation yet" description="Configure and run a simulation to see the distribution of outcomes." />
            </Card>
          ) : (
            <div className="space-y-6" data-testid="mc-result">
              <Card title="Summary" subtitle={`${mc.num_simulations.toLocaleString()} paths · ${mc.num_trades} trades · ${mc.method}${mc.seed !== null ? ` · seed ${mc.seed}` : ""}`}>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                  {[
                    ["Probability of profit", pct(mc.probability_of_profit, 1), "mc-prob-profit"],
                    [`Probability of ${pct(mc.ruin_drawdown_threshold, 0)} drawdown`, pct(mc.probability_of_ruin, 1), "mc-prob-ruin"],
                    ["Median final equity", money(mc.final_equity.percentiles.p50), "mc-median"],
                    ["Median max drawdown", pct(mc.max_drawdown.percentiles.p50), "mc-median-dd"],
                  ].map(([l, v, id]) => (
                    <div key={id} className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                      <div className="text-[11px] text-[#6b7280] uppercase tracking-wide">{l}</div>
                      <div data-testid={id} className="text-lg font-semibold font-mono mt-0.5">{v}</div>
                    </div>
                  ))}
                </div>
              </Card>
              <Card title="Equity paths" subtitle="Percentile bands across simulations (5–95 and 25–75)">
                <PlotlyChart
                  testId="mc-fan"
                  data={[
                    { x: mc.equity_fan.trade_index, y: mc.equity_fan.p95, type: "scatter", mode: "lines", line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
                    { x: mc.equity_fan.trade_index, y: mc.equity_fan.p5, type: "scatter", mode: "lines", line: { width: 0 }, fill: "tonexty", fillcolor: "rgba(59,130,246,0.12)", name: "5–95%" },
                    { x: mc.equity_fan.trade_index, y: mc.equity_fan.p75, type: "scatter", mode: "lines", line: { width: 0 }, showlegend: false, hoverinfo: "skip" },
                    { x: mc.equity_fan.trade_index, y: mc.equity_fan.p25, type: "scatter", mode: "lines", line: { width: 0 }, fill: "tonexty", fillcolor: "rgba(59,130,246,0.25)", name: "25–75%" },
                    { x: mc.equity_fan.trade_index, y: mc.equity_fan.p50, type: "scatter", mode: "lines", line: { color: "#3b82f6", width: 2 }, name: "Median" },
                  ]}
                  layout={{ xaxis: { title: { text: "Trade number" } }, yaxis: { tickprefix: "$" } }}
                />
              </Card>
              <Card title="Worst-case outcomes" subtitle="At each confidence level, the loss exceeded in (1 − level) of simulations">
                <table className="w-full text-left text-xs" data-testid="mc-levels">
                  <thead>
                    <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                      <th className="pb-2 font-semibold">Confidence</th>
                      <th className="pb-2 font-semibold text-right">Worst total return</th>
                      <th className="pb-2 font-semibold text-right">Worst max drawdown</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(mc.confidence_levels).map(([lvl, v]) => (
                      <tr key={lvl} className="border-b border-[#2a2d3a]/50">
                        <td className="py-2">{pct(Number(lvl), 0)}</td>
                        <td className="py-2 text-right font-mono">{pct(v.worst_case_total_return)}</td>
                        <td className="py-2 text-right font-mono">{pct(v.worst_case_max_drawdown)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function MonteCarloPage() {
  return (
    <AuthGate>
      <MonteCarlo />
    </AuthGate>
  );
}
