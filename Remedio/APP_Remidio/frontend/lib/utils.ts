import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "bg-red-900/60 text-red-300 border-red-700/50",
  HIGH: "bg-orange-900/60 text-orange-300 border-orange-700/50",
  MEDIUM: "bg-yellow-900/60 text-yellow-300 border-yellow-700/50",
  LOW: "bg-blue-900/60 text-blue-300 border-blue-700/50",
  UNKNOWN: "bg-slate-700/60 text-slate-300 border-slate-600/50",
};

export const SEVERITY_DOT: Record<string, string> = {
  CRITICAL: "bg-red-500",
  HIGH: "bg-orange-500",
  MEDIUM: "bg-yellow-500",
  LOW: "bg-blue-400",
  UNKNOWN: "bg-slate-400",
};

export const RISK_COLORS: Record<string, string> = {
  HIGH: "bg-red-900/60 text-red-300 border-red-700/50",
  LOW: "bg-green-900/60 text-green-300 border-green-700/50",
  PATCH: "bg-emerald-900/60 text-emerald-300 border-emerald-700/50",
  NONE: "bg-slate-700/60 text-slate-300 border-slate-600/50",
  UNKNOWN: "bg-slate-700/60 text-slate-400 border-slate-600/50",
};

export const REMEDIATION_STATUS_COLORS: Record<string, string> = {
  PENDING: "bg-slate-700/60 text-slate-300",
  ANALYZED: "bg-blue-900/60 text-blue-300",
  PR_CREATED: "bg-purple-900/60 text-purple-300",
  MERGED: "bg-green-900/60 text-green-300",
  FAILED: "bg-red-900/60 text-red-300",
};

export const EVENT_ICONS: Record<string, string> = {
  start: "🚀",
  step: "▶",
  info: "ℹ",
  analysis: "🔍",
  pr_created: "📦",
  jira: "📌",
  complete: "✅",
  error: "❌",
};

export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export function totalSeverity(counts: Record<string, number>): number {
  return Object.values(counts).reduce((a, b) => a + b, 0);
}
