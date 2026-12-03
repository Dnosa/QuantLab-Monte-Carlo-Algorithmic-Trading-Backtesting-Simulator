'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  FileText,
  Download,
  FileSpreadsheet,
  FileCode,
  ShieldCheck,
  CheckCircle2,
  Calendar,
  Layers,
  Sparkles,
} from "lucide-react";

export default function ReportsPage() {
  const reportTemplates = [
    {
      title: "Executive Performance Tear Sheet",
      format: "PDF (1-Page High Density)",
      description: "Clean institutional overview featuring cumulative equity curve, key Sharpe/Sortino ratios, monthly return heatmaps, and peak drawdown periods.",
      badge: "Standard",
      icon: FileText,
      iconColor: "text-blue-400 bg-blue-500/10 border-blue-500/20",
    },
    {
      title: "Comprehensive Audit Report",
      format: "PDF (Multi-Page In-Depth)",
      description: "Exhaustive breakdown of every execution fill, transaction cost attribution, adverse excursion (MAE/MFE) scatter plots, and regime stress tests.",
      badge: "Auditor Grade",
      icon: FileCode,
      iconColor: "text-purple-400 bg-purple-500/10 border-purple-500/20",
    },
    {
      title: "Prop Firm Compliance Certificate",
      format: "PDF / Signed Verification",
      description: "Formal certification validating compliance with max daily loss caps, overall drawdown thresholds, and minimum trading duration rules.",
      badge: "Prop Challenge",
      icon: ShieldCheck,
      iconColor: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    },
    {
      title: "Raw Trade Logs & Equity Series",
      format: "Excel (.XLSX) / CSV / JSON",
      description: "Structured raw data tables containing timestamped order fills, trade P&L, commissions, slippage deviations, and daily mark-to-market balances.",
      badge: "Raw Datasets",
      icon: FileSpreadsheet,
      iconColor: "text-amber-400 bg-amber-500/10 border-amber-500/20",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Institutional Reports & Analytics Exports
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Compile audit-ready tear sheets, prop firm certification summaries, and raw execution logs for stakeholder presentations.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Calendar className="w-3.5 h-3.5 text-blue-400" />}
          >
            Schedule Reports
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Download className="w-3.5 h-3.5" />}
          >
            Export All Records
          </Button>
        </div>
      </div>

      {/* Main Empty State */}
      <Card>
        <EmptyState
          icon={FileText}
          title="Reports"
          description="Generate detailed PDF and Excel reports from your backtests and simulations. Complete a backtest first to compile performance analytics."
          badge="No Backtest Reports Generated"
          action={{
            label: "Execute Backtest",
            href: "/backtesting",
          }}
          secondaryAction={{
            label: "Review Market Data",
            href: "/market-data",
          }}
        />
      </Card>

      {/* Report Templates Grid */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-blue-400" />
            <h3 className="text-sm font-semibold text-[#e4e4e7] tracking-tight">
              Institutional Report Templates
            </h3>
          </div>
          <span className="text-xs text-[#6b7280]">
            Export formats: PDF, Excel, JSON
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {reportTemplates.map((template, idx) => {
            const Icon = template.icon;
            return (
              <Card key={idx} hoverEffect className="space-y-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-9 h-9 rounded-lg border flex items-center justify-center ${template.iconColor}`}
                    >
                      <Icon className="w-5 h-5" />
                    </div>
                    <div>
                      <h4 className="text-sm font-semibold text-[#e4e4e7]">
                        {template.title}
                      </h4>
                      <span className="text-xs text-[#6b7280]">
                        {template.format}
                      </span>
                    </div>
                  </div>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-[#222639] text-[#9ca3af] border border-[#2a2d3a]">
                    {template.badge}
                  </span>
                </div>

                <p className="text-xs text-[#9ca3af] leading-relaxed">
                  {template.description}
                </p>

                <div className="pt-3 border-t border-[#2a2d3a]/60 flex items-center justify-between">
                  <span className="text-[11px] text-[#6b7280]">
                    Awaiting simulation data
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled
                    leftIcon={<Download className="w-3.5 h-3.5" />}
                  >
                    Generate Report
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}
