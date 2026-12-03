'use client';

import React from "react";
import { usePathname } from "next/navigation";
import { useLayout } from "./LayoutContext";
import {
  Menu,
  Search,
  Bell,
  Command,
  Activity,
} from "lucide-react";

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  "/": {
    title: "Executive Dashboard",
    subtitle: "Real-time portfolio overview, backtest telemetry, and strategy health",
  },
  "/market-data": {
    title: "Market Data Management",
    subtitle: "Import, validate, and clean historical OHLCV and tick datasets",
  },
  "/strategy-lab": {
    title: "Strategy Research Lab",
    subtitle: "Design, parameterize, and script quantitative trading algorithms",
  },
  "/backtesting": {
    title: "Historical Backtesting Engine",
    subtitle: "Event-driven backtesting with tick-level simulation and slippage models",
  },
  "/monte-carlo": {
    title: "Monte Carlo Robustness",
    subtitle: "Stress-test strategies via path randomization, bootstrapping, and ruin analysis",
  },
  "/prop-firm": {
    title: "Prop Firm Challenge Simulator",
    subtitle: "Evaluate strategy compliance with strict drawdown and profit target mandates",
  },
  "/risk-analysis": {
    title: "Portfolio Risk & Exposure",
    subtitle: "Value at Risk (VaR), Conditional VaR, tail risk, and factor decomposition",
  },
  "/strategy-comparison": {
    title: "Strategy Comparison Matrix",
    subtitle: "Side-by-side performance benchmarking and correlation analysis",
  },
  "/reports": {
    title: "Institutional Reports",
    subtitle: "Generate audit-ready performance tear sheets, tearsheets, and compliance summaries",
  },
  "/settings": {
    title: "System & Engine Settings",
    subtitle: "Configure API gateways, risk parameters, and execution environment",
  },
};

export const TopBar: React.FC = () => {
  const pathname = usePathname();
  const { toggleSidebar } = useLayout();

  const currentPage =
    pageTitles[pathname] || {
      title: "QuantLab Platform",
      subtitle: "Quantitative Trading & Risk Engine",
    };

  return (
    <header className="sticky top-0 z-30 h-16 bg-[#0f1117]/85 backdrop-blur-md border-b border-[#2a2d3a] px-4 lg:px-8 flex items-center justify-between transition-colors">
      {/* Left section: Hamburger button (mobile) + Page Title */}
      <div className="flex items-center gap-4">
        <button
          onClick={toggleSidebar}
          className="lg:hidden p-2 rounded-lg text-[#9ca3af] hover:text-white hover:bg-[#1a1d27] border border-[#2a2d3a] transition-colors"
          aria-label="Toggle navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="hidden sm:block">
          <div className="flex items-center gap-2">
            <h1 className="text-base font-semibold text-[#e4e4e7] tracking-tight">
              {currentPage.title}
            </h1>
            <span className="hidden md:inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium bg-[#1a1d27] text-[#9ca3af] border border-[#2a2d3a]">
              <Activity className="w-2.5 h-2.5 text-blue-400" />
              Live
            </span>
          </div>
          <p className="text-xs text-[#6b7280] hidden lg:block">
            {currentPage.subtitle}
          </p>
        </div>
      </div>

      {/* Right section: Search bar + Notification Bell + User Avatar */}
      <div className="flex items-center gap-3 lg:gap-4">
        {/* Search input (non-functional placeholder) */}
        <div className="relative hidden md:flex items-center">
          <Search className="w-4 h-4 text-[#6b7280] absolute left-3 pointer-events-none" />
          <input
            type="text"
            readOnly
            placeholder="Search strategies, datasets, symbols..."
            className="w-64 lg:w-80 h-9 pl-9 pr-14 text-xs rounded-lg bg-[#1a1d27] border border-[#2a2d3a] text-[#e4e4e7] placeholder-[#6b7280] focus:outline-none focus:border-[#3b82f6] cursor-pointer"
          />
          <div className="absolute right-2 flex items-center gap-0.5 text-[10px] font-medium text-[#6b7280] bg-[#222639] border border-[#2a2d3a] rounded px-1.5 py-0.5">
            <Command className="w-2.5 h-2.5" />
            <span>K</span>
          </div>
        </div>

        {/* Notifications Bell */}
        <button
          type="button"
          className="relative p-2 rounded-lg text-[#9ca3af] hover:text-white hover:bg-[#1a1d27] border border-[#2a2d3a] transition-colors"
          aria-label="Notifications"
        >
          <Bell className="w-4 h-4" />
          <span className="absolute top-1.5 right-1.5 flex h-2 w-2">
            <span className="relative inline-flex rounded-full h-2 w-2 bg-[#3b82f6]" />
          </span>
        </button>

        {/* User profile avatar */}
        <div className="flex items-center gap-3 pl-2 border-l border-[#2a2d3a]">
          <div className="relative">
            <div className="w-9 h-9 rounded-full bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center text-white text-xs font-bold shadow-md shadow-blue-500/10 border border-blue-400/30">
              U
            </div>
            <span className="absolute bottom-0 right-0 w-2.5 h-2.5 rounded-full bg-emerald-500 border-2 border-[#0f1117]" />
          </div>
          <div className="hidden xl:block text-left">
            <div className="text-xs font-semibold text-[#e4e4e7]">
              Quant Researcher
            </div>
            <div className="text-[11px] text-[#6b7280]">
              Institutional Tier
            </div>
          </div>
        </div>
      </div>
    </header>
  );
};

export default TopBar;
