'use client';

import React from "react";
import { cn } from "@/lib/utils";

export interface StatCardProps {
  title: string;
  value?: string | number | null;
  subtitle?: string;
  icon?: React.ReactNode;
  iconColor?: "blue" | "green" | "red" | "purple" | "amber";
  trend?: {
    value: string;
    isPositive?: boolean;
    isNeutral?: boolean;
  };
  className?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  subtitle,
  icon,
  iconColor = "blue",
  trend,
  className,
}) => {
  const iconColorStyles = {
    blue: "bg-blue-500/10 text-[#3b82f6] border-blue-500/20",
    green: "bg-emerald-500/10 text-[#10b981] border-emerald-500/20",
    red: "bg-red-500/10 text-[#ef4444] border-red-500/20",
    purple: "bg-purple-500/10 text-[#8b5cf6] border-purple-500/20",
    amber: "bg-amber-500/10 text-[#f59e0b] border-amber-500/20",
  };

  const displayValue =
    value === undefined || value === null || value === "" ? "—" : value;

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-xl bg-[#1a1d27] border border-[#2a2d3a] p-5 transition-all duration-200",
        "hover:border-[#3b82f6]/40 hover:shadow-lg hover:shadow-blue-500/5 hover:-translate-y-0.5",
        className
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-[#9ca3af]">
          {title}
        </span>
        {icon && (
          <div
            className={cn(
              "flex items-center justify-center w-9 h-9 rounded-lg border",
              iconColorStyles[iconColor]
            )}
          >
            {icon}
          </div>
        )}
      </div>

      <div className="mt-3 flex items-baseline gap-2">
        <span className="text-2xl lg:text-3xl font-bold tracking-tight text-[#e4e4e7]">
          {displayValue}
        </span>
        {trend && (
          <span
            className={cn(
              "text-xs font-semibold px-1.5 py-0.5 rounded",
              trend.isNeutral
                ? "bg-slate-500/10 text-[#9ca3af]"
                : trend.isPositive
                ? "bg-emerald-500/10 text-[#10b981]"
                : "bg-red-500/10 text-[#ef4444]"
            )}
          >
            {trend.value}
          </span>
        )}
      </div>

      {subtitle && (
        <p className="mt-2 text-xs text-[#6b7280] font-normal truncate">
          {subtitle}
        </p>
      )}

      {/* Decorative subtle background gradient */}
      <div className="pointer-events-none absolute -right-6 -bottom-6 w-24 h-24 bg-blue-500/5 rounded-full blur-2xl" />
    </div>
  );
};

export default StatCard;
