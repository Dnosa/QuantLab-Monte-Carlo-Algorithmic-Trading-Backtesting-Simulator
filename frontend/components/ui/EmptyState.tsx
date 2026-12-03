'use client';

import React from "react";
import { cn } from "@/lib/utils";
import { LucideIcon } from "lucide-react";

export interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: {
    label: string;
    onClick?: () => void;
    href?: string;
    icon?: React.ReactNode;
  };
  secondaryAction?: {
    label: string;
    onClick?: () => void;
    href?: string;
  };
  badge?: string;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon: Icon,
  title,
  description,
  action,
  secondaryAction,
  badge,
  className,
}) => {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center text-center p-8 lg:p-12 rounded-xl bg-[#1a1d27]/60 border border-[#2a2d3a] border-dashed relative overflow-hidden",
        className
      )}
    >
      {/* Background glow circle */}
      <div className="absolute w-48 h-48 bg-blue-500/5 rounded-full blur-3xl pointer-events-none" />

      {badge && (
        <span className="mb-4 inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[#222639] text-[#9ca3af] border border-[#2a2d3a]">
          <span className="w-1.5 h-1.5 rounded-full bg-[#3b82f6]" />
          {badge}
        </span>
      )}

      {/* Icon with glowing double ring */}
      <div className="relative mb-5">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-b from-[#222639] to-[#1a1d27] border border-[#2a2d3a] flex items-center justify-center text-[#3b82f6] shadow-inner shadow-blue-500/10">
          <Icon className="w-8 h-8 stroke-[1.6]" />
        </div>
        <div className="absolute -inset-1 rounded-2xl bg-blue-500/10 -z-10 blur-sm animate-pulse-glow" />
      </div>

      <h3 className="text-lg font-semibold text-[#e4e4e7] tracking-tight max-w-md">
        {title}
      </h3>

      <p className="mt-2 text-sm text-[#9ca3af] max-w-md leading-relaxed">
        {description}
      </p>

      {(action || secondaryAction) && (
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          {action && (
            action.href ? (
              <a
                href={action.href}
                className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg bg-[#3b82f6] hover:bg-[#2563eb] text-white shadow-lg shadow-blue-500/20 transition-all duration-200 border border-blue-400/30"
              >
                {action.icon}
                <span>{action.label}</span>
              </a>
            ) : (
              <button
                type="button"
                onClick={action.onClick}
                className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg bg-[#3b82f6] hover:bg-[#2563eb] text-white shadow-lg shadow-blue-500/20 transition-all duration-200 border border-blue-400/30 active:scale-[0.98]"
              >
                {action.icon}
                <span>{action.label}</span>
              </button>
            )
          )}

          {secondaryAction && (
            secondaryAction.href ? (
              <a
                href={secondaryAction.href}
                className="inline-flex items-center px-4 py-2 text-sm font-medium rounded-lg bg-[#1a1d27] hover:bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a] transition-all duration-200"
              >
                {secondaryAction.label}
              </a>
            ) : (
              <button
                type="button"
                onClick={secondaryAction.onClick}
                className="inline-flex items-center px-4 py-2 text-sm font-medium rounded-lg bg-[#1a1d27] hover:bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a] transition-all duration-200 active:scale-[0.98]"
              >
                {secondaryAction.label}
              </button>
            )
          )}
        </div>
      )}
    </div>
  );
};

export default EmptyState;
