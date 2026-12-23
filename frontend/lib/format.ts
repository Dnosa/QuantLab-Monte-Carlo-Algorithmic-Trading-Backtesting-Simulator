/** Display formatters. Missing/undefined values render as an em dash, never as 0. */

export const dash = "—";

const isNum = (x: number | null | undefined): x is number => typeof x === "number" && Number.isFinite(x);

/** Fraction (0.1234) -> "12.34%". */
export const pct = (x: number | null | undefined, digits = 2): string =>
  isNum(x) ? `${(x * 100).toFixed(digits)}%` : dash;

export const num = (x: number | null | undefined, digits = 2): string =>
  isNum(x) ? x.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }) : dash;

export const money = (x: number | null | undefined, digits = 2): string =>
  isNum(x) ? `${x < 0 ? "-" : ""}$${Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}` : dash;

export const dateTime = (iso: string | null | undefined): string =>
  iso ? new Date(iso).toISOString().replace("T", " ").slice(0, 16) + " UTC" : dash;

/** Clean human-readable dataset name from stored `{uuid}_raw_{filename}` path. */
export const datasetLabel = (originalFilePath: string | null | undefined, fallbackId?: string): string => {
  if (originalFilePath) {
    const base = originalFilePath.split(/[\\/]/).pop() ?? "";
    const cleaned = base.replace(/^[0-9a-fA-F-]{36}_raw_/, "");
    if (cleaned) return cleaned;
  }
  return fallbackId ? fallbackId.slice(0, 8) : dash;
};

/** Tailwind text colour for a signed value (subtle green/red). */
export const signClass = (x: number | null | undefined): string =>
  !isNum(x) || x === 0 ? "text-[#e4e4e7]" : x > 0 ? "text-[#10b981]" : "text-[#ef4444]";
