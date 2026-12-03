'use client';

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { useLayout } from "./LayoutContext";
import {
  LayoutDashboard,
  Database,
  FlaskConical,
  BarChart3,
  Dice5,
  Building2,
  ShieldAlert,
  GitCompare,
  FileText,
  Settings,
  X,
  TrendingUp,
} from "lucide-react";

interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface NavGroup {
  label?: string;
  items: NavItem[];
}

const navGroups: NavGroup[] = [
  {
    items: [
      { name: "Dashboard", href: "/", icon: LayoutDashboard },
    ],
  },
  {
    label: "DATA & STRATEGY",
    items: [
      { name: "Market Data", href: "/market-data", icon: Database },
      { name: "Strategy Lab", href: "/strategy-lab", icon: FlaskConical },
    ],
  },
  {
    label: "SIMULATION & TESTING",
    items: [
      { name: "Backtesting", href: "/backtesting", icon: BarChart3 },
      { name: "Monte Carlo", href: "/monte-carlo", icon: Dice5 },
      { name: "Prop Firm Simulator", href: "/prop-firm", icon: Building2 },
    ],
  },
  {
    label: "ANALYTICS & REPORTS",
    items: [
      { name: "Risk Analysis", href: "/risk-analysis", icon: ShieldAlert },
      { name: "Strategy Comparison", href: "/strategy-comparison", icon: GitCompare },
      { name: "Reports", href: "/reports", icon: FileText },
    ],
  },
  {
    label: "PREFERENCES",
    items: [
      { name: "Settings", href: "/settings", icon: Settings },
    ],
  },
];

export const Sidebar: React.FC = () => {
  const pathname = usePathname();
  const { sidebarOpen, setSidebarOpen } = useLayout();

  return (
    <>
      {/* Mobile backdrop overlay */}
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden transition-opacity"
          aria-hidden="true"
        />
      )}

      {/* Sidebar container */}
      <aside
        className={cn(
          "fixed top-0 bottom-0 left-0 z-50 w-[280px] bg-[#0f1117] border-r border-[#2a2d3a] flex flex-col transition-transform duration-300 ease-in-out lg:translate-x-0",
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Header / Logo */}
        <div className="h-16 px-6 flex items-center justify-between border-b border-[#2a2d3a]/60">
          <Link
            href="/"
            onClick={() => setSidebarOpen(false)}
            className="flex items-center gap-3 group"
          >
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center shadow-lg shadow-blue-500/20 group-hover:scale-105 transition-transform duration-200">
              <TrendingUp className="w-5 h-5 text-white stroke-[2.2]" />
            </div>
            <div>
              <span className="text-lg font-bold tracking-tight bg-gradient-to-r from-white via-zinc-200 to-zinc-400 bg-clip-text text-transparent">
                Quant<span className="text-blue-500">Lab</span>
              </span>
              <span className="block text-[10px] text-[#6b7280] tracking-wider uppercase font-medium">
                Research Terminal
              </span>
            </div>
          </Link>

          {/* Mobile close button */}
          <button
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-[#9ca3af] hover:text-white hover:bg-[#1a1d27]"
            aria-label="Close sidebar"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation list */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-6">
          {navGroups.map((group, groupIdx) => (
            <div key={groupIdx} className="space-y-1">
              {group.label && (
                <div className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-[#6b7280] uppercase">
                  {group.label}
                </div>
              )}
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href);

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setSidebarOpen(false)}
                    className={cn(
                      "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150 relative group",
                      isActive
                        ? "text-white bg-[#1a1d27] shadow-sm shadow-blue-500/5 font-semibold"
                        : "text-[#9ca3af] hover:text-[#e4e4e7] hover:bg-[#1a1d27]/50"
                    )}
                  >
                    {/* Active left border indicator */}
                    {isActive && (
                      <span className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-full bg-[#3b82f6] shadow-md shadow-blue-500/50" />
                    )}

                    <Icon
                      className={cn(
                        "w-4 h-4 transition-colors duration-150 shrink-0",
                        isActive
                          ? "text-[#3b82f6]"
                          : "text-[#6b7280] group-hover:text-[#9ca3af]"
                      )}
                    />
                    <span className="truncate">{item.name}</span>
                  </Link>
                );
              })}
            </div>
          ))}
        </div>

        {/* Footer / Version Badge */}
        <div className="p-4 border-t border-[#2a2d3a]/60">
          <div className="p-3 rounded-lg bg-[#1a1d27]/70 border border-[#2a2d3a] flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-[#e4e4e7]">
                QuantLab Engine
              </div>
              <div className="text-[11px] text-[#6b7280]">
                v0.1.0 — Foundation
              </div>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
              </span>
              <span className="text-[10px] font-medium text-emerald-400">Ready</span>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
