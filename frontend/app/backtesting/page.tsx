'use client';

import React, { useEffect, useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import { Field, inputClass } from "@/components/ui/Field";
import AuthGate from "@/components/auth/AuthGate";
import PlotlyChart from "@/components/charts/PlotlyChart";
import MetricsGrid from "@/components/results/MetricsGrid";
import api from "@/lib/api";
import { useBacktestRuns, useDatasets } from "@/lib/hooks";
import { dateTime, money, num, pct, signClass } from "@/lib/format";
import type { BacktestRun, Trade } from "@/lib/types";
import { BarChart3, History, Play, Sliders } from "lucide-react";

function Backtesting() {
  const datasets = useDatasets();
  const runs = useBacktestRuns();
  const usable = datasets.items.filter((d) => d.validation_status !== "invalid");

  const [datasetId, setDatasetId] = useState("");
  const [fast, setFast] = useState("10");
  const [slow, setSlow] = useState("30");
  const [allowShort, setAllowShort] = useState(false);
  const [capital, setCapital] = useState("10000");
  const [commission, setCommission] = useState("0");
  const [slippage, setSlippage] = useState("0");
  const [fraction, setFraction] = useState("100");
  const [days, setDays] = useState("252");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<BacktestRun | null>(null);
  const [trades, setTrades] = useState<Trade[]>([]);

  const chosen = datasetId || usable[0]?.id || "";

  useEffect(() => {
    if (!selected) return;
    let cancelled = false;
    api
      .get<Trade[]>(`/backtests/${selected.id}/trades`)
      .then((r) => !cancelled && setTrades(r.data))
      .catch(() => !cancelled && setTrades([]));
    return () => {
      cancelled = true;
    };
  }, [selected]);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<BacktestRun>("/backtests/run", {
        dataset_id: chosen,
        strategy_type: "sma_crossover",
        parameters: { fast_period: Number(fast), slow_period: Number(slow), allow_short: allowShort },
        initial_capital: Number(capital),
        commission_rate: Number(commission) / 100,
        slippage_rate: Number(slippage) / 100,
        position_fraction: Number(fraction) / 100,
        trading_days_per_year: Number(days),
      });
      setSelected(data);
      await runs.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backtest failed");
    } finally {
      setBusy(false);
    }
  }

  const r = selected?.results;

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Backtesting Engine</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Bar-by-bar simulation on your validated datasets. Signals use the bar close and fill at the next bar&apos;s open.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Run a backtest" subtitle="SMA crossover strategy" icon={<Sliders className="w-4 h-4" />}>
          {usable.length === 0 && !datasets.loading ? (
            <EmptyState
              icon={BarChart3}
              title="No usable dataset"
              description="Upload a valid OHLCV dataset first."
              action={{ label: "Go to Market Data", href: "/market-data" }}
            />
          ) : (
            <form onSubmit={run} className="space-y-3" data-testid="backtest-form">
              <Field label="Dataset">
                <select
                  className={inputClass}
                  value={chosen}
                  onChange={(e) => setDatasetId(e.target.value)}
                  data-testid="dataset-select"
                >
                  {usable.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.timeframe} Â· {d.row_count.toLocaleString()} rows Â· {dateTime(d.start_date).slice(0, 10)}
                    </option>
                  ))}
                </select>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Fast SMA">
                  <input className={inputClass} type="number" min={1} step={1} value={fast} onChange={(e) => setFast(e.target.value)} aria-label="Fast SMA" />
                </Field>
                <Field label="Slow SMA">
                  <input className={inputClass} type="number" min={2} step={1} value={slow} onChange={(e) => setSlow(e.target.value)} aria-label="Slow SMA" />
                </Field>
              </div>
              <label className="flex items-center gap-2 text-xs text-[#9ca3af]">
                <input type="checkbox" checked={allowShort} onChange={(e) => setAllowShort(e.target.checked)} />
                Allow short positions
              </label>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Initial capital">
                  <input className={inputClass} type="number" min={1} value={capital} onChange={(e) => setCapital(e.target.value)} aria-label="Initial capital" />
                </Field>
                <Field label="Position size (% equity)">
                  <input className={inputClass} type="number" min={1} max={100} value={fraction} onChange={(e) => setFraction(e.target.value)} aria-label="Position size" />
                </Field>
                <Field label="Commission (% of notional)">
                  <input className={inputClass} type="number" min={0} step="any" value={commission} onChange={(e) => setCommission(e.target.value)} aria-label="Commission" />
                </Field>
                <Field label="Slippage (% per fill)">
                  <input className={inputClass} type="number" min={0} step="any" value={slippage} onChange={(e) => setSlippage(e.target.value)} aria-label="Slippage" />
                </Field>
              </div>
              <Field label="Trading days / year" hint="Used for annualisation: 252 equities/FX, 365 crypto">
                <input className={inputClass} type="number" min={1} max={366} value={days} onChange={(e) => setDays(e.target.value)} aria-label="Trading days per year" />
              </Field>
              {error && (
                <p role="alert" className="text-xs text-[#ef4444]">
                  {error}
                </p>
              )}
              <Button type="submit" className="w-full" isLoading={busy} disabled={!chosen} leftIcon={<Play className="w-3.5 h-3.5" />} data-testid="run-backtest">
                Run backtest
              </Button>
            </form>
          )}
        </Card>

        <div className="lg:col-span-2 space-y-6">
          <Card title="Run history" subtitle="Click a run to inspect it" icon={<History className="w-4 h-4" />}>
            {runs.items.length === 0 ? (
              <p className="text-xs text-[#6b7280]" data-testid="no-runs">No backtests executed yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs" data-testid="run-table">
                  <thead>
                    <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                      <th className="pb-2 font-semibold">Completed</th>
                      <th className="pb-2 font-semibold">Strategy</th>
                      <th className="pb-2 font-semibold">Return</th>
                      <th className="pb-2 font-semibold">Max DD</th>
                      <th className="pb-2 font-semibold">Trades</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.items.map((x) => (
                      <tr
                        key={x.id}
                        onClick={() => setSelected(x)}
                        className={`cursor-pointer border-b border-[#2a2d3a]/50 hover:bg-[#222639]/50 ${selected?.id === x.id ? "bg-[#222639]/70" : ""}`}
                      >
                        <td className="py-2">{dateTime(x.completed_at)}</td>
                        <td className="py-2 font-mono">
                          {x.results.strategy_type} {JSON.stringify(x.results.parameters)}
                        </td>
                        <td className={`py-2 font-mono ${signClass(x.results.metrics.total_return)}`}>
                          {pct(x.results.metrics.total_return)}
                        </td>
                        <td className="py-2 font-mono">{pct(x.results.metrics.max_drawdown)}</td>
                        <td className="py-2 font-mono">{x.results.metrics.num_trades}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      </div>

      {selected && r && (
        <div className="space-y-6" data-testid="backtest-result">
          {r.warnings.length > 0 && (
            <div className="p-4 rounded-xl bg-amber-500/5 border border-amber-500/20 text-xs text-[#f59e0b] space-y-1">
              {r.warnings.map((w, i) => (
                <p key={i}>âš  {w}</p>
              ))}
            </div>
          )}
          <MetricsGrid m={r.metrics} />
          <Card title="Equity curve" subtitle={`${r.timeframe} bars Â· marked to market at each close`}>
            <PlotlyChart
              testId="equity-chart"
              data={[
                {
                  x: r.equity_curve.timestamps,
                  y: r.equity_curve.values,
                  type: "scatter",
                  mode: "lines",
                  name: "Equity",
                  line: { color: "#3b82f6", width: 2 },
                },
              ]}
              layout={{ showlegend: false, yaxis: { tickprefix: "$" } }}
            />
          </Card>
          <Card title="Trades" subtitle={`${trades.length} executed (net of commission)`}>
            {trades.length === 0 ? (
              <p className="text-xs text-[#6b7280]">This run executed no trades.</p>
            ) : (
              <div className="overflow-x-auto max-h-80 overflow-y-auto">
                <table className="w-full text-left text-xs" data-testid="trade-table">
                  <thead className="sticky top-0 bg-[#1a1d27]">
                    <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                      <th className="pb-2 font-semibold">Entry</th>
                      <th className="pb-2 font-semibold">Exit</th>
                      <th className="pb-2 font-semibold">Side</th>
                      <th className="pb-2 font-semibold text-right">Entry px</th>
                      <th className="pb-2 font-semibold text-right">Exit px</th>
                      <th className="pb-2 font-semibold text-right">P&amp;L</th>
                    </tr>
                  </thead>
                  <tbody>
                    {trades.map((t) => (
                      <tr key={t.id} className="border-b border-[#2a2d3a]/50">
                        <td className="py-1.5">{dateTime(t.entry_time)}</td>
                        <td className="py-1.5">{dateTime(t.exit_time)}</td>
                        <td className="py-1.5 uppercase">{t.direction}</td>
                        <td className="py-1.5 text-right font-mono">{num(t.entry_price, 4)}</td>
                        <td className="py-1.5 text-right font-mono">{num(t.exit_price, 4)}</td>
                        <td className={`py-1.5 text-right font-mono ${signClass(t.pnl)}`}>{money(t.pnl)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
          <Card title="Modelling assumptions">
            <ul className="list-disc pl-5 space-y-1 text-xs text-[#9ca3af]">
              {r.assumptions.map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function BacktestingPage() {
  return (
    <AuthGate>
      <Backtesting />
    </AuthGate>
  );
}

