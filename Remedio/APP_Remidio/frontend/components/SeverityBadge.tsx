import { cn, SEVERITY_COLORS, RISK_COLORS, REMEDIATION_STATUS_COLORS } from "@/lib/utils";

export default function SeverityBadge({ severity }: { severity: string }) {
  const upper = (severity || "UNKNOWN").toUpperCase();
  return (
    <span className={cn("px-2 py-0.5 rounded text-xs font-semibold border", SEVERITY_COLORS[upper] ?? SEVERITY_COLORS.UNKNOWN)}>
      {upper}
    </span>
  );
}

export function RiskBadge({ risk }: { risk: string | null }) {
  if (!risk) return <span className="text-slate-600 text-xs">—</span>;
  const upper = risk.toUpperCase();
  return (
    <span className={cn("px-2 py-0.5 rounded text-xs font-semibold border", RISK_COLORS[upper] ?? RISK_COLORS.UNKNOWN)}>
      {upper}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const upper = (status || "PENDING").toUpperCase();
  return (
    <span className={cn("px-2 py-0.5 rounded text-xs font-medium", REMEDIATION_STATUS_COLORS[upper] ?? "bg-slate-700/60 text-slate-300")}>
      {upper}
    </span>
  );
}
