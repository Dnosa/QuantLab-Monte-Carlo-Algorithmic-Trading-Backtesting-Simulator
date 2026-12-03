'use client';

import React, { useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import {
  Upload,
  Database,
  FileSpreadsheet,
  FileCode,
  HardDrive,
  Info,
  CheckCircle2,
  Calendar,
  Layers,
  Search,
} from "lucide-react";

export default function MarketDataPage() {
  const [isDragging, setIsDragging] = useState(false);

  return (
    <div className="space-y-6">
      {/* Page Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            Market Data Management
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Import, validate, and manage tick-by-tick or OHLCV candlestick time series for backtesting and strategy evaluation.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Database className="w-3.5 h-3.5 text-blue-400" />}
          >
            Sample Datasets
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Upload className="w-3.5 h-3.5" />}
          >
            Upload File
          </Button>
        </div>
      </div>

      {/* Upload Dropzone */}
      <Card
        className={`border-2 border-dashed transition-all duration-200 cursor-pointer ${
          isDragging
            ? "border-blue-500 bg-blue-500/5 shadow-lg shadow-blue-500/10"
            : "border-[#2a2d3a] hover:border-[#3b82f6]/60 bg-[#1a1d27]/40 hover:bg-[#1a1d27]/70"
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
        }}
      >
        <div className="flex flex-col items-center justify-center text-center py-10 px-4">
          <div className="w-16 h-16 rounded-2xl bg-[#222639] border border-[#2a2d3a] flex items-center justify-center text-[#3b82f6] mb-4 shadow-inner shadow-blue-500/10">
            <Upload className="w-8 h-8 stroke-[1.8]" />
          </div>

          <h3 className="text-base font-semibold text-[#e4e4e7]">
            Drag & drop your market data file here
          </h3>
          <p className="text-xs text-[#9ca3af] max-w-md mt-1 mb-5">
            Upload CSV or Excel files containing timestamp, open, high, low, close, and volume columns.
          </p>

          {/* Supported Format Badges */}
          <div className="flex flex-wrap items-center justify-center gap-2 mb-6">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a]">
              <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" />
              CSV (.csv)
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a]">
              <FileSpreadsheet className="w-3.5 h-3.5 text-blue-400" />
              Excel (.xlsx, .xls)
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a]">
              <FileCode className="w-3.5 h-3.5 text-purple-400" />
              Apache Parquet (.parquet)
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a]">
              <HardDrive className="w-3.5 h-3.5 text-amber-400" />
              Max 500 MB
            </span>
          </div>

          <div className="flex items-center gap-3">
            <Button variant="primary" size="md" leftIcon={<Upload className="w-4 h-4" />}>
              Browse Local Files
            </Button>
          </div>
        </div>
      </Card>

      {/* Dataset Inventory Section */}
      <Card
        title="Dataset Library"
        subtitle="Active historical feeds ready for strategy backtesting"
        icon={<Database className="w-4 h-4" />}
        headerAction={
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#6b7280] absolute left-2.5 top-2 pointer-events-none" />
            <input
              type="text"
              placeholder="Search datasets..."
              readOnly
              className="w-48 h-8 pl-8 pr-3 text-xs rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] placeholder-[#6b7280] focus:outline-none"
            />
          </div>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                <th className="pb-3 font-semibold">Symbol</th>
                <th className="pb-3 font-semibold">Timeframe</th>
                <th className="pb-3 font-semibold">Date Range</th>
                <th className="pb-3 font-semibold">Records</th>
                <th className="pb-3 font-semibold">File Size</th>
                <th className="pb-3 font-semibold">Format</th>
                <th className="pb-3 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {/* Empty state table row */}
              <tr>
                <td colSpan={7} className="py-12">
                  <EmptyState
                    icon={HardDrive}
                    title="No datasets uploaded yet"
                    description="Upload OHLCV price series or tick data to begin analysis and run backtests."
                    badge="Library Empty"
                    action={{
                      label: "Upload First Dataset",
                      icon: <Upload className="w-4 h-4" />,
                      onClick: () => {},
                    }}
                  />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Card>

      {/* Validation Requirements Info Box */}
      <div className="p-4 rounded-xl bg-[#1a1d27]/60 border border-[#2a2d3a] flex items-start gap-3">
        <Info className="w-5 h-5 text-blue-400 shrink-0 mt-0.5" />
        <div className="text-xs space-y-1">
          <span className="font-semibold text-[#e4e4e7]">
            Data Schema & Quality Requirements:
          </span>
          <p className="text-[#9ca3af]">
            Files must contain column headers for <code className="text-blue-400 font-mono">Timestamp</code> (ISO-8601 or UNIX epoch), <code className="text-blue-400 font-mono">Open</code>, <code className="text-blue-400 font-mono">High</code>, <code className="text-blue-400 font-mono">Low</code>, <code className="text-blue-400 font-mono">Close</code>, and <code className="text-blue-400 font-mono">Volume</code>. All rows are automatically scanned for missing ticks and zero-volume splits upon ingestion.
          </p>
        </div>
      </div>
    </div>
  );
}
