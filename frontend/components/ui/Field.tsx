import React from "react";

export const inputClass =
  "w-full h-9 px-3 text-xs rounded-lg bg-[#0f1117] border border-[#2a2d3a] text-[#e4e4e7] placeholder-[#6b7280] focus:outline-none focus:border-[#3b82f6] disabled:opacity-50";

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-xs">
      <span className="block text-[#9ca3af] font-medium mb-1">{label}</span>
      {children}
      {hint && <span className="block text-[11px] text-[#6b7280] mt-1">{hint}</span>}
    </label>
  );
}
