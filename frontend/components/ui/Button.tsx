'use client';

import React from "react";
import { cn } from "@/lib/utils";
import { Loader2 } from "lucide-react";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "success" | "danger" | "ghost" | "outline" | "secondary";
  size?: "sm" | "md" | "lg";
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "primary",
      size = "md",
      isLoading = false,
      disabled,
      leftIcon,
      rightIcon,
      children,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      "inline-flex items-center justify-center font-medium rounded-lg transition-all duration-200 select-none focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-[#0f1117] active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none disabled:active:scale-100";

    const variantStyles = {
      primary:
        "bg-[#3b82f6] hover:bg-[#2563eb] text-white shadow-lg shadow-blue-500/20 focus:ring-blue-500 border border-blue-400/30 hover:border-blue-300/40",
      success:
        "bg-[#10b981] hover:bg-[#059669] text-white shadow-lg shadow-emerald-500/20 focus:ring-emerald-500 border border-emerald-400/30 hover:border-emerald-300/40",
      danger:
        "bg-[#ef4444] hover:bg-[#dc2626] text-white shadow-lg shadow-red-500/20 focus:ring-red-500 border border-red-400/30 hover:border-red-300/40",
      secondary:
        "bg-[#1a1d27] hover:bg-[#222639] text-[#e4e4e7] border border-[#2a2d3a] hover:border-[#373b4d] focus:ring-slate-500",
      outline:
        "bg-transparent hover:bg-[#1a1d27] text-[#e4e4e7] border border-[#2a2d3a] hover:border-[#3b82f6] focus:ring-blue-500",
      ghost:
        "bg-transparent hover:bg-[#1a1d27]/70 text-[#9ca3af] hover:text-[#e4e4e7] focus:ring-slate-500",
    };

    const sizeStyles = {
      sm: "h-8 px-3 text-xs gap-1.5",
      md: "h-10 px-4 text-sm gap-2",
      lg: "h-12 px-6 text-base gap-2.5",
    };

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variantStyles[variant], sizeStyles[size], className)}
        {...props}
      >
        {isLoading ? (
          <Loader2 className="w-4 h-4 animate-spin shrink-0" />
        ) : (
          leftIcon && <span className="shrink-0">{leftIcon}</span>
        )}
        <span>{children}</span>
        {!isLoading && rightIcon && <span className="shrink-0">{rightIcon}</span>}
      </button>
    );
  }
);

Button.displayName = "Button";
export default Button;
