'use client';

import React from "react";
import { cn } from "@/lib/utils";

export interface CardProps extends Omit<React.HTMLAttributes<HTMLDivElement>, "title"> {
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  icon?: React.ReactNode;
  headerAction?: React.ReactNode;
  variant?: "default" | "glass" | "subtle";
  hoverEffect?: boolean;
}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  (
    {
      className,
      title,
      subtitle,
      icon,
      headerAction,
      variant = "default",
      hoverEffect = false,
      children,
      ...props
    },
    ref
  ) => {
    const variantStyles = {
      default: "bg-[#1a1d27] border-[#2a2d3a]",
      glass: "bg-[#1a1d27]/80 backdrop-blur-md border-[#2a2d3a]/80 shadow-xl",
      subtle: "bg-[#141721] border-[#222638]",
    };

    return (
      <div
        ref={ref}
        className={cn(
          "rounded-xl border transition-all duration-200 text-[#e4e4e7]",
          variantStyles[variant],
          hoverEffect &&
            "hover:border-[#3b82f6]/40 hover:shadow-lg hover:shadow-blue-500/5 hover:-translate-y-0.5",
          className
        )}
        {...props}
      >
        {(title || subtitle || icon || headerAction) && (
          <div className="flex items-start justify-between p-5 pb-3 border-b border-[#2a2d3a]/60 gap-4">
            <div className="flex items-center gap-3">
              {icon && (
                <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-[#222639] border border-[#2a2d3a] text-[#3b82f6]">
                  {icon}
                </div>
              )}
              <div>
                {title && (
                  <h3 className="text-base font-semibold text-[#e4e4e7] tracking-tight">
                    {title}
                  </h3>
                )}
                {subtitle && (
                  <p className="text-xs text-[#9ca3af] mt-0.5">{subtitle}</p>
                )}
              </div>
            </div>
            {headerAction && (
              <div className="flex items-center gap-2 shrink-0">{headerAction}</div>
            )}
          </div>
        )}
        <div className="p-5">{children}</div>
      </div>
    );
  }
);

Card.displayName = "Card";
export default Card;
