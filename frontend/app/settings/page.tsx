'use client';

import React from "react";
import Card from "@/components/ui/Card";
import Button from "@/components/ui/Button";
import {
  User,
  Sliders,
  Key,
  HardDrive,
  Save,
  Check,
  Shield,
  RefreshCw,
  Trash2,
  ExternalLink,
} from "lucide-react";

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-5 rounded-xl bg-[#1a1d27] border border-[#2a2d3a]">
        <div>
          <h2 className="text-lg font-bold text-[#e4e4e7] tracking-tight">
            System Settings & Engine Preferences
          </h2>
          <p className="text-xs text-[#9ca3af] mt-1 max-w-xl">
            Configure risk defaults, API gateway credentials, backtest simulation precision, and local dataset caching parameters.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Reset Defaults
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Save className="w-3.5 h-3.5" />}
          >
            Save Preferences
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Section 1: Profile & Identity */}
        <Card
          title="User Profile & Researcher Tier"
          subtitle="Identity credentials and terminal preferences"
          icon={<User className="w-4 h-4 text-blue-400" />}
        >
          <div className="space-y-4 text-xs">
            <div>
              <label className="text-[#9ca3af] font-medium block mb-1">
                Display Name
              </label>
              <input
                type="text"
                defaultValue="Quant Researcher"
                className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
              />
            </div>

            <div>
              <label className="text-[#9ca3af] font-medium block mb-1">
                Institutional Email
              </label>
              <input
                type="email"
                defaultValue="researcher@quantlab.internal"
                className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Default Base Currency
                </label>
                <select
                  defaultValue="USD"
                  className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
                >
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                  <option value="JPY">JPY (¥)</option>
                </select>
              </div>
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Timezone
                </label>
                <select
                  defaultValue="UTC"
                  className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
                >
                  <option value="UTC">UTC (Universal)</option>
                  <option value="America/New_York">US / Eastern (EST)</option>
                  <option value="Europe/London">Europe / London (GMT)</option>
                  <option value="Asia/Tokyo">Asia / Tokyo (JST)</option>
                </select>
              </div>
            </div>
          </div>
        </Card>

        {/* Section 2: Engine Preferences */}
        <Card
          title="Backtesting & Engine Defaults"
          subtitle="Global assumptions for execution modeling"
          icon={<Sliders className="w-4 h-4 text-purple-400" />}
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Default Initial Capital
                </label>
                <input
                  type="text"
                  defaultValue="$100,000.00"
                  className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] font-mono focus:outline-none focus:border-[#3b82f6]"
                />
              </div>
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Annual Risk-Free Rate (%)
                </label>
                <input
                  type="text"
                  defaultValue="4.50%"
                  className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] font-mono focus:outline-none focus:border-[#3b82f6]"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Default Slippage Model
                </label>
                <select
                  defaultValue="fixed"
                  className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
                >
                  <option value="fixed">Fixed Spread (0.05%)</option>
                  <option value="volume_weighted">Volume-Weighted Slippage</option>
                  <option value="zero">Zero Slippage (Ideal Fill)</option>
                </select>
              </div>
              <div>
                <label className="text-[#9ca3af] font-medium block mb-1">
                  Default Commission
                </label>
                <input
                  type="text"
                  defaultValue="$0.005 / share"
                  className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
                />
              </div>
            </div>

            <div>
              <label className="text-[#9ca3af] font-medium block mb-1">
                Order Fill Model
              </label>
              <select
                defaultValue="next_open"
                className="w-full h-9 px-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] focus:outline-none focus:border-[#3b82f6]"
              >
                <option value="next_open">Fill on Next Bar Open (No Lookahead)</option>
                <option value="current_close">Fill on Current Bar Close</option>
                <option value="tick_depth">Tick-Level Orderbook Simulator</option>
              </select>
            </div>
          </div>
        </Card>

        {/* Section 3: API Gateways */}
        <Card
          title="Exchange & Broker API Integrations"
          subtitle="Configure live and paper feed connectivity"
          icon={<Key className="w-4 h-4 text-emerald-400" />}
        >
          <div className="space-y-4 text-xs">
            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#e4e4e7]">
                  Interactive Brokers (TWS / Gateway)
                </span>
                <span className="text-[10px] text-amber-400 font-medium">
                  Disconnected
                </span>
              </div>
              <input
                type="password"
                placeholder="IBKR Client Port / Gateway Key"
                defaultValue="••••••••••••••••••••••••"
                className="w-full h-8 px-3 rounded bg-[#1a1d27] border border-[#2a2d3a] text-[#e4e4e7] font-mono text-xs focus:outline-none"
              />
            </div>

            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#e4e4e7]">
                  Binance / Crypto Spot & Futures
                </span>
                <span className="text-[10px] text-[#6b7280]">Not configured</span>
              </div>
              <input
                type="password"
                placeholder="API Key & Secret"
                className="w-full h-8 px-3 rounded bg-[#1a1d27] border border-[#2a2d3a] text-[#e4e4e7] font-mono text-xs focus:outline-none"
              />
            </div>

            <div className="p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a] space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#e4e4e7]">
                  Alpaca Markets (Equities Paper/Live)
                </span>
                <span className="text-[10px] text-[#6b7280]">Not configured</span>
              </div>
              <input
                type="password"
                placeholder="Alpaca APCA-API-KEY-ID"
                className="w-full h-8 px-3 rounded bg-[#1a1d27] border border-[#2a2d3a] text-[#e4e4e7] font-mono text-xs focus:outline-none"
              />
            </div>
          </div>
        </Card>

        {/* Section 4: Data Management & Cache */}
        <Card
          title="Data Management & Local Cache"
          subtitle="Storage quotas, historical parquet caches, and logs"
          icon={<HardDrive className="w-4 h-4 text-amber-400" />}
        >
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
              <div>
                <span className="font-semibold text-[#e4e4e7] block">
                  Local In-Memory Cache
                </span>
                <span className="text-[11px] text-[#6b7280]">
                  Cached OHLCV tick data and resampled bars
                </span>
              </div>
              <span className="font-mono text-[#9ca3af]">0 MB Used</span>
            </div>

            <div className="flex items-center justify-between p-3 rounded-lg bg-[#0f1117] border border-[#2a2d3a]">
              <div>
                <span className="font-semibold text-[#e4e4e7] block">
                  Telemetry & Execution Logs
                </span>
                <span className="text-[11px] text-[#6b7280]">
                  Audit log records of simulated order fills
                </span>
              </div>
              <span className="font-mono text-[#9ca3af]">0 Records</span>
            </div>

            <div className="pt-2 flex items-center justify-between gap-3">
              <Button
                variant="outline"
                size="sm"
                className="text-red-400 hover:text-red-300 hover:border-red-500/50"
                leftIcon={<Trash2 className="w-3.5 h-3.5" />}
              >
                Flush All Caches
              </Button>
              <Button
                variant="secondary"
                size="sm"
                leftIcon={<ExternalLink className="w-3.5 h-3.5" />}
              >
                Export System Diagnostics
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
