'use client';

import React, { useEffect, useRef, useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import { Field, inputClass } from "@/components/ui/Field";
import AuthGate from "@/components/auth/AuthGate";
import PlotlyChart from "@/components/charts/PlotlyChart";
import MetricsGrid from "@/components/results/MetricsGrid";
import api from "@/lib/api";
import { useBacktestRuns, useDatasets } from "@/lib/hooks";
import { datasetLabel, dateTime, money, num, pct, signClass } from "@/lib/format";
import type { AsyncBacktestResponse, BacktestRun, Trade } from "@/lib/types";
import { BarChart3, Clock, History, Play, Sliders, Upload } from "lucide-react";

type StrategyType = "sma_crossover" | "liquidity_sweep" | "yield_trend";

const STRATEGY_META: Record<StrategyType, { label: string; subtitle: string }> = {
  sma_crossover: {
    label: "SMA Crossover",
    subtitle: "Moving-average crossover on bar close",
  },
  liquidity_sweep: {
    label: "Liquidity Sweep (MT5 Strategy 3)",
    subtitle: "Previous-day sweep + MACD histogram + FVG take-profit",
  },
  yield_trend: {
    label: "Yield Trend (MT5 Strategy 4)",
    subtitle: "H4 EMA/LinReg structure + H1 EMA pullback + Parabolic SAR trail",
  },
};

function Backtesting() {
  const datasets = useDatasets();
  const runs = useBacktestRuns();
  const usable = datasets.items.filter((d) => d.validation_status !== "invalid");

  const [datasetId, setDatasetId] = useState("");
  const [strategyType, setStrategyType] = useState<StrategyType>("sma_crossover");

  // SMA Crossover params
  const [fast, setFast] = useState("10");
  const [slow, setSlow] = useState("30");
  const [allowShort, setAllowShort] = useState(false);

  // Liquidity Sweep (Strategy 3) params
  const [lsRisk, setLsRisk] = useState("1.0");
  const [lsPipSize, setLsPipSize] = useState("0.0001");
  const [lsMinSweep, setLsMinSweep] = useState("3.0");
  const [lsSlBuffer, setLsSlBuffer] = useState("2.5");
  const [lsMacdFast, setLsMacdFast] = useState("12");
  const [lsMacdSlow, setLsMacdSlow] = useState("26");
  const [lsMacdSignal, setLsMacdSignal] = useState("9");
  const [lsFvgLookback, setLsFvgLookback] = useState("50");
  const [lsFallbackRr, setLsFallbackRr] = useState("3.0");
  const [lsSessionFilter, setLsSessionFilter] = useState(true);
  const [lsStartHour, setLsStartHour] = useState("7");
  const [lsEndHour, setLsEndHour] = useState("20");

  // Yield Trend (Strategy 4) params
  const [ytH4Ema, setYtH4Ema] = useState("200");
  const [ytLookback, setYtLookback] = useState("50");
  const [ytH1Ema, setYtH1Ema] = useState("20");
  const [ytSarStep, setYtSarStep] = useState("0.02");
  const [ytSarMax, setYtSarMax] = useState("0.2");
  const [ytRisk, setYtRisk] = useState("1.0");

  // Shared execution params
  const [capital, setCapital] = useState("10000");
  const [commission, setCommission] = useState("0");
  const [slippage, setSlippage] = useState("0");
  const [fraction, setFraction] = useState("100");
  const [days, setDays] = useState("252");

  const [busy, setBusy] = useState(false);
  const [asyncBusy, setAsyncBusy] = useState(false);
  const [pendingJob, setPendingJob] = useState<{ runId: string; taskId: string; status: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<BacktestRun | null>(null);
  const [trades, setTrades] = useState<Trade[]>([]);

  // MT5 Report / Trade History direct import state
  const mt5FileRef = useRef<HTMLInputElement>(null);
  const [mt5Name, setMt5Name] = useState("");
  const [mt5Capital, setMt5Capital] = useState("");
  const [mt5Busy, setMt5Busy] = useState(false);
  const [mt5Error, setMt5Error] = useState<string | null>(null);

  const chosen = datasetId || usable[0]?.id || "";

  function handleDatasetChange(newId: string) {
    setDatasetId(newId);
    const ds = usable.find((d) => d.id === newId);
    const lbl = datasetLabel(ds?.original_file_path, ds?.id).toUpperCase();
    if (lbl.includes("GOLD") || lbl.includes("XAU")) {
      setLsPipSize("0.1");
    } else if (lbl.includes("JPY")) {
      setLsPipSize("0.01");
    } else if (ds) {
      setLsPipSize("0.0001");
    }
  }

  async function importMt5File(file: File) {
    setMt5Busy(true);
    setMt5Error(null);
    try {
      const form = new FormData();
      form.append("file", file);
      if (mt5Name.trim()) form.append("strategy_name", mt5Name.trim());
      if (mt5Capital.trim()) form.append("initial_capital", mt5Capital.trim());
      form.append("trading_days_per_year", days || "252");
      const { data } = await api.upload<BacktestRun>("/backtests/import-mt5", form);
      setSelected(data);
      await runs.reload();
    } catch (err) {
      setMt5Error(err instanceof Error ? err.message : "MT5 import failed");
    } finally {
      setMt5Busy(false);
    }
  }

  // Poll a queued background Celery backtest until it completes or fails
  useEffect(() => {
    if (!pendingJob) return;
    let cancelled = false;
    const timer = setInterval(async () => {
      try {
        const { data } = await api.get<BacktestRun>(`/backtests/${pendingJob.runId}`);
        if (cancelled) return;
        if (data.status === "completed") {
          setPendingJob(null);
          setSelected(data);
          await runs.reload();
        } else if (data.status === "failed") {
          setPendingJob(null);
          setError(data.error_message || "Background backtest failed");
          await runs.reload();
        } else {
          setPendingJob((prev) => (prev ? { ...prev, status: data.status } : null));
        }
      } catch {
        // transient poll error; retry next tick
      }
    }, 2000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [pendingJob, runs]);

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

  function buildParameters(): Record<string, unknown> {
    if (strategyType === "liquidity_sweep") {
      return {
        risk_per_trade_pct: Number(lsRisk),
        pip_size: Number(lsPipSize),
        min_sweep_pips: Number(lsMinSweep),
        sl_buffer_pips: Number(lsSlBuffer),
        macd_fast: Number(lsMacdFast),
        macd_slow: Number(lsMacdSlow),
        macd_signal: Number(lsMacdSignal),
        fvg_lookback: Number(lsFvgLookback),
        fallback_rr: Number(lsFallbackRr),
        use_session_filter: lsSessionFilter,
        session_start_hour: Number(lsStartHour),
        session_end_hour: Number(lsEndHour),
      };
    }
    if (strategyType === "yield_trend") {
      return {
        h4_ema_period: Number(ytH4Ema),
        yield_lookback: Number(ytLookback),
        h1_ema_period: Number(ytH1Ema),
        sar_step: Number(ytSarStep),
        sar_maximum: Number(ytSarMax),
        risk_per_trade_pct: Number(ytRisk),
      };
    }
    return { fast_period: Number(fast), slow_period: Number(slow), allow_short: allowShort };
  }

  async function run(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<BacktestRun>("/backtests/run", {
        dataset_id: chosen,
        strategy_type: strategyType,
        parameters: buildParameters(),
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

  async function runAsync() {
    setAsyncBusy(true);
    setError(null);
    try {
      const { data } = await api.post<AsyncBacktestResponse>("/backtests/run-async", {
        dataset_id: chosen,
        strategy_type: strategyType,
        parameters: buildParameters(),
        initial_capital: Number(capital),
        commission_rate: Number(commission) / 100,
        slippage_rate: Number(slippage) / 100,
        position_fraction: Number(fraction) / 100,
        trading_days_per_year: Number(days),
      });
      setPendingJob({ runId: data.run.id, taskId: data.task_id, status: data.run.status });
      await runs.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not queue background backtest");
    } finally {
      setAsyncBusy(false);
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
        <Card title="Run a backtest" subtitle={STRATEGY_META[strategyType].subtitle} icon={<Sliders className="w-4 h-4" />}>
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
                  onChange={(e) => handleDatasetChange(e.target.value)}
                  data-testid="dataset-select"
                >
                  {usable.map((d) => (
                    <option key={d.id} value={d.id}>
                      {datasetLabel(d.original_file_path, d.id)} · {d.timeframe} · {d.row_count.toLocaleString()} rows
                    </option>
                  ))}
                </select>
              </Field>

              <Field label="Strategy">
                <select
                  className={inputClass}
                  value={strategyType}
                  onChange={(e) => setStrategyType(e.target.value as StrategyType)}
                  data-testid="strategy-select"
                  aria-label="Strategy"
                >
                  {(Object.keys(STRATEGY_META) as StrategyType[]).map((key) => (
                    <option key={key} value={key}>
                      {STRATEGY_META[key].label}
                    </option>
                  ))}
                </select>
              </Field>

              {strategyType === "sma_crossover" && (
                <>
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
                </>
              )}

              {strategyType === "liquidity_sweep" && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Risk / trade (%)">
                      <input className={inputClass} type="number" min={0.1} max={100} step="any" value={lsRisk} onChange={(e) => setLsRisk(e.target.value)} aria-label="Risk per trade" />
                    </Field>
                    <Field label="Pip size" hint="0.0001 FX, 0.01 JPY, 0.1 Gold">
                      <input className={inputClass} type="number" min={0.00001} step="any" value={lsPipSize} onChange={(e) => setLsPipSize(e.target.value)} aria-label="Pip size" />
                    </Field>
                    <Field label="Min sweep (pips)">
                      <input className={inputClass} type="number" min={0} step="any" value={lsMinSweep} onChange={(e) => setLsMinSweep(e.target.value)} aria-label="Min sweep pips" />
                    </Field>
                    <Field label="SL buffer (pips)">
                      <input className={inputClass} type="number" min={0} step="any" value={lsSlBuffer} onChange={(e) => setLsSlBuffer(e.target.value)} aria-label="SL buffer pips" />
                    </Field>
                    <Field label="FVG lookback">
                      <input className={inputClass} type="number" min={1} step={1} value={lsFvgLookback} onChange={(e) => setLsFvgLookback(e.target.value)} aria-label="FVG lookback" />
                    </Field>
                    <Field label="Fallback R:R">
                      <input className={inputClass} type="number" min={0.1} step="any" value={lsFallbackRr} onChange={(e) => setLsFallbackRr(e.target.value)} aria-label="Fallback RR" />
                    </Field>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <Field label="MACD Fast">
                      <input className={inputClass} type="number" min={1} value={lsMacdFast} onChange={(e) => setLsMacdFast(e.target.value)} aria-label="MACD Fast" />
                    </Field>
                    <Field label="MACD Slow">
                      <input className={inputClass} type="number" min={2} value={lsMacdSlow} onChange={(e) => setLsMacdSlow(e.target.value)} aria-label="MACD Slow" />
                    </Field>
                    <Field label="MACD Sig">
                      <input className={inputClass} type="number" min={1} value={lsMacdSignal} onChange={(e) => setLsMacdSignal(e.target.value)} aria-label="MACD Signal" />
                    </Field>
                  </div>
                  <label className="flex items-center gap-2 text-xs text-[#9ca3af]">
                    <input type="checkbox" checked={lsSessionFilter} onChange={(e) => setLsSessionFilter(e.target.checked)} />
                    Session filter (UTC hours)
                  </label>
                  {lsSessionFilter && (
                    <div className="grid grid-cols-2 gap-3">
                      <Field label="Start hour (UTC)">
                        <input className={inputClass} type="number" min={0} max={23} value={lsStartHour} onChange={(e) => setLsStartHour(e.target.value)} aria-label="Session start hour" />
                      </Field>
                      <Field label="End hour (UTC)">
                        <input className={inputClass} type="number" min={1} max={24} value={lsEndHour} onChange={(e) => setLsEndHour(e.target.value)} aria-label="Session end hour" />
                      </Field>
                    </div>
                  )}
                </>
              )}

              {strategyType === "yield_trend" && (
                <div className="grid grid-cols-2 gap-3">
                  <Field label="H4 EMA period">
                    <input className={inputClass} type="number" min={1} value={ytH4Ema} onChange={(e) => setYtH4Ema(e.target.value)} aria-label="H4 EMA period" />
                  </Field>
                  <Field label="Yield lookback (H4)">
                    <input className={inputClass} type="number" min={2} value={ytLookback} onChange={(e) => setYtLookback(e.target.value)} aria-label="Yield lookback" />
                  </Field>
                  <Field label="H1 EMA period">
                    <input className={inputClass} type="number" min={1} value={ytH1Ema} onChange={(e) => setYtH1Ema(e.target.value)} aria-label="H1 EMA period" />
                  </Field>
                  <Field label="Risk / trade (%)">
                    <input className={inputClass} type="number" min={0.1} max={100} step="any" value={ytRisk} onChange={(e) => setYtRisk(e.target.value)} aria-label="Risk per trade" />
                  </Field>
                  <Field label="SAR step">
                    <input className={inputClass} type="number" min={0.001} step="any" value={ytSarStep} onChange={(e) => setYtSarStep(e.target.value)} aria-label="SAR step" />
                  </Field>
                  <Field label="SAR max">
                    <input className={inputClass} type="number" min={0.01} step="any" value={ytSarMax} onChange={(e) => setYtSarMax(e.target.value)} aria-label="SAR max" />
                  </Field>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <Field label="Initial capital">
                  <input className={inputClass} type="number" min={1} value={capital} onChange={(e) => setCapital(e.target.value)} aria-label="Initial capital" />
                </Field>
                {strategyType === "sma_crossover" && (
                  <Field label="Position size (% equity)">
                    <input className={inputClass} type="number" min={1} max={100} value={fraction} onChange={(e) => setFraction(e.target.value)} aria-label="Position size" />
                  </Field>
                )}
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
              {pendingJob && (
                <p className="text-xs text-blue-400" data-testid="async-job-status">
                  Background job {pendingJob.taskId.slice(0, 8)}… status: <span className="font-mono">{pendingJob.status}</span>
                </p>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <Button type="submit" className="w-full" isLoading={busy} disabled={!chosen} leftIcon={<Play className="w-3.5 h-3.5" />} data-testid="run-backtest">
                  Run backtest
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  className="w-full"
                  isLoading={asyncBusy}
                  disabled={!chosen || busy}
                  leftIcon={<Clock className="w-3.5 h-3.5" />}
                  onClick={() => void runAsync()}
                  data-testid="run-backtest-async"
                >
                  Run in background
                </Button>
              </div>
            </form>
          )}
        </Card>

        <div className="lg:col-span-2 space-y-6">
          <Card
            title="Import MT5 Results"
            subtitle="Upload an MT5 Strategy Tester or Account History report (.xlsx, .html, .csv) to use in Monte Carlo, Prop Firm Simulator, Risk Analysis & Reports"
            icon={<Upload className="w-4 h-4" />}
          >
            <div className="space-y-3 text-xs" data-testid="mt5-import-card">
              <p className="text-[#9ca3af]">
                In MetaTrader 5: open <span className="text-[#e4e4e7]">Strategy Tester → Backtest</span> (or{" "}
                <span className="text-[#e4e4e7]">Toolbox → History</span>), right-click →{" "}
                <span className="text-[#e4e4e7]">Report → Open XML (.xlsx)</span> or <span className="text-[#e4e4e7]">HTML (.html)</span>, then upload the saved report below.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
                <Field label="Strategy / EA label (optional)">
                  <input
                    className={inputClass}
                    type="text"
                    placeholder="Auto from MT5 report"
                    value={mt5Name}
                    onChange={(e) => setMt5Name(e.target.value)}
                    aria-label="MT5 strategy label"
                  />
                </Field>
                <Field label="Initial deposit override ($)">
                  <input
                    className={inputClass}
                    type="number"
                    min={1}
                    step="any"
                    placeholder="Auto from MT5 report"
                    value={mt5Capital}
                    onChange={(e) => setMt5Capital(e.target.value)}
                    aria-label="MT5 initial deposit"
                  />
                </Field>
                <div>
                  <input
                    ref={mt5FileRef}
                    type="file"
                    accept=".xlsx,.html,.htm,.csv,.txt"
                    className="hidden"
                    data-testid="mt5-file-input"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void importMt5File(f);
                      e.target.value = "";
                    }}
                  />
                  <Button
                    type="button"
                    className="w-full"
                    isLoading={mt5Busy}
                    leftIcon={<Upload className="w-3.5 h-3.5" />}
                    onClick={() => mt5FileRef.current?.click()}
                    data-testid="mt5-upload-btn"
                  >
                    Upload MT5 Report
                  </Button>
                </div>
              </div>
              {mt5Error && (
                <p role="alert" className="text-xs text-[#ef4444]">
                  {mt5Error}
                </p>
              )}
            </div>
          </Card>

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
                <p key={i}>⚠ {w}</p>
              ))}
            </div>
          )}
          <MetricsGrid m={r.metrics} />
          <Card title="Equity curve" subtitle={`${r.timeframe} bars · marked to market at each close`}>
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
