'use client';

import React, { useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import { Field, inputClass } from "@/components/ui/Field";
import AuthGate from "@/components/auth/AuthGate";
import PlotlyChart from "@/components/charts/PlotlyChart";
import api from "@/lib/api";
import { useBacktestRuns, usePropProfiles } from "@/lib/hooks";
import { dateTime, money, num, pct } from "@/lib/format";
import type { PropSimulation } from "@/lib/types";
import { Building2, Play, Plus, ShieldCheck, Trash2 } from "lucide-react";

const OUTCOME_LABEL: Record<string, string> = {
  passed: "Passed",
  incomplete: "Incomplete (ran out of trades)",
  daily_loss_breach: "Daily loss limit breached",
  total_loss_breach: "Total loss limit breached",
  time_limit_expired: "Time limit expired",
};

const OUTCOME_COLOR: Record<string, string> = {
  passed: "#10b981",
  incomplete: "#6b7280",
  daily_loss_breach: "#ef4444",
  total_loss_breach: "#dc2626",
  time_limit_expired: "#f59e0b",
};

function PropFirm() {
  const runs = useBacktestRuns();
  const eligible = runs.items.filter((r) => r.status === "completed" && r.results.metrics.num_trades >= 2);

  const { items: profiles, error: loadError, reload: loadProfiles } = usePropProfiles();

  const [name, setName] = useState("");
  const [size, setSize] = useState("100000");
  const [target, setTarget] = useState("");
  const [daily, setDaily] = useState("");
  const [total, setTotal] = useState("");
  const [trailing, setTrailing] = useState(false);
  const [limit, setLimit] = useState("");
  const [minDays, setMinDays] = useState("0");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [runId, setRunId] = useState("");
  const [profileId, setProfileId] = useState("");
  const [sims, setSims] = useState("1000");
  const [method, setMethod] = useState<"bootstrap" | "shuffle">("bootstrap");
  const [seed, setSeed] = useState("");
  const [busy, setBusy] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);
  const [result, setResult] = useState<PropSimulation | null>(null);

const chosenRun = runId || eligible[0]?.id || "";
  const chosenProfile = profileId || profiles[0]?.id || "";

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      await api.post("/prop-firm/profiles", {
        name,
        account_size: Number(size),
        profit_target_pct: Number(target),
        max_daily_drawdown_pct: Number(daily),
        max_total_drawdown_pct: Number(total),
        trailing_drawdown: trailing,
        time_limit_days: limit === "" ? null : Number(limit),
        min_trading_days: Number(minDays || 0),
      });
      setName("");
      await loadProfiles();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save profile");
    } finally {
      setSaving(false);
    }
  }

  async function removeProfile(id: string) {
    try {
      await api.delete(`/prop-firm/profiles/${id}`);
      await loadProfiles();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not delete profile");
    }
  }

  async function simulate(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setSimError(null);
    try {
      const { data } = await api.post<PropSimulation>("/prop-firm/simulate", {
        backtest_run_id: chosenRun,
        profile_id: chosenProfile,
        num_simulations: Number(sims),
        method,
        seed: seed === "" ? null : Number(seed),
      });
      setResult(data);
    } catch (err) {
      setSimError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setBusy(false);
    }
  }

  const d = result?.data;
  const breakdown = d ? Object.entries(d.monte_carlo.outcome_breakdown) : [];

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Prop Firm Challenge Simulator</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Define your own challenge rules, replay a backtest&apos;s trades against them, and estimate the probability of
          passing. QuantLab does not assume any firm&apos;s rulebook - copy the numbers from the firm you care about.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-6">
          <Card title="Challenge rules" subtitle="Saved per account" icon={<Building2 className="w-4 h-4" />}>
            <form onSubmit={saveProfile} className="space-y-3" data-testid="profile-form">
              <Field label="Profile name">
                <input className={inputClass} required value={name} onChange={(e) => setName(e.target.value)} aria-label="Profile name" />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Account size">
                  <input className={inputClass} type="number" min={1} required value={size} onChange={(e) => setSize(e.target.value)} aria-label="Account size" />
                </Field>
                <Field label="Profit target (%)">
                  <input className={inputClass} type="number" min={0.01} step="any" required value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Profit target" />
                </Field>
                <Field label="Max daily loss (%)">
                  <input className={inputClass} type="number" min={0.01} max={100} step="any" required value={daily} onChange={(e) => setDaily(e.target.value)} aria-label="Max daily loss" />
                </Field>
                <Field label="Max total loss (%)">
                  <input className={inputClass} type="number" min={0.01} max={100} step="any" required value={total} onChange={(e) => setTotal(e.target.value)} aria-label="Max total loss" />
                </Field>
                <Field label="Time limit (days)" hint="Empty = none">
                  <input className={inputClass} type="number" min={1} value={limit} onChange={(e) => setLimit(e.target.value)} aria-label="Time limit" />
                </Field>
                <Field label="Min trading days">
                  <input className={inputClass} type="number" min={0} value={minDays} onChange={(e) => setMinDays(e.target.value)} aria-label="Min trading days" />
                </Field>
              </div>
              <label className="flex items-center gap-2 text-xs text-[#9ca3af]">
                <input type="checkbox" checked={trailing} onChange={(e) => setTrailing(e.target.checked)} />
                Trailing drawdown (from high-water mark)
              </label>
              <button
                type="button"
                className="text-xs text-[#3b82f6] hover:underline"
                onClick={() => {
                  setName("Generic example");
                  setTarget("10");
                  setDaily("5");
                  setTotal("10");
                  setLimit("");
                  setMinDays("4");
                  setTrailing(false);
                }}
              >
                Fill a generic example (edit to match your firm&apos;s actual rules)
              </button>
              {formError && <p role="alert" className="text-xs text-[#ef4444]">{formError}</p>}
              <Button type="submit" className="w-full" isLoading={saving} leftIcon={<Plus className="w-3.5 h-3.5" />} data-testid="save-profile">
                Save profile
              </Button>
            </form>
          </Card>

          <Card title="Saved profiles">
            {loadError && <p role="alert" className="text-xs text-[#ef4444] mb-2">{loadError}</p>}
            {profiles.length === 0 ? (
              <p className="text-xs text-[#6b7280]" data-testid="no-profiles">No profiles yet.</p>
            ) : (
              <ul className="space-y-2 text-xs">
                {profiles.map((p) => (
                  <li key={p.id} data-testid="profile-row" className="flex items-start justify-between gap-2 p-2.5 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                    <div>
                      <div className="font-semibold text-[#e4e4e7]">{p.name}</div>
                      <div className="text-[#9ca3af]">
                        {money(p.account_size, 0)} · target {p.profit_target_pct}% · daily {p.max_daily_drawdown_pct}% · total{" "}
                        {p.max_total_drawdown_pct}%{p.rules.trailing_drawdown ? " (trailing)" : ""}
                        {p.time_limit_days ? ` · ${p.time_limit_days}d limit` : ""}
                        {p.min_trading_days ? ` · min ${p.min_trading_days} trading days` : ""}
                      </div>
                    </div>
                    <button type="button" aria-label={`Delete ${p.name}`} onClick={() => void removeProfile(p.id)} className="p-1.5 rounded-md text-[#9ca3af] hover:text-[#ef4444] hover:bg-[#222639]">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <div className="lg:col-span-2 space-y-6">
          <Card title="Run a simulation" subtitle="Replays the backtest's trades, then re-samples them">
            {eligible.length === 0 || profiles.length === 0 ? (
              <EmptyState
                icon={Building2}
                title={eligible.length === 0 ? "No eligible backtest" : "No challenge profile"}
                description={
                  eligible.length === 0
                    ? "Run a backtest that produces at least 2 trades first."
                    : "Save a challenge profile with your rules first."
                }
                action={eligible.length === 0 ? { label: "Go to Backtesting", href: "/backtesting" } : undefined}
              />
            ) : (
              <form onSubmit={simulate} className="grid grid-cols-1 md:grid-cols-2 gap-3" data-testid="prop-form">
                <Field label="Backtest run">
                  <select className={inputClass} value={chosenRun} onChange={(e) => setRunId(e.target.value)} aria-label="Backtest run">
                    {eligible.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.results.strategy_type} · {r.results.metrics.num_trades} trades · {dateTime(r.completed_at)}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Challenge profile">
                  <select className={inputClass} value={chosenProfile} onChange={(e) => setProfileId(e.target.value)} aria-label="Challenge profile">
                    {profiles.map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </select>
                </Field>
                <Field label="Method">
                  <select className={inputClass} value={method} onChange={(e) => setMethod(e.target.value as "bootstrap" | "shuffle")} aria-label="Method">
                    <option value="bootstrap">Bootstrap (with replacement)</option>
                    <option value="shuffle">Shuffle (reorder trades)</option>
                  </select>
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Simulations">
                    <input className={inputClass} type="number" min={1} max={20000} value={sims} onChange={(e) => setSims(e.target.value)} aria-label="Simulations" />
                  </Field>
                  <Field label="Seed (optional)">
                    <input className={inputClass} type="number" min={0} value={seed} onChange={(e) => setSeed(e.target.value)} aria-label="Seed" />
                  </Field>
                </div>
                {simError && <p role="alert" className="md:col-span-2 text-xs text-[#ef4444]">{simError}</p>}
                <div className="md:col-span-2">
                  <Button type="submit" isLoading={busy} leftIcon={<Play className="w-3.5 h-3.5" />} data-testid="run-prop-sim">
                    Run challenge simulation
                  </Button>
                </div>
              </form>
            )}
          </Card>

          {d && (
            <div className="space-y-6" data-testid="prop-result">
              {d.warnings.length > 0 && (
                <div className="p-4 rounded-xl bg-amber-500/5 border border-amber-500/20 text-xs text-[#f59e0b] space-y-1">
                  {d.warnings.map((w, i) => <p key={i}>⚠ {w}</p>)}
                </div>
              )}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <Card title="Historical replay" subtitle="The actual trades, in order">
                  <div className="space-y-2 text-xs">
                    <div data-testid="prop-replay-status" className="text-base font-semibold" style={{ color: OUTCOME_COLOR[d.historical_replay.status] }}>
                      {OUTCOME_LABEL[d.historical_replay.status] ?? d.historical_replay.status}
                    </div>
                    <dl className="grid grid-cols-2 gap-y-1.5">
                      <dt className="text-[#9ca3af]">Final balance</dt>
                      <dd className="text-right font-mono">{money(d.historical_replay.final_balance)}</dd>
                      <dt className="text-[#9ca3af]">Return</dt>
                      <dd className="text-right font-mono">{pct(d.historical_replay.profit_pct)}</dd>
                      <dt className="text-[#9ca3af]">Worst daily loss</dt>
                      <dd className="text-right font-mono">{pct(d.historical_replay.worst_daily_loss)}</dd>
                      <dt className="text-[#9ca3af]">Worst total loss</dt>
                      <dd className="text-right font-mono">{pct(d.historical_replay.worst_total_loss)}</dd>
                      <dt className="text-[#9ca3af]">Ended on day</dt>
                      <dd className="text-right font-mono">{d.historical_replay.end_day ?? "—"}</dd>
                    </dl>
                  </div>
                </Card>
                <Card title="Pass probability" subtitle={`${d.monte_carlo.num_simulations.toLocaleString()} ${d.monte_carlo.method} paths`}>
                  <div data-testid="prop-pass-probability" className="text-3xl font-bold font-mono text-[#e4e4e7]">
                    {pct(d.monte_carlo.pass_probability, 1)}
                  </div>
                  <p className="text-xs text-[#9ca3af] mt-2">
                    Median days to pass: {d.monte_carlo.median_days_to_pass === null ? "—" : num(d.monte_carlo.median_days_to_pass, 0)}
                  </p>
                  <p className="text-xs text-[#9ca3af]">
                    95th-percentile worst daily / total loss: {pct(d.monte_carlo.worst_daily_loss_p95)} / {pct(d.monte_carlo.worst_total_loss_p95)}
                  </p>
                </Card>
              </div>
              <Card title="Outcome breakdown" subtitle="Share of simulated challenges by result">
                <PlotlyChart
                  testId="prop-breakdown"
                  height={260}
                  data={[
                    {
                      type: "bar",
                      x: breakdown.map(([k]) => OUTCOME_LABEL[k] ?? k),
                      y: breakdown.map(([, v]) => v * 100),
                      marker: { color: breakdown.map(([k]) => OUTCOME_COLOR[k] ?? "#6b7280") },
                      hovertemplate: "%{y:.1f}%<extra></extra>",
                    },
                  ]}
                  layout={{ showlegend: false, yaxis: { ticksuffix: "%" }, hovermode: "closest" }}
                />
              </Card>

              {d.risk_plan && (
                <>
                  <Card
                    title="Prop-Firm Risk Management Plan"
                    subtitle={d.risk_plan.headline}
                    icon={<ShieldCheck className="w-4 h-4" />}
                  >
                    <div className="space-y-4 text-xs" data-testid="prop-risk-plan">
                      {!d.risk_plan.has_positive_edge && (
                        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/25 text-[#ef4444]">
                          Negative expectancy ({pct(d.risk_plan.edge_stats.expectancy_pct)} per trade, Profit Factor{" "}
                          {num(d.risk_plan.edge_stats.profit_factor)}). Improve entry/filter rules before deploying on a
                          paid challenge; lot sizing below shows survival-safe guardrails once edge is positive.
                        </div>
                      )}

                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                        <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                          <div className="text-[11px] text-[#6b7280] uppercase">Recommended Size Scale</div>
                          <div className="text-lg font-bold font-mono text-[#10b981] mt-0.5" data-testid="rec-scale">
                            {d.risk_plan.sizing.recommended_scale.toFixed(2)}x
                          </div>
                          <div className="text-[#9ca3af] mt-1">
                            Avg loss: {pct(d.risk_plan.sizing.target_avg_loss_pct)} ({money(d.risk_plan.sizing.target_avg_loss_usd, 0)})
                          </div>
                        </div>

                        <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                          <div className="text-[11px] text-[#6b7280] uppercase">Daily Circuit Breaker</div>
                          <div className="text-lg font-bold font-mono text-[#f59e0b] mt-0.5">
                            -{pct(d.risk_plan.guardrails.daily_stop_pct)} ({money(-d.risk_plan.guardrails.daily_stop_usd, 0)})
                          </div>
                          <div className="text-[#9ca3af] mt-1">
                            Or max {d.risk_plan.guardrails.max_losses_per_day} losing trade(s) / day
                          </div>
                        </div>

                        <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                          <div className="text-[11px] text-[#6b7280] uppercase">50% De-Risk Trigger</div>
                          <div className="text-lg font-bold font-mono text-[#e4e4e7] mt-0.5">
                            -{pct(d.risk_plan.guardrails.derisk_drawdown_pct)} ({money(-d.risk_plan.guardrails.derisk_drawdown_usd, 0)})
                          </div>
                          <div className="text-[#9ca3af] mt-1">
                            Cut to {(d.risk_plan.sizing.recommended_scale * 0.5).toFixed(2)}x until &gt; -{pct(d.risk_plan.guardrails.recovery_drawdown_pct)}
                          </div>
                        </div>

                        <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
                          <div className="text-[11px] text-[#6b7280] uppercase">Losing-Streak Runway</div>
                          <div className="text-lg font-bold font-mono text-[#e4e4e7] mt-0.5">
                            {d.risk_plan.guardrails.losses_to_breach_total_at_recommended ?? "—"} losses
                          </div>
                          <div className="text-[#9ca3af] mt-1">
                            vs 95th-pct streak: {d.risk_plan.edge_stats.p95_losing_streak} · Funded: {d.risk_plan.sizing.funded_phase_scale.toFixed(2)}x
                          </div>
                        </div>
                      </div>

                      {d.risk_plan.direction_summary &&
                        (d.risk_plan.direction_summary.long || d.risk_plan.direction_summary.short) && (
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            {(["long", "short"] as const).map((side) => {
                              const s = d.risk_plan?.direction_summary?.[side];
                              if (!s) return null;
                              return (
                                <div key={side} className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] flex items-center justify-between">
                                  <div>
                                    <span className="uppercase font-semibold text-[#e4e4e7]">{side}</span>{" "}
                                    <span className="text-[#9ca3af]">({s.count} trades · win {pct(s.win_rate, 1)} · PF {num(s.profit_factor)})</span>
                                  </div>
                                  <div className={`font-mono font-semibold ${s.net_pnl >= 0 ? "text-[#10b981]" : "text-[#ef4444]"}`}>
                                    {money(s.net_pnl)}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        )}

                      <ul className="list-disc pl-5 space-y-1.5 text-[#e4e4e7] leading-relaxed">
                        {d.risk_plan.action_items.map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  </Card>

                  <Card
                    title="Position-Size Multiplier Optimization"
                    subtitle="Pass probability vs account breach probability across lot-size multipliers (1.00x = tested backtest/MT5 size)"
                  >
                    <PlotlyChart
                      testId="prop-scale-chart"
                      height={260}
                      data={[
                        {
                          type: "scatter",
                          mode: "lines+markers",
                          name: "Pass %",
                          x: d.risk_plan.scale_sweep.map((pt) => `${pt.scale.toFixed(2)}x`),
                          y: d.risk_plan.scale_sweep.map((pt) => pt.pass_probability * 100),
                          line: { color: "#10b981", width: 2 },
                        },
                        {
                          type: "scatter",
                          mode: "lines+markers",
                          name: "Total Breach % (Daily + Max DD)",
                          x: d.risk_plan.scale_sweep.map((pt) => `${pt.scale.toFixed(2)}x`),
                          y: d.risk_plan.scale_sweep.map((pt) => pt.breach_probability * 100),
                          line: { color: "#ef4444", width: 2 },
                        },
                        {
                          type: "scatter",
                          mode: "lines+markers",
                          name: "Daily Breach %",
                          x: d.risk_plan.scale_sweep.map((pt) => `${pt.scale.toFixed(2)}x`),
                          y: d.risk_plan.scale_sweep.map((pt) => pt.daily_breach_probability * 100),
                          line: { color: "#f59e0b", width: 1.5, dash: "dot" },
                        },
                      ]}
                      layout={{
                        xaxis: { title: { text: "Lot / Position-Size Multiplier" } },
                        yaxis: { ticksuffix: "%", range: [0, 100] },
                      }}
                    />
                  </Card>
                </>
              )}
              <Card title="Modelling assumptions">
                <ul className="list-disc pl-5 space-y-1 text-xs text-[#9ca3af]">
                  {d.assumptions.map((a, i) => <li key={i}>{a}</li>)}
                </ul>
              </Card>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function PropFirmPage() {
  return (
    <AuthGate>
      <PropFirm />
    </AuthGate>
  );
}
