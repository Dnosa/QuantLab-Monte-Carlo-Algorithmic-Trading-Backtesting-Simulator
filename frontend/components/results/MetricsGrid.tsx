'use client';

import React from "react";
import Card from "@/components/ui/Card";
import { dash, money, num, pct, signClass } from "@/lib/format";
import type { Metrics } from "@/lib/types";

function Metric({ label, value, tone, id, hint }: { label: string; value: string; tone?: string; id: string; hint?: string }) {
  return (
    <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]" title={hint}>
      <div className="text-[11px] text-[#6b7280] uppercase tracking-wide">{label}</div>
      <div data-testid={`metric-${id}`} className={`text-lg font-semibold font-mono mt-0.5 ${tone ?? "text-[#e4e4e7]"}`}>
        {value}
      </div>
    </div>
  );
}

export function MetricsGrid({ m }: { m: Metrics }) {
  const ratio = (x: number | null) => (x === null ? dash : num(x, 2));
  return (
    <Card title="Performance" subtitle={`${m.bars.toLocaleString()} bars · ${m.num_trades} trades`}>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Metric id="total-return" label="Total return" value={pct(m.total_return)} tone={signClass(m.total_return)} />
        <Metric id="cagr" label="CAGR" value={pct(m.cagr)} tone={signClass(m.cagr)} />
        <Metric id="max-drawdown" label="Max drawdown" value={pct(m.max_drawdown)} tone={signClass(m.max_drawdown)} />
        <Metric id="final-equity" label="Final equity" value={money(m.final_equity)} />
        <Metric id="sharpe" label="Sharpe" value={ratio(m.sharpe_ratio)} hint="Annualised, risk-free rate as configured" />
        <Metric id="sortino" label="Sortino" value={ratio(m.sortino_ratio)} />
        <Metric id="calmar" label="Calmar" value={ratio(m.calmar_ratio)} />
        <Metric id="volatility" label="Ann. volatility" value={pct(m.annualized_volatility)} />
        <Metric id="win-rate" label="Win rate" value={pct(m.win_rate)} />
        <Metric id="profit-factor" label="Profit factor" value={ratio(m.profit_factor)} hint="— when there are no losing trades" />
        <Metric id="expectancy" label="Expectancy / trade" value={money(m.expectancy_per_trade)} tone={signClass(m.expectancy_per_trade)} />
        <Metric id="costs" label="Commission + slippage" value={money((m.total_commission ?? 0) + (m.total_slippage_cost ?? 0))} />
      </div>
    </Card>
  );
}

export default MetricsGrid;
