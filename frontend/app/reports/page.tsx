'use client';

import React, { useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import AuthGate from "@/components/auth/AuthGate";
import { useBacktestRuns } from "@/lib/hooks";
import { TOKEN_KEY } from "@/lib/auth";
import { dateTime, pct, signClass } from "@/lib/format";
import { Download, FileSpreadsheet, FileText } from "lucide-react";

const API_BASE =
  (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) || "http://localhost:8000/api/v1";

function Reports() {
  const runs = useBacktestRuns();
  const completed = runs.items.filter((r) => r.status === "completed");
  const [downloading, setDownloading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function downloadReport(runId: string, format: "pdf" | "xlsx") {
    const key = `${runId}:${format}`;
    setDownloading(key);
    setError(null);
    try {
      const token = localStorage.getItem(TOKEN_KEY);
      const res = await fetch(`${API_BASE}/reports/backtests/${runId}?format=${format}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(text || `Download failed (${res.status})`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `quantlab_backtest_${runId.slice(0, 8)}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloading(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Reports &amp; Export</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Export completed backtest runs as structured PDF tear sheets or multi-sheet Excel (.xlsx) workbooks containing
          metrics, trade logs, equity curves, and any linked Monte Carlo or Prop-Firm results.
        </p>
      </div>

      {error && <p role="alert" className="text-xs text-[#ef4444]">{error}</p>}

      {completed.length === 0 && !runs.loading ? (
        <Card>
          <EmptyState
            icon={FileText}
            title="No completed backtests to export"
            description="Run a backtest first, then return here to download PDF or Excel reports."
            action={{ label: "Go to Backtesting", href: "/backtesting" }}
          />
        </Card>
      ) : (
        <Card title="Exportable backtest runs" subtitle="Every report includes explicit modelling assumptions and warnings">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs" data-testid="reports-table">
              <thead>
                <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                  <th className="pb-2 font-semibold">Completed</th>
                  <th className="pb-2 font-semibold">Strategy</th>
                  <th className="pb-2 font-semibold text-right">Return</th>
                  <th className="pb-2 font-semibold text-right">Trades</th>
                  <th className="pb-2 font-semibold text-right">Export</th>
                </tr>
              </thead>
              <tbody>
                {completed.map((r) => (
                  <tr key={r.id} className="border-b border-[#2a2d3a]/50">
                    <td className="py-2.5">{dateTime(r.completed_at)}</td>
                    <td className="py-2.5 font-mono">
                      {r.results.strategy_type} {JSON.stringify(r.results.parameters)}
                    </td>
                    <td className={`py-2.5 text-right font-mono ${signClass(r.results.metrics.total_return)}`}>
                      {pct(r.results.metrics.total_return)}
                    </td>
                    <td className="py-2.5 text-right font-mono">{r.results.metrics.num_trades}</td>
                    <td className="py-2.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          isLoading={downloading === `${r.id}:pdf`}
                          leftIcon={<Download className="w-3.5 h-3.5" />}
                          onClick={() => void downloadReport(r.id, "pdf")}
                          data-testid={`export-pdf-${r.id}`}
                        >
                          PDF
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          isLoading={downloading === `${r.id}:xlsx`}
                          leftIcon={<FileSpreadsheet className="w-3.5 h-3.5" />}
                          onClick={() => void downloadReport(r.id, "xlsx")}
                          data-testid={`export-xlsx-${r.id}`}
                        >
                          Excel
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

export default function ReportsPage() {
  return (
    <AuthGate>
      <Reports />
    </AuthGate>
  );
}
