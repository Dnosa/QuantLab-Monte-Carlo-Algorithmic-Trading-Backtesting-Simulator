'use client';

import React, { useRef, useState } from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import AuthGate from "@/components/auth/AuthGate";
import api from "@/lib/api";
import { useDatasets } from "@/lib/hooks";
import { datasetLabel, dateTime } from "@/lib/format";
import type { UploadResponse } from "@/lib/types";
import { Upload, Database, FileSpreadsheet, HardDrive, Info, Trash2 } from "lucide-react";

const statusStyle: Record<string, string> = {
  valid: "text-[#10b981] bg-emerald-500/10 border-emerald-500/20",
  warning: "text-[#f59e0b] bg-amber-500/10 border-amber-500/20",
  invalid: "text-[#ef4444] bg-red-500/10 border-red-500/20",
  pending: "text-[#9ca3af] bg-[#222639] border-[#2a2d3a]",
};

function MarketData() {
  const { items, loading, error, reload } = useDatasets();
  const [isDragging, setIsDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [last, setLast] = useState<UploadResponse | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  async function uploadFiles(files: FileList | File[]) {
    const list = Array.from(files);
    if (list.length === 0) return;
    setBusy(true);
    setUploadError(null);
    try {
      for (const file of list) {
        const form = new FormData();
        form.append("file", file);
        const { data } = await api.upload<UploadResponse>("/market-data/upload", form);
        setLast(data);
      }
      await reload();
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : "Upload failed");
      await reload();
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    if (!window.confirm("Delete this dataset and its stored files?")) return;
    try {
      await api.delete(`/market-data/datasets/${id}`);
      if (last?.dataset.id === id) setLast(null);
      await reload();
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : "Delete failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">Market Data Management</h2>
        <p className="text-xs text-[#9ca3af] mt-1 max-w-2xl">
          Import OHLCV candles from CSV or Excel. Files are validated on ingestion; the original upload is preserved
          unchanged and no missing prices are ever invented.
        </p>
      </div>

      <Card
        className={`border-2 border-dashed ${isDragging ? "border-blue-500 bg-blue-500/5" : "border-[#2a2d3a]"}`}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          if (e.dataTransfer.files?.length) void uploadFiles(e.dataTransfer.files);
        }}
      >
        <div className="flex flex-col items-center text-center py-8 px-4 gap-4">
          <div className="w-14 h-14 rounded-2xl bg-[#222639] border border-[#2a2d3a] flex items-center justify-center text-[#3b82f6]">
            <Upload className="w-7 h-7" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-[#e4e4e7]">Drag &amp; drop a market data file</h3>
            <p className="text-xs text-[#9ca3af] mt-1">
              Required columns: timestamp, open, high, low, close. Optional: volume.
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-2 text-xs text-[#e4e4e7]">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#222639] border border-[#2a2d3a]">
              <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" /> CSV
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#222639] border border-[#2a2d3a]">
              <FileSpreadsheet className="w-3.5 h-3.5 text-blue-400" /> Excel (.xlsx, .xls)
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#222639] border border-[#2a2d3a]">
              <HardDrive className="w-3.5 h-3.5 text-amber-400" /> Max 100 MB
            </span>
          </div>
          <input
            ref={fileInput}
            type="file"
            multiple
            accept=".csv,.txt,.xlsx,.xls"
            className="hidden"
            data-testid="file-input"
            onChange={(e) => {
              if (e.target.files?.length) void uploadFiles(e.target.files);
              e.target.value = "";
            }}
          />
          <Button isLoading={busy} leftIcon={<Upload className="w-4 h-4" />} onClick={() => fileInput.current?.click()}>
            Browse local files
          </Button>
          {uploadError && (
            <p role="alert" className="text-xs text-[#ef4444]">
              {uploadError}
            </p>
          )}
        </div>
      </Card>

      {last && (
        <Card title="Last upload: validation report" subtitle={`${last.validation.total_rows.toLocaleString()} rows · inferred timeframe ${last.validation.inferred_timeframe ?? "unknown"}`}>
          <div data-testid="validation-report" className="space-y-2 text-xs">
            <span className={`inline-block px-2 py-0.5 rounded border ${statusStyle[last.validation.status]}`}>
              {last.validation.status}
            </span>
            {last.validation.issues.length === 0 ? (
              <p className="text-[#9ca3af]">No issues detected.</p>
            ) : (
              <ul className="space-y-1">
                {last.validation.issues.map((i, k) => (
                  <li key={k} className={i.severity === "error" ? "text-[#ef4444]" : "text-[#f59e0b]"}>
                    <span className="font-mono">{i.code}</span>: {i.message}
                  </li>
                ))}
              </ul>
            )}
            {last.validation.status === "invalid" && (
              <p className="text-[#9ca3af]">Invalid datasets are stored for inspection but cannot be backtested.</p>
            )}
          </div>
        </Card>
      )}

      <Card title="Dataset Library" subtitle="Your validated historical feeds" icon={<Database className="w-4 h-4" />}>
        {error && <p role="alert" className="text-xs text-[#ef4444] mb-3">{error}</p>}
        {loading ? (
          <p className="text-xs text-[#6b7280]">Loading…</p>
        ) : items.length === 0 ? (
          <EmptyState
            icon={HardDrive}
            title="No datasets uploaded yet"
            description="Upload an OHLCV file to begin analysis and run backtests."
            badge="Library Empty"
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs" data-testid="dataset-table">
              <thead>
                <tr className="border-b border-[#2a2d3a] text-[#9ca3af]">
                  <th className="pb-3 font-semibold">File</th>
                  <th className="pb-3 font-semibold">Timeframe</th>
                  <th className="pb-3 font-semibold">Range</th>
                  <th className="pb-3 font-semibold">Rows</th>
                  <th className="pb-3 font-semibold">Status</th>
                  <th className="pb-3 font-semibold">Uploaded</th>
                  <th className="pb-3 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((d) => (
                  <tr key={d.id} data-testid="dataset-row" className="border-b border-[#2a2d3a]/50">
                    <td className="py-3 font-mono text-[#e4e4e7]">{datasetLabel(d.original_file_path, d.id)}</td>
                    <td className="py-3 font-mono">{d.timeframe}</td>
                    <td className="py-3">
                      {dateTime(d.start_date)} → {dateTime(d.end_date)}
                    </td>
                    <td className="py-3 font-mono">{d.row_count.toLocaleString()}</td>
                    <td className="py-3">
                      <span className={`px-2 py-0.5 rounded border ${statusStyle[d.validation_status]}`}>{d.validation_status}</span>
                    </td>
                    <td className="py-3">{dateTime(d.created_at)}</td>
                    <td className="py-3 text-right">
                      <button
                        type="button"
                        aria-label="Delete dataset"
                        onClick={() => void remove(d.id)}
                        className="p-1.5 rounded-md text-[#9ca3af] hover:text-[#ef4444] hover:bg-[#222639]"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="p-4 rounded-xl bg-[#1a1d27]/60 border border-[#2a2d3a] flex items-start gap-3 text-xs">
        <Info className="w-5 h-5 text-blue-400 shrink-0" />
        <p className="text-[#9ca3af]">
          Validation checks OHLC integrity, duplicate timestamps (first kept), ordering, gaps and timezone (normalised to
          UTC). Naive timestamps are assumed to be UTC.
        </p>
      </div>
    </div>
  );
}

export default function MarketDataPage() {
  return (
    <AuthGate>
      <MarketData />
    </AuthGate>
  );
}
