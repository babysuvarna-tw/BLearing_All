import Link from "next/link";
import { ChevronRight, Cloud } from "lucide-react";
import { AccountSummary } from "@/lib/api";
import { SEVERITY_DOT } from "@/lib/utils";

export default function AccountCard({ account }: { account: AccountSummary }) {
  const sev = account.severity_counts;
  const criticalPct = account.total_vulns
    ? Math.round((sev.CRITICAL / account.total_vulns) * 100)
    : 0;

  return (
    <Link
      href={`/accounts/${account.id}`}
      className="card p-5 hover:border-blue-600/40 hover:bg-slate-800/80 transition-all group block"
    >
      {/* Cloud badge + name */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-slate-700/60 flex items-center justify-center">
            <Cloud className="w-4 h-4 text-slate-300" />
          </div>
          <div>
            <div className="font-semibold text-white text-sm leading-tight">{account.account_name}</div>
            <div className="text-slate-500 text-xs mt-0.5">{account.cloud_provider}</div>
          </div>
        </div>
        <ChevronRight className="w-4 h-4 text-slate-600 group-hover:text-blue-400 transition-colors mt-1" />
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-2 mb-4">
        <StatChip label="Repos" value={account.repo_count} />
        <StatChip label="Vulns" value={account.total_vulns} highlight />
        <StatChip label="Critical %" value={`${criticalPct}%`} danger={criticalPct > 20} />
      </div>

      {/* Severity breakdown */}
      <div className="space-y-1.5">
        {(["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const).map((s) => {
          const count = sev[s] || 0;
          const pct = account.total_vulns ? (count / account.total_vulns) * 100 : 0;
          return (
            <div key={s} className="flex items-center gap-2">
              <span className={`w-2 h-2 rounded-full flex-shrink-0 ${SEVERITY_DOT[s]}`} />
              <span className="text-slate-400 text-xs w-16">{s}</span>
              <div className="flex-1 bg-slate-700/40 rounded-full h-1.5 overflow-hidden">
                <div
                  className={`h-full rounded-full ${SEVERITY_DOT[s]}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
              <span className="text-slate-300 text-xs w-6 text-right">{count}</span>
            </div>
          );
        })}
      </div>
    </Link>
  );
}

function StatChip({
  label,
  value,
  highlight,
  danger,
}: {
  label: string;
  value: string | number;
  highlight?: boolean;
  danger?: boolean;
}) {
  return (
    <div className="bg-slate-700/30 rounded-lg px-2 py-2 text-center">
      <div className={`text-lg font-bold ${danger ? "text-red-400" : highlight ? "text-white" : "text-blue-400"}`}>
        {value}
      </div>
      <div className="text-slate-500 text-xs">{label}</div>
    </div>
  );
}
